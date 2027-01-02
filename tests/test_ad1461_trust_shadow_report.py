"""AD-1461 (#2345 slice 1): the report on trust under other rules and after a recalibration.

Real: the identity registry and the trust network, over temporary stores, and the script, which is loaded inside the
cases, so a tree without it fails those cases only. In one session the outcomes of a member follow each other at once:
AD-558 counts the second of a run at 0.75, the third at 0.5 and each later one at 0.25, but at 0.5 or more while the
record is below 20 in total (the cold start). A record of 33 and 6 is a Commander (0.8462).
"""

from __future__ import annotations

import contextlib
import functools
import importlib.util
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from probos.consensus.trust import TrustNetwork
from probos.identity import AgentIdentityRegistry
from tests.test_ad1441_s1_dream_credit_off_and_counted import _files

_SCRIPT = Path(__file__).absolute().parents[1] / "scripts" / "trust_shadow_report.py"
THINK, DREAM, CHECKED = "proactive_think", "dream_consolidation", "capability_request"


@functools.cache
def _report() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_ad1461_trust_shadow_report", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


async def _old_ship(folder: Path, scores: dict[str, tuple[float, float] | None]) -> None:
    """The stores of a ship that has not started since AD-1439. ``None``: a crew member without a trust record."""
    registry = AgentIdentityRegistry(data_dir=folder)
    try:
        await registry.start(instance_id="ship-a", vessel_name="Ship-A", version="1")
        for name in scores:
            await registry.issue_birth_certificate(
                agent_type="crew", callsign=name, instance_id="ship-a", vessel_name="Ship-A", department="science",
                post_id=f"post-{name}", baseline_version="v1", slot_id=f"slot-{name}",
            )
    finally:
        await registry.stop()
    with contextlib.closing(sqlite3.connect(folder / "trust.db")) as store:
        store.execute(
            "CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL NOT NULL, beta REAL NOT NULL, "
            "updated TEXT NOT NULL)",
        )
        store.executemany(
            "INSERT INTO trust_scores VALUES (?, ?, ?, '')",
            [(f"slot-{name}", *pair) for name, pair in scores.items() if pair is not None],
        )
        store.commit()


async def _session(folder: Path, *outcomes: tuple[str, str, bool]) -> TrustNetwork:
    """The trust network started on the store, after these (callsign, source, success) outcomes. The caller stops it."""
    network = TrustNetwork(db_path=str(folder / "trust.db"))
    await network.start()
    for name, source, success in outcomes:
        network.record_outcome(f"slot-{name}", success, source=source)
    return network


def _rows(out: str, name: str) -> list[list[str]]:
    """The cells of each row of ``name``: table 1, table 2, and one row for each source in table 3."""
    return [line.split() for line in out.splitlines() if line.startswith(f"{name} ")]


async def test_each_member_now_and_without_the_named_credits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0), "Nog": None, "Troi": (33.0, 6.0), "Worf": (8.0, 2.0)})
    with contextlib.closing(sqlite3.connect(tmp_path / "identity.db")) as identity:  # Worf came from another ship
        identity.execute(
            "INSERT INTO foreign_birth_certificates SELECT *, 'did:probos:peer', 1.0 FROM birth_certificates "
            "WHERE callsign = 'Worf'",
        )
        identity.execute("DELETE FROM birth_certificates WHERE callsign = 'Worf'")
        identity.commit()
    network = await _session(
        tmp_path, ("Bones", THINK, True), ("Bones", THINK, True), ("Bones", CHECKED, True),
        *[("Troi", THINK, True)] * 4, ("device", THINK, True),
    )
    await network.stop()

    assert _report().main(["--data", str(tmp_path)]) == 0

    out = capsys.readouterr().out
    bones, troi, worf = (_rows(out, name) for name in ("Bones", "Troi", "Worf"))
    assert [row[0][1:-1] for row in (bones, troi, worf)] == [
        ["0.8545", "senior_officer", "0.8481", "0.8466", "0.8500", "commander", "possible", "94.5%", "baseline"],
        ["0.8554", "senior_officer", "0.8462", "0.8462", "0.8462", "commander", "certain", "93.9%", "baseline"],
        ["0.8000", "commander", "0.8000", "0.8000", "0.8000", "commander", "-", "100.0%", "baseline"],
    ]
    assert [row[1:] for row in bones[2:]] == [
        [CHECKED, "1", "0.500", "0", "0.000", "0", "-"], [THINK, "2", "1.750", "0", "0.000", "0", "credits"],
    ]
    assert [row[1:] for row in troi[2:]] == [[THINK, "4", "2.500", "0", "0.000", "0", "credits"]]
    assert worf[2:] == []
    assert f"Nothing to leave out by: {DREAM}." in out and "No trust record: Nog." in out
    assert "(an estimate)" in out and "device" not in out


