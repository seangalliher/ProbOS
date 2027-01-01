"""BF-1028 slice 1 (#1963): junk from the vision model is discarded, never stored or shared as sight.

The consumer, supervisor, proactive observer, working memory and attachment store are real. The model's reply, the
intent bus and the episode store are the stand-ins of the AD-733a tests. The frame is the same in every step, so a scene
that did not change is the ordinary case here.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import AsyncMock

import httpx
import pytest

from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.perception import consumer as consumer_module
from probos.perception.consumer import VisionConsumer, get_or_create_working_memory, reset_working_memories_for_tests
from probos.perception.observer import ProactiveVisionObserver
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.routers.perception import get_recent_observations, get_vision_budget
from probos.types import IntentMessage, LLMResponse
from tests.test_ad733a_vision_consumer import _build_runtime, _make_jpeg, _store_frame

JUNK = "!" * 31  # the text of the issue's eight rows
MUG = "A mug."
SENTENCE = "A person sits at a desk with a mug."
LONG = " ".join([SENTENCE] * 14)  # 503 characters; an observation holds 400
JUNK_THEN_WORDS = "!" * 400 + " ".join([SENTENCE] * 5)  # usable as a whole, not in its first 400 characters
WORDS_THEN_JUNK = " ".join([SENTENCE] * 5) + "!" * 800  # usable in its first 400 characters, not as a whole
SESSION = "s-bf1028"
DISCARDED = "unusable_description"


@pytest.fixture(autouse=True)
def _fresh_module_state() -> Iterator[None]:
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()
    yield
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()


async def _ship(tmp_path: Path, *replies: str, min_interval: float = 0.0, strategy: str = "ahash") -> SimpleNamespace:
    """One observer (Ezri), one stored frame and a model that gives ``replies`` in turn. The baseline never ages out."""
    runtime = _build_runtime(tmp_path)
    model = AsyncMock(side_effect=[LLMResponse(content=text, model="vision-fake") for text in replies])
    runtime.llm_client.complete = model
    consumer = VisionConsumer(
        runtime, min_interval_seconds=min_interval, baseline_max_age_seconds=0.0, supervisor_strategy_name=strategy,
    )
    consumer.register_observer("ezri")
    consumer.wire_proactive_observer(ProactiveVisionObserver(runtime))
    runtime.vision_consumer = consumer
    sha = await _store_frame(runtime, _make_jpeg())
    return SimpleNamespace(runtime=runtime, consumer=consumer, model=model, sha=sha)


async def _frame(ship: SimpleNamespace) -> None:
    """The camera sends the frame."""
    params = {"attachment_ref": ship.sha, "session_id": SESSION}
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=params))


async def _forced_frame(ship: SimpleNamespace) -> str | None:
    """A DM asks for the frame to be described now."""
    ship.consumer.record_uploaded_frame(ship.sha, SESSION, time.time())
    return await ship.consumer.force_describe_current_frame(SESSION, timeout_s=30.0)


def _seen(ship: SimpleNamespace) -> dict[str, Any]:
    """What the crew got: the observer's rows, the shared frame, the episodes and the DMs."""
    shared = ship.consumer.latest_shared_observation()
    return {
        "rows": [row.description for row in get_or_create_working_memory("ezri").entries()],
        "shared": None if shared is None else shared.description,
        "episodes": [call.args[0].reflection for call in ship.runtime.episodic_memory.store.await_args_list],
        "messages": [call.args[0].params["proactive_reason"] for call in ship.runtime.intent_bus.send.await_args_list],
    }


NOTHING: dict[str, Any] = {"rows": [], "shared": None, "episodes": [], "messages": []}
ONE_MUG: dict[str, Any] = {
    "rows": [MUG], "shared": MUG, "episodes": [f"Vision observation: {MUG}"], "messages": ["scene_introduction"],
}


def _reasons(ship: SimpleNamespace) -> list[str]:
    """The operator's list of decisions, newest first."""
    return [entry["reason"] for entry in ship.consumer.recent_decisions()]


@pytest.mark.parametrize(
    ("text", "usable"),
    [
        pytest.param(MUG, True, id="short"),
        pytest.param("\u732b", True, id="one-character"),
        pytest.param("\u4eba\u304c\u5ea7\u3063\u3066\u3044\u307e\u3059\u3002", True, id="another-script"),
        pytest.param("AAA", True, id="three-alike"),
        pytest.param("Aaaaah, a coffee mug on a desk", True, id="a-long-a"),
        pytest.param("A sign that reads " + "A" * 20, True, id="a-run-among-words"),
        pytest.param("A person holding a can" + "!" * 30, True, id="words-then-a-run"),
        pytest.param("3 cans", True, id="digits-and-a-word"),
        pytest.param("a" * 15 + "bcde", True, id="under-the-share"),
        pytest.param(JUNK, False, id="the-issues"),
        pytest.param("", False, id="empty"),
        pytest.param(" \n\t ", False, id="white-space"),
        pytest.param("1234567890", False, id="digits"),
        pytest.param("?!. ,;", False, id="punctuation"),
        pytest.param("\U0001f964\U0001f600", False, id="emoji"),
        pytest.param("G" * 31, False, id="one-letter-repeated"),
        pytest.param("G " * 8, False, id="spaced-out"),
        pytest.param("A" + "!" * 30, False, id="a-letter-then-marks"),
        pytest.param("aaaa", False, id="four-alike"),
        pytest.param("a" * 8 + "bc", False, id="at-the-share"),
    ],
)
def test_what_counts_as_a_description(text: str, usable: bool) -> None:
    """T1: the rule by itself."""
    assert consumer_module.is_usable_description(text) is usable


