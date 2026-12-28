"""AD-1351 (#1650): a model profile per crew member over the ship's tier table.

The real client, router and wiring over an in-process transport (the AD-1327 rig); no network, no live model.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

import probos
from probos.cognitive.code_reviewer import CodeReviewAgent
from probos.cognitive.crew_client import CrewModelClient, crew_client
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.cognitive.verifier_independence import classify_independence
from probos.config import CognitiveConfig, LLMRateConfig, ModelRoutingConfig, SystemConfig
from probos.events import EventType
from probos.startup.finalize import _wire_model_routing
from probos.substrate.identity import generate_agent_id
from probos.types import LLMRequest, LLMResponse
from probos.ws_event_stream import detach_json_value
from tests.test_ad741_config_api import _build_runtime, _client
from tests.test_ad1324_router_floor import _Runtime
from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES, _cognitive, _FakeEndpoints

OWN = {"fast": "gpt-5.1-mini", "standard": "gpt-5.1", "deep": "gemini-3-pro"}
CREW = generate_agent_id("counselor", "counselor", 0)
SCOUT = generate_agent_id("scout", "scout", 0)
BUILDER = generate_agent_id("builder", "builder", 0)
REVIEWER = "code_reviewer"  # the id the build pipeline gives it


class _Models(_FakeEndpoints):
    """Answers with the model's name, in the OpenAI and the native shape at once.

    ``missing`` models get a 404, ``silent`` ones an empty reply, ``renamed`` ones another name; ``fail`` hits all.
    """

    def __init__(self) -> None:
        super().__init__()
        self.missing: set[str] = set()
        self.silent: set[str] = set()
        self.renamed: dict[str, str] = {}
        self.fail = ""

    def handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        model = body["model"]
        self.calls.append((request.url.host, model))
        self.bodies.append(body)
        if self.fail == "down":
            raise httpx.ConnectError("down", request=request)
        if self.fail == "slow":
            raise httpx.ReadTimeout("slow", request=request)
        if self.fail == "broken":
            return httpx.Response(200, text="not json")
        if self.fail == "missing" or model in self.missing:
            return httpx.Response(404, json={})
        content = "" if self.fail == "silent" or model in self.silent else f"pong from {model}"
        return httpx.Response(200, json={
            "message": {"content": content},
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 2, "prompt_tokens": 1},
            "model": self.renamed.get(model, model),
        })


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> _Models:
    monkeypatch.delenv("PROBOS_LLM_URL", raising=False)
    endpoints = _Models()

    def build(client: OpenAICompatibleClient, tier: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=client._tier_configs[tier]["base_url"], transport=httpx.MockTransport(endpoints.handle),
        )

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", build)
    return endpoints


def _ship(
    profiles: dict[str, dict[str, str]] | None = None, *, ceiling: float | None = None,
    cognitive: CognitiveConfig | None = None, spawner: Any = None,
) -> tuple[Any, OpenAICompatibleClient]:
    config = SystemConfig(
        cognitive=cognitive or _cognitive(),
        model_routing=ModelRoutingConfig(
            cost_ceiling_per_million_output_tokens=ceiling,
            crew_model_profiles={"counselor": OWN} if profiles is None else profiles,
        ),
    )
    client = OpenAICompatibleClient(config=config.cognitive, rate_config=LLMRateConfig())
    client._endpoint_failopen_jitter_seconds = 0.0  # the pause after an empty answer is not under test
    runtime = _Runtime(client)
    if spawner is not None:
        runtime.spawner = spawner
    _wire_model_routing(runtime=runtime, config=config)
    return runtime, client


async def _ask(client: Any, agent_id: str = CREW, tier: str = "standard", **fields: Any) -> LLMResponse:
    return await crew_client(client, agent_id).complete(LLMRequest(prompt="ping", tier=tier, **fields))


def _reports(runtime: Any) -> list[tuple[Any, dict[str, Any]]]:
    """The events that say which model answered, oldest first; the ship's own routing events name none."""
    return [(kind, data) for kind, data in runtime.events if "answered_model" in data]


