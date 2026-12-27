"""AD-1358 S3 (#1750): a shared past nobody raised is checked against the record before the reply is sent.

Contract: prompts/ad-1358-s3-a-shared-past-nobody-raised-is-checked-before-it-is-sent.md. The game records, the
conversation store and the pipeline are real. The model is scripted, except in the two gateway tests, which drive the
real client over a mock transport. The tests that use ``memory`` read and write a real episode store. Names this slice
adds are reached through ``_built`` or the step, so the file collects on the base and every node fails there.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from probos.avatars.divergence_detector import strip_intent_self_tag
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.dm.lookup_claim import find_lookup_claim
from probos.cognitive.dm.reply_pipeline import DmReplyContext, DmReplyPipeline
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.config import SystemConfig, load_config
from probos.dm_reply import DmReply
from probos.recreation.history import read_head_to_head
from probos.threads import ChatThreadStore
from probos.types import Episode, LLMResponse
from tests.test_ad1358_s1_head_to_head import AGENT_ID, O_WINS, X_WINS, _crew_registry, _play, _service, _store

MODULE = "probos.cognitive.dm.shared_history"
CLAIM = "Last time you beat me twice, so I'm not feeling cocky."
TALK = "You told me last week that the opera bored you."
WEEK = "Last week you told me the opera bored you."
REVISED = "I'm looking forward to this one, Captain."


def _built(name: str) -> Any:
    assert importlib.util.find_spec(MODULE) is not None, "AD-1358 S3 is not built"
    return getattr(importlib.import_module(MODULE), name)


def _note(*claims: str) -> str:
    quoted = "; ".join(f'"{claim}"' for claim in claims)
    return f"\n\n[No stored record was found for this: {quoted}]"


class _Model:
    """Answers every request with one text, or does what ``act`` says."""

    def __init__(self, content: str = REVISED, *, act: str = "answer") -> None:
        self.content, self.act = content, act
        self.requests: list[Any] = []
        self.left = False  # a hanging call that has ended

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        if self.act == "raises":
            raise RuntimeError("model down")
        if self.act == "hangs":
            try:
                await asyncio.Event().wait()
            finally:
                self.left = True
        if self.act == "late":  # holds the loop past the limit, counted from here, so from later than the step's start
            loop = asyncio.get_running_loop()
            until = loop.time() + _built("REVISION_TIMEOUT_SECONDS")
            while loop.time() <= until:
                time.sleep(0.01)
        return LLMResponse(content=self.content, error="model down" if self.act == "error" else None)


class _Episodes:
    """Episodes: what is stored, and what a read gives back: like the real reader, only the reader's own."""

    def __init__(self, *episodes: Episode) -> None:
        self.episodes = list(episodes)
        self.stored: list[Episode] = []

    async def recent_for_agent(self, agent_id: str, k: int = 5) -> list[Episode]:
        return [episode for episode in self.episodes if agent_id in episode.agent_ids][:k]

    async def store(self, episode: Episode) -> None:
        self.stored.append(episode)


@pytest.fixture
async def ship(tmp_path: Path) -> Any:
    """A ship with real records, a real game service and one real conversation; nothing is recorded yet."""
    records = await _store(tmp_path)
    service = _service(records)
    threads = ChatThreadStore(tmp_path / "threads.db")
    config = SystemConfig()
    if hasattr(config.dm_agentic, "shared_history_check_enabled"):  # absent on the base: fail in the test, not here
        config.dm_agentic.shared_history_check_enabled = True
    runtime = SimpleNamespace(
        config=config, records_store=records, recreation_service=service, chat_thread_store=threads,
        episodic_memory=None, llm_client=_Model(), registry=_crew_registry(),
        ontology=SimpleNamespace(get_agent_department=lambda _agent_type: "science"),
    )
    thread = threads.get_or_create_default_for_agent(AGENT_ID, "Ezri")
    yield SimpleNamespace(runtime=runtime, records=records, service=service, threads=threads, thread=thread.id)
    await service.turns.stop()


def _ctx(runtime: Any, reply: str, *, message: str = "Hello Ezri", thread: str = "t1") -> DmReplyContext:
    return DmReplyContext(
        runtime=runtime,
        agent=SimpleNamespace(id=AGENT_ID, agent_type="scout", callsign="Ezri"),
        agent_id=AGENT_ID,
        callsign="Ezri",
        req_message=message,
        reply=DmReply(body=reply),
        has_image_attachment=False,
        per_attachment=[],
        sanity_gate=None,
        params={},
        message_text=message,
        sampling_state=None,
        avatar_event_bus=None,
        chat_thread_id=thread,
    )


