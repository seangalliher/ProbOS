"""BF-1086 (#2171): a group round's shared frame (BF-617) honours the source binding (AD-746) and the uploader binding (AD-742c).

BF-617's shared append gave every participant the room's latest frame outside the two bindings the observer fan-out
applies. The observation now records its sources and its uploader binding, and one public rule decides both paths:
``source_binding_admits`` (AD-746 + BF-1085, one agent) under ``shared_observation_admits`` (the uploader's binding, then
the source binding). N1-N3 pin the rules; N4 and N5 cross the router's shared append with a typed profile store; N6 crosses
the whole chain: the real ``VisionConsumer._process`` over a real attachment store, then the room's render for a
participant the uploader's binding leaves out.

The three new functions are imported inside the tests that need them, so this module imports on a tree that lacks them and
N4 to N6 can be run there.
"""
from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.config import PerceptionConfig, SystemConfig
from probos.crew_profile import CrewProfile, PerceptionProfile
from probos.perception.consumer import (
    VisionConsumer,
    get_or_create_working_memory,
    reset_working_memories_for_tests,
)
from probos.perception.working_memory import VisionObservation
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.routers.thread_fanout import _render_agent_scene_block
from probos.types import IntentMessage, LLMResponse
from tests.test_ad746_source_binding import _make_jpeg, _store


@pytest.fixture(autouse=True)
def _clean_wm():
    reset_working_memories_for_tests()
    yield
    reset_working_memories_for_tests()


def _typed_profile(agent_id: str, bound_sources: list[str] | None) -> CrewProfile:
    """A typed profile (not a MagicMock); ``None`` keeps the default binding, both sources."""
    profile = CrewProfile(agent_id=agent_id, agent_type="counselor")
    profile.perception = PerceptionProfile() if bound_sources is None else PerceptionProfile(bound_sources=bound_sources)
    return profile


class _Profiles:
    """The profile store's boundary: ``get(agent_id)`` reads a dict; ``raises`` names one id whose read fails."""

    def __init__(self, profiles: dict[str, Any], *, raises: str = "") -> None:
        self._profiles = profiles
        self._raises = raises

    def get(self, agent_id: str) -> Any:
        if agent_id == self._raises:
            raise RuntimeError(f"profile read failed for {agent_id}")
        return self._profiles.get(agent_id)


class _FakeConsumer:
    """The consumer's boundary for the router: it holds the room's shared observation (as test_bf617's double does)."""

    def __init__(self, obs: VisionObservation | None) -> None:
        self._obs = obs

    def latest_shared_observation(self) -> VisionObservation | None:
        return self._obs


def _room_frame(desc: str = "the Captain in a black shirt, plant behind") -> VisionObservation:
    """The room's frame built from the six fields that exist without BF-1086: its sources are not recorded."""
    return VisionObservation(
        timestamp=time.time(),
        attachment_ref="sha-shared",
        description=desc,
        novelty_score=0.9,
        subject_identity="captain",
        session_id="bf1086-room",
    )


def _room_runtime(*, consumer: Any, profile_store: Any) -> SimpleNamespace:
    """The shape of test_bf617's ``_runtime`` (perception on) plus a profile store."""
    return SimpleNamespace(
        config=SimpleNamespace(perception=PerceptionConfig(enabled=True)),
        perception_mode_controller=None,
        perception_engagement_registry=None,
        vision_consumer=consumer,
        profile_store=profile_store,
    )


def test_parse_bound_agent_ids_is_the_observer_rule() -> None:
    from probos.perception.consumer import parse_bound_agent_ids

    assert parse_bound_agent_ids(None) is None
    assert parse_bound_agent_ids([]) is None
    assert parse_bound_agent_ids("e1") is None
    assert parse_bound_agent_ids({"e1"}) is None  # neither a list nor a tuple
    assert parse_bound_agent_ids(("e1",)) == frozenset({"e1"})
    assert parse_bound_agent_ids(["e1", "", 3]) == frozenset({"e1"})
    # A non-empty list with no valid id restricts to nobody; it is not "no restriction" (None).
    assert parse_bound_agent_ids(["", 3]) == frozenset()


