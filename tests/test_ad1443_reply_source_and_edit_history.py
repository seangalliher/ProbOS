"""AD-1443 (#2320): a Ward Room reply names its source, and an edit keeps the earlier text.

A real ``WardRoomService`` over SQLite and a real ``RecordsStore``, both in ``tmp_path``, asked through the QUERY step's
own function. The crew's reply goes through the real reply extractor, with stand-ins for its similarity, cooldown and
command helpers. One test starts a ship. No model runs. Does not prove: how often a crew member names a source, or
whether the source it names supports its claim.
"""

from __future__ import annotations

import importlib
import json
import logging
import re
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from probos.api_models import CreatePostRequest
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks import ComposeHandler
from probos.cognitive.sub_tasks.compose import _build_proactive_compose_prompt, _build_ward_room_compose_prompt
from probos.cognitive.sub_tasks.query import _query_ward_room_lookup
from probos.config import NatsConfig, SystemConfig
from probos.config_models.crew import WardRoomConfig
from probos.config_models.knowledge import RecordsConfig
from probos.knowledge.records_store import RecordsStore
from probos.proactive import ProactiveCognitiveLoop
from probos.routers.wardroom import wardroom_create_post
from probos.runtime import ProbOSRuntime
from probos.types import LLMResponse
from probos.ward_room.lookup import lookup_grounding
from probos.ward_room.service import WardRoomService
from tests.test_ad1337_render_seam import _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known

FORGE = "forge-1"  # Engineering
LAFORGE = "laforge-1"  # Engineering
CHAPEL = "chapel-1"  # Medical
READERS = {FORGE: ("Forge", "engineering"), LAFORGE: ("LaForge", "engineering"), CHAPEL: ("Chapel", "medical")}
CLAIM = "Relay 4 is at 93 percent of its rated load."
SECRET = "The spare coil is hidden behind panel nine."
VALUE = "tok-R5x8Wm2Qz6Lp4Kd9"
RECORD = "reports/relay.md"
PRIVATE_RECORD = "notebooks/Forge/relay.md"
NO_POST = "post:00000000-0000-4000-8000-000000000000"
NONE_GIVEN = "Source: none given."
UNSEEN = "Source: one was given, but no post or record you can see matches it."
_SPEC = SubTaskSpec(sub_task_type=SubTaskType.QUERY, name="lookup", context_keys=("ward_room_lookup",))


def _origins() -> Any:
    """The new module, looked up inside each test, so that a missing one is that test's own failure."""
    return importlib.import_module("probos.ward_room.origins")


@asynccontextmanager
async def _ship(tmp_path: Path) -> AsyncIterator[Any]:
    """A started Ward Room with two engineers and one medical officer aboard."""
    ward_room = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=lambda *_args, **_kwargs: None)
    await ward_room.start()
    try:
        for agent_id, (_, department) in READERS.items():
            channel = await ward_room.get_channel_by_department(department)
            await ward_room.subscribe(agent_id, channel.id)
        yield ward_room
    finally:
        await ward_room.stop()


async def _records(tmp_path: Path, ward_room: Any) -> RecordsStore:
    """Ship's Records with one open record and one private to Forge, attached to the Ward Room."""
    store = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    await store.initialize()
    await store.write_entry("Forge", RECORD, CLAIM, "a test record")
    await store.write_entry("Forge", PRIVATE_RECORD, SECRET, "a private one", classification="private")
    origins = _origins()  # before the attachment, so that a missing module is what fails
    ward_room.attach_record_origins(
        origins.RecordOrigins(records=store, reader_of=lambda agent_id: READERS.get(agent_id, ("", ""))),
    )
    return store


async def _thread(ward_room: Any, department: str = "engineering", body: str = CLAIM) -> Any:
    """A new thread by FORGE in a department's channel."""
    channel = await ward_room.get_channel_by_department(department)
    return await ward_room.create_thread(channel.id, FORGE, "Plasma relay", body, author_callsign="Forge")


