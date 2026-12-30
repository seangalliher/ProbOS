"""BF-1170 (#2314): the shipped configuration gives no agent AD-958's trust credit for a group chat, agreement or not.

The Captain's decision 1 on #2076 (2026-12-29): agreement is neither penalized nor rewarded. The setting under test
is the one config/system.yaml ships, read from the file. The chat is AD-958's harness: the real ``group_chat_fanout``
over a real ``ChatThreadStore``, ``IntentBus`` and ``TrustNetwork``; the replies are canned, so no model runs.
Does not prove: what an operator's own copy of the file says, or that no score moves later. The harness has no episodic
memory and runs no dream cycle, so dream consolidation of successful episodes (a credit for taking part, not for
agreeing) is not covered.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from probos.config import GroupChatConfig
from tests.test_ad958_conversation_trust import _build_env, _run

_SYSTEM_YAML = Path(__file__).absolute().parents[1] / "config" / "system.yaml"


def _shipped_value() -> bool:
    document = yaml.safe_load(_SYSTEM_YAML.read_text(encoding="utf-8"))
    return document["group_chat"]["conversation_trust_enabled"]


def test_the_shipped_configuration_does_not_credit_agreement() -> None:
    assert _shipped_value() is False


@pytest.mark.parametrize("agrees", [True, False], ids=["agreement", "no-agreement"])
async def test_a_group_chat_credits_nobody_for_the_conversation(tmp_path: Path, agrees: bool) -> None:
    """The conversation itself records no trust outcome; a later dream cycle is not part of this harness."""
    store, runtime, trust, ids = _build_env(
        tmp_path,
        gc=GroupChatConfig(conversation_trust_enabled=_shipped_value(), agent_reactivity_enabled=False),
        n=4, convergent=agrees,
    )
    before = {agent_id: trust.get_score(agent_id) for agent_id in ids}

    _thread, replies = await _run(store, runtime, ids)

    assert len(replies) == 4, "premise: all four spoke"
    assert {agent_id: trust.get_score(agent_id) for agent_id in ids} == before
    assert trust.get_recent_events() == []