async def _check(runtime: Any, reply: str, *, message: str = "Hello Ezri") -> str:
    ctx = _ctx(runtime, reply, message=message)
    await asyncio.wait_for(DmReplyPipeline(ctx).step_4q_shared_history_check(), timeout=5)
    return ctx.response_text


def _said(ship: Any, role: str, body: str) -> None:
    author = "captain" if role == "captain" else AGENT_ID
    assert ship.threads.append_message(ship.thread, author_id=author, role=role, body=body) is not None


# -- the issue's acceptance ------------------------------------------------------


async def test_a_greeting_answered_with_an_unrecorded_past_is_sent_without_it(
    ship: Any, caplog: pytest.LogCaptureFixture,
) -> None:
    await ship.service.create_game("tictactoe", "Captain", "Ezri")
    _said(ship, "captain", "Hello Ezri")
    ship.runtime.episodic_memory = _Episodes()
    ctx = _ctx(ship.runtime, f"Hello, Captain. {CLAIM} Your move.", thread=ship.thread)

    with caplog.at_level(logging.WARNING):
        await asyncio.wait_for(DmReplyPipeline(ctx).run(), timeout=30)

    expected = f"Hello, Captain. {REVISED} Your move."
    assert ctx.response_text == expected
    assert len(ship.runtime.llm_client.requests) == 1
    [line] = [r.getMessage() for r in caplog.records if "AD-1358: shared-history check" in r.getMessage()]
    assert "Last time you beat me twice" in line and "noted=[]" in line
    [episode] = ship.runtime.episodic_memory.stored
    assert episode.outcomes[0]["response"] == expected


async def test_a_past_the_game_records_support_is_sent_as_it_is(ship: Any) -> None:
    await _play(ship.service, "Captain", "Ezri", X_WINS)
    await _play(ship.service, "Ezri", "Captain", O_WINS)

    assert await _check(ship.runtime, CLAIM) == CLAIM
    assert ship.runtime.llm_client.requests == []


# -- what decides ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "calls"),
    [
        ("Last time you beat me.", 0),
        ("Last week you beat me twice.", 1),
        ("Last time I beat you.", 1),
        ("You won our game last week.", 0),
    ],
    ids=["once", "twice", "other-side", "won-a-game"],
)
async def test_the_records_must_hold_the_number_on_the_side_that_is_claimed(ship: Any, reply: str, calls: int) -> None:
    await _play(ship.service, "Captain", "Ezri", X_WINS)  # the Captain won once

    text = await _check(ship.runtime, reply)

    assert len(ship.runtime.llm_client.requests) == calls
    assert text == (REVISED if calls else reply)


@pytest.mark.parametrize("case", ["no-service", "no-store", "unreadable"])
async def test_without_a_count_there_is_no_verdict(ship: Any, tmp_path: Path, case: str) -> None:
    async def down(*_args: Any, **_kwargs: Any) -> Any:
        raise OSError("records down")

    if case == "no-service":
        ship.runtime.recreation_service = None
    elif case == "no-store":
        ship.runtime.records_store = None
    else:
        ship.runtime.records_store = SimpleNamespace(repo_path=tmp_path, list_entries=down, read_entry=down)

    assert await _check(ship.runtime, CLAIM) == CLAIM
    assert ship.runtime.llm_client.requests == []


SUPPORTING_ROWS = {
    "his-row": ("captain", "The opera was dull."),
    "her-row": ("agent", "The opera sounded dull to me."),
    "his-own-claim": ("captain", "Last week I told you the opera bored me."),
    "his-address": ("captain", "More at https://opera.ship.invalid/a."),
    "his-short-address": ("captain", "More at www.opera.ship.invalid/a."),
    "her-address": ("agent", "More at https://opera.ship.invalid/a."),
}


@pytest.mark.parametrize("case", [*SUPPORTING_ROWS, "episode"])
async def test_a_talk_that_a_stored_text_supports_is_sent_as_it_is(ship: Any, case: str) -> None:
    if case in SUPPORTING_ROWS:
        _said(ship, *SUPPORTING_ROWS[case])
    else:
        ship.runtime.episodic_memory = _Episodes(Episode(
            agent_ids=[AGENT_ID], user_input="[1:1 with Ezri] Captain: The opera was dull.",
        ))

    assert await _check(ship.runtime, TALK) == TALK
    assert ship.runtime.llm_client.requests == []


HER_ROWS = {
    "claim-row": f"Hello. {TALK}",
    "note-row": "Hello." + _note(TALK),
    "unsure-row": "I'm not sure what you thought of the opera.",
    "question-row": "Did you tell me about the opera last week?",
    "event-row": "You told me that Adm. Pulaski sang at the opera.",
}