@pytest.mark.parametrize(
    ("start", "outcomes", "penalties_too", "estimate", "replay", "span"),
    [
        pytest.param(
            (33.0, 6.0), "T+ T+ C+", False, 33.5 / 39.5, 34 / 40, (33.125 / 39.125, 34 / 40), id="a_run_gets_shorter",
        ),
        pytest.param(
            (33.0, 6.0), "C- T+ C-", False, 33 / 41, 33 / 40.75, (33 / 41, 33 / 39.25), id="two_failures_become_a_run",
        ),
        pytest.param(
            (33.0, 6.0), "C+ T- C+", True, 35 / 41, 34.75 / 40.75, (33.25 / 39.25, 35 / 41),
            id="two_credits_become_a_run",
        ),
        pytest.param((2.0, 37.0), "T- C-", True, 2 / 39, 2 / 40, (2 / 40, 2 / 39), id="a_refused_failure_counts"),
        pytest.param(
            (1.0, 190.0), "C+ T- C+", True, 3 / 193, 2.75 / 192.75, (1.25 / 191.25, 3 / 193),
            id="a_refused_failure_had_parted_a_run",
        ),
        pytest.param((2.0, 38.0), "T+ C-", False, 2 / 41, 2 / 40, (2 / 41, 2 / 40), id="a_failure_is_refused"),
    ],
)
async def test_the_range_holds_a_replay_that_the_estimate_misses(
    tmp_path: Path, start: tuple[float, float], outcomes: str, penalties_too: bool, estimate: float, replay: float,
    span: tuple[float, float],
) -> None:
    """The replay is the real network over the same outcomes without those of the think. 2 of 40 is the hard floor."""
    steps = [({"T": THINK, "C": CHECKED}[step[0]], step[1] == "+") for step in outcomes.split()]
    await _old_ship(tmp_path, {"Bones": start})
    await (await _session(tmp_path, *(("Bones", *step) for step in steps))).stop()
    replayed = TrustNetwork()
    replayed.create_with_prior("slot-Bones", *start)
    for source, success in steps:
        if source != THINK:
            replayed.record_outcome("slot-Bones", success, source=source)

    (bones,), _ = _report().read_members(tmp_path)
    found = _report().without(bones, (THINK,), penalties_too)

    assert (found.score, replayed.get_score("slot-Bones")) == pytest.approx((estimate, replay))
    assert (found.low, found.high) == pytest.approx(span)
    assert found.low <= replayed.get_score("slot-Bones") <= found.high


@pytest.mark.parametrize(
    ("named", "least", "another"),
    [
        pytest.param((CHECKED,), "0.4615", "possible", id="it_stays"),
        pytest.param((CHECKED, DREAM), "0.5455", "certain", id="it_is_left_out"),
    ],
)
async def test_another_rank_is_not_certain_while_a_refused_failure_could_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], named: tuple[str, ...], least: str, another: str,
) -> None:
    """Many denials bring Bones to the hard floor, so the failure of the dream is refused. Without them it counts."""
    await _old_ship(tmp_path, {"Bones": (3.0, 2.5)})
    await (await _session(tmp_path, *[("Bones", CHECKED, False)] * 200, ("Bones", DREAM, False))).stop()

    arguments = [word for source in named for word in ("--without", source)]
    assert _report().main(["--data", str(tmp_path), "--penalties-too", *arguments]) == 0

    rows = _rows(capsys.readouterr().out, "Bones")
    assert [row[1:] for row in rows[2:]] == [
        [CHECKED, "0", "0.000", "187", "54.500", "13", "both"],
        [DREAM, "0", "0.000", "0", "0.000", "1", "both" if DREAM in named else "-"],
    ]
    assert rows[0][1:8] == ["0.0500", "ensign", "0.5455", least, "0.5455", "lieutenant", another]