@pytest.mark.parametrize(
    "reply",
    [JUNK, "G" * 31, "", JUNK_THEN_WORDS, WORDS_THEN_JUNK],
    ids=["marks", "letters", "empty", "junk-then-words", "words-then-junk"],
)
@pytest.mark.parametrize("forced", [False, True], ids=["ambient", "forced"])
async def test_junk_is_neither_stored_nor_shared_and_is_reported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, forced: bool, reply: str,
) -> None:
    """T2: junk reaches no agent, and the operator can see that it happened. A long reply is junk when all of it is, or
    when the 400 characters an observation would hold are."""
    ship = await _ship(tmp_path, reply)
    with caplog.at_level(logging.DEBUG, logger="probos.perception.consumer"):
        if forced:
            assert await _forced_frame(ship) is None
        else:
            await _frame(ship)
    assert ship.model.await_count == 1  # premise: the model was asked
    assert _seen(ship) == NOTHING
    assert _reasons(ship) == [DISCARDED, "forced" if forced else "first_frame"]
    newest = ship.consumer.recent_decisions()[0]
    assert (newest["sha"], newest["novelty_score"]) == (ship.sha[:8], 1.0)
    assert ship.consumer.get_budget_snapshot()["unusable_descriptions"] == 1
    [line] = [record for record in caplog.records if "BF-1028" in record.getMessage()]
    assert line.levelno == logging.WARNING
    assert f"({len(reply)} characters" in line.getMessage()  # the length, never the text


async def test_a_description_is_stored_and_shared_as_before(tmp_path: Path) -> None:
    """T3: the control. A short true answer goes everywhere a description went before."""
    ship = await _ship(tmp_path, MUG)
    await _frame(ship)
    assert _seen(ship) == ONE_MUG
    assert _reasons(ship) == ["first_frame"]


@pytest.mark.parametrize("strategy", ["ahash", "motion", "scene_change"])
async def test_an_unchanged_scene_is_described_again_after_junk(tmp_path: Path, strategy: str) -> None:
    """T4: a frame without a description is no baseline, so the same scene is described once the model answers. Then it
    is a baseline again. The first real description is the one that introduces the scene."""
    ship = await _ship(tmp_path, JUNK, MUG, strategy=strategy)
    await _frame(ship)
    await _frame(ship)
    assert _seen(ship) == ONE_MUG
    await _frame(ship)
    assert _reasons(ship)[0] == "low_novelty"
    assert ship.model.await_count == 2


async def test_a_discard_does_not_shorten_the_interval(tmp_path: Path) -> None:
    """T5: a model that keeps failing is asked no more often than the interval allows."""
    ship = await _ship(tmp_path, JUNK, MUG, min_interval=3600.0)
    await _frame(ship)
    await _frame(ship)
    assert _reasons(ship)[0] == "throttled"
    assert ship.model.await_count == 1


async def test_junk_from_a_forced_frame_leaves_the_baseline(tmp_path: Path) -> None:
    """T6: the supervisor did not admit the forced frame, so what it compares with is still the described one."""
    ship = await _ship(tmp_path, MUG, JUNK)
    await _frame(ship)
    await _forced_frame(ship)
    await _frame(ship)
    assert _reasons(ship)[0] == "low_novelty"
    assert ship.model.await_count == 2


async def test_a_strategy_without_a_baseline_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T7: ``always`` compares nothing and has nothing to forget."""
    # BF-1196: this test does not ask how long the read of the live calls may take; a late one logs exception info.
    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)
    ship = await _ship(tmp_path, JUNK, MUG, strategy="always")
    with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
        await _frame(ship)
        await _frame(ship)
    assert [record for record in caplog.records if record.exc_info] == []
    assert _seen(ship) == ONE_MUG


async def test_the_routes_show_the_failure_and_no_text(tmp_path: Path) -> None:
    """T8: what the preview panel and the budget badge read."""
    ship = await _ship(tmp_path, JUNK)
    await _frame(ship)
    recent = await get_recent_observations(limit=16, runtime=ship.runtime)
    assert recent["observations"] == []
    assert [entry["reason"] for entry in recent["recent_decisions"]] == [DISCARDED, "first_frame"]
    budget = await get_vision_budget(runtime=ship.runtime)
    assert (budget["unusable_descriptions"], budget["consumer_wired"]) == (1, True)


async def test_junk_through_the_real_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T9: from the model server's HTTP reply to the crew: the junk is dropped, the next description is kept."""
    ship = await _ship(tmp_path)
    replies = [JUNK, MUG]
    asked: list[str] = []

    def _answer(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        message = {"role": "assistant", "content": replies[len(asked) - 1]}
        return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": "stop"}]})

    def _in_memory(_client: OpenAICompatibleClient, _tier: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://vision.test/v1/", transport=httpx.MockTransport(_answer))

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", _in_memory)
    cognitive = ship.runtime.config.cognitive
    cognitive.llm_base_url_vision_fast = "http://vision.test/v1"
    cognitive.llm_model_vision_fast = "a-vision-model"
    cognitive.llm_api_format_vision_fast = "openai"
    ship.runtime.llm_client = OpenAICompatibleClient(config=cognitive, attachment_store=ship.runtime._attachment_store)
    await _frame(ship)
    await _frame(ship)
    assert asked == ["/v1/chat/completions"] * 2  # premise: both replies came over HTTP
    assert _seen(ship) == ONE_MUG


async def test_a_long_description_is_kept_as_before(tmp_path: Path) -> None:
    """T10: the control. The caller and the observation get the first 400 characters, the episode the whole reply."""
    ship = await _ship(tmp_path, LONG)
    assert await _forced_frame(ship) == LONG[:400]
    assert _seen(ship) == {
        "rows": [LONG[:400]],
        "shared": LONG[:400],
        "episodes": [f"Vision observation: {LONG}"],
        "messages": ["scene_introduction"],
    }