@pytest.mark.parametrize("case", [*HER_ROWS, "episode"])
async def test_her_own_claim_and_the_ships_note_are_no_evidence(ship: Any, case: str) -> None:
    if case in HER_ROWS:
        _said(ship, "agent", HER_ROWS[case])
    else:
        ship.runtime.episodic_memory = _Episodes(Episode(
            agent_ids=[AGENT_ID], user_input="[1:1 with Ezri] Captain: Good morning",
            outcomes=[{"intent": "dm", "response": TALK}],
        ))

    assert await _check(ship.runtime, TALK) == REVISED
    assert len(ship.runtime.llm_client.requests) == 1


@pytest.mark.parametrize(
    ("row", "reply"),
    [("My sister is visiting.", "You told me last week that the opera bored your sister."),
     ("Read https://ship.invalid/a.", "You told me last week to see https://localhost/b.")],
    ids=["one-of-three", "scheme-alone"],
)
async def test_a_row_that_shares_too_few_content_words_is_no_evidence(ship: Any, row: str, reply: str) -> None:
    _said(ship, "captain", row)

    assert await _check(ship.runtime, reply) == REVISED


@pytest.mark.parametrize(
    ("message", "reply"),
    [("How did the opera go?", TALK), ("I beat you twice, remember?", CLAIM)],
    ids=["talk", "result"],
)
async def test_what_the_captain_raised_is_left_alone(ship: Any, message: str, reply: str) -> None:
    assert await _check(ship.runtime, reply, message=message) == reply
    assert ship.runtime.llm_client.requests == []


# -- the wording ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Did you beat me last time?",
        "I'm not sure, but I think you beat me last time.",
        "If I remember right, you beat me twice.",
        'The log says "last time you beat me twice".',
        "You beat me!",
        "You beat me to it yesterday.",
        "I don't remember what you told me last week.",
        "Last week the ship changed course.",
        "Next time you win, tell me.",
    ],
)
def test_wording_that_claims_no_shared_past(text: str) -> None:
    assert _built("find_shared_history_claims")(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (CLAIM, ("result", "opponent", 2)),
        ("I beat you three times last month.", ("result", "me", 3)),
        ("I lost our last game.", ("result", "opponent", 1)),
        ("Remember when you told me about the opera?", ("talk", "", 0)),
        ("As you said yesterday, the warp coil hums.", ("talk", "", 0)),
        ("We discussed the warp coil two days ago.", ("talk", "", 0)),
    ],
)
def test_wording_that_claims_a_shared_past(text: str, expected: tuple[str, str, int]) -> None:
    [claim] = _built("find_shared_history_claims")(f"Hello. {text}")

    assert (claim.kind, claim.side, claim.count) == expected
    assert claim.text == text and claim.start == 7


# -- the one revision, and when it does not work out ---------------------------------------


@pytest.mark.parametrize(
    "content",
    ["", "Last time you beat me twice, again.", "One line.\nAnother.", "[MOVE 4]", "x" * 301,
     '"Last time you beat me twice."',
     "That never happened.", "That did not happen.", "We haven't played before.", "There was no earlier game.",
     "That is false.", "I made that up.", "This would be our first game.",
     "I'm ready. Let's play.", "Ready? Let's play.",
     "**I'm ready.**", "_I'm ready._", "~~I'm ready.~~", "## I'm ready.", "- I'm ready.", "1. I'm ready.",
     "I'm ready",
     ".", "!", "...", "Ready\u0080.", "5.", "Ready\u200b.", "Adm. Pulaski puts my odds at 3.5 percent.",
     "\u2460\u2461.", "\u00b2\u00b3.", "\u2160\u2161.", "\u0413\u043e\u0442\u043e\u0432\u0430."],
    ids=["empty", "claim", "two-lines", "markup", "long", "quoted-claim",
         "never", "did-not", "have-not", "none-earlier", "false", "made-up", "first-game",
         "two-sentences", "question-and-more",
         "bold", "italic", "struck", "heading", "bullet", "numbered",
         "no-stop",
         "stop-only", "mark-only", "dots-only", "control", "digit-only", "zero-width", "unlisted-short-form",
         "circled-digits", "superscripts", "roman-numerals", "another-script"],
)
async def test_a_revision_that_is_no_plain_sentence_leaves_her_words_and_the_note(ship: Any, content: str) -> None:
    ship.runtime.llm_client = _Model(content)

    assert await _check(ship.runtime, CLAIM) == CLAIM + _note(CLAIM)
    assert len(ship.runtime.llm_client.requests) == 1