def test_source_binding_admits_agrees_with_the_observer_filter_on_every_case() -> None:
    from probos.perception.consumer import source_binding_admits

    agents = ["counselor", "ops", "legacy", "both", "emptied", "unbound", "mocked", "raising"]
    mocked = _typed_profile("mocked", None)
    mocked.perception = MagicMock()  # a MagicMock-shaped perception block: ``bound_sources`` is not a list
    store = _Profiles(
        {
            "counselor": _typed_profile("counselor", ["camera"]),
            "ops": _typed_profile("ops", ["screen"]),
            "legacy": _typed_profile("legacy", None),
            "both": _typed_profile("both", ["screen", "camera"]),
            "emptied": _typed_profile("emptied", []),
            "mocked": mocked,
        },
        raises="raising",  # a profile read that fails; "unbound" has no profile at all
    )
    observers = VisionConsumer(SimpleNamespace(profile_store=store))
    see_all = ["emptied", "unbound", "mocked", "raising"]  # no concrete binding: every source reaches them
    expected = {
        ("camera",): ["counselor", "legacy", "both", *see_all],
        ("screen",): ["ops", "legacy", "both", *see_all],
        ("camera", "screen"): list(agents),
        ("force_describe",): ["legacy", "both", *see_all],  # source unknown: only a binding that covers every source
        (): list(see_all),
        ("mic",): list(see_all),
    }

    for sources, kept in expected.items():
        admitted = [agent for agent in agents if source_binding_admits(store, agent, sources)]
        assert admitted == observers._filter_by_bound_sources(agents, list(sources)), sources
        assert admitted == kept, sources

    # No profile store: the source binding is not applied (pre-AD-746), by the rule and by the filter alike.
    unwired = VisionConsumer(SimpleNamespace(profile_store=None))
    for sources in expected:
        assert all(source_binding_admits(None, agent, sources) for agent in agents), sources
        assert unwired._filter_by_bound_sources(agents, list(sources)) == agents, sources


# (the sources the observation recorded, the uploader's agents it recorded, the agent asked about, that agent's binding
# -- "default", "no-profile" or a list --, whether a profile store is wired, whether the agent is admitted)
_ADMITS_ROWS = [
    pytest.param(None, None, "yeo", "default", True, True, id="a-source-unknown-default-binding"),
    pytest.param(None, None, "yeo", ["screen"], True, False, id="b-source-unknown-narrow-binding"),
    pytest.param(("force_describe",), None, "yeo", ["camera"], True, False, id="c-forced-describe-narrow-binding"),
    pytest.param(("camera",), None, "yeo", ["camera"], True, True, id="d-camera-frame-camera-binding"),
    pytest.param(("camera",), None, "yeo", ["screen"], True, False, id="e-camera-frame-screen-binding"),
    pytest.param(("camera", "screen"), None, "yeo", ["screen"], True, True, id="f-fused-frame-screen-binding"),
    pytest.param(None, ("a",), "b", "default", False, False, id="g-uploader-binding-leaves-the-agent-out"),
    pytest.param(None, ("a",), "a", "default", True, True, id="h-uploader-binding-names-the-agent"),
    pytest.param(None, (), "a", "default", True, False, id="i-uploader-binding-names-nobody"),
    pytest.param(("screen",), None, "yeo", ["camera"], False, True, id="j-no-profile-store-no-source-binding"),
    pytest.param(None, None, "yeo", "no-profile", True, True, id="k-no-profile-for-the-agent"),
]


@pytest.mark.parametrize(("sources", "agents", "agent_id", "bound", "wired", "admitted"), _ADMITS_ROWS)
def test_shared_observation_admits(
    sources: tuple[str, ...] | None,
    agents: tuple[str, ...] | None,
    agent_id: str,
    bound: str | list[str],
    wired: bool,
    admitted: bool,
) -> None:
    from probos.perception.consumer import shared_observation_admits

    profiles = {} if bound == "no-profile" else {agent_id: _typed_profile(agent_id, None if bound == "default" else bound)}
    observation = VisionObservation(
        timestamp=1.0,
        attachment_ref="sha-n3",
        description="a scene",
        novelty_score=0.5,
        capture_sources=sources,
        bound_agent_ids=agents,
    )

    # Row (j) builds the narrow profile and then passes no store: the rule must not read what it was not given.
    assert shared_observation_admits(observation, agent_id, _Profiles(profiles) if wired else None) is admitted


