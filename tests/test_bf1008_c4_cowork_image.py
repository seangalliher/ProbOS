"""Guards for the cowork image's CI build and smoke script (#1905 C4, BF-1008 residual finding F16).

What it guards:

- ``.github/workflows/cowork-image.yml``: its triggers, its read-only token (no secret, no expression in a ``run``),
  its single job's shape, the exact ``docker run`` that runs the smoke script offline through the image's own
  entrypoint, and the total line its last step requires;
- ``docker/cowork-base/smoke/cowork_smoke.py``: its registry of checks and probes (names, order, count), its
  standard-library-only module level, the pin reader ``read_pins`` and the runner ``run``, which prints one line per
  check, warning and probe and the total line last;
- the docs pointers: the Dockerfile, the README and ``requirements.txt`` name the smoke script, and the README gives
  its run line;
- the cohort's pins: each package in ``FIRST_PATCHED`` is pinned at or above the first release whose advisories
  GitHub reports as patched (#1905 F16);
- the image's system libraries: the Dockerfile's apt layer installs ``libharfbuzz-subset0``, without which WeasyPrint
  70.0 logs a WARNING and subsets fonts with fontTools (#1905 C4, R1);
- the browser path: the Dockerfile sets ``PLAYWRIGHT_BROWSERS_PATH`` once, to the smoke's ``BROWSERS_PATH``, before
  root installs Chromium, so the image's user finds the browser (#1905 F17).

Nothing here needs Docker. The smoke script is loaded by path and its runner is driven with planted checks; the
checks themselves run only inside the built image (the workflow, or the slow test in
``tests/test_ad815d_cowork_base.py``).

Run: ``d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c4_cowork_image.py -q -n 0``
"""

from __future__ import annotations

import ast
import importlib.util
import io
import re
import shlex
import sys
import warnings
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[1]
COWORK_DIR = REPO_ROOT / "docker" / "cowork-base"
SMOKE_PY = COWORK_DIR / "smoke" / "cowork_smoke.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "cowork-image.yml"
PATHS = ["docker/cowork-base/**", ".github/workflows/cowork-image.yml", "tests/test_ad815d_cowork_base.py"]
EXPECTED_CHECKS = (
    "pip_check", "pins_installed", "imports", "pillow_roundtrip", "docx_picture", "pptx_picture",
    "openpyxl_image", "pandas_excel", "weasyprint_pdf", "reportlab_image", "lxml_xpath", "bs4_lxml",
    "jinja2_render", "markdown_convert", "yaml_roundtrip", "requests_prepare", "httpx_request", "chromium_launch",
)
SMOKE_RUN = [
    "docker", "run", "--rm", "--pull", "never", "--network", "none",
    "-v", "$GITHUB_WORKSPACE/docker/cowork-base/smoke:/smoke:ro",
    "probos/cowork-base:ci", "python", "/smoke/cowork_smoke.py",
    "|", "tee", "$RUNNER_TEMP/cowork-smoke.log",
]
# The first patched version of the open alerts on docker/cowork-base/requirements.txt, read 2026-12-04 13:18Z
# (#1905 C4). Each pin slice adds its package; a pin below its floor reopens alerts.
FIRST_PATCHED = {
    "weasyprint": "70.0", "markdown": "3.8.1", "jinja2": "3.1.6", "requests": "2.33.0", "pillow": "13.0.0",
    "lxml": "6.1.0",
}
# WeasyPrint 70.0 logs a WARNING and subsets fonts with fontTools when this library is absent (#1905 C4, R1).
HARFBUZZ_SUBSET = "libharfbuzz-subset0"
APT_INSTALL = "RUN apt-get update && apt-get install -y --no-install-recommends \\"
APT_END = "&& rm -rf /var/lib/apt/lists/*"
# Root installs Playwright's Chromium at build time; the image's user (uid 1500) must find it at run time (#1905 F17).
BROWSERS_ENV = "ENV PLAYWRIGHT_BROWSERS_PATH="
CHROMIUM_INSTALL = "RUN python -m playwright install chromium"