async def _private_thread(ward_room: Any) -> Any:
    """A direct message of FORGE to LAFORGE."""
    channel = await ward_room.get_or_create_dm_channel(FORGE, LAFORGE, "Forge", "LaForge")
    return await ward_room.create_thread(channel.id, FORGE, "Between us", SECRET, author_callsign="Forge")


async def _reply(ward_room: Any, thread_id: str, body: str, author: str = FORGE, **more: Any) -> Any:
    return await ward_room.create_post(thread_id, author, body, author_callsign=READERS[author][0], **more)


async def _look(ward_room: Any, reader: str, ref: str, *, masker: Any = None, offset: object = None) -> str:
    """What the chain's lookup step shows ``reader`` of a record that it finds."""
    answer = await _query_ward_room_lookup(
        SimpleNamespace(ward_room=ward_room, secret_masker=masker), _SPEC,
        {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": offset, "_agent_id": reader},
    )
    assert answer["ward_room_lookup_outcome"] == "found", answer["ward_room_lookup"]
    return answer["ward_room_lookup"]


async def _rows(ward_room: Any, sql: str, *params: Any) -> list[tuple[Any, ...]]:
    async with ward_room._db.execute(sql, params) as cursor:
        return [tuple(row) async for row in cursor]


async def _run(ward_room: Any, sql: str, *params: Any) -> None:
    await ward_room._db.execute(sql, params)
    await ward_room._db.commit()


async def _crew_says(ward_room: Any, author: str, text: str) -> None:
    """``author``'s proactive output ``text``, through the real reply extractor."""
    runtime = MagicMock()
    runtime.ward_room = ward_room
    runtime.boot_camp = None
    runtime.config.ward_room = SimpleNamespace(max_thread_posts=50)
    runtime.callsign_registry.get_callsign.return_value = READERS[author][0]
    loop: Any = ProactiveCognitiveLoop.__new__(ProactiveCognitiveLoop)
    loop._runtime = runtime
    loop._reply_cooldowns = {}
    loop._is_similar_to_recent_posts = AsyncMock(return_value=False)
    loop._get_comm_gate_overrides = MagicMock(return_value=None)
    loop._extract_commands_from_reply = AsyncMock(side_effect=lambda _agent, body, _callsign: (body, []))
    loop._maybe_suggest_escalation = MagicMock()
    agent = SimpleNamespace(id=author, agent_type="builder", callsign=READERS[author][0])
    await loop._extract_and_execute_replies(agent, text)


# -- A reply names its source -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["reply", "opening-post"])
async def test_a_reply_names_a_post_and_the_next_reader_gets_the_original(tmp_path: Path, kind: str) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room, body=CLAIM if kind == "opening-post" else "Status?")
        source = thread if kind == "opening-post" else await _reply(ward_room, thread.id, CLAIM)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        citing = await _reply(ward_room, medical.id, "It runs hot.", LAFORGE, origin_ref=f"post:{source.id[:8]}")
        assert citing.origin_ref == f"post:{source.id}", "the whole id is stored"
        lines = (await _look(ward_room, CHAPEL, citing.id)).split("\n")
        what = "thread" if kind == "opening-post" else "post"
        [place] = [line for line in lines if line.startswith("Source: ")]
        assert place.startswith(f"Source: {what} {source.id} by Forge at ")
        assert place.endswith(", #Engineering. Look up that id to read it whole.")
        assert f"Source text: {CLAIM}" in lines
        assert lines[-1] == "It runs hot.", "the reply's own text stays last"
        assert CLAIM in await _look(ward_room, CHAPEL, source.id), "the original is one lookup away"


