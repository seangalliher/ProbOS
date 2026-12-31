"""AD-1441 S1 (#2342): a dream's trust credit can be turned off by its weight, and the sources of trust can be counted.

Real: DreamingEngine, HebbianRouter, TrustNetwork (over a temporary trust.db where the file matters), and in one case
the proactive think and the Ward Room of tests/bf934_world.py. The report script is loaded inside the cases that use it,
so a tree without it fails those cases only. Every dream here is given its two weights by name. Nothing sleeps.
Outcomes of one test follow each other at once, so AD-558 dampens the second of a run to 0.75 and the third to 0.5.
"""

from __future__ import annotations

import functools
import importlib.util
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import aiosqlite
import pytest

from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.config import DreamingConfig, ProactiveCognitiveConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.routing import HebbianRouter
from probos.types import Episode
from probos.ward_room.service import WardRoomService
from tests import bf934_world

AGENT = "agent-a"
OTHER = "agent-b"
LATER = 4_000_000_000.0  # an episode from after any start in these tests (BF-1179)
DAY = 86_400.0
_SCRIPT = Path(__file__).absolute().parents[1] / "scripts" / "trust_sources_report.py"

#: The outcome of a success as the writers of these episodes store it, cut to the keys that say which writer it was.
_SUCCESSES: dict[str, dict[str, Any]] = {
    "group_reply": {"intent": "direct_message", "session_type": "group", "source": "group_chat_fanout"},
    "ward_room_post": {"intent": "ward_room_post", "is_reply": False},
    "peer_echo": {"intent": "peer_repetition", "similarity": 0.8},
    "one_to_one": {"intent": "direct_message", "session_type": "1:1"},
    "agent_action": {"intent": "read_file"},
    "mcp_call": {"intent": "mcp_invoke", "kind": "mcp_invoke"},
}
_OBSERVATIONS = (
    "Coolant pressure in section four dropped by two percent overnight.",
    "Nobody has the late watch on Thursday, so someone should take it.",
)


def _episode(number: int, success: bool = True, **outcome: Any) -> Episode:
    return Episode(
        id=f"ep-{number}", timestamp=LATER, user_input=f"task {number}", agent_ids=[AGENT],
        outcomes=[{"intent": "read_file", **outcome, "success": success}],
    )


def _two_of_each() -> list[Episode]:
    return [_episode(1), _episode(2), _episode(3, success=False), _episode(4, success=False)]


async def _started(folder: Path) -> TrustNetwork:
    network = TrustNetwork(db_path=str(folder / "trust.db"))
    await network.start()
    return network


async def _dream(
    network: TrustNetwork, episodes: list[Episode], *, boost: float, penalty: float, path: str = "dream_cycle",
) -> int:
    """One dream over ``episodes`` with these two weights; the trust adjustments that it reports."""
    memory = MockEpisodicMemory(relevance_threshold=0.3)
    await memory.seed(episodes)
    config = DreamingConfig(trust_boost=boost, trust_penalty=penalty)
    engine = DreamingEngine(HebbianRouter(), network, memory, config)
    return (await getattr(engine, path)()).trust_adjustments


def _pair(network: TrustNetwork, agent: str = AGENT) -> tuple[float, float] | None:
    record = network.get_record(agent)
    return None if record is None else (record.alpha, record.beta)


def _state(network: TrustNetwork, episodes: list[Episode]) -> tuple[Any, ...]:
    """The score (None: no record), the length of the run that dampens the next outcome, and the uncounted episodes."""
    run = network.get_dampening_telemetry()["per_agent"].get(AGENT, {}).get("consecutive_count")
    return _pair(network), run, network.uncounted_episodes(AGENT, episodes)


async def _stored(folder: Path, sql: str) -> list[tuple[Any, ...]]:
    async with aiosqlite.connect(str(folder / "trust.db")) as reader:
        return [tuple(row) for row in await reader.execute_fetchall(sql)]


@pytest.mark.parametrize("writer", list(_SUCCESSES))
async def test_at_a_boost_of_zero_no_success_moves_anything(tmp_path: Path, writer: str) -> None:
    """Issue line 1, for a group reply and for the other writers of a success."""
    episodes = [_episode(number, **_SUCCESSES[writer]) for number in (1, 2)]
    network = await _started(tmp_path)
    try:
        adjustments = await _dream(network, episodes, boost=0.0, penalty=0.1)
        assert (adjustments, _state(network, episodes)) == (0, (None, None, ("ep-1", "ep-2")))
    finally:
        await network.stop()
    assert await _stored(tmp_path, "SELECT * FROM trust_history") == []
    assert await _stored(tmp_path, "SELECT * FROM trust_counted_episodes") == []


