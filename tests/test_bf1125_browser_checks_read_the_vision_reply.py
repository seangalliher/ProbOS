"""BF-1125 (#2246): the browser tool's visual checks read the vision model's reply.

``verify`` and ``compute_use_click`` read the reply's ``.text``, which an ``LLMResponse`` does not have, so with a real
client they always read an empty string. These tests go through ``BrowserTool.invoke`` with real ``LLMResponse`` objects.
The page, the session start and the attachment store are the stand-ins of the AD-706c-1 tests: no browser is launched.
"""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from typing import Any

import pytest

from probos.config import SystemConfig
from probos.events import EventType
from probos.tools.browser import tool as tool_module
from probos.tools.browser.tool import BrowserTool
from probos.types import LLMRequest, LLMResponse
from tests.test_ad706c_1_browser_verify import (
    _FakeAttachmentStore,
    _FakePage,
    _patch_attachment_store_lookup,
    _session_factory,
)

PNG = b"\x89PNG-bf1125"
CONTEXT = {"agent_id": "a1"}
POINT = LLMResponse(content='{"x": 100, "y": 200, "confidence": 0.9}')
AGREES = LLMResponse(content='{"ok": true, "observation": "Play button there"}')
CLICK = {"action": "compute_use_click", "intent": "the play button", "session_id": "s-bf1125"}
FENCE = "`" * 3
NO_OK = '{"description": "The page is a login screen"}'
LONG = '{"description": "%s"}' % ("x" * 300)


class _Page(_FakePage):
    def __init__(self) -> None:
        super().__init__(screenshot_bytes=PNG)
        self.clicks: list[tuple[int, int]] = []
        self.mouse = SimpleNamespace(click=self._mouse_click)

    async def _mouse_click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))


class _Client:
    """Answers each tier with the given reply and keeps the requests."""

    def __init__(self, replies: dict[str, LLMResponse]) -> None:
        self._replies = replies
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        return self._replies[request.tier]


def _ship(monkeypatch: pytest.MonkeyPatch, *, budget: int | None = None, **replies: LLMResponse) -> SimpleNamespace:
    """A browser tool on a ship with both vision tiers configured, whose models give ``replies``."""
    config = SystemConfig()
    config.browser_tool.enabled = True
    cognitive = config.cognitive
    cognitive.llm_base_url_vision = cognitive.llm_base_url_compute_use = "http://127.0.0.1:1/v1"
    cognitive.llm_model_vision = cognitive.llm_model_compute_use = "a-vision-model"
    cognitive.llm_max_tokens_vision = budget
    client = _Client(replies)
    _patch_attachment_store_lookup(monkeypatch, _FakeAttachmentStore())
    events: list[tuple[Any, dict[str, Any]]] = []
    tool = BrowserTool(
        config=config.browser_tool,
        emit_event=lambda event, data: events.append((event, data)),
        runtime=SimpleNamespace(config=config, llm_client=client),
    )
    page = _Page()
    tool._session_factory = _session_factory(page)
    return SimpleNamespace(tool=tool, client=client, page=page, events=events)


def _observed(ship: SimpleNamespace) -> list[dict[str, Any]]:
    return [data for event, data in ship.events if event == EventType.BROWSER_VERIFY_OBSERVED]


async def _verify(ship: SimpleNamespace) -> dict[str, Any]:
    result = await ship.tool.invoke({"action": "verify", "expectation": "A banner is visible"}, CONTEXT)
    assert result.error is None, result.error
    return result.output


@pytest.mark.parametrize(
    ("text", "ok", "observation"),
    [
        ('{"ok": true, "observation": "Banner at the top"}', True, "Banner at the top"),
        ('{"ok": false, "observation": "Banner at the top"}', False, "Banner at the top"),
        ('{"ok": true}', True, ""),
    ],
    ids=["true", "false", "verdict-only"],
)
async def test_verify_answers_with_the_models_verdict(
    monkeypatch: pytest.MonkeyPatch, text: str, ok: bool, observation: str,
) -> None:
    """T1: the verdict and the observation reach the caller and the event. A verdict needs no explanation."""
    ship = _ship(monkeypatch, vision=LLMResponse(content=text))
    ref = hashlib.sha256(PNG).hexdigest()
    assert await _verify(ship) == {
        "ok": ok, "observation": observation, "screenshot_ref": ref, "skipped_reason": None,
    }
    [event] = _observed(ship)
    assert (event["ok"], event["observation"], event["screenshot_ref"]) == (ok, observation, ref)


@pytest.mark.parametrize(
    "reply",
    [
        LLMResponse(content="", error="LLM endpoint unreachable"),
        LLMResponse(content='{"ok": true, "observation": "half an answer"}', error="LLM request timed out"),
        LLMResponse(content=""),
        LLMResponse(content=" \n"),
    ],
    ids=["errored", "errored-with-text", "empty", "blank"],
)
async def test_verify_names_a_reason_when_the_tier_gives_no_answer(
    monkeypatch: pytest.MonkeyPatch, reply: LLMResponse,
) -> None:
    """T2: a client answers a failed call with ``error`` set and does not raise. That is a skipped check with a reason,
    never a verdict, and it is not announced as an observation."""
    ship = _ship(monkeypatch, vision=reply)
    assert await _verify(ship) == {
        "ok": None,
        "observation": "the vision tier gave no answer",
        "screenshot_ref": hashlib.sha256(PNG).hexdigest(),
        "skipped_reason": "vision_unavailable",
    }
    assert len(ship.client.requests) == 1  # premise: the model was asked
    assert _observed(ship) == []


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("I can see a login page.", "I can see a login page."),
        (NO_OK, NO_OK),
        ('{"ok": "uncertain", "details": "Still loading"}', '{"ok": "uncertain", "details": "Still loading"}'),
        ('{"ok": null, "observation": " "}', '{"ok": null, "observation": " "}'),
        ('{"ok": "uncertain", "observation": "A login page"}', "A login page"),
        (f"{FENCE}json\n{NO_OK}\n{FENCE}", NO_OK),
        (f"{FENCE}json {NO_OK} {FENCE}", f"{FENCE}json {NO_OK} {FENCE}"),
        (LONG, LONG[:200]),
    ],
    ids=[
        "prose", "no-ok", "ok-is-no-boolean", "blank-observation", "own-observation", "fenced", "on-the-fence-line", "long",
    ],
)
async def test_a_reply_that_is_no_verdict_is_reported_in_the_models_words(
    monkeypatch: pytest.MonkeyPatch, text: str, words: str,
) -> None:
    """T3: the model answered, but without a yes or no. The caller and the event get its own observation when it gave
    one, else the start of its reply: never neither a verdict nor a word."""
    ship = _ship(monkeypatch, vision=LLMResponse(content=text))
    output = await _verify(ship)
    assert (output["ok"], output["observation"], output["skipped_reason"]) == (None, words, None)
    [event] = _observed(ship)
    assert (event["ok"], event["observation"]) == (None, words)