async def test_a_share_is_rounded_down_and_a_small_credit_can_carry_a_rank(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": (50.994, 9.006), "Kes": (250.0, 50.0), "Nog": (8.0, 2.0)})
    network = await _session(tmp_path)
    for name in ("Bones", "Kes"):
        network.record_outcome(f"slot-{name}", True, weight=0.1, source=THINK)
    await network.stop()

    assert _report().main(["--data", str(tmp_path)]) == 0

    out = capsys.readouterr().out
    assert [_rows(out, name)[0][1:9] for name in ("Bones", "Kes", "Nog")] == [
        ["0.8501", "senior_officer", "0.8499", "0.8499", "0.8499", "commander", "certain", "99.8%"],
        ["0.8334", "commander", "0.8333", "0.8333", "0.8333", "commander", "-", "99.9%"],
        ["0.8000", "commander", "0.8000", "0.8000", "0.8000", "commander", "-", "100.0%"],
    ]
    assert "No outcome to split yet" not in out


async def test_rounding_at_a_threshold_matters_for_the_rank_now_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Without what is left out Kes and Nog are at 0.85, an edge of the rank each has now, so rounding could decide.
    Worf is at 0.7, and no side of that is his rank now. Nothing is left out for Troi, who is at 0.85.
    """
    await _old_ship(tmp_path, {"Kes": (34.0, 6.0), "Nog": (34.0, 6.0), "Troi": (34.0, 6.0), "Worf": (7.0, 3.0)})
    network = await _session(tmp_path, ("Kes", THINK, False), ("Nog", THINK, True))
    network.record_outcome("slot-Worf", True, weight=30.0, source=THINK)
    await network.stop()

    assert _report().main(["--data", str(tmp_path), "--penalties-too"]) == 0

    out = capsys.readouterr().out
    assert [_rows(out, name)[0][1:8] for name in ("Kes", "Nog", "Troi", "Worf")] == [
        ["0.8293", "commander", "0.8500", "0.8500", "0.8500", "senior_officer", "possible"],
        ["0.8537", "senior_officer", "0.8500", "0.8500", "0.8500", "senior_officer", "possible"],
        ["0.8500", "senior_officer", "0.8500", "0.8500", "0.8500", "senior_officer", "-"],
        ["0.9250", "senior_officer", "0.7000", "0.7000", "0.7000", "commander", "certain"],
    ]


@pytest.mark.parametrize(
    ("start", "stays", "most"),
    [
        pytest.param((8.0, 8.0), (), "0.5000", id="all_is_left_out"),
        pytest.param((8.0, 7.0), (("Bones", CHECKED, False),), "0.5289", id="a_failure_stays"),
    ],
)
async def test_the_split_begins_at_the_stored_pair_to_the_last_bit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], start: tuple[float, float],
    stays: tuple[tuple[str, str, bool], ...], most: str,
) -> None:
    """Two dream credits of 0.1, each of a session of its own. Without them Bones is exactly 0.5, a Lieutenant."""
    await _old_ship(tmp_path, {"Bones": start})
    for _ in range(2):
        network = await _session(tmp_path)
        network.record_outcome("slot-Bones", True, weight=0.1, source=DREAM)
        await network.stop()
    await (await _session(tmp_path, *stays)).stop()
    replayed = TrustNetwork()
    replayed.create_with_prior("slot-Bones", *start)
    for _, source, success in stays:
        replayed.record_outcome("slot-Bones", success, source=source)

    (bones,), _ = _report().read_members(tmp_path)
    found = _report().without(bones, (DREAM,), False)
    assert _report().main(["--data", str(tmp_path)]) == 0

    assert bones.record.alpha - (0.1 + 0.1) < 8.0  # premise: taking the credits off again loses the last bit
    assert bones.start == start
    assert found.score == replayed.get_score("slot-Bones") == 0.5
    assert found.low <= 0.5 <= found.high
    assert _rows(capsys.readouterr().out, "Bones")[0][1:8] == [
        "0.5062", "lieutenant", "0.5000", "0.5000", most, "lieutenant", "possible",
    ]


async def test_every_printed_name_is_one_member(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Callsigns that differ by an accent only, that look like an escape or like a name with its slot, that two members
    share, that are blank, or that hold what the report puts between names. Sources are printed the same way.
    """
    callsigns = {
        "a": "Zo\u00e9", "b": "Zo\u00eb", "c": "Zo\\xeb", "d": "Bones", "e": "Bones", "f": " ", "g": "Two\nlines",
        "h": "Bones/slot-d", "i": "Jo\u00e9/\n, Kes", "j": "Nog", "k": "Nog, Kes",
    }
    await _old_ship(tmp_path, {slot: None if slot in "jk" else (33.0, 6.0) for slot in callsigns})
    with contextlib.closing(sqlite3.connect(tmp_path / "identity.db")) as identity:
        identity.executemany(
            "UPDATE birth_certificates SET callsign = ? WHERE callsign = ?",
            [(callsign, slot) for slot, callsign in callsigns.items()],
        )
        identity.commit()
    await (await _session(tmp_path, ("a", "x, y", True))).stop()

    assert _report().main(["--data", str(tmp_path), "--without", "x, y", "--without", "z, x"]) == 0

    out = capsys.readouterr().out
    shown = [
        r"Zo\xe9", r"Zo\xeb", r"Zo\\xeb", "Bones/slot-d", "Bones/slot-e", "/slot-f", r"Two\nlines",
        r"Bones\x2fslot-d", r"Jo\xe9\x2f\n\x2c Kes",
    ]
    rows = {name: len(_rows(out, name)) for name in shown}
    assert rows == dict.fromkeys(shown, 2) | {shown[0]: 3}  # in table 1 and in table 2, and the one outcome in table 3
    assert r"No trust record: Nog, Nog\x2c Kes." in out
    assert r"without the credits of x\x2c y, z\x2c x (an estimate)" in out
    assert r"Nothing to leave out by: z\x2c x." in out


async def test_a_lighter_record_keeps_its_score_and_reacts_sooner(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """On a store without a history: table 2 needs none. 176 and 2 is the heaviest record that #2345 names."""
    await _old_ship(tmp_path, {"Bones": (176.0, 2.0), "Kes": (1.0, 3.0), "Nog": (34.0, 6.0), "Troi": (10.0, 4.0)})

    assert _report().main(["--data", str(tmp_path)]) == 0
    at_20 = capsys.readouterr().out
    assert _report().main(["--data", str(tmp_path), "--limit", "50"]) == 0
    at_50 = capsys.readouterr().out

    assert _rows(at_20, "Bones")[0][1:] == [
        "0.9888", "senior_officer", "0.9888", "0.9888", "0.9888", "senior_officer", "-", "100.0%", "none", "-",
    ]
    assert "No outcome to split yet" in at_20
    assert [_rows(at_20, name)[1][1:] for name in ("Bones", "Kes", "Nog", "Troi")] == [
        ["178.0", "20.0", "0.0079", "0.0230", "30", "4", "111", "8", "-"],
        ["4.0", "4.0", "0.1936", "0.1936", "-", "-", "-", "-", "untouched"],
        ["40.0", "20.0", "0.0558", "0.0779", "1", "1", "1", "1", "edge"],
        ["14.0", "14.0", "0.1166", "0.1166", "1", "1", "1", "1", "untouched"],
    ]
    bones = _rows(at_50, "Bones")[1]
    assert (bones[2], bones[6], bones[8]) == ("50.0", "9", "27")


@pytest.mark.parametrize("limit", [4.5, 20.0, 50.0])
def test_a_recalibration_keeps_the_score_and_leaves_a_light_record(limit: float) -> None:
    for alpha, beta in ((176.0, 2.0), (68.7, 2.0), (22.4, 2.0), (2.5, 61.0), (3.0, 1.5), (0.4, 0.6)):
        then = _report().recalibrated(alpha, beta, limit)
        assert sum(then) == pytest.approx(min(alpha + beta, limit))
        assert then[0] / sum(then) == pytest.approx(alpha / (alpha + beta), rel=1e-12)
        if alpha + beta <= limit:
            assert then == (alpha, beta)


@pytest.mark.parametrize("state", ["open", "stopped"])
async def test_the_report_changes_no_score_and_no_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], state: str,
) -> None:
    """Acceptance line 1 of #2345. In the data folder both stores keep their bytes, and no path appears or goes. The
    bytes of a -shm file are not compared: SQLite may refresh it for any reader.
    """
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    registry = AgentIdentityRegistry(data_dir=tmp_path)
    await registry.start()
    network = await _session(tmp_path, ("Bones", THINK, True))
    try:
        await network.save()
        if state == "stopped":
            await network.stop()
            await registry.stop()
        before, scores = _files(tmp_path), network.raw_scores()
        assert ("trust.db-wal" in before) is (state == "open")  # premise

        assert _report().main(["--data", str(tmp_path)]) == 0

        assert (_files(tmp_path), network.raw_scores()) == (before, scores)
        assert _rows(capsys.readouterr().out, "Bones")[0][9] == "baseline"  # the newest rows were read
    finally:
        await network.stop()
        await registry.stop()