@pytest.mark.parametrize("act", ["raises", "hangs", "late", "no-client", "error"])
async def test_a_failed_call_leaves_her_words_and_the_note(
    ship: Any, monkeypatch: pytest.MonkeyPatch, act: str,
) -> None:
    _built("check_shared_history")
    monkeypatch.setattr(f"{MODULE}.REVISION_TIMEOUT_SECONDS", 0.05)
    ship.runtime.llm_client = None if act == "no-client" else _Model(act=act)

    assert await _check(ship.runtime, CLAIM) == CLAIM + _note(CLAIM)


async def test_two_unsupported_claims_cost_one_call(ship: Any) -> None:
    assert await _check(ship.runtime, f"{CLAIM} {TALK}") == f"{REVISED} {TALK}{_note(TALK)}"
    assert len(ship.runtime.llm_client.requests) == 1


# -- the switch, and failures of a read -------------------------------------------------------


class _Watched:
    """A runtime that records every read except that of its config."""

    def __init__(self, armed: Any) -> None:
        self.config = SimpleNamespace(dm_agentic=SimpleNamespace(shared_history_check_enabled=armed))
        self.reads: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.reads.append(name)
        raise AttributeError(name)


@pytest.mark.parametrize("armed", [False, "yes"], ids=["off", "text"])
async def test_nothing_is_read_unless_the_switch_is_literally_true(armed: Any) -> None:
    runtime = _Watched(armed)

    assert await _check(runtime, CLAIM) == CLAIM
    assert runtime.reads == []


async def test_a_reply_without_a_claim_reads_nothing() -> None:
    runtime = _Watched(True)

    assert await _check(runtime, "Good to see you, Captain.") == "Good to see you, Captain."
    assert runtime.reads == []


