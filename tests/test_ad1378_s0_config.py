"""AD-1378 (#1935) S0 M4a: the ``music`` config is off by default, names crew roles and bounds a phrase.

Real ``MusicConfig`` and ``SystemConfig``, built and parsed as the loader does; nothing is mocked.
"""

from __future__ import annotations

import pytest

from probos.config import MusicConfig, SystemConfig


def test_c1_the_music_config_is_off_and_empty_by_default() -> None:
    cfg = MusicConfig()
    assert cfg.enabled is False
    assert cfg.crew_allowlist == []
    assert cfg.python_path == "tools/musichost/venv/Scripts/python"
    assert cfg.host_config_path == "tools/musichost/host.json"
    assert cfg.max_phrase_seconds == 45.0

    first, second = MusicConfig(), MusicConfig()
    first.crew_allowlist.append("counselor")
    assert second.crew_allowlist == []

    assert SystemConfig().music == cfg
    assert SystemConfig().music.enabled is False
    parsed = SystemConfig.model_validate({"music": {"enabled": True, "crew_allowlist": ["counselor"]}})
    assert parsed.music.enabled is True
    assert parsed.music.crew_allowlist == ["counselor"]


def test_c2_an_allowlist_entry_that_is_not_a_role_name_is_refused() -> None:
    for entry in ("Counselor", "", "x" * 65, "counselor officer", "1counselor", "counselor-2"):
        with pytest.raises(ValueError, match=r"music\.crew_allowlist: .* is not a role name"):
            MusicConfig(crew_allowlist=[entry])

    assert MusicConfig(crew_allowlist=["counselor", "ensign"]).crew_allowlist == ["counselor", "ensign"]
    assert MusicConfig(crew_allowlist=["x" * 64]).crew_allowlist == ["x" * 64]


def test_c3_an_allowlist_entry_the_config_api_treats_as_a_secret_name_is_refused() -> None:
    from probos.settings.section_registry import is_secret_field_id

    for entry in ("secretary", "token_keeper", "password_clerk", "api_key_officer", "private_key_holder"):
        assert is_secret_field_id(entry)
        with pytest.raises(ValueError, match=rf"music\.crew_allowlist: '{entry}' contains secret"):
            MusicConfig(crew_allowlist=[entry])


def test_c4_an_allowlist_entry_listed_twice_is_refused() -> None:
    with pytest.raises(ValueError, match=r"music\.crew_allowlist: 'counselor' is listed more than once"):
        MusicConfig(crew_allowlist=["counselor", "ensign", "counselor"])


def test_c5_a_blank_path_is_refused() -> None:
    for name in ("python_path", "host_config_path"):
        for value in ("", "   "):
            with pytest.raises(ValueError, match=rf"{name}[\s\S]*non-blank"):
                MusicConfig(**{name: value})


def test_c6_a_path_holding_a_nul_character_is_refused() -> None:
    for name in ("python_path", "host_config_path"):
        with pytest.raises(ValueError, match=rf"{name}[\s\S]*NUL"):
            MusicConfig(**{name: "tools/musichost/a\x00b"})


def test_c7_a_phrase_limit_above_the_ceiling_the_render_margin_covers_is_refused() -> None:
    for value in (120.5, 121, 1e9):
        with pytest.raises(ValueError, match="max_phrase_seconds"):
            MusicConfig(max_phrase_seconds=value)

    assert MusicConfig(max_phrase_seconds=120).max_phrase_seconds == 120.0


def test_c8_a_zero_negative_or_non_finite_phrase_limit_is_refused() -> None:
    for value in (0, 0.0, -1, -0.5, float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="max_phrase_seconds"):
            MusicConfig(max_phrase_seconds=value)

    assert MusicConfig(max_phrase_seconds=0.5).max_phrase_seconds == 0.5