@pytest.mark.parametrize(
    ("state", "said"),
    [
        pytest.param("no_trust", "there is no trust.db in", id="no_trust"),
        pytest.param("no_identity", "there is no identity.db in", id="no_identity"),
        pytest.param("not_a_store", "could not be read", id="not_a_store"),
        pytest.param("no_table", "no such table: trust_scores", id="no_table"),
        pytest.param("half_copied", "trust.db-shm is not beside trust.db-wal", id="half_copied"),
    ],
)
async def test_a_store_that_cannot_be_read_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], state: str, said: str,
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    if state == "no_trust":
        (tmp_path / "trust.db").unlink()
    elif state == "no_identity":
        (tmp_path / "identity.db").unlink()
    elif state == "not_a_store":
        (tmp_path / "identity.db").write_bytes(b"x" * 4096)
    elif state == "no_table":
        (tmp_path / "trust.db").write_bytes(b"")
    else:
        (tmp_path / "trust.db-wal").write_bytes(b"")
    before = _files(tmp_path)

    assert _report().main(["--data", str(tmp_path)]) == 2

    assert said in capsys.readouterr().err
    assert _files(tmp_path) == before


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param("UPDATE trust_scores SET alpha = 0, beta = 0", id="zero"),
        pytest.param("UPDATE trust_scores SET alpha = 9e999", id="infinite"),
        pytest.param("UPDATE trust_scores SET alpha = 'x'", id="text"),
        pytest.param("UPDATE trust_history SET weight = NULL WHERE kind = 'outcome'", id="an_outcome_without_a_weight"),
    ],
)
async def test_a_stored_value_that_is_no_number_to_count_with_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], damage: str,
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True))).stop()
    with contextlib.closing(sqlite3.connect(tmp_path / "trust.db")) as store:
        store.execute(damage)
        store.commit()

    assert _report().main(["--data", str(tmp_path)]) == 2

    shown = capsys.readouterr()
    assert "could not be read" in shown.err and "slot-Bones" in shown.err and shown.out == ""