def test_a_participant_bound_to_another_source_does_not_receive_the_rooms_frame() -> None:
    # The frame's source is not recorded (six fields), which counts as unknown, as a forced describe's is: only a binding
    # that covers every source admits it. yeo is bound to the screen alone, so BF-617's shared append is withheld: its ring
    # stays empty and its prompt carries the no-data sentinel. Red where the router appends without asking the rule.
    profiles = _Profiles({"yeo": _typed_profile("yeo", ["screen"])})
    rt = _room_runtime(consumer=_FakeConsumer(_room_frame()), profile_store=profiles)

    out = _render_agent_scene_block(rt, "yeo")

    assert "camera not active" in out.lower()
    assert "black shirt" not in out
    assert get_or_create_working_memory("yeo").entries() == []


def test_default_bound_unbound_and_matching_participants_still_receive_the_rooms_frame() -> None:
    # BF-617's purpose survives: a participant with an empty ring still sees the room's camera when its binding covers the
    # frame's (unknown) source: the default binding, no profile at all, or both sources listed in another order.
    profiles = _Profiles({"legacy": _typed_profile("legacy", None), "both": _typed_profile("both", ["screen", "camera"])})
    rt = _room_runtime(consumer=_FakeConsumer(_room_frame()), profile_store=profiles)

    for agent_id in ("legacy", "nobody", "both"):
        out = _render_agent_scene_block(rt, agent_id)

        assert "black shirt" in out, agent_id
        assert [e.attachment_ref for e in get_or_create_working_memory(agent_id).entries()] == ["sha-shared"], agent_id


@pytest.mark.asyncio
async def test_an_uploader_bound_frame_is_not_shared_with_an_agent_outside_its_binding(tmp_path: Path) -> None:
    # The whole chain, no stand-in for the consumer: the uploader binds a camera frame to data1 and bones1; the real
    # ``_process`` describes it and fans it out to the one registered observer (bones1); the room's render then asks each
    # participant. yeo is outside the uploader's binding, so the shared copy is not appended to its ring; data1 is inside
    # it and, though not an observer, still receives the room's frame (BF-617's purpose). The runtime is the one of
    # test_ad746_source_binding's episodic-anchor test, with no profile store: only the uploader's binding is in play.
    attachments_dir = tmp_path / "attachments"
    attachments_dir.mkdir(parents=True, exist_ok=True)
    runtime = MagicMock()
    cfg = SystemConfig()
    cfg.perception.enabled = True
    cfg.attachments.attachments_dir = str(attachments_dir)
    runtime.config = cfg
    runtime._attachment_store = FilesystemAttachmentStore(attachments_dir)
    runtime.intent_bus = MagicMock()
    runtime.episodic_memory = MagicMock()
    runtime.episodic_memory.store = AsyncMock(return_value=None)
    runtime.llm_client = MagicMock()
    runtime.llm_client.complete = AsyncMock(return_value=LLMResponse(content="camera scene", model="vision-fake"))
    runtime.profile_store = None
    runtime.perception_mode_controller = None
    runtime.perception_engagement_registry = None

    _ATTACHMENT_STORE_CACHE.clear()
    reset_working_memories_for_tests()
    try:
        consumer = VisionConsumer(runtime)
        runtime.vision_consumer = consumer
        consumer.register_observer("bones1")
        sha = await _store(runtime, _make_jpeg((20, 20, 20)))

        await consumer._process(
            IntentMessage(
                intent="vision_observation",
                params={
                    "attachment_ref": sha,
                    "source": "camera",
                    "session_id": "bf1086-u",
                    "bound_agent_ids": ["data1", "bones1"],
                },
            )
        )

        observer_frame = get_or_create_working_memory("bones1").latest()
        assert observer_frame is not None and observer_frame.attachment_ref == sha  # premise: the fan-out reached bones1
        assert "camera scene" not in _render_agent_scene_block(runtime, "yeo")
        assert get_or_create_working_memory("yeo").entries() == []
        assert "camera scene" in _render_agent_scene_block(runtime, "data1")
        # The field premise comes last: on a tree without BF-1086 the render assertions above are the red ones.
        shared = consumer.latest_shared_observation()
        assert shared.capture_sources == ("camera",)
        assert shared.bound_agent_ids == ("bones1", "data1")
    finally:
        reset_working_memories_for_tests()
        _ATTACHMENT_STORE_CACHE.clear()
