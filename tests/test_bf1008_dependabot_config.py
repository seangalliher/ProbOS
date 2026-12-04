"""BF-1008 (#1881): the Dependabot configuration.

``.github/dependabot.yml`` turns version updates off and gives each lockfile directory one grouped pull
request for its minor and patch security fixes; a fix that needs a major version matches no group and
arrives as its own pull request. Its aiohttp ignore rule exists exactly while ``pyproject.toml`` caps
aiohttp, and its chromadb rule exactly while ``uv.lock`` holds a chromadb inside the advisories that have no
patched release (#1905 C4). GitHub parses the configuration only after the merge, where no check of ours sees
an error, so these checks run first.

Run: d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1008_dependabot_config.py -q -n 0
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPENDABOT_YML = REPO_ROOT / ".github" / "dependabot.yml"
PYPROJECT = REPO_ROOT / "pyproject.toml"
UV_LOCK = REPO_ROOT / "uv.lock"

# (package-ecosystem, directory) -> the lockfile that entry watches.
EXPECTED_ENTRIES = {
    ("uv", "/"): "uv.lock",
    ("npm", "/ui"): "ui/package-lock.json",
    ("npm", "/desktop"): "desktop/package-lock.json",
    # #1905 F3 and F15: the requirement files outside uv.lock (the cowork image's cohort, the docs site).
    ("pip", "/docker/cowork-base"): "docker/cowork-base/requirements.txt",
    ("pip", "/docs"): "docs/requirements.txt",
}
# The documented schedule.interval values, less "cron", which needs a cronjob key this file does not allow.
INTERVALS = frozenset({"daily", "weekly", "monthly", "quarterly", "semiannually", "yearly"})
# A group identifier starts and ends with a letter and holds letters, pipes, underscores or hyphens.
GROUP_ID = re.compile(r"^[A-Za-z](?:[A-Za-z|_-]*[A-Za-z])?$")
SECURITY_GROUP = {"applies-to": "security-updates", "patterns": ["*"], "update-types": ["minor", "patch"]}
TOP_KEYS = frozenset({"version", "updates"})
ENTRY_KEYS = frozenset(
    {"package-ecosystem", "directory", "schedule", "open-pull-requests-limit", "groups", "ignore"}
)
SCHEDULE_KEYS = frozenset({"interval"})
GROUP_KEYS = frozenset({"applies-to", "patterns", "update-types"})
IGNORE_KEYS = frozenset({"dependency-name", "versions"})

_AIOHTTP = re.compile(r"^\s*aiohttp(?![\w.-])\s*(?:\[[^\]]*\])?\s*(?P<spec>[^;#]*)", re.IGNORECASE)
_UPPER_BOUND = re.compile(r"^<(?P<version>\d+(?:\.\d+)*)$")

# #1905 C4 (F16): chromadb's four open alerts (DECISIONS.md, BF-1008 batch A, D6) have no patched release and every
# range ends at 1.5.9, so a grouped pull request that proposes 1.5.9 clears nothing (#1920, #1943, #2049). The rule
# exists exactly while the locked chromadb is at or below 1.5.9; past it, the rule must go.
CHROMADB_LAST_AFFECTED = "1.5.9"
CHROMADB_RULE = {"dependency-name": "chromadb", "versions": [f"<={CHROMADB_LAST_AFFECTED}"]}


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _config() -> dict[str, Any]:
    config = _load_yaml(DEPENDABOT_YML)
    assert isinstance(config, dict), f"{DEPENDABOT_YML} is not a mapping"
    return config


def _where(entry: dict[str, Any]) -> tuple[Any, Any]:
    return entry.get("package-ecosystem"), entry.get("directory")


def _entry(config: dict[str, Any], ecosystem: str, directory: str) -> dict[str, Any]:
    found = [entry for entry in config["updates"] if _where(entry) == (ecosystem, directory)]
    assert len(found) == 1, found
    return found[0]


def _unknown(where: str, mapping: dict[Any, Any], allowed: frozenset[str]) -> list[str]:
    return [f"{where}: {key}" for key in sorted(map(str, set(mapping) - allowed))]


def key_problems(config: Any) -> list[str]:
    """Keys outside the allow-lists, and a few shapes, as ``where: what``.

    The shapes are a file, entry, group or ignore rule that is not a mapping, ``updates`` that is not a list,
    and an ``ignore`` that is empty or not a list. A missing or non-mapping ``schedule`` or ``groups`` is not
    reported here; the shape tests reject those.
    """
    if not isinstance(config, dict):
        return ["the file is not a mapping"]
    problems = _unknown("top level", config, TOP_KEYS)
    updates = config.get("updates")
    if not isinstance(updates, list):
        return [*problems, "updates is not a list"]
    for index, entry in enumerate(updates):
        where = f"updates[{index}]"
        if not isinstance(entry, dict):
            problems.append(f"{where} is not a mapping")
            continue
        problems += _unknown(where, entry, ENTRY_KEYS)
        schedule = entry.get("schedule")
        if isinstance(schedule, dict):
            problems += _unknown(f"{where}.schedule", schedule, SCHEDULE_KEYS)
        groups = entry.get("groups")
        if isinstance(groups, dict):
            for name, group in groups.items():
                if isinstance(group, dict):
                    problems += _unknown(f"{where}.groups.{name}", group, GROUP_KEYS)
                else:
                    problems.append(f"{where}.groups.{name} is not a mapping")
        if "ignore" in entry:
            rules = entry["ignore"]
            if not isinstance(rules, list) or not rules:
                problems.append(f"{where}.ignore is empty or not a list")
                continue
            for position, rule in enumerate(rules):
                if isinstance(rule, dict):
                    problems += _unknown(f"{where}.ignore[{position}]", rule, IGNORE_KEYS)
                else:
                    problems.append(f"{where}.ignore[{position}] is not a mapping")
    return problems


def _version_key(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def aiohttp_cap(requirements: list[str]) -> str | None:
    """The version that ``requirements`` keep aiohttp below (``"3.13"`` for ``aiohttp>=3.9,<3.13``), or None.

    Only ``<V`` is a cap the ignore rule mirrors. ``<=``, ``==``, ``===`` and ``~=`` cap a version too, so they
    raise rather than pass unmirrored.
    """
    caps: list[str] = []
    for requirement in requirements:
        match = _AIOHTTP.match(requirement)
        if match is None:
            continue
        for clause in match.group("spec").replace(" ", "").split(","):
            if not clause or clause.startswith((">", "!=")):
                continue
            bound = _UPPER_BOUND.match(clause)
            if bound is None:
                raise ValueError(f"write the aiohttp cap as <V so the ignore rule can mirror it: {requirement!r}")
            caps.append(bound.group("version"))
    return min(caps, key=_version_key) if caps else None


def aiohttp_ignore_problem(requirements: list[str], uv_entry: dict[str, Any]) -> str | None:
    """None when the uv entry ignores aiohttp from the cap up (or not at all without a cap); otherwise why not."""
    cap = aiohttp_cap(requirements)
    rules = [
        rule for rule in uv_entry.get("ignore") or []
        if isinstance(rule, dict) and rule.get("dependency-name") == "aiohttp"
    ]
    if cap is None:
        return f"aiohttp is not capped, but the uv entry still ignores it: {rules}" if rules else None
    expected = [{"dependency-name": "aiohttp", "versions": [f">={cap}"]}]
    if rules != expected:
        return f"pyproject.toml caps aiohttp below {cap}, so the uv entry must carry exactly {expected}; found {rules}"
    return None


def locked_version(lock_text: str, name: str) -> str | None:
    """The version ``uv.lock`` resolves for ``name``, or None; two entries (a fork by marker) raise."""
    found = [
        package.get("version")
        for package in tomllib.loads(lock_text).get("package", [])
        if package.get("name") == name
    ]
    if len(found) > 1:
        raise ValueError(f"uv.lock resolves {name} more than once: {found}")
    return found[0] if found else None


def chromadb_ignore_problem(locked: str | None, uv_entry: dict[str, Any]) -> str | None:
    """None when the uv entry ignores chromadb up to 1.5.9 exactly while the lock is inside that range."""
    rules = [
        rule for rule in uv_entry.get("ignore") or []
        if isinstance(rule, dict) and rule.get("dependency-name") == "chromadb"
    ]
    if locked is None or Version(locked) > Version(CHROMADB_LAST_AFFECTED):
        return f"uv.lock holds chromadb {locked}, past {CHROMADB_LAST_AFFECTED}: remove {rules}" if rules else None
    if rules != [CHROMADB_RULE]:
        return f"uv.lock holds chromadb {locked}, so the uv entry must carry exactly {[CHROMADB_RULE]}; found {rules}"
    return None


def project_requirements(pyproject: dict[str, Any]) -> list[str]:
    """Every requirement string: the core dependencies, every extra and every dependency group."""
    project = pyproject.get("project", {})
    found = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        found.extend(extra)
    for group in pyproject.get("dependency-groups", {}).values():
        found.extend(item for item in group if isinstance(item, str))
    return found


def _valid_config() -> dict[str, Any]:
    return {
        "version": 2,
        "updates": [
            {
                "package-ecosystem": "uv",
                "directory": "/",
                "schedule": {"interval": "weekly"},
                "open-pull-requests-limit": 0,
                "groups": {"uv-security": dict(SECURITY_GROUP)},
                "ignore": [{"dependency-name": "aiohttp", "versions": [">=3.13"]}],
            }
        ],
    }


def _plant(path: tuple[str | int, ...], key: str) -> dict[str, Any]:
    config = _valid_config()
    target: Any = config
    for step in path:
        target = target[step]
    target[key] = "x"
    return config


# -- 1-4: the file's shape ------------------------------------------------------------------------------


def test_the_file_is_version_2_with_only_updates() -> None:
    config = _config()

    assert set(config) == TOP_KEYS
    assert type(config["version"]) is int and config["version"] == 2


def test_it_watches_exactly_the_declared_lockfile_directories() -> None:
    pairs = [_where(entry) for entry in _config()["updates"]]

    assert len(pairs) == len(set(pairs)) == len(EXPECTED_ENTRIES), pairs
    assert set(pairs) == set(EXPECTED_ENTRIES)
    missing = [lockfile for lockfile in EXPECTED_ENTRIES.values() if not (REPO_ROOT / lockfile).is_file()]
    assert not missing, f"an entry watches a directory without its lockfile: {missing}"


def test_version_updates_are_off_on_a_documented_schedule_with_no_target_branch() -> None:
    for entry in _config()["updates"]:
        limit = entry.get("open-pull-requests-limit")
        assert type(limit) is int and limit == 0, (_where(entry), limit)  # YAML false would equal 0
        assert entry.get("schedule") in [{"interval": interval} for interval in INTERVALS], _where(entry)
        assert "target-branch" not in entry, _where(entry)  # with one, groups and ignores skip security updates


def test_each_directory_has_one_security_group_for_minor_and_patch() -> None:
    names: list[str] = []
    for entry in _config()["updates"]:
        groups = entry.get("groups")
        assert isinstance(groups, dict) and len(groups) == 1, (_where(entry), groups)
        [(name, group)] = groups.items()
        assert isinstance(name, str) and GROUP_ID.match(name), (_where(entry), name)
        assert group == SECURITY_GROUP, (_where(entry), group)
        names.append(name)
    assert len(names) == len(set(names)), names


# -- 5: the key allow-list ------------------------------------------------------------------------------


def test_every_key_in_the_file_is_on_the_allow_list() -> None:
    assert key_problems(_config()) == []


def test_a_valid_configuration_has_no_key_problem() -> None:
    assert key_problems(_valid_config()) == []


@pytest.mark.parametrize(
    ("path", "key", "expected"),
    [
        pytest.param((), "registries", "top level: registries", id="top-level"),
        pytest.param(("updates", 0), "target-branch", "updates[0]: target-branch", id="target-branch"),
        pytest.param(("updates", 0), "allow", "updates[0]: allow", id="allow"),
        pytest.param(("updates", 0, "schedule"), "day", "updates[0].schedule: day", id="schedule-day"),
        pytest.param(
            ("updates", 0, "groups", "uv-security"), "applies_to",
            "updates[0].groups.uv-security: applies_to", id="applies_to",
        ),
        pytest.param(
            ("updates", 0, "groups", "uv-security"), "update_types",
            "updates[0].groups.uv-security: update_types", id="update_types",
        ),
        pytest.param(
            ("updates", 0, "ignore", 0), "update-types", "updates[0].ignore[0]: update-types", id="ignore-key",
        ),
    ],
)
def test_the_allow_list_reports_a_misspelt_or_unused_key(
    path: tuple[str | int, ...], key: str, expected: str
) -> None:
    assert key_problems(_plant(path, key)) == [expected]


def test_the_allow_list_reports_an_empty_ignore_list() -> None:
    config = _valid_config()
    config["updates"][0]["ignore"] = []

    assert key_problems(config) == ["updates[0].ignore is empty or not a list"]


# -- 6: the aiohttp cap and its ignore rule move together -----------------------------------------------


def test_the_repository_aiohttp_cap_and_ignore_rule_agree() -> None:
    config = _config()
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    uv_entry = _entry(config, "uv", "/")

    assert aiohttp_ignore_problem(project_requirements(pyproject), uv_entry) is None
    # Each ignore rule is a decision with its own guard here: aiohttp's above, chromadb's in
    # test_the_locked_chromadb_and_its_ignore_rule_agree (#1905 C4). A third rule needs its own.
    names = [rule.get("dependency-name") for rule in uv_entry.get("ignore") or []]
    assert len(names) == len(set(names)) and set(names) <= {"aiohttp", "chromadb"}, names
    # #1905 C3: checked per entry, not as a fixed-length list, so a new lockfile directory needs no edit here;
    # test_it_watches_exactly_the_declared_lockfile_directories holds the count.
    assert not any("ignore" in entry for entry in config["updates"] if entry is not uv_entry)


_CAPPED = ["discord.py>=2.0", "aiohttp>=3.9,<3.13"]
_FLOORED = ["discord.py>=2.0", "aiohttp>=3.14.4"]
_RULE = {"dependency-name": "aiohttp", "versions": [">=3.13"]}


@pytest.mark.parametrize(
    ("requirements", "ignore", "fails"),
    [
        pytest.param(_CAPPED, [_RULE], False, id="capped-with-the-rule"),
        pytest.param(_FLOORED, None, False, id="floored-without-a-rule"),
        pytest.param(["aiohttp[speedups] < 3.13"], [_RULE], False, id="capped-with-extras-and-spaces"),
        pytest.param(["aiohttp-retry<3.13"], None, False, id="another-package-is-not-aiohttp"),
        pytest.param(_CAPPED, None, True, id="capped-without-a-rule"),
        pytest.param(_CAPPED, [], True, id="capped-with-an-empty-list"),
        pytest.param(
            _CAPPED, [{"dependency-name": "aiohttp", "versions": [">=3.14"]}], True, id="capped-with-another-range"
        ),
        pytest.param(_FLOORED, [_RULE], True, id="stale-rule"),
    ],
)
def test_the_aiohttp_checker(requirements: list[str], ignore: list[dict[str, Any]] | None, fails: bool) -> None:
    uv_entry: dict[str, Any] = {"package-ecosystem": "uv", "directory": "/"}
    if ignore is not None:
        uv_entry["ignore"] = ignore

    assert (aiohttp_ignore_problem(requirements, uv_entry) is not None) is fails


@pytest.mark.parametrize("requirement", ["aiohttp<=3.12.15", "aiohttp==3.12.15", "aiohttp~=3.12"])
def test_an_aiohttp_cap_in_another_form_is_refused(requirement: str) -> None:
    with pytest.raises(ValueError, match="write the aiohttp cap as <V"):
        aiohttp_cap([requirement])


# -- 7: the chromadb rule and the lock move together (#1905 C4) ----------------------------------------------


def test_the_locked_chromadb_and_its_ignore_rule_agree() -> None:
    locked = locked_version(UV_LOCK.read_text(encoding="utf-8"), "chromadb")

    assert locked is not None, "premise: uv.lock holds chromadb"
    assert chromadb_ignore_problem(locked, _entry(_config(), "uv", "/")) is None


@pytest.mark.parametrize(
    ("locked", "ignore", "fails"),
    [
        pytest.param("1.5.8", [CHROMADB_RULE], False, id="affected-with-the-rule"),
        pytest.param("1.5.9", [CHROMADB_RULE], False, id="last-affected-with-the-rule"),
        pytest.param("1.5.10", None, False, id="past-without-a-rule"),
        pytest.param(None, None, False, id="absent-without-a-rule"),
        pytest.param("1.5.8", None, True, id="affected-without-a-rule"),
        pytest.param(
            "1.5.8", [{"dependency-name": "chromadb", "versions": ["<1.5.9"]}], True, id="affected-with-another-range"
        ),
        pytest.param("1.5.10", [CHROMADB_RULE], True, id="stale-rule"),
        pytest.param(None, [CHROMADB_RULE], True, id="absent-with-a-rule"),
    ],
)
def test_the_chromadb_checker(locked: str | None, ignore: list[dict[str, Any]] | None, fails: bool) -> None:
    uv_entry: dict[str, Any] = {"package-ecosystem": "uv", "directory": "/"}
    if ignore is not None:
        uv_entry["ignore"] = ignore

    assert (chromadb_ignore_problem(locked, uv_entry) is not None) is fails