@pytest.mark.parametrize(
    ("damage", "score"),
    [
        pytest.param("UPDATE trust_scores SET alpha = alpha + 1", "0.8537", id="another_score"),
        pytest.param("UPDATE trust_history SET alpha_after = 'x' WHERE kind = 'baseline'", "0.8500", id="no_start"),
    ],
)
async def test_rows_that_do_not_lead_to_the_score_split_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], damage: str, score: str,
) -> None:
    """The first is as after a session of an older version, which writes scores and no history."""
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True))).stop()
    with contextlib.closing(sqlite3.connect(tmp_path / "trust.db")) as store:
        store.execute(damage)
        store.commit()

    assert _report().main(["--data", str(tmp_path)]) == 0

    rows = _rows(capsys.readouterr().out, "Bones")
    assert len(rows) == 2
    assert rows[0][1:] == [
        score, "senior_officer", score, score, score, "senior_officer", "-", "100.0%", "unmatched", "-",
    ]


async def test_only_what_follows_the_last_other_change_is_split(tmp_path: Path) -> None:
    """A start put the Knowledge Store's copy over the score, so the credit before it is no part of the record."""
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True))).stop()
    network = await _session(tmp_path)
    network.restore_record("slot-Bones", 40.0, 6.0)
    network.record_outcome("slot-Bones", True, source=CHECKED)
    await network.stop()

    (bones,), _ = _report().read_members(tmp_path)

    assert (bones.begin, [s.source for s in bones.outcomes]) == ("restored", [CHECKED])
    assert bones.opaque == pytest.approx(46 / 47)
    assert _report().without(bones, (THINK,), False).score == bones.record.score == pytest.approx(41 / 47)


