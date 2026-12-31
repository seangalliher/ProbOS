"""AD-1440 (#2338): a crew member looks into an open Ward Room channel by its name.

A real ``WardRoomService`` over SQLite in ``tmp_path``, asked through the QUERY step's own function. Four tests run the
whole routed chain, QUERY to REFLECT, with the real handlers and settings; their stand-ins are the model client, the
runtime and its trust score. No model runs. Does not prove: how often a crew member looks, whether it posts more because
of it, or what a real model makes of the offer.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple

import aiosqlite
import pytest
from pydantic import ValidationError

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks import AnalyzeHandler, ComposeHandler, EvaluateHandler, QueryHandler, ReflectHandler
from probos.cognitive.sub_tasks.analyze import _build_situation_review_prompt, _build_thread_analysis_prompt
from probos.cognitive.sub_tasks.compose import composer_world_text
from probos.cognitive.sub_tasks.query import _query_ward_room_lookup
from probos.config import SystemConfig
from probos.config_models.crew import WardRoomConfig
from probos.types import LLMResponse
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.service import WardRoomService
from tests.test_ad1337_render_seam import _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known
from tests.test_ad1347_s4_ward_room_lookup import _Identities
from tests.test_bf922_output_grounding import _ChainRuntime
from tests.test_bf1020_s2_whole_post_lookup import LABEL, _Trust

FORGE = "forge-1"  # Engineering
LAFORGE = "laforge-1"  # Engineering
CHAPEL = "chapel-1"  # Medical
WORF = "worf-1"  # the ship-wide channel only
GUEST = "guest-1"  # a member of one DM and of nothing else
VISITOR = "0f8b6d3e-5c1a-4b7d-9e2f-3a6c8d1b4e70"
UNMAPPED = "7c2e9a14-6d3b-4f58-8a07-1b9e4d6f2c35"
VALUE = "tok-R5x8Wm2Qz6Lp4Kd9"
MARK = "(AD-1440)"
HEADING = "## Ward Room (an open room you looked into)"
ID_RULE = (  # as both ANALYZE prompts have it on the base
    '   Add "ward_room_lookup" ONLY when you need the text of one\n'
    "   Ward Room thread or post whose id you know (at least its first\n"
    '   8 characters, as in "thread 51d91a7d"), including one pruned\n'
    "   from the Ward Room. List it with the "
)
ID_FIELD = '   "ward_room_lookup", the thread or post id. Omit or set to null\n'  # as both have it on the base
NAME_TOO = ", or an open channel's name"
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


async def _look(
    ward_room: Any, reader: str, ref: str, *, offered: bool = True, masker: Any = None, offset: object = None,
) -> tuple[str, str]:
    """What the chain's lookup step answers ``reader``: the outcome and the text."""
    answer = await _query_ward_room_lookup(
        SimpleNamespace(ward_room=ward_room, secret_masker=masker),
        _SPEC,
        {
            "ward_room_lookup_ref": ref, "ward_room_lookup_offset": offset,
            "_agent_id": reader, "_ward_room_rooms_offered": offered,
        },
    )
    return answer["ward_room_lookup_outcome"], answer["ward_room_lookup"]


async def _engineering_thread(ward_room: Any, title: str = "Plasma relay", callsign: str = "Forge") -> Any:
    """A new Engineering thread by FORGE."""
    engineering = await ward_room.get_channel_by_department("engineering")
    return await ward_room.create_thread(
        engineering.id, FORGE, title, "Relay 4 is at 93 percent.", author_callsign=callsign,
    )