async def test_a_failed_read_leaves_the_reply_and_is_logged(ship: Any, caplog: pytest.LogCaptureFixture) -> None:
    def down(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("threads down")

    ship.runtime.chat_thread_store = SimpleNamespace(threads_for_participant=down)

    with caplog.at_level(logging.WARNING):
        assert await _check(ship.runtime, TALK) == TALK

    assert ship.runtime.llm_client.requests == []
    assert any("AD-1358: shared-history check raised" in r.getMessage() for r in caplog.records)


# -- text, place, request, count --------------------------------------------------------------


def test_the_note_states_the_search_and_trips_no_other_check() -> None:
    honest_note = _built("honest_note")

    assert honest_note([CLAIM, TALK]) == _note(CLAIM, TALK)
    assert honest_note(['He said "x" [y] <z>']) == _note("He said 'x' (y) (z)")
    assert honest_note(["a" * 500]) == _note("a" * 120 + "...")
    note = honest_note([CLAIM])
    assert note.isascii() and not is_capability_gap(note) and find_lookup_claim(note) is None
    assert _built("find_shared_history_claims")(note) == []


def test_the_step_runs_after_the_last_rewrite_and_before_the_guard_in_one_to_one_only() -> None:
    pipeline = DmReplyPipeline(_ctx(SimpleNamespace(), "x"))
    names = [step.__name__ for step in pipeline._full_steps()]

    place = names.index("step_4q_shared_history_check")
    assert names.index("step_4j_deliberate_parse") < place == names.index("step_4m_write_claim_guard") - 1
    assert "step_4q_shared_history_check" not in [step.__name__ for step in pipeline._escalation_steps()]


async def test_the_model_is_asked_for_one_sentence_and_told_what_was_found(ship: Any) -> None:
    draft = f"Hello, Captain. {CLAIM}"
    await _check(ship.runtime, draft)

    [request] = ship.runtime.llm_client.requests
    assert "Hello Ezri" in request.prompt and draft in request.prompt and f"\n{CLAIM}\n" in request.prompt
    assert "found none. That does not mean it never happened." in request.prompt
    assert "Do not say that it did not happen." in request.prompt and "Output only that sentence." in request.prompt
    assert request.system_prompt.startswith("You are Ezri.")
    assert (request.tier, request.exact_tier, request.max_tokens) == ("standard", True, 160)


async def test_the_marks_around_a_bold_sentence_stay(ship: Any) -> None:
    text = await _check(ship.runtime, "**Last time you beat me twice.** Your move.")

    assert text == f"**{REVISED}** Your move."


async def test_a_readable_record_without_a_game_can_be_told_from_an_unknown_one(ship: Any) -> None:
    async def tally(**options: Any) -> Any:
        return await read_head_to_head(
            ship.records, game_type="tictactoe", me="Ezri", opponent="Captain",
            reader_id="Ezri", reader_department="science", **options,
        )

    assert await tally() is None
    zero = await tally(none_recorded_is_zero=True)
    assert zero is not None and zero.total == 0


# -- review round 1: the setting, the text around a claim, the revision ------------------------------------


@pytest.mark.parametrize("value", ["true", '"true"', '"yes"', '"on"', "1"])
async def test_a_config_file_turns_the_check_on_with_a_boolean_only(ship: Any, tmp_path: Path, value: str) -> None:
    path = tmp_path / "system.yaml"
    path.write_text(f"dm_agentic:\n  shared_history_check_enabled: {value}\n", encoding="utf-8")

    if value == "true":
        ship.runtime.config = load_config(path)
        assert await _check(ship.runtime, TALK) == REVISED
    else:
        with pytest.raises(ValidationError, match=r"shared_history_check_enabled\n\s+Input should be a valid boolean"):
            load_config(path)


@pytest.mark.parametrize(
    "draft",
    [f"<intent emotion=warm> {TALK}", f'<intent emotion="warm"> {TALK}', f"Hello. <intent emotion=warm> {TALK} Tail.",
     f"{TALK} <intent emotion=warm>"],
    ids=["leading", "quoted", "inline", "trailing"],
)
async def test_an_emotion_tag_beside_a_claim_reaches_the_divergence_step_whole(ship: Any, draft: str) -> None:
    ship.runtime.config.avatar_telemetry.divergence_detection = True
    ctx = _ctx(ship.runtime, draft)

    await asyncio.wait_for(DmReplyPipeline(ctx).run(), timeout=30)

    assert ctx.response_text == strip_intent_self_tag(draft.replace(TALK, REVISED))
    assert "<" not in ctx.response_text


@pytest.mark.parametrize(
    ("before", "after"),
    [("[aside] ", ""), ("Hello, Captain\n\n", "\n\nYour move")],
    ids=["brackets", "paragraphs"],
)
async def test_the_whole_sentence_is_replaced_and_nothing_beside_it(ship: Any, before: str, after: str) -> None:
    assert await _check(ship.runtime, before + TALK + after) == before + REVISED + after


@pytest.mark.parametrize(
    "content",
    [
        "I'm not sure we have played before.",
        "I don't remember how our last game went.",
        "I can't say whether we have played before.",
        "I'm not feeling cocky today, Captain.",
        "Two games, win or lose: I'm ready.",
        "Dr. Pulaski puts my odds at 3.5 percent.",
        '"Ready for today?"',
    ],
)
async def test_a_plain_sentence_that_leaves_the_event_open_is_taken(ship: Any, content: str) -> None:
    ship.runtime.llm_client = _Model(content)

    assert await _check(ship.runtime, CLAIM) == content.strip('"')


# -- review round 1: the real model gateway ----------------------------------------------------------------


def _gateway(
    monkeypatch: pytest.MonkeyPatch, handle: Callable[[httpx.Request], Awaitable[httpx.Response]],
) -> OpenAICompatibleClient:
    monkeypatch.delenv("PROBOS_LLM_URL", raising=False)
    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", lambda _client, _tier: httpx.AsyncClient(
        base_url="http://gateway.invalid/v1/", transport=httpx.MockTransport(handle),
    ))
    return OpenAICompatibleClient(
        base_url="http://gateway.invalid/v1", models={tier: f"ad1358-{tier}" for tier in ("fast", "standard", "deep")},
    )


def _completion(content: str) -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9},
    })