@pytest.mark.parametrize(
    ("boost", "penalty", "adjustments", "state"),
    [
        pytest.param(0.0, 0.1, 1, ((2.0, 2.1), 1, ("ep-1", "ep-2")), id="boost_off"),
        pytest.param(0.1, 0.0, 1, ((2.1, 2.0), 1, ("ep-3", "ep-4")), id="penalty_off"),
        pytest.param(0.0, 0.0, 0, (None, None, ("ep-1", "ep-2", "ep-3", "ep-4")), id="both_off"),
        pytest.param(-0.1, -0.1, 0, (None, None, ("ep-1", "ep-2", "ep-3", "ep-4")), id="both_negative"),
    ],
)
async def test_each_weight_turns_off_its_own_side_only(
    boost: float, penalty: float, adjustments: int, state: tuple[Any, ...],
) -> None:
    network = TrustNetwork()
    episodes = _two_of_each()

    assert await _dream(network, episodes, boost=boost, penalty=penalty) == adjustments
    assert _state(network, episodes) == state


@pytest.mark.parametrize("path", ["dream_cycle", "consolidate_for_shutdown"])
async def test_at_the_weights_in_force_a_dream_does_what_it_did(tmp_path: Path, path: str) -> None:
    """0.1 and 0.1, as config/system.yaml has them now; the credit census pins that it does."""
    episodes = _two_of_each()
    network = await _started(tmp_path)
    try:
        reported = [await _dream(network, episodes, boost=0.1, penalty=0.1, path=path) for _ in range(2)]
        assert (reported, _state(network, episodes)) == ([2, 0], ((2.1, 2.1), 1, ()))
    finally:
        await network.stop()
    assert await _stored(
        tmp_path, "SELECT source, success, weight, dampening FROM trust_history WHERE kind = 'outcome' ORDER BY seq",
    ) == [("dream_consolidation", 1, 0.1, 1.0), ("dream_consolidation", 0, 0.1, 1.0)]


async def test_a_checked_result_after_a_dream_counts_in_full() -> None:
    """Issue line 3: with the credit off, an approval gives what it gives an agent that never dreamed."""
    dreamed, undreamed = TrustNetwork(), TrustNetwork()
    await _dream(dreamed, [_episode(1), _episode(2)], boost=0.0, penalty=0.1)

    for network in (dreamed, undreamed):
        network.record_outcome(AGENT, True, source="capability_request")

    assert (_pair(dreamed), _pair(undreamed)) == ((3.0, 2.0), (3.0, 2.0))