async def _every_row(database: Path) -> dict[str, list[str]]:
    """Every row of every table, each as text."""
    async with aiosqlite.connect(database) as db:
        names = [row[0] for row in await db.execute_fetchall("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return {
            name: sorted(repr(tuple(row)) for row in await db.execute_fetchall(f'SELECT * FROM "{name}"'))
            for name in names
        }


class _Model:
    """One answer for each step that asks, in order: ANALYZE, COMPOSE, EVALUATE, REFLECT. It keeps the user prompts."""

    def __init__(self, analysis: dict[str, Any], reply: str) -> None:
        self._answers = [
            json.dumps(analysis),
            reply,
            json.dumps({"pass": True, "score": 0.9, "criteria": {}, "recommendation": "approve"}),
            json.dumps({"output": reply, "revised": False, "reflection": ""}),
        ]
        self.prompts: list[str] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.prompts.append(request.prompt)
        return LLMResponse(
            content=self._answers.pop(0), tier="fast", model="test-model",
            prompt_tokens=5, completion_tokens=5, tokens_used=10, usage_reported=True,
        )


class _Think(NamedTuple):
    """One routed think: the user prompt of each model request, the steps that ran, the observation, the decision."""

    prompts: list[str]
    steps: list[str]
    observation: dict[str, Any]
    decision: dict[str, Any]


async def _think(
    ward_room: Any, *, setting: bool, room: str | None, trust: float = 0.9, reply: str = "Acknowledged.",
) -> _Think:
    """CHAPEL's whole routed think about a Medical thread; ``room`` is the reference ANALYZE gives, or None for none.

    At trust 0.9 EVALUATE and REFLECT each ask the model, unless EVALUATE stops the draft for ids it was not given.
    At 0.5, the chain's low band, neither does (AD-639).
    """
    medical = await ward_room.get_channel_by_department("medical")
    thread = await ward_room.create_thread(
        medical.id, LAFORGE, "Status", "What is the status?", author_callsign="LaForge",
    )
    actions = ["ward_room_reply"] if room is None else ["ward_room_reply", "ward_room_lookup"]
    model = _Model({
        "contribution_assessment": "RESPOND",
        "intended_actions": actions,
        "ward_room_lookup_ref": room,
        "composition_brief": {"situation": "Status request"},
    }, reply)
    config = SystemConfig.model_validate({"ward_room": {"room_listing_enabled": setting}})
    runtime = _ChainRuntime(
        ward_room=ward_room, config=config, trust_network=SimpleNamespace(get_score=lambda _agent_id: trust),
    )
    agent: Any = CognitiveAgent(
        agent_id=CHAPEL, instructions="Report observed facts.", llm_client=model, runtime=runtime,
    )
    agent.agent_type = "medical_officer"
    agent.callsign = "Chapel"
    agent.department = "medical"
    steps: list[str] = []

    def recorded(handler: Any) -> Any:
        async def run(spec: SubTaskSpec, context: dict[str, Any], prior_results: list[Any]) -> Any:
            steps.append(spec.name)
            return await handler(spec, context, prior_results)

        return run

    executor = SubTaskExecutor(config=config.sub_task)
    executor.register_handler(SubTaskType.QUERY, recorded(QueryHandler(runtime)))
    executor.register_handler(SubTaskType.ANALYZE, recorded(AnalyzeHandler(llm_client=model, runtime=runtime)))
    executor.register_handler(SubTaskType.COMPOSE, recorded(ComposeHandler(llm_client=model, runtime=runtime)))
    executor.register_handler(SubTaskType.EVALUATE, recorded(EvaluateHandler(llm_client=model, runtime=runtime)))
    executor.register_handler(SubTaskType.REFLECT, recorded(ReflectHandler(llm_client=model, runtime=runtime)))
    agent.set_sub_task_executor(executor)
    observation: dict[str, Any] = {
        "intent": "ward_room_notification",
        "intent_id": "ad1440",
        "context": "LaForge: What is the status?",
        "params": {
            "thread_id": thread.id, "channel_id": medical.id, "channel_name": "Medical", "is_dm_channel": False,
            "author_id": LAFORGE, "author_callsign": "LaForge", "title": "Status", "text": "What is the status?",
        },
    }
    decision = await agent._execute_chain_with_intent_routing(observation)
    assert decision is not None, "premise: the chain ran to its end"
    return _Think(model.prompts, steps, observation, decision)


@pytest.mark.parametrize("room", ["#Engineering", "engineering", "  #  ENGINEERING "], ids=["hash", "plain", "spaced"])
async def test_a_crew_member_outside_a_department_lists_its_threads_and_opens_one_by_its_id(
    tmp_path: Path, room: str,
) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _engineering_thread(ward_room)
        await ward_room.create_post(thread.id, LAFORGE, "Confirmed on my side.", author_callsign="LaForge")

        outcome, text = await _look(ward_room, CHAPEL, room)

        assert outcome == "listed"
        assert "#Engineering" in text and "Forge" in text and "replies: 1: Plasma relay" in text
        assert "Relay 4 is at 93 percent." not in text and "Confirmed on my side." not in text
        shown = re.search(r"\[([0-9a-f]{8})\]", text)
        assert shown is not None and thread.id.startswith(shown.group(1))
        opened, record = await _look(ward_room, CHAPEL, shown.group(1))
        assert opened == "found" and "Relay 4 is at 93 percent." in record


async def test_a_listing_is_bounded_newest_activity_first_and_counts_the_rest(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        for number in range(14):
            await _engineering_thread(ward_room, f"Report {number:02d}")
        async with aiosqlite.connect(tmp_path / "wr.db") as db:
            for number in range(14):
                opened = 1_760_000_000.0 + number * 60
                active = 1_760_003_600.0 if number == 0 else opened  # the oldest thread has the newest activity
                await db.execute(
                    "UPDATE threads SET created_at = ?, last_activity = ? WHERE title = ?",
                    (opened, active, f"Report {number:02d}"),
                )
            await db.commit()

        outcome, text = await _look(ward_room, CHAPEL, "#Engineering")

    assert outcome == "listed"
    assert re.findall(r"Report (\d\d)", text) == ["00", *(f"{number:02d}" for number in range(13, 2, -1))]
    assert "Live threads in #Engineering: 14. Listed, newest activity first: 12." in text
    assert text.endswith("Not listed: 2.")
    assert "opened 2025-10-09 08:53 UTC, last activity 2025-10-09 09:53 UTC, replies: 0: Report 00" in text


async def test_a_direct_message_is_never_listed(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.get_or_create_dm_channel(FORGE, LAFORGE, "Forge", "LaForge")
        await ward_room.create_thread(channel.id, FORGE, "Between us", "Quietly.", author_callsign="Forge")

        for reader in (FORGE, LAFORGE, CHAPEL, "captain"):
            _, missing = await _look(ward_room, reader, "#Holodeck 9")
            for ref in (channel.name, f"#{channel.name}"):
                outcome, text = await _look(ward_room, reader, ref)
                assert outcome == "no_room", (reader, ref)
                assert text.replace(ref, "X") == missing.replace("#Holodeck 9", "X"), (reader, ref)
        for room in await ward_room.list_channels():
            if room.channel_type != "dm":
                outcome, text = await _look(ward_room, FORGE, room.name)
                assert outcome == "listed" and "Between us" not in text, room.name


@pytest.mark.parametrize("reader", [VISITOR, UNMAPPED, ""], ids=["visitor", "unmapped", "blank"])
async def test_a_visitor_an_unmapped_id_and_a_blank_are_refused_as_the_lookup_refuses_them(
    tmp_path: Path, reader: str,
) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _engineering_thread(ward_room)
        ward_room._identity_registry = _Identities({}, frozenset({VISITOR}))

        looked = await _look(ward_room, reader, "#Engineering")
        by_id = await _look(ward_room, reader, thread.id[:8])

    assert looked == by_id and looked[0] == "refused"


@pytest.mark.parametrize("reader", ["stranger-1", "captain", GUEST])
async def test_an_id_that_is_in_no_open_channel_sees_no_room(tmp_path: Path, reader: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await ward_room.get_or_create_dm_channel(GUEST, FORGE, "Guest", "Forge")
        await _engineering_thread(ward_room)

        outcome, text = await _look(ward_room, reader, "#Engineering")

    assert outcome == "no_room" and "Plasma relay" not in text


async def test_looking_changes_nothing_and_tells_nobody(tmp_path: Path) -> None:
    events: list[Any] = []
    async with _ship(tmp_path, events) as ward_room:
        await _engineering_thread(ward_room)
        async with aiosqlite.connect(tmp_path / "wr.db") as db:
            await db.execute("UPDATE memberships SET last_seen = 0")  # any later position would differ
            await db.commit()
        rows, sent = await _every_row(tmp_path / "wr.db"), list(events)
        assert rows["memberships"] and rows["threads"], "premise: the tables that matter are read"

        for reader in (CHAPEL, FORGE):  # not a member, and a member with something unread
            assert (await _look(ward_room, reader, "#Engineering"))[0] == "listed"

        assert await _every_row(tmp_path / "wr.db") == rows
        assert events == sent


async def test_an_archived_room_is_not_listed(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel("Warp theory", "custom", FORGE)
        await ward_room.create_thread(channel.id, FORGE, "Field notes", "Open notes.", author_callsign="Forge")
        assert (await _look(ward_room, CHAPEL, "#Warp theory"))[0] == "listed"

        await ward_room.archive_channel(channel.id)
        outcome, text = await _look(ward_room, CHAPEL, "#Warp theory")

    assert outcome == "no_room" and "Field notes" not in text


async def test_credentials_in_a_listing_are_masked(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel(f"Room {VALUE}", "custom", FORGE)
        await ward_room.create_thread(
            channel.id, FORGE, "t" * 69 + " " + VALUE, "Open notes.", author_callsign=VALUE,
        )

        outcome, text = await _look(
            ward_room, CHAPEL, f"#Room {VALUE}", masker=_real_masker(tmp_path, github=VALUE),
        )

    assert outcome == "listed"
    assert "Live threads in #Room <secret:github>: 1." in text
    assert "] <secret:github>, opened " in text
    assert text.endswith("t" * 69 + " <secret...")  # masked whole, then cut to 80 characters
    assert VALUE[:5] not in text


@pytest.mark.parametrize(("trust", "requests"), [(0.5, 2), (0.9, 4)], ids=["low-trust", "high-trust"])
async def test_a_look_costs_one_step_and_no_model_call_more(tmp_path: Path, trust: float, requests: int) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _engineering_thread(ward_room, "Report 11", "LaForge")

        plain = await _think(ward_room, setting=True, room=None, trust=trust)
        by_id = await _think(ward_room, setting=True, room=thread.id, trust=trust)
        looked = await _think(ward_room, setting=True, room="#Engineering", trust=trust)

    assert by_id.observation["_ward_room_lookup_outcome"] == "found"
    assert looked.observation["_ward_room_lookup_outcome"] == "listed"
    assert len(plain.prompts) == len(by_id.prompts) == len(looked.prompts) == requests  # the draft cites no id
    before, after = ["query-thread-context", "analyze-thread"], ["compose-reply", "evaluate-reply", "reflect-reply"]
    assert plain.steps == before + after
    assert looked.steps == by_id.steps == [*before, "ward-room-lookup", *after]
    assert MARK in looked.prompts[0] and HEADING not in plain.prompts[1] and HEADING not in by_id.prompts[1]
    assert "Report 11" in looked.prompts[1].split(HEADING, 1)[1]


async def test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count(tmp_path: Path) -> None:
    name = "Sensors " + "s" * 292
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel(name, "custom", FORGE)
        marks = {
            (await ward_room.create_thread(
                channel.id, FORGE, f"Report {number:02d} " + "x" * 300, "Open notes.", author_callsign="C" * 300,
            )).id[:8]
            for number in range(14)
        }
        async with aiosqlite.connect(tmp_path / "wr.db") as db:
            await db.execute("UPDATE threads SET reply_count = 9999999999")  # ten digits, as the ceiling counts them
            await db.commit()

        looked = await _think(ward_room, setting=True, room=f"#{name}")

    prompt, last = looked.prompts[1], "\nNot listed: 2."
    start = prompt.index(HEADING)
    section = prompt[start : prompt.index(last, start) + len(last)]
    listed = re.findall(r"\n- \[([0-9a-f]{8})\]", section)
    assert len(listed) == 12 and set(listed) <= marks
    assert ": 14. Listed, newest activity first: 12." in section
    assert len(section) <= 3000


async def test_a_draft_may_cite_the_ids_a_look_listed_and_not_those_of_a_miss(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        marks = [(await _engineering_thread(ward_room, f"Report {number}")).id[:8] for number in range(12)]
        ids = [mark for mark in marks if cited_ids(mark)][:2]  # a mark of digits alone is no id to EVALUATE
        assert len(ids) == 2, "premise: two of twelve marks hold a letter"
        reply = f"Per {ids[0]} and {ids[1]}, the relay is in hand."

        listed = await _think(ward_room, setting=True, room="#Engineering", reply=reply)
        missed = await _think(ward_room, setting=True, room=f"{ids[0]} {ids[1]}", reply=reply)

    assert listed.decision["llm_output"] == reply and len(listed.prompts) == 4
    assert missed.observation["_ward_room_lookup_outcome"] == "no_room"
    assert all(mark in missed.prompts[1] for mark in ids), "premise: COMPOSE read both ids in the miss"
    assert missed.decision["_suppression_reason"] == "confabulation_detected"
    assert len(missed.prompts) == 2  # the same draft and trust: stopped before EVALUATE's and REFLECT's model calls


async def test_while_the_setting_is_off_a_room_name_is_answered_as_before(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        await _engineering_thread(ward_room)

        prompts, _, observation, _ = await _think(ward_room, setting=False, room="#Engineering")

    assert len(prompts) == 4
    assert MARK not in prompts[0]
    assert observation["_ward_room_lookup_outcome"] == "invalid_ref"
    assert "'#Engineering' is not a Ward Room id" in prompts[1] and "Plasma relay" not in prompts[1]


@pytest.mark.parametrize(
    "build", [_build_thread_analysis_prompt, _build_situation_review_prompt], ids=["thread", "situation"],
)
def test_the_offer_adds_one_paragraph_to_each_analyze_prompt(build: Any) -> None:
    _, off = build({"context": "test", "params": {}}, [], "Forge", "Engineering")
    _, on = build({"context": "test", "params": {}, "_ward_room_rooms_offered": True}, [], "Forge", "Engineering")

    assert off.count(ID_RULE) == off.count(ID_FIELD) == 1  # the base's words, as they were
    assert MARK not in off and on.count(MARK) == 1
    start = on.index("   One exception to the id rule: ")
    end = on.index(MARK) + len(MARK) + 1
    assert on[:start].endswith("ward_room_lookup_ref below. (AD-1347)\n"), "it follows the rule it widens"
    assert "ward_room_lookup_ref in place of the id" in on[start:end]
    rest = on[:start] + on[end:]
    assert rest.count(ID_FIELD.replace(". Omit", f"{NAME_TOO}. Omit")) == 1  # the field's definition is widened too
    assert rest.replace(NAME_TOO, "") == off
    assert len(on) - len(off) <= 450


async def test_ids_a_listing_gave_are_grounded_for_its_reader(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        firewall = ContentFirewall(trust_network=_Trust())
        ward_room._messages.set_content_firewall(firewall)
        ward_room._threads.set_content_firewall(firewall)
        marks = [(await _engineering_thread(ward_room, f"Report {number}")).id[:8] for number in range(12)]
        ids = [mark for mark in marks if cited_ids(mark)][:2]  # a mark of digits alone is no id to the firewall
        assert len(ids) == 2, "premise: two of twelve marks hold a letter"
        body = f"I read [{ids[0]}] and [{ids[1]}]."
        all_hands = next(channel for channel in await ward_room.list_channels() if channel.name == "All Hands")

        assert (await _look(ward_room, CHAPEL, "#Engineering"))[0] == "listed"

        unread = await ward_room.create_thread(all_hands.id, WORF, "Notes", body)
        assert unread.body.startswith(LABEL), "premise: nothing else grounds the two ids"
        assert (await ward_room.create_thread(all_hands.id, CHAPEL, "Notes", body)).body == body

    context = {"_ward_room_lookup_context": "The list names 7f3a9c2e."}
    assert "7f3a9c2e" in composer_world_text({**context, "_ward_room_lookup_outcome": "listed"}, [])
    assert "7f3a9c2e" not in composer_world_text({**context, "_ward_room_lookup_outcome": "no_room"}, [])


async def test_an_empty_room_says_so_and_a_stopped_ward_room_lists_nothing(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        outcome, text = await _look(ward_room, FORGE, "#Medical")
        assert outcome == "listed" and text.endswith("#Medical has no live threads.")

        await ward_room.stop()
        assert (await _look(ward_room, FORGE, "#Medical"))[0] == "unavailable"


def test_the_setting_is_off_by_default_and_takes_only_a_boolean() -> None:
    assert WardRoomConfig().room_listing_enabled is False
    assert WardRoomConfig.model_validate({"room_listing_enabled": True}).room_listing_enabled is True
    with pytest.raises(ValidationError):
        WardRoomConfig.model_validate({"room_listing_enabled": "yes"})


async def test_each_look_leaves_one_line_in_the_log(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    async with _ship(tmp_path) as ward_room:
        await _engineering_thread(ward_room)
        with caplog.at_level(logging.INFO, logger="probos.ward_room.lookup"):
            await _look(ward_room, CHAPEL, "#Engineering")
            await _look(ward_room, CHAPEL, "#Quiet words")

    lines = [record.getMessage() for record in caplog.records if "AD-1440: Ward Room look by" in record.getMessage()]
    assert len(lines) == 2
    assert lines[0].startswith("AD-1440: Ward Room look by chapel-1: listed (room ")
    assert lines[0].endswith(", 1 of 1 threads listed)")
    assert lines[1] == "AD-1440: Ward Room look by chapel-1: no_room (room -, 0 of 0 threads listed)"


@pytest.mark.parametrize("offset", [7, "later"], ids=["number", "refused"])
async def test_an_offset_sent_with_a_room_is_not_read_and_no_log_repeats_the_asked_name(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, offset: object,
) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel(f"Vault {VALUE}", "custom", FORGE)
        await ward_room.create_thread(channel.id, FORGE, "Notes", "Open notes.", author_callsign="Forge")
        masker = _real_masker(tmp_path, github=VALUE)
        caplog.clear()
        with caplog.at_level(logging.INFO):  # every logger, not the lookup's alone
            for ref, outcome in ((f"#Vault {VALUE}", "listed"), (f"#Vault nine {VALUE}", "no_room")):
                plain = await _look(ward_room, CHAPEL, ref, masker=masker)
                assert plain[0] == outcome
                assert await _look(ward_room, CHAPEL, ref, masker=masker, offset=offset) == plain
                await _look(None, CHAPEL, ref, masker=masker, offset=offset)  # no Ward Room to ask

    said = "\n".join(record.getMessage() for record in caplog.records)
    assert said.count("AD-1440: Ward Room look by chapel-1") == 4
    assert "Vault" not in said and VALUE not in said
