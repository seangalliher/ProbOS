"""AD-1351 slice 2 (#1650): the one-sentence revision of AD-1358 S3 is written by her own model."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES
from tests.test_ad1351_crew_model_profile import _Models, _reports, _ship, fake  # noqa: F401  (fake is a fixture)
from tests.test_ad1358_s1_head_to_head import AGENT_ID
from tests.test_ad1358_s3_shared_history_check import CLAIM, _check, ship  # noqa: F401  (ship is a fixture)


@pytest.mark.parametrize("own", [True, False], ids=["her-model", "no-profile-of-hers"])
async def test_the_revision_asks_her_model(ship: Any, fake: _Models, own: bool) -> None:  # noqa: F811
    # An id that is no generated id is read as an agent type (slice 1), so the profile is keyed by it here.
    runtime, client = _ship({AGENT_ID if own else "counselor": {"standard": "gpt-5.1"}})
    ship.runtime.llm_client = client
    await _check(ship.runtime, CLAIM)

    assert set(fake.calls) == {(_HOSTS["standard"], "gpt-5.1" if own else _NAMES["standard"])}
    assert "You are Ezri." in json.dumps(fake.bodies[0])
    assert {data["agent_id"] for _, data in _reports(runtime)} == ({AGENT_ID} if own else set())