@pytest.mark.parametrize(("budget", "asked"), [(None, 300), (8192, 8192)], ids=["unset", "set"])
async def test_verify_asks_for_the_tiers_own_token_budget(
    monkeypatch: pytest.MonkeyPatch, budget: int | None, asked: int,
) -> None:
    """T4: a reasoning model can spend a small budget before it answers, so the tier's setting is used when there is one."""
    ship = _ship(monkeypatch, budget=budget, vision=AGREES)
    await _verify(ship)
    assert [(request.tier, request.max_tokens) for request in ship.client.requests] == [("vision", asked)]


def _ship_that_offers_the_click(monkeypatch: pytest.MonkeyPatch, **replies: LLMResponse) -> SimpleNamespace:
    """The tool refuses ``compute_use_click`` by its vocabulary. These tests add the verb for their own duration, so that
    the approval gate behind the vocabulary and the handler behind the gate are the real ones."""
    offered = tool_module._AGENT_ACTION_SET
    assert "compute_use_click" not in offered  # premise: crew are not offered it
    monkeypatch.setattr(tool_module, "_AGENT_ACTION_SET", offered | {"compute_use_click"})
    return _ship(monkeypatch, **replies)


def _is_held(output: dict[str, Any]) -> bool:
    return output == {"intervention_required": True, "tier": 3, "session_id": CLICK["session_id"]}


async def _approved_click(ship: SimpleNamespace) -> dict[str, Any]:
    """Ask for the click, find it held, approve it once and ask again."""
    held = await ship.tool.invoke(dict(CLICK), CONTEXT)
    assert _is_held(held.output) and ship.client.requests == []
    ship.tool.seed_confirmation_token(token="approved", session_id=CLICK["session_id"], action="compute_use_click")
    result = await ship.tool.invoke({**CLICK, "confirmation_token": "approved"}, CONTEXT)
    assert result.error is None, result.error
    return result.output


@pytest.mark.parametrize("extra", [{}, {"confirmation_token": "a-guess"}], ids=["no-token", "made-up-token"])
async def test_a_coordinate_click_waits_for_the_captain(monkeypatch: pytest.MonkeyPatch, extra: dict[str, str]) -> None:
    """T5: without an approval the model is not asked and nothing is clicked."""
    ship = _ship_that_offers_the_click(monkeypatch, compute_use=POINT, vision=AGREES)
    result = await ship.tool.invoke({**CLICK, **extra}, CONTEXT)
    assert _is_held(result.output)
    assert ship.client.requests == [] and ship.page.clicks == []


async def test_an_approved_coordinate_click_lands_where_the_model_pointed(monkeypatch: pytest.MonkeyPatch) -> None:
    """T6: both replies are read, and one approval gives one click."""
    ship = _ship_that_offers_the_click(monkeypatch, compute_use=POINT, vision=AGREES)
    output = await _approved_click(ship)
    assert (output["ok"], output["x"], output["y"], output["verified"]) == (True, 100, 200, True), output
    assert ship.page.clicks == [(100, 200)]
    again = await ship.tool.invoke({**CLICK, "confirmation_token": "approved"}, CONTEXT)
    assert _is_held(again.output) and ship.page.clicks == [(100, 200)]


@pytest.mark.parametrize(
    ("point", "verdict", "reason"),
    [
        (LLMResponse(content=POINT.content, error="LLM request timed out"), AGREES, "parse_error"),
        (LLMResponse(content=""), AGREES, "parse_error"),
        (POINT, LLMResponse(content=AGREES.content, error="LLM request timed out"), "verification_failed"),
        (POINT, LLMResponse(content='{"ok": false, "observation": "nothing there"}'), "verification_failed"),
    ],
    ids=["coordinates-errored", "coordinates-empty", "verdict-errored", "verdict-disagrees"],
)
async def test_an_approved_coordinate_click_needs_both_answers(
    monkeypatch: pytest.MonkeyPatch, point: LLMResponse, verdict: LLMResponse, reason: str,
) -> None:
    """T7: an approval is not enough. Without coordinates, or without a verdict that agrees, nothing is clicked, the
    reason is named and the call counts against the session's budget."""
    ship = _ship_that_offers_the_click(monkeypatch, compute_use=point, vision=verdict)
    output = await _approved_click(ship)
    assert (output["ok"], output["skipped_reason"]) == (False, reason), output
    assert ship.page.clicks == []
    session = ship.tool.get_session(CLICK["session_id"])
    assert session is not None and session.compute_use_total_calls == 1
