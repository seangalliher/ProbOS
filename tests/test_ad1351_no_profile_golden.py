"""AD-1351: with no crew model profile, routing is what it was before. This file passes before and after the change."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from probos.cognitive.code_reviewer import CodeReviewAgent
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.events import EventType
from probos.types import LLMRequest
from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES, _cognitive, _FakeEndpoints, _wired

TIERS = ("fast", "standard", "deep")


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> _FakeEndpoints:
    monkeypatch.delenv("PROBOS_LLM_URL", raising=False)
    endpoints = _FakeEndpoints()

    def build(client: OpenAICompatibleClient, tier: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=client._tier_configs[tier]["base_url"], transport=httpx.MockTransport(endpoints.handle),
        )

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", build)
    return endpoints


def _routed(tier: str) -> tuple[Any, dict[str, Any]]:
    return EventType.MODEL_ROUTED, {"chosen_model": _NAMES[tier], "tier": tier, "reason": "single candidate"}


@pytest.mark.parametrize("tier", TIERS)
async def test_a_tier_call_sends_the_ships_model_and_says_what_it_said(fake: _FakeEndpoints, tier: str) -> None:
    runtime, client = _wired(_cognitive())
    response = await client.complete(LLMRequest(prompt="ping", tier=tier))
    await client.close()

    assert fake.calls == [(_HOSTS[tier], _NAMES[tier])]
    assert runtime.events == [_routed(tier)]
    assert list(client._cache) == [f"{tier}:{hash('ping')}"]
    assert (response.model, response.answered_model, response.answered_tier) == (_NAMES[tier], _NAMES[tier], tier)


async def test_a_named_agent_without_a_profile_adds_only_the_correlation(fake: _FakeEndpoints) -> None:
    runtime, client = _wired(_cognitive())
    request = LLMRequest(prompt="ping", tier="fast", agent_id="agent-1")
    await client.complete(request)
    await client.close()

    kind, data = _routed("fast")
    assert runtime.events == [(kind, {
        **data, "request_id": request.id, "agent_id": "agent-1", "requested_tier": "fast", "chosen_tier": "fast",
    })]
    assert list(client._cache) == [f"fast:{hash('ping')}"]


async def test_the_fallback_chain_keeps_its_order(fake: _FakeEndpoints) -> None:
    _, client = _wired(_cognitive())
    fake.down.update({_HOSTS["standard"], _HOSTS["fast"]})
    await client.complete(LLMRequest(prompt="ping", tier="standard"))
    await client.close()

    assert fake.models == [_NAMES["standard"], _NAMES["fast"], _NAMES["deep"]]
    assert [client._consecutive_failures[tier] for tier in TIERS] == [1, 1, 0]


async def test_an_empty_native_answer_of_the_ships_model_is_still_an_answer(fake: _FakeEndpoints) -> None:
    _, client = _wired(_cognitive(llm_api_format_standard="ollama"))
    response = await client.complete(LLMRequest(prompt="ping", tier="standard"))  # the fake's reply has no native text
    await client.close()

    assert fake.models == [_NAMES["standard"]]
    assert (response.content, response.error, response.answered_tier) == ("", None, "standard")


async def test_an_agent_holds_the_ships_client_itself(fake: _FakeEndpoints) -> None:
    _, client = _wired(_cognitive())
    agent = CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent", llm_client=client)
    await client.close()

    assert agent.llm_client is client


async def test_a_review_names_no_agent_in_its_routing(fake: _FakeEndpoints) -> None:
    runtime, client = _wired(_cognitive())
    reviewer = CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent")
    await reviewer.review(file_changes=[], spec_title="t", llm_client=client)
    await client.close()

    assert fake.models == [_NAMES["standard"]]
    assert runtime.events == [_routed("standard")]
