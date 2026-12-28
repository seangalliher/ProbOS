"""AD-1351 slice 2 (#1650): a judge of crew work is compared with every model a crew member can run on."""

from __future__ import annotations

import re
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from rich.console import Console

import probos
import probos.__main__ as main_mod
import probos.cognitive.crew_verifier as crew_verifier_mod
from probos.cognitive.crew_verifier import SubtaskVerifier
from probos.cognitive.independent_convergence import build_independent_convergence
from probos.cognitive.llm_client import _LLM_TIERS
from probos.cognitive.verifier_independence import VerifierJudgePolicy
from probos.config import CognitiveConfig, GroupChatConfig, ModelRoutingConfig, SystemConfig
from probos.doctor.checks import verifier_check
from tests.test_ad1137_doctor import _Connectivity
from tests.test_ad1326_procedure_challenger import (
    _build,
    _champion,
    _episodes,
    _FakeJudgeLLM,
    _fix_result,
    _Script,
    store,  # noqa: F401  (a fixture)
)
from tests.test_ad1327_verifier_independence import _doctor_ctx, _report_config

JUDGE = "gpt-5.1"  # independent of the ship's tiers in every test here, which all run Claude models
CASES = [
    pytest.param("gpt-5.1", "same_model", id="the-judges-model"),
    pytest.param("gpt-6.1-sol", "same_family", id="the-judges-family"),
    pytest.param("grok-4.7", "unknown", id="a-family-not-known"),
    pytest.param("gemini-3-pro", "independent", id="another-family"),
]


def _config(model: str = "") -> SystemConfig:
    """The orchestrator on, a Claude ship, the judge ``JUDGE``; ``model`` is one member's model at one tier."""
    config = _report_config(orchestrator=True, verifier_model=JUDGE)
    if model:
        config.model_routing = ModelRoutingConfig(crew_model_profiles={"counselor": {"deep": model}})
    assert VerifierJudgePolicy.from_cognitive(config.cognitive).assess() == "independent"  # premise
    return config


def test_the_set_is_the_ships_tiers_and_every_profile_model() -> None:
    config = _config()
    config.model_routing = ModelRoutingConfig(crew_model_profiles={
        "counselor": {"fast": "gpt-5.1-mini", "deep": "gemini-3-pro"}, "scout": {"standard": "gemini-3-pro"},
    })
    ship, policy = VerifierJudgePolicy.from_cognitive(config.cognitive), VerifierJudgePolicy.from_config(config)

    assert policy.crew_models == (*ship.crew_models, "gpt-5.1-mini", "gemini-3-pro")
    assert (policy.request_tier, policy.configured_model) == (ship.request_tier, ship.configured_model)


def test_without_a_profile_the_policy_is_what_it_was() -> None:
    for cognitive in (CognitiveConfig(), CognitiveConfig(llm_model_verifier=JUDGE)):
        config = SystemConfig(cognitive=cognitive)
        assert VerifierJudgePolicy.from_config(config) == VerifierJudgePolicy.from_cognitive(cognitive)


@pytest.mark.parametrize("model, outcome", CASES)
def test_a_judge_is_never_independent_of_a_profile_model(model: str, outcome: str) -> None:
    policy = VerifierJudgePolicy.from_config(_config(model))

    assert policy.assess() == outcome
    verdict = policy.provenance(answered_tier="verifier", answered_model=JUDGE)
    assert (verdict.independence, verdict.fallback) == (outcome, False)


@pytest.mark.parametrize("model, outcome", CASES)
async def test_the_doctor_compares_the_judge_with_the_profiles(model: str, outcome: str, tmp_path: Path) -> None:
    result = await verifier_check._VerifierIndependenceCheck().run(_doctor_ctx(_config(model), tmp_path))
    assert result.message.startswith(f"Crew verifier: {outcome} --")


async def test_the_boot_banner_compares_the_judge_with_the_profiles(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = {tier: True for tier in _LLM_TIERS}
    monkeypatch.setattr(main_mod, "OpenAICompatibleClient", lambda **kwargs: _Connectivity(answer))
    said = StringIO()
    await main_mod._create_llm_client(_config(JUDGE), Console(file=said, width=240))
    assert "Crew verifier: same_model --" in said.getvalue()


def test_the_crew_verifier_is_given_the_profile_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.startup.finalize import _wire_crew_orchestrator

    given: list[Any] = []

    class _Recording(SubtaskVerifier):
        def __init__(self, **kwargs: Any) -> None:
            given.append(kwargs["judge_policy"])
            super().__init__(**kwargs)

    monkeypatch.setattr(crew_verifier_mod, "SubtaskVerifier", _Recording)
    config = _config(JUDGE)
    config.attachments.attachments_dir = str(tmp_path / "attachments")
    services = (
        "work_item_store", "registry", "capability_registry", "ontology", "trust_network", "llm_client",
        "crew_session_service", "chat_thread_store", "artifact_store", "order_manager", "episodic_memory",
    )
    runtime = SimpleNamespace(
        config=config, emit_event=lambda *a, **k: None, **{name: MagicMock() for name in services},
    )

    assert _wire_crew_orchestrator(runtime=runtime, config=config) is True
    [policy] = given
    assert policy.provenance(answered_tier="verifier", answered_model=JUDGE).independence == "same_model"


@pytest.mark.parametrize(
    "model, expected", [(JUDGE, ("several_families", 2)), ("", ("single_family", 1))], ids=["profile", "none"],
)
async def test_the_model_signal_of_a_group_chat_reads_the_profiles(model: str, expected: tuple[str, int]) -> None:
    config = _config(model)
    config.group_chat = GroupChatConfig(independent_convergence="shadow")
    assessor = build_independent_convergence(
        config, store=MagicMock(), episodic_memory=None, registry=None, ontology=None, identity_registry=None,
    )
    assert assessor is not None
    reading = await assessor.assess([], round0=False)
    assert (reading.model_state, reading.model_families) == expected


async def test_a_profile_does_not_loosen_the_procedure_judge(store: Any) -> None:  # noqa: F811
    """The ship's standard model writes procedures. Its answer in the judge's place stays uncounted, profile or not."""
    config = SystemConfig(
        cognitive=CognitiveConfig(llm_model_verifier=JUDGE),
        model_routing=ModelRoutingConfig(crew_model_profiles={"counselor": {"standard": JUDGE}}),
    )
    champion = _champion()
    await store.save(champion)
    llm = _FakeJudgeLLM(_Script("challenger-fallback"), model=JUDGE)
    challenger = _build(config, store, llm=llm)
    assert challenger is not None
    plan = await challenger.prepare(champion, _episodes())
    assert plan is not None and await challenger.submit(plan, _fix_result("ch-a")) is not None

    report = await challenger.run_cycle()

    assert llm.requests  # premise: the judge was asked
    assert report.promoted == 0


def test_only_the_procedure_judge_takes_the_ships_set_alone() -> None:
    """A new name here compares a judge with the ship's tiers only: say in the change why a profile cannot matter."""
    source = Path(probos.__file__).parent
    named = {
        path.relative_to(source).as_posix() for path in source.rglob("*.py")
        if re.search(r"\.from_cognitive\(", path.read_text(encoding="utf-8"))
    }
    assert named == {"cognitive/verifier_independence.py", "cognitive/procedure_challenger.py"}