async def test_a_new_record_has_no_opaque_part_and_a_refused_failure_counts_nothing(tmp_path: Path) -> None:
    await _old_ship(tmp_path, {"Bones": None, "Kes": (1.0, 30.0)})
    network = await _session(tmp_path, ("Bones", CHECKED, True), ("Kes", CHECKED, False))
    assert network.get_score("slot-Kes") == 1 / 31  # premise: under the hard floor, so the failure was refused
    await network.stop()

    (bones, kes), _ = _report().read_members(tmp_path)

    assert (bones.begin, bones.opaque, bones.record.score) == ("created", 0.0, 0.6)
    assert (kes.begin, kes.opaque) == ("baseline", 1.0)
    assert [(s.penalties, s.beta, s.refused, s.refused_weight) for s in kes.outcomes] == [(0, 0.0, 1, 1.0)]


async def test_a_created_record_without_an_outcome_is_its_prior_and_has_no_opaque_part(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": None})
    network = await _session(tmp_path)
    network.create_with_prior("slot-Bones", 3.0, 1.5)
    await network.stop()

    assert _report().main(["--data", str(tmp_path)]) == 0

    out = capsys.readouterr().out
    first, _second = _rows(out, "Bones")  # no row in table 3
    assert first[1:10] == [
        "0.6667", "lieutenant", "0.6667", "0.6667", "0.6667", "lieutenant", "-", "0.0%", "created",
    ]
    assert "A record split from created has 0.0%" in out and "No outcome to split yet" in out


@pytest.mark.parametrize("limit", [pytest.param("4", id="the_prior"), pytest.param("nan"), pytest.param("inf")])
def test_a_limit_that_makes_no_sense_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], limit: str,
) -> None:
    with pytest.raises(SystemExit) as refused:
        _report().main(["--data", str(tmp_path), "--limit", limit])

    assert refused.value.code == 2
    assert "argument --limit" in capsys.readouterr().err


async def test_the_captain_names_the_sources_and_can_leave_out_their_penalties(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True), ("Bones", DREAM, False), ("Bones", CHECKED, True))).stop()

    shown = []
    for more in (["--penalties-too"], []):
        assert _report().main(["--data", str(tmp_path), "--without", DREAM, *more]) == 0
        shown.append(_rows(capsys.readouterr().out, "Bones"))

    assert [rows[0][1:9] for rows in shown] == [
        ["0.8333", "commander", "0.8537", "0.8471", "0.8537", "senior_officer", "possible", "92.8%"],
        ["0.8333", "commander", "0.8333", "0.8333", "0.8333", "commander", "-", "92.8%"],  # it gave no credit
    ]
    assert [[(row[1], row[-1]) for row in rows[2:]] for rows in shown] == [
        [(CHECKED, "-"), (DREAM, "both"), (THINK, "-")], [(CHECKED, "-"), (DREAM, "credits"), (THINK, "-")],
    ]


async def test_a_rank_that_rounding_would_move_is_marked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nog is exactly 0.85. The scaling is replaced by one that loses a little, whatever this host's rounding does."""
    await _old_ship(tmp_path, {"Nog": (34.0, 6.0)})
    monkeypatch.setattr(_report(), "recalibrated", lambda _alpha, _beta, _limit: (16.999, 3.001))

    assert _report().main(["--data", str(tmp_path)]) == 0

    assert _rows(capsys.readouterr().out, "Nog")[1][-1] == "edge,MOVES"


async def test_the_command_runs_as_the_captain_runs_it(tmp_path: Path) -> None:
    """Another process, no PYTHONPATH, its output into a pipe, and letters that the pipe may not be able to carry."""
    data = tmp_path / "\u0113"
    data.mkdir()
    await _old_ship(data, {"Zo\u0113": (33.0, 6.0)})

    done = subprocess.run(
        [sys.executable, "-P", str(_SCRIPT), "--data", str(data)], cwd=tmp_path, capture_output=True, text=True,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"}, check=False,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.isascii() and r"\u0113; times are UTC" in done.stdout
    assert len(_rows(done.stdout, r"Zo\u0113")) == 2


def test_the_help_names_the_vessels_folder_and_the_decoy(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as shown:
        _report().main(["--help"])

    assert shown.value.code == 0
    text = " ".join(capsys.readouterr().out.split())
    assert r"%LOCALAPPDATA%\ProbOS\data" in text and "decoy" in text
