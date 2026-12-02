"""AD-1378 (#1935) S2 L4a: the ``lessons`` config is off by default, names crew roles, bounds its times
and keeps its recordings in one safe directory.

Real ``LessonsConfig`` and ``SystemConfig``, built and parsed as the loader does; neither configuration model is mocked
(the one API test stands in a runtime for the app, as ``test_ad741_config_api.py`` does). A refusal
is checked by the rule that made it (the error type, or its message where one type covers two rules), so a
value refused for the wrong reason does not pass.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

from probos.api import create_app
from probos.config import LessonsConfig, SystemConfig, load_config
from probos.settings.section_registry import is_secret_field_id

_CANONICAL_UUID = "123e4567-e89b-12d3-a456-426614174000"
_UNDASHED_UUID = _CANONICAL_UUID.replace("-", "")


def _refused(**fields: Any) -> list[dict[str, Any]]:
    """The validation errors of a ``LessonsConfig`` that must be refused."""
    with pytest.raises(ValidationError) as caught:
        LessonsConfig(**fields)
    return caught.value.errors()


def _rules(**fields: Any) -> list[tuple[str, str]]:
    """The (field, error type) of every rule that refused the values."""
    return [(str(error["loc"][0]), error["type"]) for error in _refused(**fields)]


def _message(**fields: Any) -> str:
    return " | ".join(error["msg"] for error in _refused(**fields))


def _assert_allowlist_refused(allowlist: list[str], expected: str) -> None:
    errors = _refused(crew_allowlist=allowlist)
    assert [(error["loc"], error["type"]) for error in errors] == [(("crew_allowlist",), "value_error")], allowlist
    assert expected in errors[0]["msg"]


def test_c1_the_lessons_config_is_off_and_empty_by_default() -> None:
    cfg = LessonsConfig()
    assert cfg.enabled is False
    assert cfg.crew_allowlist == []
    assert cfg.recordings_dir == "lesson-recordings"
    assert (cfg.idle_minutes, cfg.max_minutes, cfg.tts_wait_seconds) == (20, 90, 20.0)

    assert SystemConfig().lessons == cfg
    assert SystemConfig().lessons.enabled is False


@pytest.mark.parametrize(
    ("field", "low", "high", "below", "above"),
    [
        ("idle_minutes", 5, 120, 4, 121),
        ("max_minutes", 10, 240, 9, 241),
        ("tts_wait_seconds", 0.0, 60.0, math.nextafter(0.0, -math.inf), math.nextafter(60.0, math.inf)),
    ],
)
def test_c2_each_time_is_held_to_its_range(field: str, low: float, high: float, below: float, above: float) -> None:
    assert getattr(LessonsConfig(**{field: low}), field) == low
    assert getattr(LessonsConfig(**{field: high}), field) == high
    assert _rules(**{field: below}) == [(field, "greater_than_equal")]
    assert _rules(**{field: above}) == [(field, "less_than_equal")]


@pytest.mark.parametrize("field", ["idle_minutes", "max_minutes", "tts_wait_seconds"])
def test_c3_a_bool_a_nan_and_an_infinity_are_not_numbers(field: str) -> None:
    for value in (True, False):
        assert _rules(**{field: value}) == [(field, "value_error")]
        assert "a bool is not a number" in _message(**{field: value})
    for value in (math.nan, math.inf, -math.inf):
        assert _rules(**{field: value}) == [(field, "finite_number")]


def _assert_recordings_dir_refused(name: str) -> None:
    assert _rules(recordings_dir=name) == [("recordings_dir", "value_error")], repr(name)
    assert "is not one lowercase directory name starting with 'lesson-'" in _message(recordings_dir=name), repr(name)


def test_c4_recordings_dir_is_one_lowercase_name() -> None:
    for name in ("lesson-recordings", "lesson-x", "lesson-violin_2", "lesson-2026", "lesson-0", "lesson-a-b_c"):
        assert LessonsConfig(recordings_dir=name).recordings_dir == name

    refused = (
        "", "   ", "a/b", "a\\b", "lesson-a/b", "lesson-a\\b", "lesson-/", "./lesson-x", "../lesson-x", "..", ".",
        "/lesson-recordings", "/var/lessons", "C:\\lessons", "\\\\server\\share\\lessons", "c:", "c:lessons",
        "lesson-x\x00y", "Lessons", "lesson-Recordings", "LESSON-RECORDINGS", " lesson-x", "lesson-x ", "lesson-x\n",
        "lesson-a b", "lesson--x", "lesson-_x", "lesson-é",
    )
    for name in refused:
        _assert_recordings_dir_refused(name)


def test_recordings_dir_requires_lesson_prefix() -> None:
    names = (
        "recordings", "checkpoints", "semantic", "ship-records", "scout_reports", "procedures", "skill-nature",
        "lesson-", "lessons", "lesson_recordings", "xlesson-x", "piano-lessons",
    )
    for name in names:
        _assert_recordings_dir_refused(name)


def test_no_reset_target_is_in_the_lesson_namespace() -> None:
    from probos import __main__ as probos_main

    targets = {
        name
        for tier in probos_main.RESET_TIERS.values()
        for name in (*tier.get("dirs", []), *tier.get("files", []))
    }
    targets.add(probos_main._NATURE_DIR)
    targets.update({"skill-nature"})  # the L6b nature directory, not in the reset code yet
    assert {"checkpoints", "semantic", "ship-records", "scout_reports", "procedures", "events.db", "skills.db"} <= targets  # the premise: dirs and files are enumerated

    for name in sorted(targets):
        assert not name.casefold().startswith("lesson-"), name  # Windows names a directory without regard to case
        _assert_recordings_dir_refused(name)


def test_c5_a_uuid_shaped_recordings_dir_is_refused_so_a_reset_cannot_take_it() -> None:
    for name in (_CANONICAL_UUID, _UNDASHED_UUID):
        _assert_recordings_dir_refused(name)  # no UUID starts with 'lesson-'


def test_recordings_dir_length_boundary() -> None:
    accepted = "lesson-" + "a" * 57
    assert len(accepted) == 64
    assert LessonsConfig(recordings_dir=accepted).recordings_dir == accepted
    refused = "lesson-" + "a" * 58
    assert len(refused) == 65
    _assert_recordings_dir_refused(refused)


def test_recordings_dir_refuses_dot() -> None:
    for name in ("lesson-recordings.v2", "lesson-x.", "lesson-.x", "lesson-x.."):
        _assert_recordings_dir_refused(name)


def test_c6_the_allowlist_takes_role_names_once_each_and_names_lessons_in_its_refusals() -> None:
    assert LessonsConfig(crew_allowlist=["counselor", "ensign"]).crew_allowlist == ["counselor", "ensign"]
    assert LessonsConfig(crew_allowlist=["x" * 64]).crew_allowlist == ["x" * 64]

    for entry in ("Counselor", "", "x" * 65, "counselor officer", "1counselor", "counselor-2"):
        _assert_allowlist_refused([entry], f"lessons.crew_allowlist: {entry!r} is not a role name (an agent_type)")
    for entry in ("secretary", "token_keeper", "password_clerk", "api_key_officer", "private_key_holder"):
        assert is_secret_field_id(entry)  # the premise: the config API hides these names
        _assert_allowlist_refused([entry], f"lessons.crew_allowlist: {entry!r} contains secret")
    _assert_allowlist_refused(["counselor", "ensign", "counselor"], "lessons.crew_allowlist: 'counselor' is listed more than once")


def test_c7_the_loader_reads_the_section_and_refuses_what_the_model_refuses(tmp_path: Path) -> None:
    path = tmp_path / "system.yaml"
    path.write_text(
        "lessons:\n  enabled: true\n  crew_allowlist: [counselor]\n  recordings_dir: lesson-piano\n"
        "  idle_minutes: 30\n  max_minutes: 120\n  tts_wait_seconds: 15\n",
        encoding="utf-8",
    )
    cfg = load_config(path).lessons
    assert (cfg.enabled, cfg.crew_allowlist, cfg.recordings_dir) == (True, ["counselor"], "lesson-piano")
    assert (cfg.idle_minutes, cfg.max_minutes, cfg.tts_wait_seconds) == (30, 120, 15.0)

    for line, field in (
        ("tts_wait_seconds: true", "tts_wait_seconds"),
        (f"recordings_dir: {_CANONICAL_UUID}", "recordings_dir"),
        ("idle_minutes: 4", "idle_minutes"),
    ):
        path.write_text(f"lessons:\n  {line}\n", encoding="utf-8")
        with pytest.raises(ValidationError) as caught:
            load_config(path)
        assert [error["loc"] for error in caught.value.errors()] == [("lessons", field)], line


def test_a_reset_tier_directory_is_refused_by_the_loader_and_the_config_api(tmp_path: Path) -> None:
    path = tmp_path / "system.yaml"
    path.write_text("lessons:\n  recordings_dir: checkpoints\n", encoding="utf-8")
    with pytest.raises(ValidationError) as caught:
        load_config(path)
    assert [error["loc"] for error in caught.value.errors()] == [("lessons", "recordings_dir")]

    config_path = tmp_path / "api-system.yaml"
    config_path.write_text(yaml.safe_dump({}), encoding="utf-8")
    runtime = MagicMock()
    runtime.config = SystemConfig()
    runtime.config_path = str(config_path)
    runtime._start_time = 0.0
    (tmp_path / "data").mkdir()
    runtime._data_dir = tmp_path / "data"
    client = TestClient(create_app(runtime))
    csrf = client.get("/api/config").json()["csrf_token"]

    refused = client.post(
        "/api/config", json={"patch": {"lessons": {"recordings_dir": "checkpoints"}}}, headers={"X-Probos-CSRF": csrf}
    )
    assert refused.status_code == 422, refused.text
    assert any(error["loc"][:2] == ["lessons", "recordings_dir"] for error in refused.json()["errors"])
    assert yaml.safe_load(config_path.read_text(encoding="utf-8")) == {}  # nothing written

    csrf = client.get("/api/config").json()["csrf_token"]  # the token is spent by the refused post
    accepted = client.post(
        "/api/config", json={"patch": {"lessons": {"recordings_dir": "lesson-alt"}}}, headers={"X-Probos-CSRF": csrf}
    )  # the premise: this section is patchable, so the refusal above is the validator's
    assert accepted.status_code == 200, accepted.text
    assert yaml.safe_load(config_path.read_text(encoding="utf-8"))["lessons"]["recordings_dir"] == "lesson-alt"