async def test_a_reply_names_a_record_and_its_revision(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        store = await _records(tmp_path, ward_room)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "As recorded.", origin_ref=f"record:{RECORD}")
        assert citing.origin_ref == f"record:{RECORD}@1"
        lines = (await _look(ward_room, CHAPEL, citing.id)).split("\n")
        assert f"Source: record {RECORD}, revision 1" in lines
        assert f"Source text: {CLAIM}" in lines
        await store.write_entry("Forge", RECORD, "Relay 4 was replaced.", "a later text")
        lines = (await _look(ward_room, CHAPEL, citing.id)).split("\n")
        assert (
            f"Source: record {RECORD}, revision 1 (it is now at revision 2, and the text below is the current one)"
        ) in lines
        assert "Source text: Relay 4 was replaced." in lines


async def test_a_crew_reply_names_its_source_and_another_reader_sees_it(tmp_path: Path) -> None:
    """The whole path: the crew member's text, the stored reply, the next reader's lookup."""
    async with _ship(tmp_path) as ward_room:
        source = await _reply(ward_room, (await _thread(ward_room, body="Status?")).id, CLAIM)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        await _crew_says(
            ward_room, LAFORGE,
            f"[REPLY {medical.id}]\nIt runs hot, so keep clear.\n[SOURCE post:{source.id[:8]}]\n[/REPLY]",
        )
        [(reply_id, body, origin_ref)] = await _rows(
            ward_room, "SELECT id, body, origin_ref FROM posts WHERE thread_id = ?", medical.id,
        )
        assert (body, origin_ref) == ("It runs hot, so keep clear.", f"post:{source.id}")
        assert f"Source text: {CLAIM}" in (await _look(ward_room, CHAPEL, reply_id)).split("\n")


async def test_a_crew_reply_whose_source_it_cannot_read_is_posted_without_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    async with _ship(tmp_path) as ward_room:
        private = await _private_thread(ward_room)
        medical = await _thread(ward_room, "medical", "Where is the spare coil?")
        with caplog.at_level(logging.INFO, logger="probos.proactive"):
            await _crew_says(
                ward_room, CHAPEL,
                f"[REPLY {medical.id}]I am told it is behind a panel. [SOURCE post:{private.id}][/REPLY]",
            )
        [(reply_id, body, origin_ref)] = await _rows(
            ward_room, "SELECT id, body, origin_ref FROM posts WHERE thread_id = ?", medical.id,
        )
        assert (body, origin_ref) == ("I am told it is behind a panel.", None)
        assert NONE_GIVEN in (await _look(ward_room, FORGE, reply_id)).split("\n")
        said = [record.getMessage() for record in caplog.records if record.getMessage().startswith("AD-1443: ")]
        assert len(said) == 1 and private.id[:8] not in said[0], "the log names the reply, not what it asked for"


@pytest.mark.parametrize("change", ["source-gone", "thread-locked"])
async def test_a_source_that_goes_before_the_write_does_not_cost_the_crew_its_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, change: str,
) -> None:
    """The change comes after the extractor's check and before the write. Only the source's refusal is tried again."""
    async with _ship(tmp_path) as ward_room:
        source = await _reply(ward_room, (await _thread(ward_room, body="Status?")).id, CLAIM)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        write = ward_room.create_post
        asked: list[str | None] = []

        async def write_after_the_change(**named: Any) -> Any:
            if not asked and change == "source-gone":
                await _run(ward_room, "DELETE FROM posts WHERE id = ?", source.id)
            elif not asked:
                await _run(ward_room, "UPDATE threads SET locked = 1 WHERE id = ?", medical.id)
            asked.append(named.get("origin_ref"))
            return await write(**named)

        monkeypatch.setattr(ward_room, "create_post", write_after_the_change)
        with caplog.at_level(logging.INFO, logger="probos.proactive"):
            await _crew_says(
                ward_room, LAFORGE,
                f"[REPLY {medical.id}]It runs hot, so keep clear. [SOURCE post:{source.id}][/REPLY]",
            )
        named_once = [f"post:{source.id}"]  # the extractor's own check found it readable
        assert asked == (named_once + [None] if change == "source-gone" else named_once)
        stored = await _rows(ward_room, "SELECT body, origin_ref FROM posts WHERE thread_id = ?", medical.id)
        said = [
            record.getMessage() for record in caplog.records
            if record.name == "probos.proactive" and record.getMessage().startswith("AD-1443: ")
        ]
        if change == "source-gone":
            assert stored == [("It runs hot, so keep clear.", None)]
            assert len(said) == 1 and source.id[:8] not in said[0]
        else:
            assert (stored, said) == ([], [])