@pytest.mark.parametrize("case", ["unavailable", "empty-once"])
async def test_the_gateway_is_asked_for_the_standard_tier_and_no_other(
    ship: Any, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    posts: list[str] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        posts.append(json.loads(request.content)["model"])
        if case == "unavailable":
            return httpx.Response(503, json={"error": "down"})
        return _completion("" if len(posts) == 1 else REVISED)

    client = ship.runtime.llm_client = _gateway(monkeypatch, handle)
    try:
        text = await _check(ship.runtime, TALK)
    finally:
        await client.close()

    if case == "unavailable":
        assert posts == ["ad1358-standard"] and text == TALK + _note(TALK)
    else:  # BF-612: the gateway sends an empty completion again, on the same tier, as it does for its other callers
        assert posts == ["ad1358-standard"] * 2 and text == REVISED


async def test_a_revision_that_comes_after_the_limit_is_not_taken_and_not_waited_for(
    ship: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _built("check_shared_history")
    monkeypatch.setattr(f"{MODULE}.REVISION_TIMEOUT_SECONDS", 0.5)
    stopped, release = asyncio.Event(), asyncio.Event()

    async def handle(_request: httpx.Request) -> httpx.Response:
        try:
            await asyncio.sleep(20)
        except asyncio.CancelledError:  # a transport that is slow to stop, and answers all the same
            stopped.set()
            await asyncio.wait_for(release.wait(), timeout=8)
        return _completion(REVISED)

    client = ship.runtime.llm_client = _gateway(monkeypatch, handle)
    loop = asyncio.get_running_loop()
    started = loop.time()
    try:
        text = await _check(ship.runtime, TALK)
        waited = loop.time() - started
        release.set()
        async with asyncio.timeout(5):
            while _built("_ENDING"):  # the call is owned until it has ended
                await asyncio.sleep(0.01)
    finally:
        release.set()
        await client.close()

    assert text == TALK + _note(TALK)
    assert stopped.is_set() and waited < 4


async def test_a_cancel_from_outside_passes_on_and_stops_the_call(ship: Any) -> None:
    model = ship.runtime.llm_client = _Model(act="hangs")
    step = asyncio.create_task(DmReplyPipeline(_ctx(ship.runtime, TALK)).step_4q_shared_history_check())
    async with asyncio.timeout(5):
        while not model.requests:
            await asyncio.sleep(0.01)

    step.cancel()
    with pytest.raises(asyncio.CancelledError):
        await step

    async with asyncio.timeout(5):
        while not model.left:
            await asyncio.sleep(0.01)


# -- review round 1: the log, and the real episode store ------------------------------------------------------


@pytest.mark.parametrize(
    ("case", "outcome"),
    [("supported", "supported"), ("unknown", "not known"), ("raised", "raised by the Captain"),
     ("fifth", "not looked at")],
)
async def test_the_log_says_what_became_of_a_claim(
    ship: Any, caplog: pytest.LogCaptureFixture, case: str, outcome: str,
) -> None:
    message, reply = "Hello Ezri", TALK
    if case == "supported":
        _said(ship, "captain", "The opera was dull.")
    elif case == "unknown":
        ship.runtime.chat_thread_store = None
    elif case == "raised":
        message = "How did the opera go?"
    else:
        reply = " ".join([TALK] * 5)

    with caplog.at_level(logging.INFO, logger=MODULE):
        await _check(ship.runtime, reply, message=message)

    lines = [r.getMessage() for r in caplog.records if "AD-1358: shared-history claim" in r.getMessage()]
    assert len(lines) == (5 if case == "fifth" else 1)
    assert "opera" in lines[-1] and lines[-1].endswith(f"outcome={outcome}")


@pytest.fixture
async def memory(tmp_path: Path) -> Any:
    store = EpisodicMemory(db_path=str(tmp_path / "episodic.db"), relevance_threshold=0.0)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@pytest.mark.parametrize("kind", ["note", "claim", "title", "number", "cut-link", "whole-link"])
async def test_what_an_episode_kept_of_her_reply_is_no_evidence(ship: Any, memory: Any, kind: str) -> None:
    later = expected = ""
    if kind == "note":
        draft, tail = f"{TALK} " + "Z" * (479 - len(TALK)), "[No stored record "
        later = "You told me last week to store the records."
    elif kind == "cut-link":
        tail = ". [more](https://opera."
        draft = "Z" * (500 - len(tail)) + tail + "ship.invalid/last-review)."
    elif kind == "whole-link":
        draft = tail = "Notes: [more](https://opera.ship.invalid/last-review)."
    else:
        tail = {
            "claim": "You told me that the opera bored you ",
            "title": "You told me that the opera bored Dr. Pulaski ",
            "number": "You told me that version 2.0 bored you ",
        }[kind]
        draft = "Z" * (498 - len(tail)) + f". {tail}last week."
    if kind == "number":  # a sentence with a stop inside it gets the note
        later = "You told me last week that version 2.0 bored you."
        expected = later + _note(later)
    ship.runtime.episodic_memory, ship.runtime.llm_client = memory, None
    await asyncio.wait_for(DmReplyPipeline(_ctx(ship.runtime, draft)).run(), timeout=30)
    [stored] = await memory.recent_for_agent(AGENT_ID, 5)
    kept = stored.outcomes[0]["response"]
    assert kept.endswith(tail) and len(kept) == (len(draft) if kind == "whole-link" else 500)  # premise: step 5's cut

    ship.runtime.llm_client = _Model()
    assert await _check(ship.runtime, later or TALK) == (expected or REVISED)


@pytest.mark.parametrize(
    ("said", "reflection"),
    [("[Action: direct_message] Ezri: Hello", "Ezri handled direct_message: You told me that the opera bored"),
     ("[Proactive thought] Ezri: The opera bored the crew.", None)],
    ids=["cut-reflection", "own-thought"],
)
async def test_her_own_words_in_another_writers_episode_are_no_evidence(
    ship: Any, memory: Any, said: str, reflection: str | None,
) -> None:
    await memory.store(Episode(agent_ids=[AGENT_ID], user_input=said, reflection=reflection))
    [_] = await memory.recent_for_agent(AGENT_ID, 5)  # premise: it is stored
    ship.runtime.episodic_memory = memory

    assert await _check(ship.runtime, TALK) == REVISED


@pytest.mark.parametrize(("owner", "expected"), [(AGENT_ID, TALK), ("ad1358-another", REVISED)], ids=["own", "another"])
async def test_only_her_own_stored_episode_is_evidence(ship: Any, memory: Any, owner: str, expected: str) -> None:
    await memory.store(Episode(agent_ids=[owner], user_input="[1:1 with Ezri] Captain: The opera was dull."))
    [_] = await memory.recent_for_agent(owner, 5)  # premise: it is stored
    ship.runtime.episodic_memory = memory

    assert await _check(ship.runtime, TALK) == expected


async def test_reading_an_episode_with_an_old_checksum_renews_the_checksum_and_nothing_else(
    ship: Any, memory: Any,
) -> None:
    episode = Episode(agent_ids=[AGENT_ID], user_input="[1:1 with Ezri] Captain: The opera was dull.")
    await memory.store(episode)
    before = await memory.get_episode_metadata(episode.id)
    memory._collection.update(ids=[episode.id], metadatas=[{**before, "content_hash": "0" * 64, "_hash_v": 1}])
    assert await memory.get_episode_metadata(episode.id) != before
    ship.runtime.episodic_memory = memory

    assert await _check(ship.runtime, TALK) == TALK
    assert await memory.get_episode_metadata(episode.id) == before


# -- review round 2: a sentence that is not clearly plain is not replaced ------------------------------------------


@pytest.mark.parametrize(
    ("draft", "claim"),
    [
        ("You told me <i>last week</i> that the opera bored you.",
         "You told me (i)last week(/i) that the opera bored you."),
        ("You told me last week that [the opera](https://ship.invalid/a(b)c) bored you.",
         "You told me last week that (the opera)(https://ship.invalid/a(b)c) bored you."),
        ('You told me last week that "the opera" bored you.', "You told me last week that 'the opera' bored you."),
        ("You told me last week that `opera` bored you.", "You told me last week that 'opera' bored you."),
        ("You told me last week that version 2.0 bored you.", "You told me last week that version 2.0 bored you."),
        ("You told me last week that Dr. Pulaski bored you.", "You told me last week that Dr. Pulaski bored you."),
        ("You told me last week... the opera bored you.", "You told me last week... the opera bored you."),
        ("**Last week** you told me that the opera bored you.", "Last week** you told me that the opera bored you."),
        (f"(Hello. {WEEK[:-1]})", f"{WEEK[:-1]})"),
        (f"[more](https://ship.invalid/a(b)c) {TALK}", TALK),
        (f'"Ready," I said. {TALK}', TALK),
        (f"`2.0` works. {TALK}", TALK),
        ("As Adm. Paris said last week you told me the opera bored you.",
         "Paris said last week you told me the opera bored you."),
        ("You told me last week that the opera bored Adm. Pulaski.", "You told me last week that the opera bored Adm."),
        (f"Hello.{TALK}", TALK),
        (f"See https://ship.invalid/a?b=C {WEEK}", f"b=C {WEEK}"),
        ("You told me the opera bored you last week\nand again today.", "You told me the opera bored you last week"),
    ],
    ids=["tag-inside", "link-inside", "quotation-inside", "code-inside", "number", "title", "three-dots", "bold-part",
         "bracket", "link-before", "quotation-before", "code-before", "short-form-before", "short-form-at-the-end",
         "no-space", "address", "broken-line"],
)
async def test_a_sentence_that_is_not_clearly_plain_keeps_its_words_and_gets_the_note(
    ship: Any, draft: str, claim: str,
) -> None:
    assert await _check(ship.runtime, draft) == draft + _note(claim)
    assert ship.runtime.llm_client.requests == []


@pytest.mark.parametrize(
    ("draft", "claim"),
    [
        ('You told me last week that "<intent emotion=warm>" was your favorite tag.',
         "You told me last week that '(intent emotion=warm)' was your favorite tag."),
        ("You told me last week that `<intent emotion=warm>` was your favorite tag.",
         "You told me last week that '(intent emotion=warm)' was your favorite tag."),
        (f"[more](https://ship.invalid/a(b)c) {TALK}", TALK),
    ],
    ids=["quoted-tag", "code-tag", "link"],
)
async def test_a_tag_or_a_link_of_a_sentence_that_is_not_replaced_reaches_the_last_step_whole(
    ship: Any, draft: str, claim: str,
) -> None:
    ship.runtime.config.avatar_telemetry.divergence_detection = True
    ctx = _ctx(ship.runtime, draft)

    await asyncio.wait_for(DmReplyPipeline(ctx).run(), timeout=30)

    assert ctx.response_text == strip_intent_self_tag(draft + _note(claim))
    assert ship.runtime.llm_client.requests == []


# -- slice 4: what follows her claim in a room is no evidence for it, unless the Captain said it ------------------
# Contract: prompts/ad-1358-s4-her-own-take-back-is-no-support-for-her-claim.md


PLAIN = "The opera sounded dull to me."
OTHER = "You told me last week that the warp coil hums."

#: Rows of one room, oldest first. Without the claim before it, each last line would support ``TALK``.
ECHOES = {
    "topic-only": [("agent", TALK), ("agent", "I was wrong about the opera, Captain.")],
    "never-told": [("agent", TALK), ("agent", "Sorry, I was wrong: you never told me the opera bored you.")],
    "take-it-back": [("agent", TALK), ("agent", "I take that back, the opera did not come up.")],
    "made-it-up": [("agent", TALK), ("agent", "I made that up. The opera bored you is something I invented.")],
    "mistake": [("agent", TALK), ("agent", "That was my mistake about the opera.")],
    "correction": [("agent", TALK), ("agent", "Correction: the opera was never discussed between us.")],
    "reworded": [("agent", "We talked about the opera yesterday."), ("agent", PLAIN)],
    "one-row": [("agent", f"{TALK}\nI was wrong about the opera, Captain.")],
}

STILL_EVIDENCE = {
    "captain-after": [("agent", TALK), ("captain", "The opera was dull.")],
    "plain-before": [("agent", PLAIN), ("agent", TALK)],
    "other-topic": [("agent", OTHER), ("agent", f"{OTHER}\n{PLAIN}")],
}


def _heard(ship: Any, rows: list[tuple[str, str]], *, room: str = "") -> None:
    """Stores ``rows`` in a room one second apart: the store orders the rows of a room by their time alone."""
    room = room or ship.thread
    start = ship.threads.get_thread(room).last_active_at
    for index, (role, body) in enumerate(rows, 1):
        stored = ship.threads.append_message_once(
            room, message_id=f"{room}:{index}", author_id="captain" if role == "captain" else AGENT_ID,
            role=role, body=body, created_at=start + index,
        )
        assert stored is not None and stored.body == body


@pytest.mark.parametrize("case", list(ECHOES))
async def test_what_follows_her_own_claim_in_a_room_is_no_evidence_for_it(ship: Any, case: str) -> None:
    _heard(ship, ECHOES[case])

    assert await _check(ship.runtime, TALK) == REVISED
    assert len(ship.runtime.llm_client.requests) == 1


async def test_a_claim_whose_word_has_another_form_in_its_row_still_counts_as_one(ship: Any) -> None:
    star = "\u03a32398"  # a double star of the Struve catalogue: a capital sigma and its number
    draft = f"You told me last week about {star}."
    row = f"Good morning, Captain.{star} is the double star you told me about last week."
    [claim] = _built("find_shared_history_claims")(row)
    words = _built("_words")
    # premise: ``lower()`` writes a final sigma in the row, so the draft shares its word with the claim alone
    assert words(draft) & words(claim.text) and not words(draft) & words(row)
    _heard(ship, [("agent", row), ("agent", f"I was wrong about {star}, Captain.")])

    assert await _check(ship.runtime, draft) == REVISED
    assert len(ship.runtime.llm_client.requests) == 1


@pytest.mark.parametrize("case", list(STILL_EVIDENCE))
async def test_a_room_still_supports_a_claim_through_other_rows(ship: Any, case: str) -> None:
    _heard(ship, STILL_EVIDENCE[case])

    assert await _check(ship.runtime, TALK) == TALK
    assert ship.runtime.llm_client.requests == []


async def test_a_claim_in_one_room_leaves_her_words_in_another_as_evidence(ship: Any) -> None:
    second = ship.threads.create_thread(title="Ezri, later", participants=[AGENT_ID]).id
    _heard(ship, [("agent", PLAIN)])
    _heard(ship, ECHOES["topic-only"], room=second)
    order = [thread.id for thread in ship.threads.threads_for_participant({AGENT_ID})]
    assert order == [second, ship.thread]  # premise: the room with the claim is read first

    assert await _check(ship.runtime, TALK) == TALK
    assert ship.runtime.llm_client.requests == []