Registry = tuple[tuple[str, Callable[[], None]], ...]


# -- loading --------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def smoke() -> ModuleType:
    """The smoke script, loaded once by path (never by name from sys.path) and not registered in sys.modules."""
    spec = importlib.util.spec_from_file_location("cowork_smoke_under_test", SMOKE_PY)
    assert spec is not None and spec.loader is not None, f"{SMOKE_PY} cannot be loaded as a module"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def workflow() -> dict[str, Any]:
    loaded = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict) and loaded, f"{WORKFLOW} did not load as a non-empty mapping"
    return loaded


def _steps(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    jobs = workflow["jobs"]
    assert set(jobs) == {"cowork-image"}, f"expected the one job cowork-image, found {sorted(jobs)}"
    steps = jobs["cowork-image"]["steps"]
    assert isinstance(steps, list) and steps, "the cowork-image job has no steps"
    return steps


def _step_named(workflow: dict[str, Any], name: str) -> dict[str, Any]:
    matches = [step for step in _steps(workflow) if step.get("name") == name]
    assert len(matches) == 1, f"expected exactly one step named {name!r}, found {len(matches)}"
    return matches[0]


# -- planted checks and probes for the runner -----------------------------------------------------------------------


def _ok() -> None:
    return None


def _fails() -> None:
    raise ValueError("first\nsecond")


def _warns() -> None:
    warnings.warn("careful", UserWarning)


def _probe_ok() -> None:
    return None


def _probe_bad() -> None:
    raise RuntimeError("no browser")


def _run(smoke: ModuleType, checks: Registry, probes: Registry) -> tuple[int, list[str]]:
    out = io.StringIO()
    code = smoke.run(checks, probes, out)
    return code, out.getvalue().splitlines()


# -- S: the smoke script's registry, reader and runner --------------------------------------------------------------


def test_the_smoke_declares_the_contracts_checks_and_no_probe(smoke: ModuleType) -> None:
    assert tuple(name for name, _ in smoke.CHECKS) == EXPECTED_CHECKS
    assert len(smoke.CHECKS) == 18
    assert all(callable(check) for _, check in smoke.CHECKS)
    assert smoke.PROBES == ()


def test_the_smoke_imports_only_the_standard_library_at_module_level() -> None:
    tree = ast.parse(SMOKE_PY.read_text(encoding="utf-8"), filename=str(SMOKE_PY))
    roots: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            roots += [alias.name.partition(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
            roots.append("." * node.level + (node.module or "").partition(".")[0])

    assert roots, "premise: the smoke script imports something at module level, so the scan has a subject"
    assert sorted({root for root in roots if root not in sys.stdlib_module_names}) == []


def test_the_smoke_reads_the_cohort_where_the_dockerfile_copies_it(smoke: ModuleType) -> None:
    dockerfile = (COWORK_DIR / "Dockerfile").read_text(encoding="utf-8")
    copies = [line.split() for line in dockerfile.splitlines() if line.startswith("COPY requirements.txt ")]

    assert len(copies) == 1, f"expected one COPY requirements.txt line in the Dockerfile, found {len(copies)}"
    [copy] = copies
    assert len(copy) == 3, f"expected 'COPY requirements.txt <destination>', found {copy}"
    assert copy[2] == smoke.REQUIREMENTS.as_posix()


def test_the_smoke_imports_one_module_per_pin(smoke: ModuleType) -> None:
    pins = smoke.read_pins((COWORK_DIR / "requirements.txt").read_text(encoding="utf-8"))

    assert len(smoke.IMPORTS) == len(pins) == 16, f"{len(smoke.IMPORTS)} imports for {len(pins)} pins"


@pytest.mark.parametrize(
    ("text", "pins"),
    [
        pytest.param(
            "Pillow==10.4.0\nlxml==5.3.0\n",
            {"Pillow": "10.4.0", "lxml": "5.3.0"},
            id="plain",
        ),
        pytest.param(
            "# c\n\nPillow==10.4.0\n   \n# d\nlxml==5.3.0\n",
            {"Pillow": "10.4.0", "lxml": "5.3.0"},
            id="comments-and-blanks",
        ),
        pytest.param(
            "Pillow==10.4.0  # Images\nlxml==5.3.0# parser\n",
            {"Pillow": "10.4.0", "lxml": "5.3.0"},
            id="inline-comment",
        ),
        pytest.param(
            "# c\r\n\r\nPillow==10.4.0  # Images\r\nlxml==5.3.0\r\n",
            {"Pillow": "10.4.0", "lxml": "5.3.0"},
            id="crlf",
        ),
    ],
)
def test_read_pins_accepts(smoke: ModuleType, text: str, pins: dict[str, str]) -> None:
    assert smoke.read_pins(text) == pins


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("Pillow>=10.4.0\n", None, id="range"),
        pytest.param("Pillow==\n", None, id="no-version"),
        pytest.param("Pillow==1.0\npillow==1.0\n", "pinned twice", id="duplicate"),
        pytest.param('lxml==5.3.0 ; python_version < "4"\n', None, id="marker"),
        pytest.param("-r other.txt\n", None, id="option"),
    ],
)
def test_read_pins_refuses(smoke: ModuleType, text: str, message: str | None) -> None:
    with pytest.raises(ValueError, match=message):
        smoke.read_pins(text)


def test_read_pins_agrees_with_packaging_on_the_cohort_file(smoke: ModuleType) -> None:
    text = (COWORK_DIR / "requirements.txt").read_text(encoding="utf-8")
    ours = {canonicalize_name(name): version for name, version in smoke.read_pins(text).items()}
    expected: dict[str, str] = {}
    for raw in text.splitlines():
        line = re.sub(r"(^|\s+)#.*$", "", raw).strip()  # pip's own comment rule
        if not line:
            continue
        requirement = Requirement(line)
        [specifier] = list(requirement.specifier)
        assert specifier.operator == "==", f"{line!r} is not an exact pin"
        expected[canonicalize_name(requirement.name)] = specifier.version

    assert expected, "premise: the cohort file holds pins, so there is something to compare"
    assert ours == expected


def test_run_reports_each_check_warning_probe_and_the_total(smoke: ModuleType) -> None:
    code, lines = _run(
        smoke,
        (("ok", _ok), ("fails", _fails), ("warns", _warns)),
        (("probe_ok", _probe_ok), ("probe_bad", _probe_bad)),
    )

    assert code == 1
    assert lines == [
        "cowork-smoke: PASS ok",
        "cowork-smoke: FAIL fails: ValueError: first | second",
        "cowork-smoke: PASS warns",
        "cowork-smoke: WARN warns: UserWarning: careful",
        "cowork-smoke: PROBE probe_ok: ok",
        "cowork-smoke: PROBE probe_bad: failed: RuntimeError: no browser",
        "cowork-smoke: 2/3 checks passed",
    ]


def test_run_exits_zero_only_when_every_check_passed(smoke: ModuleType) -> None:
    code, lines = _run(smoke, (("one", _ok), ("two", _ok), ("three", _ok)), ())

    assert code == 0
    assert lines[-1] == "cowork-smoke: 3/3 checks passed"


def test_a_probe_failure_changes_neither_the_count_nor_the_exit(smoke: ModuleType) -> None:
    code, lines = _run(smoke, (("one", _ok), ("two", _ok)), (("probe_bad", _probe_bad),))

    assert code == 0
    assert lines[-1] == "cowork-smoke: 2/2 checks passed"
    assert "cowork-smoke: PROBE probe_bad: failed: RuntimeError: no browser" in lines, "the probe must have run"


def test_run_refuses_an_empty_registry(smoke: ModuleType) -> None:
    out = io.StringIO()

    with pytest.raises(ValueError):
        smoke.run((), (), out)

    assert out.getvalue() == ""


# -- F: the pin floors ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("package", list(FIRST_PATCHED))
def test_the_cohort_is_at_or_above_the_first_patched_version(smoke: ModuleType, package: str) -> None:
    pins = {
        canonicalize_name(k): v
        for k, v in smoke.read_pins((COWORK_DIR / "requirements.txt").read_text(encoding="utf-8")).items()
    }

    assert package in pins, (
        f"expected {package} to be pinned in docker/cowork-base/requirements.txt, found only {sorted(pins)}"
    )
    assert Version(pins[package]) >= Version(FIRST_PATCHED[package]), (
        f"expected {package} at or above its first patched version {FIRST_PATCHED[package]}, "
        f"found {package}=={pins[package]}"
    )


# -- H: the image's system libraries --------------------------------------------------------------------------------


def test_the_image_installs_harfbuzz_subset_for_weasyprint() -> None:
    lines = [line.strip() for line in (COWORK_DIR / "Dockerfile").read_text(encoding="utf-8").splitlines()]
    start = lines.index(APT_INSTALL)
    end = lines.index(APT_END)
    holders = [i for i, line in enumerate(lines) if HARFBUZZ_SUBSET in line.split()]

    assert len(holders) == 1, (
        f"expected {HARFBUZZ_SUBSET} named on exactly one Dockerfile line (WeasyPrint 70.0 logs a WARNING without it), "
        f"found it on {len(holders)} lines"
    )
    assert start < holders[0] < end, (
        f"expected {HARFBUZZ_SUBSET} inside the apt-get install layer, lines {start + 1} to {end + 1} "
        f"(WeasyPrint 70.0 logs a WARNING without it), found it on line {holders[0] + 1}"
    )
    assert not lines[holders[0]].startswith("#"), (
        f"expected {HARFBUZZ_SUBSET} on an install line (WeasyPrint 70.0 logs a WARNING without it), "
        f"found it on a comment line: {lines[holders[0]]!r}"
    )


def test_the_image_sets_the_browser_path_before_installing_chromium(smoke: ModuleType) -> None:
    lines = [line.strip() for line in (COWORK_DIR / "Dockerfile").read_text(encoding="utf-8").splitlines()]
    installs = [i for i, line in enumerate(lines) if line.split("&&")[0].strip() == CHROMIUM_INSTALL]
    setters = [i for i, line in enumerate(lines) if "PLAYWRIGHT_BROWSERS_PATH" in line and not line.startswith("#")]
    expected = BROWSERS_ENV + smoke.BROWSERS_PATH.as_posix()

    assert len(installs) == 1, f"expected one {CHROMIUM_INSTALL!r} line in the Dockerfile, found {len(installs)}"
    assert len(setters) == 1, (
        "expected PLAYWRIGHT_BROWSERS_PATH on exactly one non-comment Dockerfile line, so root installs "
        f"Chromium where the image's user looks for it (#1905 F17), found it on {len(setters)} lines"
    )
    assert lines[setters[0]] == expected, (
        f"expected {expected!r}, the path the smoke's chromium_launch check requires, found {lines[setters[0]]!r}"
    )
    assert setters[0] < installs[0], (
        f"expected the browser path set before Chromium is installed (line {installs[0] + 1}), found it on line "
        f"{setters[0] + 1}: root would install the browser under its own cache (#1905 F17)"
    )


# -- W: the workflow ------------------------------------------------------------------------------------------------


def test_cowork_image_triggers(workflow: dict[str, Any]) -> None:
    triggers = workflow.get("on", workflow.get(True))  # PyYAML reads the key `on` as True (YAML 1.1)

    assert isinstance(triggers, dict), f"the workflow has no readable `on` mapping: {triggers!r}"
    assert set(triggers) == {"pull_request", "push", "workflow_dispatch"}
    assert triggers["workflow_dispatch"] is None
    assert triggers["pull_request"] == {"branches": ["main"], "paths": PATHS}
    assert triggers["push"] == {"branches": ["main", "scratch/cowork-image/**"], "paths": PATHS}


def test_cowork_image_token_is_read_only_and_names_no_secret(workflow: dict[str, Any]) -> None:
    jobs = workflow["jobs"]
    text = WORKFLOW.read_text(encoding="utf-8")

    assert workflow["permissions"] == {"contents": "read"}
    assert jobs, "premise: the workflow has jobs, so the per-job scan has a subject"
    assert [name for name, job in jobs.items() if "permissions" in job] == [], "a job widened its own token"
    named = [token for token in ("secrets.", "pull_request_target", "workflow_run", "GITHUB_TOKEN") if token in text]
    assert named == [], f"the workflow text names {named}"


def test_no_run_step_interpolates_an_expression(workflow: dict[str, Any]) -> None:
    runs = [step["run"] for step in _steps(workflow) if "run" in step]

    assert runs, "premise: the job has run steps, so the scan has a subject"
    assert [run for run in runs if "${{" in run] == []


def test_cowork_image_job_shape(workflow: dict[str, Any]) -> None:
    jobs = workflow["jobs"]
    assert set(jobs) == {"cowork-image"}, f"expected the one job cowork-image, found {sorted(jobs)}"
    job = jobs["cowork-image"]
    steps = job["steps"]

    assert job["runs-on"] == "ubuntu-latest"
    assert job["timeout-minutes"] == 30
    assert steps[0] == {"uses": "actions/checkout@v7", "with": {"persist-credentials": False}}
    assert [step for step in steps[1:] if "uses" in step] == [], "only the checkout step may use an action"
    assert [step.get("name") for step in steps[1:]] == [
        "Build the image",
        "Record the installed distributions",
        "Run the smoke script in the image, offline",
        "Require every check to have passed",
    ]
    build, record = steps[1], steps[2]
    assert build["run"] == "docker build --pull --progress=plain -t probos/cowork-base:ci docker/cowork-base"
    assert build["timeout-minutes"] == 20
    assert record["run"] == (
        "docker run --rm --pull never --network none probos/cowork-base:ci python -m pip freeze --all"
    )
    assert record["timeout-minutes"] == 2


def test_cowork_image_runs_the_smoke_offline_through_the_image_entrypoint(workflow: dict[str, Any]) -> None:
    step = _step_named(workflow, "Run the smoke script in the image, offline")

    assert step["shell"] == "bash"
    assert step["timeout-minutes"] == 5
    assert shlex.split(step["run"]) == SMOKE_RUN


def test_cowork_image_requires_the_contracts_total_line(workflow: dict[str, Any], smoke: ModuleType) -> None:
    step = _steps(workflow)[-1]
    count = len(smoke.CHECKS)
    # What the runner prints last when every registered check passes: the line the workflow must be waiting for.
    _, printed = _run(smoke, tuple((name, _ok) for name, _ in smoke.CHECKS), ())

    assert step["shell"] == "bash"
    assert count == len(EXPECTED_CHECKS)
    assert printed[-1] == f"cowork-smoke: {count}/{count} checks passed"
    required = [line.strip() for line in step["run"].splitlines() if line.strip().startswith("test ")]
    assert required == [f'test "$last" = "{printed[-1]}"'], f"the last step's test lines: {required}"


# -- D: the docs pointers -------------------------------------------------------------------------------------------


def test_the_readme_dockerfile_and_requirements_point_to_the_smoke() -> None:
    names = ("Dockerfile", "README.md", "requirements.txt")
    texts = {name: (COWORK_DIR / name).read_text(encoding="utf-8") for name in names}

    assert [name for name, text in texts.items() if "smoke/cowork_smoke.py" not in text] == []
    run_line = 'docker run --rm --network none -v "$PWD/docker/cowork-base/smoke:/smoke:ro" \\'
    assert run_line in texts["README.md"].splitlines()
