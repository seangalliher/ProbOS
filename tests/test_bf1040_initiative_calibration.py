"""BF-1040 (#2064): AD-675's calibrate_initiative reaches the initiative level on the chain sensorium's status line.

Each agent is a real ``CognitiveAgent`` over a real ``TrustNetwork`` (Beta(8, 2): trust 0.8, rank commander, agency
autonomous, AD-674 initiative 3) and a real ``SystemConfig``. A low-confidence proactive cycle carries the context part
``ProactiveCognitiveLoop._gather_context`` writes while its AD-576 link state is not operational (``proactive.py``).
No model is called and no clock is read.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import NoReturn

import pytest
from pydantic import ValidationError

import probos.earned_agency as earned_agency
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.config import EarnedAgencyConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.earned_agency import (
    INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS,
    InitiativeCalibrationTally,
    InitiativeLevel,
    calibrate_initiative,
    uncertainty_from_llm_status,
)

_AGENT_ID = "bf1040-agent"
_LOG_NAME = "probos.earned_agency"
_AGENT_LOG_NAME = "probos.cognitive.cognitive_agent"
_MARK = "BF-1040 initiative calibration:"
_BASE_LINE = "Your trust: 0.8 | Initiative: 3 | Agency: autonomous | Rank: commander"


def _agent(mode: str | None = None) -> CognitiveAgent:
    """A crew agent at trust 0.8. ``mode`` sets ``earned_agency.initiative_calibration``; None keeps the default."""
    network = TrustNetwork()
    network.create_with_prior(_AGENT_ID, 8.0, 2.0)
    overrides: dict[str, object] = {} if mode is None else {"earned_agency": {"initiative_calibration": mode}}
    agent = CognitiveAgent(agent_id=_AGENT_ID, instructions="BF-1040 test agent.")
    agent._runtime = SimpleNamespace(trust_network=network, config=SystemConfig.model_validate(overrides))
    return agent


def _cycle_parts(llm_status: str) -> dict[str, object]:
    """The context parts of a proactive cycle whose LLM link state is ``llm_status`` (proactive.py, AD-576)."""
    return {
        "infrastructure_status": {
            "llm_status": llm_status,
            "consecutive_failures": 6,
            "message": "The ship's communications array (LLM backend) is currently " + llm_status + ".",
        },
    }


def _cycle(llm_status: str) -> dict[str, object]:
    """A chain observation as ``_build_cognitive_state`` hands it to the sensorium on that cycle."""
    return {"_context_parts": _cycle_parts(llm_status)}


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == _LOG_NAME and record.getMessage().startswith(_MARK)
    ]


def _lowered_line(level: int, llm_status: str) -> str:
    return (
        f"Your trust: 0.8 | Initiative: {level} (lowered from 3 while the communications array is {llm_status}) | "
        "Agency: autonomous | Rank: commander"
    )


def test_default_off_shows_the_ad674_line_and_logs_nothing(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent()

    line = agent._sensorium_agent_metrics(_cycle("offline"))

    assert line == _BASE_LINE
    assert _lines(caplog) == []
    assert agent._initiative_tally is None


@pytest.mark.parametrize(
    ("llm_status", "calibrated", "confidence"),
    [("degraded", 2, "0.30"), ("offline", 1, "0.10")],
)
def test_shadow_shows_the_ad674_line_and_logs_the_level_it_would_show(
    caplog: pytest.LogCaptureFixture, llm_status: str, calibrated: int, confidence: str,
) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("shadow")

    line = agent._sensorium_agent_metrics(_cycle(llm_status))

    assert line == _BASE_LINE
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=shadow base=3 calibrated={calibrated} shown=3 "
        f"confidence={confidence} llm_status={llm_status} builds=1 clamped=1"
    ]


@pytest.mark.parametrize(
    ("llm_status", "calibrated", "confidence"),
    [("degraded", 2, "0.30"), ("offline", 1, "0.10")],
)
def test_on_shows_the_lowered_level_and_the_level_it_was_lowered_from(
    caplog: pytest.LogCaptureFixture, llm_status: str, calibrated: int, confidence: str,
) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("on")

    line = agent._sensorium_agent_metrics(_cycle(llm_status))

    assert line == _lowered_line(calibrated, llm_status)
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=on base=3 calibrated={calibrated} shown={calibrated} "
        f"confidence={confidence} llm_status={llm_status} builds=1 clamped=1"
    ]


def test_on_with_no_link_state_in_the_observation_shows_the_ad674_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("on")

    line = agent._sensorium_agent_metrics({})

    assert line == _BASE_LINE
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=on base=3 calibrated=3 shown=3 "
        "confidence=1.00 llm_status=operational builds=1 clamped=0"
    ]


def test_a_degraded_proactive_cycle_lowers_the_status_the_chain_reads_and_a_healthy_cycle_restores_it(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("on")
    monkeypatch.setattr(agent, "_build_temporal_context", lambda: "")

    degraded = agent._build_cognitive_state(_cycle_parts("degraded"), observation={})
    healthy = agent._build_cognitive_state({}, observation={})

    assert degraded["_agent_metrics"] == _lowered_line(2, "degraded")
    assert healthy["_agent_metrics"] == _BASE_LINE
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=on base=3 calibrated=2 shown=2 "
        "confidence=0.30 llm_status=degraded builds=1 clamped=1"
    ]


def test_the_tally_writes_a_line_at_the_first_build_every_lowered_build_and_every_hundredth_build() -> None:
    tally = InitiativeCalibrationTally()
    level = InitiativeLevel.PROACTIVE

    written = [tally.record(level, level) for _ in range(INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS)]
    lowered = [tally.record(level, InitiativeLevel.CONTRIBUTORY) for _ in range(2)]

    assert INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS == 100
    assert [index + 1 for index, wrote in enumerate(written) if wrote] == [1, 100]
    assert lowered == [True, True]
    assert (tally.builds, tally.clamped) == (102, 2)


@pytest.mark.parametrize("llm_status", ["operational", "recovering", "", "unknown"])
def test_a_link_state_other_than_degraded_or_offline_leaves_every_confidence_at_one(llm_status: str) -> None:
    uncertainty = uncertainty_from_llm_status(llm_status)

    assert (uncertainty.oracle_confidence, uncertainty.health_confidence, uncertainty.data_freshness) == (
        1.0, 1.0, 1.0,
    )
    assert calibrate_initiative(InitiativeLevel.PROACTIVE, uncertainty.aggregate_confidence) is InitiativeLevel.PROACTIVE


def test_degraded_lowers_one_level_and_offline_two_through_ad675() -> None:
    degraded = uncertainty_from_llm_status("degraded")
    offline = uncertainty_from_llm_status("offline")

    assert (degraded.oracle_confidence, degraded.health_confidence, degraded.data_freshness) == (1.0, 0.3, 1.0)
    assert (offline.oracle_confidence, offline.health_confidence, offline.data_freshness) == (1.0, 0.1, 1.0)
    assert calibrate_initiative(InitiativeLevel.PROACTIVE, degraded.aggregate_confidence) is (
        InitiativeLevel.CONTRIBUTORY
    )
    assert calibrate_initiative(InitiativeLevel.PROACTIVE, offline.aggregate_confidence) is InitiativeLevel.RESPONSIVE


def test_the_setting_defaults_off_and_refuses_a_value_it_does_not_name() -> None:
    assert EarnedAgencyConfig().initiative_calibration == "off"
    assert SystemConfig().earned_agency.initiative_calibration == "off"
    with pytest.raises(ValidationError):
        EarnedAgencyConfig(initiative_calibration="enabled")


def test_a_calibration_that_raises_shows_the_ad674_line(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(llm_status: str) -> NoReturn:
        raise RuntimeError(f"BF-1040 stand-in failure for {llm_status}")

    monkeypatch.setattr(earned_agency, "uncertainty_from_llm_status", _raise)
    caplog.set_level(logging.WARNING, logger=_AGENT_LOG_NAME)
    agent = _agent("on")

    line = agent._sensorium_agent_metrics(_cycle("degraded"))

    assert line == _BASE_LINE
    assert f"BF-1040: initiative calibration failed for {_AGENT_ID}; showing the AD-674 level" in [
        record.getMessage() for record in caplog.records if record.name == _AGENT_LOG_NAME
    ]