@pytest.mark.parametrize(
    ("text", "body", "source"),
    [
        pytest.param("It runs hot.\n[SOURCE post:51d91a7d]", "It runs hot.", "post:51d91a7d", id="one"),
        pytest.param(f"It runs hot. `[source record:{RECORD}]`", "It runs hot.", f"record:{RECORD}", id="in-backticks"),
        pytest.param(
            "It runs hot.\n[SOURCE post:51d91a7d]\n[SOURCE post:61d91a7d]", "It runs hot.", "post:51d91a7d", id="two",
        ),
        pytest.param("It runs hot. [SOURCE event:42]", "It runs hot.", "event:42", id="event"),  # AD-1447
        pytest.param("It runs hot. [SOURCE memory:42]", "It runs hot. [SOURCE memory:42]", None, id="another-kind"),
        pytest.param("It runs hot [source needed].", "It runs hot [source needed].", None, id="ordinary-text"),
    ],
)
def test_the_tag_comes_off_and_other_brackets_stay(text: str, body: str, source: str | None) -> None:
    assert _origins().take_source(text) == (body, source)


# -- Who may name a source, and who may see it ----------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["direct-message", "private-record"])
async def test_a_hidden_source_reads_exactly_as_one_that_is_gone(tmp_path: Path, kind: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await _records(tmp_path, ward_room)
        private = await _private_thread(ward_room)
        origin_ref = f"post:{private.id}" if kind == "direct-message" else f"record:{PRIVATE_RECORD}"
        thread = await _thread(ward_room, body="Where is the spare coil?")
        citing = await _reply(ward_room, thread.id, "I know where it is.", origin_ref=origin_ref)
        assert f"Source text: {SECRET}" in (await _look(ward_room, FORGE, citing.id)).split("\n")
        hidden = await _look(ward_room, CHAPEL, citing.id)
        assert UNSEEN in hidden.split("\n")
        for told in (SECRET, private.id[:8], PRIVATE_RECORD, "Between us"):
            assert told not in hidden, told
        if kind == "direct-message":
            await _run(ward_room, "DELETE FROM threads WHERE id = ?", private.id)
        else:
            (tmp_path / "ship-records" / PRIVATE_RECORD).unlink()
        assert await _look(ward_room, CHAPEL, citing.id) == hidden
        assert UNSEEN in (await _look(ward_room, FORGE, citing.id)).split("\n"), "premise: it is gone for its author too"


@pytest.mark.parametrize(
    "case",
    ["hidden", "missing", "malformed", "event", "no-scheme", "later-revision", "private-record", "too-long"],
)
async def test_a_source_the_author_cannot_read_is_refused_in_one_text(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await _records(tmp_path, ward_room)
        private = await _private_thread(ward_room)
        thread = await _thread(ward_room)
        origin_ref = {
            "hidden": f"post:{private.id}",
            "missing": NO_POST,
            "malformed": "post:relay four",
            "event": "event:42",
            "no-scheme": thread.id,
            "later-revision": f"record:{RECORD}@9",
            "private-record": f"record:{PRIVATE_RECORD}",
            "too-long": "record:" + "a" * 300 + ".md",
        }[case]
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", CHAPEL, origin_ref=origin_ref)
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        assert await _rows(ward_room, "SELECT id FROM posts") == [], "nothing is stored"


async def test_the_name_captain_reads_records_as_nobody(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        store = await _records(tmp_path, ward_room)
        reader = _origins().RecordOrigins(records=store, reader_of=lambda _agent_id: ("captain", ""))
        assert (await reader.read("anyone", RECORD)).text.strip() == CLAIM, "premise: a ship record is open"
        assert await reader.read("anyone", PRIVATE_RECORD) is None


async def test_the_route_takes_a_source_and_answers_400_for_one_it_cannot_read(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        runtime = SimpleNamespace(
            ward_room=ward_room, cycle_registry=None, callsign_registry=None, registry=MagicMock(),
        )

        def request(origin_ref: str) -> CreatePostRequest:
            return CreatePostRequest(
                author_id=LAFORGE, body="As Forge wrote.", author_callsign="LaForge", origin_ref=origin_ref,
            )

        answer = await wardroom_create_post(thread.id, request(f"post:{thread.id[:8]}"), runtime)
        assert answer.get("origin_ref") == f"post:{thread.id}"
        with pytest.raises(HTTPException) as refused:
            await wardroom_create_post(thread.id, request("event:42"), runtime)
        assert (refused.value.status_code, refused.value.detail) == (400, _origins().ORIGIN_REFUSED)


async def test_no_source_is_a_normal_state_and_is_said(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, "Noted.")
        text = await _look(ward_room, CHAPEL, reply.id)
        assert NONE_GIVEN in text.split("\n") and text.endswith("\nNoted.")
        assert "Source: " not in await _look(ward_room, CHAPEL, thread.id), "a thread's lookup shows no sources"


async def test_the_other_reads_of_a_reply_do_not_return_the_reference(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        source = await _reply(ward_room, (await _thread(ward_room)).id, "Checked twice.")
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        citing = await _reply(ward_room, medical.id, "It runs hot.", LAFORGE, origin_ref=f"post:{source.id}")
        reads = json.dumps([
            await ward_room.get_post(citing.id),
            await ward_room.get_thread(medical.id),
            await ward_room.get_recent_activity(medical.channel_id, limit=10, since=0.0),
        ], default=str)
        assert "It runs hot." in reads, "premise: the reply is in them"
        assert source.id not in reads and "origin_ref" not in reads


async def test_a_reader_may_cite_the_source_it_was_shown(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        source = await _reply(ward_room, thread.id, "Checked twice.")
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        by_post = await _reply(ward_room, medical.id, "It runs hot.", LAFORGE, origin_ref=f"post:{source.id}")
        by_thread = await _reply(ward_room, medical.id, "It does.", LAFORGE, origin_ref=f"post:{thread.id}")
        assert source.id in lookup_grounding(await ward_room.lookup_record(CHAPEL, by_post.id))
        assert f"thread {thread.id}" in lookup_grounding(await ward_room.lookup_record(CHAPEL, by_thread.id))


async def test_a_sources_text_and_an_earlier_text_are_masked(tmp_path: Path) -> None:
    masker = _real_masker(tmp_path / "masker", gate=VALUE)
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room, body=f"The gate opens with {VALUE} today.")
        citing = await _reply(ward_room, thread.id, f"Use {VALUE} then.", origin_ref=f"post:{thread.id}")
        await ward_room.edit_post(citing.id, FORGE, "Ask the chief for it.")
        assert (await _look(ward_room, CHAPEL, citing.id)).count(VALUE) == 2, "premise: both texts hold it"
        text = await _look(ward_room, CHAPEL, citing.id, masker=masker)
        assert VALUE not in text
        assert "Source text: The gate opens with " in text and "Earlier texts kept: 1." in text


# -- An edit keeps the earlier text -------------------------------------------------------------------------------------


async def test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, "draft 0")
        edits = [(await ward_room.edit_post(reply.id, FORGE, f"draft {n}")).edited_at for n in range(1, 5)]
        times = [reply.created_at, *edits]
        assert await _rows(
            ward_room, "SELECT post_id, body, written_at, replaced_at FROM post_earlier_bodies ORDER BY id",
        ) == [(reply.id, f"draft {n}", times[n], times[n + 1]) for n in range(4)]
        text = await _look(ward_room, CHAPEL, reply.id)
        head, _, earlier = text.partition("\nThis reply was edited. ")
        assert head.endswith("\ndraft 4"), "the text as it is now comes first"
        lines = earlier.split("\n")
        assert lines[0] == "Earlier texts kept: 4. Shown, newest first, each up to 400 characters: 3."
        assert [line.rsplit(": ", 1)[1] for line in lines[1:]] == ["draft 3", "draft 2", "draft 1"]
        assert all(re.match(r"- written \d{4}-.* UTC, replaced \d{4}-.* UTC: ", line) for line in lines[1:])
        assert "This reply was edited" not in await _look(ward_room, CHAPEL, reply.id, offset="3")


async def test_the_same_text_again_adds_no_earlier_text(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, "as it was")
        await ward_room.edit_post(reply.id, FORGE, "as it was")
        assert await _rows(ward_room, "SELECT body FROM post_earlier_bodies") == []


async def test_the_new_text_and_the_earlier_one_are_committed_together(tmp_path: Path) -> None:
    """Any statement that changes a body keeps the earlier one, and one commit holds both."""
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, "first")
        texts = "SELECT body FROM posts UNION ALL SELECT body FROM post_earlier_bodies"
        await ward_room._db.execute("UPDATE posts SET body = 'second' WHERE id = ?", (reply.id,))
        assert await _rows(ward_room, texts) == [("second",), ("first",)]
        other = sqlite3.connect(str(tmp_path / "wr.db"))
        try:
            assert other.execute(texts).fetchall() == [("first",)], "nobody else sees half of it"
        finally:
            other.close()
        await ward_room._db.rollback()
        assert await _rows(ward_room, texts) == [("first",)]


async def test_deleting_a_reply_takes_its_earlier_texts(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        kept, gone = [await _reply(ward_room, thread.id, f"reply {n}") for n in range(2)]
        for reply in (kept, gone):
            await ward_room.edit_post(reply.id, FORGE, "edited")
        await _run(ward_room, "DELETE FROM posts WHERE id = ?", gone.id)
        assert await _rows(ward_room, "SELECT post_id, body FROM post_earlier_bodies") == [(kept.id, "reply 0")]


async def test_a_prune_archives_the_source_and_the_earlier_texts_and_leaves_none_behind(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    month = archive / "ward_room_archive_2026-12.jsonl"
    async with _ship(tmp_path) as ward_room:
        await ward_room.start_prune_loop(WardRoomConfig(enabled=True), archive)
        await ward_room.stop_prune_loop()
        thread = await _thread(ward_room)
        citing = await _reply(ward_room, thread.id, "draft 0", LAFORGE, origin_ref=f"post:{thread.id}")
        plain = await _reply(ward_room, thread.id, "never edited", CHAPEL)
        for n in range(1, 3):
            await ward_room.edit_post(citing.id, LAFORGE, f"draft {n}")
        await _run(ward_room, "UPDATE threads SET last_activity = ?", time.time() - 40 * 86400)
        await ward_room.prune_old_threads(retention_days=7, archive_path=str(month))
        for table in ("threads", "posts", "post_earlier_bodies"):
            assert await _rows(ward_room, f"SELECT COUNT(*) FROM {table}") == [(0,)], table
        posts = {post["id"]: post for post in json.loads(month.read_text(encoding="utf-8"))["posts"]}
        assert posts[citing.id]["origin_ref"] == f"post:{thread.id}"
        assert [one["body"] for one in posts[citing.id]["earlier_bodies"]] == ["draft 0", "draft 1"]
        assert posts[plain.id]["origin_ref"] is None and "earlier_bodies" not in posts[plain.id]
        text = await _look(ward_room, CHAPEL, citing.id)
        assert "from the Ward Room archive (pruned " in text and f"Source text: {CLAIM}" in text.split("\n")
        assert "Earlier texts kept: 2." in text
        assert [line.rsplit(": ", 1)[1] for line in text.split("\n")[-2:]] == ["draft 1", "draft 0"]


# -- A vessel that is older than this change ----------------------------------------------------------------------------

OLD_SCHEMA = """
CREATE TABLE channels (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, channel_type TEXT NOT NULL, department TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL, created_at REAL NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE threads (
    id TEXT PRIMARY KEY, channel_id TEXT NOT NULL, author_id TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
    created_at REAL NOT NULL, last_activity REAL NOT NULL, pinned INTEGER NOT NULL DEFAULT 0,
    locked INTEGER NOT NULL DEFAULT 0, thread_mode TEXT NOT NULL DEFAULT 'discuss',
    max_responders INTEGER NOT NULL DEFAULT 0, reply_count INTEGER NOT NULL DEFAULT 0,
    net_score INTEGER NOT NULL DEFAULT 0, author_callsign TEXT NOT NULL DEFAULT '',
    channel_name TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (channel_id) REFERENCES channels(id)
);
CREATE TABLE posts (
    id TEXT PRIMARY KEY, thread_id TEXT NOT NULL, parent_id TEXT, author_id TEXT NOT NULL, body TEXT NOT NULL,
    created_at REAL NOT NULL, edited_at REAL, deleted INTEGER NOT NULL DEFAULT 0,
    delete_reason TEXT NOT NULL DEFAULT '', deleted_by TEXT NOT NULL DEFAULT '',
    net_score INTEGER NOT NULL DEFAULT 0, author_callsign TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (thread_id) REFERENCES threads(id)
);
CREATE TABLE endorsements (
    id TEXT PRIMARY KEY, target_id TEXT NOT NULL, target_type TEXT NOT NULL, voter_id TEXT NOT NULL,
    direction TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TRIGGER threads_delete_takes_posts_and_votes BEFORE DELETE ON threads
BEGIN
    DELETE FROM endorsements
        WHERE target_id = OLD.id OR target_id IN (SELECT id FROM posts WHERE thread_id = OLD.id);
    DELETE FROM posts WHERE thread_id = OLD.id;
END;
INSERT INTO channels (id, name, channel_type, created_by, created_at)
    VALUES ('ch-old', 'Old Deck', 'custom', 'system', 1000.0);
INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity, reply_count, author_callsign)
    VALUES ('aaaaaaaa-0000-4000-8000-000000000001', 'ch-old', 'forge-1', 'Old', 'opened', 1000.0, 1001.0, 1, 'Forge');
INSERT INTO posts (id, thread_id, author_id, body, created_at, author_callsign)
    VALUES ('bbbbbbbb-0000-4000-8000-000000000001', 'aaaaaaaa-0000-4000-8000-000000000001', 'forge-1', 'an old reply',
            1001.0, 'Forge');
"""


async def test_an_older_vessel_keeps_its_posts_and_gains_both(tmp_path: Path) -> None:
    """The tables and the trigger as the base makes them, started twice with this change."""
    old_reply = "bbbbbbbb-0000-4000-8000-000000000001"
    old_columns = (
        "SELECT id, thread_id, parent_id, author_id, body, created_at, edited_at, deleted, delete_reason, deleted_by, "
        "net_score, author_callsign FROM posts"
    )
    other = sqlite3.connect(str(tmp_path / "wr.db"))
    try:
        other.executescript(OLD_SCHEMA)
        before = other.execute(old_columns).fetchall()
    finally:
        other.close()
    for _ in range(2):
        async with _ship(tmp_path) as ward_room:
            assert await _rows(ward_room, old_columns) == before
            assert NONE_GIVEN in (await _look(ward_room, FORGE, old_reply)).split("\n")
    async with _ship(tmp_path) as ward_room:
        await ward_room.edit_post(old_reply, FORGE, "a new text")
        assert await _rows(ward_room, "SELECT body, written_at FROM post_earlier_bodies") == [("an old reply", 1001.0)]
        await _run(ward_room, "DELETE FROM threads WHERE channel_id = 'ch-old'")
        assert await _rows(ward_room, "SELECT body FROM post_earlier_bodies") == []


# -- The setting --------------------------------------------------------------------------------------------------------


class _Capture:
    """A model client that keeps each request."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(content="ok", tokens_used=1)


@pytest.mark.parametrize(
    ("setting", "mode", "action"),
    [
        pytest.param(True, "proactive_observation", "ward_room_reply", id="on"),
        pytest.param(False, "proactive_observation", "ward_room_reply", id="off"),
        pytest.param(True, "proactive_observation", "endorse", id="no-reply-decided"),
        pytest.param(True, "ward_room_response", "ward_room_reply", id="response-mode"),
    ],
)
async def test_the_prompt_names_sources_only_where_a_tag_is_read(setting: bool, mode: str, action: str) -> None:
    """Without the note, the system prompt is exactly what the mode's own builder makes."""
    builder = {
        "proactive_observation": _build_proactive_compose_prompt, "ward_room_response": _build_ward_room_compose_prompt,
    }[mode]
    context = {"_agent_type": "builder", "_callsign": "Forge", "_department": "engineering"}
    analysis = SubTaskResult(
        sub_task_type=SubTaskType.ANALYZE, name="analyze", result={"intended_actions": [action]}, success=True,
    )
    expected, _ = builder(dict(context), [analysis], "Forge", "engineering")
    if (setting, mode, action) == (True, "proactive_observation", "ward_room_reply"):
        expected += "\n\n" + _origins().REPLY_SOURCE_NOTE
    config = SystemConfig.model_validate({"ward_room": {"reply_source_enabled": setting}})
    llm = _Capture()
    handler = ComposeHandler(llm_client=llm, runtime=SimpleNamespace(agent_work=None, config=config))
    spec = SubTaskSpec(sub_task_type=SubTaskType.COMPOSE, name="compose", prompt_template=mode)
    result = await handler(spec, dict(context), [analysis])
    assert result.success, result.error
    assert llm.requests[0].system_prompt == expected


def test_the_setting_is_off_and_takes_only_a_boolean() -> None:
    assert WardRoomConfig().reply_source_enabled is False
    for value in (1, "yes", None):
        with pytest.raises(ValidationError):
            WardRoomConfig(reply_source_enabled=value)


def test_the_note_teaches_only_forms_that_are_taken() -> None:
    origins = _origins()
    forms = re.findall(r"\[SOURCE [^\]]+\]", origins.REPLY_SOURCE_NOTE)
    assert len(forms) == 3  # AD-1447 adds the event
    for form in forms:
        tag = form.replace("event:<id>", "event:42").replace("<id>", "51d91a7d").replace("<path>", RECORD)
        body, source = origins.take_source(f"Relay 4 is down.\n{tag}")
        assert body == "Relay 4 is down." and origins.parse_origin(source) is not None, form


async def test_a_started_ship_takes_a_record_as_a_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    config = SystemConfig()
    config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
    config.ward_room.enabled = True
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.qa.enabled = False
    assert config.nats.enabled is False, "premise: this start contacts no broker"
    runtime = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient())
    try:
        await runtime.start()
        await runtime.records_store.write_entry("Forge", RECORD, CLAIM, "a test record")
        channel = await runtime.ward_room.get_channel_by_name("All Hands")
        thread = await runtime.ward_room.create_thread(channel.id, "captain", "Relay", "Status?")
        post = await runtime.ward_room.create_post(
            thread.id, "captain", "As recorded.", origin_ref=f"record:{RECORD}",
        )
        assert post.origin_ref == f"record:{RECORD}@1"
    finally:
        await runtime.stop()