# -- the model of each tier ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("tier", list(OWN))
async def test_a_profile_names_the_model_of_each_tier(fake: _Models, tier: str) -> None:
    runtime, client = _ship()
    request = LLMRequest(prompt="ping", tier=tier)
    response = await crew_client(client, CREW).complete(request)

    assert fake.calls == [(_HOSTS[tier], OWN[tier])]
    assert (response.model, response.answered_model, response.answered_tier) == (OWN[tier], OWN[tier], tier)
    assert runtime.events == [(EventType.MODEL_ROUTED, {
        "chosen_model": OWN[tier], "tier": tier, "reason": "crew model profile", "request_id": request.id,
        "agent_id": CREW, "requested_tier": tier, "chosen_tier": tier, "answered_model": OWN[tier], "cached": False,
    })]


async def test_a_tier_the_profile_does_not_name_is_the_ships_and_is_recorded(
    fake: _Models, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, client = _ship({"counselor": {"deep": OWN["deep"]}})
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        response = await _ask(client, tier="fast")

    assert fake.models == [_NAMES["fast"]]
    assert list(client._cache) == [f"fast:{hash('ping')}"]  # the ship's own key
    assert _reports(runtime) == [(EventType.MODEL_ROUTED, {
        "chosen_model": _NAMES["fast"], "tier": "fast",
        "reason": "the crew model profile names no model for tier fast", "request_id": response.request_id,
        "agent_id": CREW, "requested_tier": "fast", "chosen_tier": "fast", "answered_model": _NAMES["fast"],
        "cached": False,
    })]
    assert [r.levelname for r in caplog.records if "AD-1351" in r.getMessage()] == ["INFO"]  # no WARNING


async def test_a_member_without_a_profile_gets_the_ships_client_itself(fake: _Models) -> None:
    _, client = _ship()
    assert crew_client(client, SCOUT) is client
    assert crew_client(client, "") is client
    assert crew_client(crew_client(client, CREW), SCOUT) is client
    assert crew_client(None, CREW) is None


# -- ceiling, floor, exact tier -----------------------------------------------------------------------------------


@pytest.mark.parametrize("model", ["claude-opus-4-6", "gpt-5.1"], ids=["above", "unpriced"])
async def test_a_profile_does_not_pass_the_cost_ceiling(fake: _Models, model: str) -> None:
    runtime, client = _ship({"counselor": {"standard": model}}, ceiling=20.0)
    await _ask(client)

    assert fake.models == [_NAMES["standard"]]
    [report] = runtime.of(EventType.MODEL_FALLBACK)
    assert report["chosen_model"] == report["answered_model"] == _NAMES["standard"]
    assert report["reason"].startswith("cost ceiling 20.00") and model in report["reason"]


async def test_a_priced_model_within_the_ceiling_is_asked(fake: _Models) -> None:
    _, client = _ship({"counselor": {"standard": _NAMES["fast"]}}, ceiling=20.0)
    await _ask(client)
    assert fake.models == [_NAMES["fast"]]


async def test_the_floor_picks_the_tier_of_her_model(fake: _Models) -> None:
    _, client = _ship()
    await _ask(client, tier="fast", min_tier="deep")
    assert fake.calls == [(_HOSTS["deep"], OWN["deep"])]


async def test_below_the_floor_nothing_is_asked_when_her_model_fails(fake: _Models) -> None:
    _, client = _ship()
    fake.missing.add(OWN["deep"])
    await _ask(client, tier="fast", min_tier="deep")
    assert fake.calls == [(_HOSTS["deep"], OWN["deep"]), (_HOSTS["deep"], _NAMES["deep"])]


async def test_an_exact_request_stays_in_its_tier(fake: _Models) -> None:
    _, client = _ship()
    fake.missing.update({OWN["standard"], _NAMES["standard"]})
    response = await _ask(client, exact_tier=True)
    assert fake.models == [OWN["standard"], _NAMES["standard"]]
    assert response.error_kind == "tier_unavailable"


# -- a model that does not answer ---------------------------------------------------------------------------------


async def test_the_ships_model_answers_when_hers_does_not_and_the_record_says_so(fake: _Models) -> None:
    runtime, client = _ship()
    fake.missing.add(OWN["standard"])
    response = await _ask(client)

    assert fake.calls == [(_HOSTS["standard"], OWN["standard"]), (_HOSTS["standard"], _NAMES["standard"])]
    assert response.answered_model == _NAMES["standard"]
    [report] = runtime.of(EventType.MODEL_FALLBACK)
    assert report["reason"] == "the crew model profile's gpt-5.1 did not answer"
    assert (report["agent_id"], report["answered_model"]) == (CREW, _NAMES["standard"])


async def test_an_empty_native_answer_of_hers_goes_to_the_ships_model(fake: _Models) -> None:
    runtime, client = _ship(cognitive=_cognitive(llm_api_format_standard="ollama"))
    fake.silent.add(OWN["standard"])
    response = await _ask(client)

    assert fake.models == [OWN["standard"], _NAMES["standard"]]  # hers once: no second try on a native endpoint
    assert (response.content, response.error) == (f"pong from {_NAMES['standard']}", None)
    [report] = runtime.of(EventType.MODEL_FALLBACK)
    assert report["answered_model"] == _NAMES["standard"]


@pytest.mark.parametrize("fail", ["missing", "silent", "down", "slow", "broken", "error"])
async def test_her_failed_attempt_is_not_the_tiers_failure(
    fake: _Models, monkeypatch: pytest.MonkeyPatch, fail: str,
) -> None:
    _, client = _ship()
    fake.fail = fail
    if fail == "error":
        async def _refuse(*_args: Any, **_kwargs: Any) -> LLMResponse:
            return LLMResponse(content="", error="refused")

        monkeypatch.setattr(client, "_call_api", _refuse)
    for prompt in ("one", "two"):
        await crew_client(client, CREW).complete(LLMRequest(prompt=prompt, tier="standard"))

    assert client._consecutive_failures["standard"] == 2  # the ship's own model, once in each call
    if fail == "silent":
        assert client._endpoint_failure_states[client._client_key("standard")].failures == 2


async def test_her_answer_does_not_clear_the_tiers_failures(fake: _Models) -> None:
    _, client = _ship()
    client._consecutive_failures["standard"] = 3
    for _ in range(3):
        await _ask(client)
    assert client._consecutive_failures["standard"] == 3


async def test_a_reply_that_names_another_model_is_reported_once(
    fake: _Models, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, client = _ship()
    fake.renamed[OWN["standard"]] = "gpt-4o-mini"
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.model_router"):
        await _ask(client)
        response = await _ask(client)

    assert response.answered_model == "gpt-4o-mini"
    assert [e["answered_model"] for e in runtime.of(EventType.MODEL_ROUTED)] == ["gpt-4o-mini"] * 2
    assert len([r for r in caplog.records if "the reply names gpt-4o-mini" in r.getMessage()]) == 1


LONG = "crew-" + "x" * 195  # 200 characters: as much of a provider's name as a report shows


@pytest.mark.parametrize(
    ("sent", "named", "warnings"),
    [
        (LONG + "a", [LONG + "a"], 0),
        (LONG, [LONG + "a"], 1),
        (OWN["standard"], [LONG + "a", LONG + "b", LONG + "a"], 2),
    ],
    ids=["same", "other-after-200", "two-that-start-alike"],
)
async def test_a_long_name_is_compared_whole_and_shown_short(
    fake: _Models, caplog: pytest.LogCaptureFixture, sent: str, named: list[str], warnings: int,
) -> None:
    assert len(LONG) == 200
    runtime, client = _ship({"counselor": {"standard": sent}})
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        for name in named:
            fake.renamed[sent] = name
            response = await _ask(client)
            assert (response.model, response.answered_model, response.cached) == (sent, name, False)

    assert fake.models == [sent] * len(named)
    assert [data["answered_model"] for _, data in _reports(runtime)] == [LONG] * len(named)
    lines = [(r.levelname, r.getMessage()) for r in caplog.records if r.name == "probos.cognitive.model_router"]
    assert len([text for level, text in lines if level == "INFO" and f" answered={LONG} own=True" in text]) == len(named)
    warned = [text for level, text in lines if level == "WARNING"]
    assert len(warned) == warnings and all(f"the reply names {LONG}: another model" in text for text in warned)
    # The repeat memory holds no text whose length a provider chose.
    assert all(len(part) <= 200 for key in runtime.model_router.profiles._reported for part in key)


async def test_half_a_surrogate_pair_in_a_reply_name_does_not_cost_her_answer(
    fake: _Models, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    named = "gpt-5.1\ud800"  # valid as a JSON escape, not as UTF-8
    shown = "gpt-5.1\\ud800"  # the escape as plain text
    body = json.dumps({
        "choices": [{"message": {"content": "pong"}, "finish_reason": "stop"}],
        "usage": {"total_tokens": 2, "prompt_tokens": 1}, "model": named,
    })
    monkeypatch.setattr(fake, "handle", lambda _request: httpx.Response(200, content=body))
    runtime, client = _ship()
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        response = await _ask(client)

    assert (response.model, response.answered_model) == (OWN["standard"], named)
    [(kind, data)] = _reports(runtime)
    assert (kind, data["answered_model"]) == (EventType.MODEL_ROUTED, shown)
    assert detach_json_value(data) == data  # the HXI's event stream drops an event that this refuses
    lines = [(r.levelname, r.getMessage()) for r in caplog.records if r.name == "probos.cognitive.model_router"]
    [warned] = [text for level, text in lines if level == "WARNING"]
    [logged] = [text for level, text in lines if level == "INFO" and f" answered={shown} own=True" in text]
    assert f"the reply names {shown}: another model" in warned
    assert warned.encode("utf-8") and logged.encode("utf-8")  # the log file and the gate's workers take no other text


# -- the cache ----------------------------------------------------------------------------------------------------


async def test_a_cached_reply_is_never_another_models(fake: _Models) -> None:
    _, client = _ship({"counselor": {"standard": "gpt-5.1"}, "scout": {"standard": "gemini-3-pro"}})
    asked = {CREW: "gpt-5.1", SCOUT: "gemini-3-pro", BUILDER: _NAMES["standard"]}
    for agent_id in asked:
        await _ask(client, agent_id)
    fake.fail = "down"

    for agent_id, model in asked.items():
        replay = await _ask(client, agent_id)
        assert (replay.cached, replay.answered_model, replay.content) == (True, model, f"pong from {model}")


def test_the_cache_key_changes_only_with_a_profile_model(fake: _Models) -> None:
    _, client = _ship()
    assert client._cache_key("standard", "p") == client._cache_key("standard", "p", "", "") == f"standard:{hash('p')}"
    keys = {client._cache_key("standard", "p", rules, model) for rules in ("", "r") for model in ("", "a", "b")}
    assert len(keys) == 6


@pytest.mark.parametrize("hers", [True, False], ids=["hers", "ships"])
@pytest.mark.parametrize("limited", [True, False], ids=["rate-limited", "unavailable"])
async def test_a_cached_reply_is_reported_as_the_call_that_got_it(
    fake: _Models, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, limited: bool, hers: bool,
) -> None:
    runtime, client = _ship()
    if not hers:
        fake.missing.add(OWN["standard"])
    await _ask(client)

    async def _refuse(*_args: Any, **_kwargs: Any) -> bool:
        return False

    if limited:
        monkeypatch.setattr(client, "_wait_for_rate_limit", _refuse)
    else:
        fake.fail = "down"
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        replay = await _ask(client)

    assert (replay.cached, replay.answered_model) == (True, OWN["standard"] if hers else _NAMES["standard"])
    (first_kind, first), (kind, report) = _reports(runtime)
    assert first_kind == kind == (EventType.MODEL_ROUTED if hers else EventType.MODEL_FALLBACK)
    assert report == {**first, "request_id": replay.request_id, "cached": True}
    [line] = [r.getMessage() for r in caplog.records if "crew model call" in r.getMessage()]
    assert replay.request_id in line and line.endswith(f"own={hers} cached=True")


# -- what a profile does not reach --------------------------------------------------------------------------------


@pytest.mark.parametrize("tier, model", [("vision", "qwen-vl"), ("verifier", "gpt-judge")])
async def test_vision_and_the_verifier_tier_ignore_profiles(fake: _Models, tier: str, model: str) -> None:
    _, client = _ship(cognitive=_cognitive(llm_model_vision="qwen-vl", llm_model_verifier="gpt-judge"))
    await _ask(client, tier=tier)
    assert fake.models == [model]


# -- the reviewer, and independence -------------------------------------------------------------------------------


@pytest.mark.parametrize("own, asked", [(True, "gpt-5.1"), (False, "claude-sonnet-4-6")], ids=["profile", "none"])
async def test_a_reviewer_never_speaks_with_the_builders_model(fake: _Models, own: bool, asked: str) -> None:
    profiles = {"builder": {"standard": "claude-opus-4-6"}}
    if own:
        profiles["code_reviewer"] = {"standard": "gpt-5.1"}
    _, client = _ship(profiles)
    reviewer = CodeReviewAgent(agent_id=REVIEWER, name="CodeReviewAgent")
    await reviewer.review(file_changes=[], spec_title="t", llm_client=crew_client(client, BUILDER))
    assert fake.models == [asked]


@pytest.mark.parametrize("model, outcome", [("gpt-5.1", "independent"), ("claude-opus-4-6", "same_model")])
async def test_independence_reads_the_models_that_answered(fake: _Models, model: str, outcome: str) -> None:
    _, client = _ship({"builder": {"standard": "claude-opus-4-6"}, "code_reviewer": {"standard": model}})
    built, reviewed = await _ask(client, BUILDER), await _ask(client, REVIEWER)
    assert classify_independence(reviewed.answered_model or "", [built.answered_model or ""]) == outcome


# -- the crew's paths ---------------------------------------------------------------------------------------------


async def test_an_agent_with_a_profile_holds_her_own_client(fake: _Models) -> None:
    _, client = _ship({"code_reviewer": OWN})
    hers = CodeReviewAgent(agent_id=REVIEWER, name="CodeReviewAgent", llm_client=client).llm_client
    assert isinstance(hers, CrewModelClient) and hers.ship is client
    assert hers.model_router is client.model_router
    assert hers.get_health_status() == client.get_health_status()

    await hers.close()  # the ship's client stays open
    await hers.complete(LLMRequest(prompt="ping", tier="deep"))
    assert fake.models == [OWN["deep"]]


async def test_a_request_that_names_its_agent_keeps_that_name(fake: _Models) -> None:
    _, client = _ship({"counselor": OWN, "scout": {"standard": "gemini-3-pro"}})
    await crew_client(client, CREW).complete(LLMRequest(prompt="ping", tier="standard", agent_id=SCOUT))
    assert fake.models == ["gemini-3-pro"]


# -- the setting, and who writes it -------------------------------------------------------------------------------


@pytest.mark.parametrize("fields", [
    {"crew_model_profiles": {"counselor": {"vision": "m"}}},
    {"crew_model_profiles": {"counselor": {"fast": ""}}},
    {"crew_model_profiles": {"counselor": {"fast": " m"}}},
    {"crew_model_profiles": {"counselor": {}}},
    {"crew_model_profiles": {" ": {"fast": "m"}}},
    {"crew_model_profiles": {"counselor": {"fast": "m"}}, "enabled": False},
], ids=["vision-tier", "no-name", "padded-name", "no-tier", "no-agent", "routing-off"])
def test_a_profile_that_could_not_work_is_refused(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ModelRoutingConfig(**fields)


def test_the_default_is_no_profile() -> None:
    assert SystemConfig().model_routing.crew_model_profiles == {}
    assert ModelRoutingConfig(enabled=False).crew_model_profiles == {}


def test_the_wiring_names_the_profiles_and_an_unknown_agent_type(
    fake: _Models, caplog: pytest.LogCaptureFixture,
) -> None:
    spawner = SimpleNamespace(list_templates=lambda: {"counselor": object})
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        _ship({"counselor": {"fast": "m"}, "code_reviewer": {"deep": "n"}, "counsellor": {"fast": "o"}}, spawner=spawner)

    said = [(r.levelname, r.getMessage()) for r in caplog.records if "AD-1351" in r.getMessage()]
    assert [level for level, _ in said] == ["INFO", "WARNING"]
    assert "counselor (fast=m); code_reviewer (deep=n)" in said[0][1]
    assert "names counsellor, and" in said[1][1]


def test_the_settings_route_does_not_write_profiles(tmp_path: Path) -> None:
    runtime = _build_runtime(tmp_path)
    before = Path(runtime.config_path).read_bytes()
    client = _client(runtime)
    for value in ({}, {"counselor": {"fast": "m"}}):
        csrf = client.get("/api/config").json()["csrf_token"]
        answer = client.post(
            "/api/config", json={"patch": {"model_routing": {"crew_model_profiles": value}}},
            headers={"X-Probos-CSRF": csrf},
        )
        assert (answer.status_code, answer.json()["error"]) == (400, "file_only_field")
    assert Path(runtime.config_path).read_bytes() == before
    assert runtime.config.model_routing.crew_model_profiles == {}


def test_only_these_files_name_the_setting() -> None:
    """A new name here is a new reader or writer: say in the change why an agent cannot reach it."""
    source = Path(probos.__file__).parent
    named = {
        path.relative_to(source).as_posix() for path in source.rglob("*.py")
        if re.search(r"\bcrew_model_profiles\b", path.read_text(encoding="utf-8"))
    }
    assert named == {
        "config_models/operations.py", "cognitive/model_router.py", "startup/finalize.py", "routers/config.py",
        "cognitive/verifier_independence.py",  # slice 2: reads the names a judge is compared with, writes nothing
    }