async def test_a_posting_think_and_a_silent_one_leave_equal_trust_after_a_dream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue line 2, from the think through the Ward Room and its episode to the dream, and to the next real credit."""
    memory = MockEpisodicMemory(relevance_threshold=0.3)
    monkeypatch.setattr(bf934_world, "WardRoomService", functools.partial(WardRoomService, episodic_memory=memory))
    async with bf934_world.world(tmp_path) as w:
        w.loop.set_config(ProactiveCognitiveConfig(
            trust_reward_weight=0.0, trust_no_response_weight=0.0, trust_duty_bonus=0.0,
        ))
        posting = bf934_world.thinker(w, _OBSERVATIONS[0]).id
        silent: SimpleNamespace = bf934_world.thinker(w, "[NO_RESPONSE]")
        silent.id, silent.agent_type, silent.callsign = w.ids["security_officer"], "security_officer", "Worf"
        for observation in _OBSERVATIONS:
            await bf934_world.think(w, bf934_world.thinker(w, observation))
            await bf934_world.think(w, silent)
        posts = await memory.recent(10)
        assert [(post.outcomes[0]["intent"], post.outcomes[0]["success"], post.agent_ids) for post in posts] == (
            [("ward_room_post", True, [posting])] * 2
        )  # premise: each post left an episode that a dream reads as a success, and silence left none

        network = w.rt.trust_network
        await _dream(network, posts, boost=0.0, penalty=0.0)
        for agent in (posting, silent.id):
            network.record_outcome(agent, True, source="capability_request")

        assert (_pair(network, posting), _pair(network, silent.id)) == ((3.0, 2.0), (3.0, 2.0))


# -- the report ----------------------------------------------------------------------------------------


@functools.cache
def _report() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_ad1441_trust_sources_report", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _files(folder: Path) -> dict[str, bytes | None]:
    """Every path under ``folder`` with the bytes of its files, so a new file shows and so does a changed one.

    A ``-shm`` file is compared by its name only. It is SQLite's index of the WAL and holds no row; any reader may
    refresh it, and the report does not promise otherwise.
    """
    return {
        path.relative_to(folder).as_posix(): path.read_bytes() if path.is_file() and path.name[-4:] != "-shm" else None
        for path in folder.rglob("*")
    }


async def test_the_report_counts_each_agents_outcomes_by_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(
            AGENT, True, source="capability_request", episode_id="ep-private", verifier_id="peer-private",
        )
        for _ in range(2):
            network.record_outcome(AGENT, True, weight=0.1, source="proactive_think")
        network.record_outcome(AGENT, False, source="system_qa")
        network.create_with_prior(OTHER, 1.0, 30.0)
        network.record_outcome(OTHER, False, source="device")  # the hard floor refuses it
        network.record_outcome(OTHER, True, source="capability_request")
        await network.save()

        assert _report().main(["--data", str(tmp_path)]) == 0  # while the ship has the store open
    finally:
        await network.stop()

    out = capsys.readouterr().out
    assert [line.split() for line in out.splitlines() if line.startswith((AGENT, OTHER, "(all)"))] == [
        [AGENT, "capability_request", "1", "1.000", "0", "0.000", "0"],
        [AGENT, "proactive_think", "2", "0.125", "0", "0.000", "0"],
        [AGENT, "system_qa", "0", "0.000", "1", "1.000", "0"],
        [OTHER, "capability_request", "1", "1.000", "0", "0.000", "0"],
        [OTHER, "device", "0", "0.000", "0", "0.000", "1"],
        ["(all)", "capability_request", "2", "2.000", "0", "0.000", "0"],
        ["(all)", "device", "0", "0.000", "0", "0.000", "1"],
        ["(all)", "proactive_think", "2", "0.125", "0", "0.000", "0"],
        ["(all)", "system_qa", "0", "0.000", "1", "1.000", "0"],
    ]
    assert "private" not in out


@pytest.mark.parametrize("state", ["open", "stopped"])
async def test_the_report_changes_no_row_and_makes_no_new_file(tmp_path: Path, state: str) -> None:
    """The store and its WAL keep their bytes, and no path appears or goes, with the ship running or stopped."""
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="device")
        await network.save()
        if state == "stopped":
            await network.stop()
        before = _files(tmp_path)
        assert ("trust.db-wal" in before) is (state == "open")  # premise
        assert ("immutable=1" in _report().store_uri(tmp_path / "trust.db")) is (state == "stopped")

        assert _report().main(["--data", str(tmp_path)]) == 0

        assert _files(tmp_path) == before
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("state", "said"),
    [
        pytest.param("no_folder", "there is no trust.db in", id="no_folder"),
        pytest.param("no_store", "there is no trust.db in", id="no_store"),
        pytest.param("not_a_store", "could not be read", id="not_a_store"),
        pytest.param("half_copied", "trust.db-shm is not beside trust.db-wal", id="half_copied"),
        pytest.param("linked", "trust.db is a link", id="linked"),
    ],
)
async def test_a_store_that_cannot_be_read_is_named_and_nothing_is_made(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, state: str, said: str,
) -> None:
    data = tmp_path / "data"
    if state != "no_folder":
        data.mkdir()
    if state == "not_a_store":
        (data / "trust.db").write_bytes(b"x" * 4096)
    if state == "half_copied":
        live = tmp_path / "live"
        live.mkdir()
        network = await _started(live)
        try:
            for name in ("trust.db", "trust.db-wal"):
                (data / name).write_bytes((live / name).read_bytes())
        finally:
            await network.stop()
    if state == "linked":
        await (await _started(tmp_path)).stop()
        try:
            (data / "trust.db").symlink_to(tmp_path / "trust.db")
        except OSError:  # this host grants no link: a whole store in its place, and a link's answer to is_symlink
            (data / "trust.db").write_bytes((tmp_path / "trust.db").read_bytes())
            monkeypatch.setattr(Path, "is_symlink", lambda path: path.name == "trust.db")
    before = _files(tmp_path)

    assert _report().main(["--data", str(data)]) == 2

    assert said in capsys.readouterr().err
    assert _files(tmp_path) == before


async def test_a_store_without_a_history_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The store of a ship that has not started on a version with AD-1439."""
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as old:
        await old.execute("CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL, beta REAL, updated TEXT)")
        await old.commit()
    before = _files(tmp_path)

    assert _report().main(["--data", str(tmp_path)]) == 1

    assert "holds no trust history yet" in capsys.readouterr().out
    assert _files(tmp_path) == before


async def test_only_the_outcomes_of_the_period_are_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    network = await _started(tmp_path)
    network.record_outcome(AGENT, True, source="device")
    await network.stop()
    in_eight_days = time.time() + 8 * DAY

    empty: list[bool] = []
    for period in ([], ["--days", "9"]):  # without the argument: 7
        assert _report().main(["--data", str(tmp_path), *period], now=in_eight_days) == 0
        empty.append("no outcome in this period" in capsys.readouterr().out)

    assert empty == [True, False]


@pytest.mark.parametrize("days", [pytest.param("0", id="zero"), pytest.param("nan"), pytest.param("inf")])
def test_a_period_that_makes_no_sense_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], days: str,
) -> None:
    with pytest.raises(SystemExit) as refused:
        _report().main(["--data", str(tmp_path), "--days", days])

    assert refused.value.code == 2
    assert "argument --days" in capsys.readouterr().err


def test_the_help_names_the_vessels_folder_and_the_decoy(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as shown:
        _report().main(["--help"])

    assert shown.value.code == 0
    text = " ".join(capsys.readouterr().out.split())
    assert r"%LOCALAPPDATA%\ProbOS\data" in text and "decoy" in text
