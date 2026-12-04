"""AD-815d: cowork-base image smoke test.

File-layout + entrypoint-content checks always run. The build/smoke
pair that actually exercises Docker is skipped when docker is missing,
and on GitHub Actions, where .github/workflows/cowork-image.yml builds
the image and runs the same smoke script (#1905 F16); COWORK_SMOKE=1
forces it anywhere.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path

import pytest

_DOCKER = shutil.which("docker")
_REPO_ROOT = Path(__file__).resolve().parents[1]
_DOCKERFILE_DIR = _REPO_ROOT / "docker" / "cowork-base"


def _docker_available() -> bool:
    if _DOCKER is None:
        return False
    try:
        subprocess.run(
            [_DOCKER, "info"], capture_output=True, timeout=5, check=True
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return False
    return True


def _docker_smoke_skipped(environ: Mapping[str, str], docker_available: bool) -> bool:
    """#1905 F16: skip where Docker is missing, and on GitHub Actions, where cowork-image.yml builds the image (a
    shard's 180 s per-test limit is shorter than a build); COWORK_SMOKE=1 forces the run anywhere."""
    if environ.get("COWORK_SMOKE") == "1":
        return False
    return not docker_available or environ.get("GITHUB_ACTIONS") == "true"


_NEED_DOCKER = pytest.mark.skipif(
    _docker_smoke_skipped(os.environ, _docker_available()),
    reason="docker not available, or on GitHub Actions (cowork-image.yml builds the image); COWORK_SMOKE=1 forces it",
)


@pytest.mark.parametrize(
    ("environ", "docker_available", "skipped"),
    [
        pytest.param({}, True, False, id="docker"),
        pytest.param({}, False, True, id="no-docker"),
        pytest.param({"GITHUB_ACTIONS": "true"}, True, True, id="github-actions"),
        pytest.param({"GITHUB_ACTIONS": "true", "COWORK_SMOKE": "1"}, True, False, id="forced-on-github-actions"),
        pytest.param({"COWORK_SMOKE": "1"}, False, False, id="forced-without-docker"),
    ],
)
def test_the_docker_smoke_runs_only_where_it_should(
    environ: dict[str, str], docker_available: bool, skipped: bool
) -> None:
    assert _docker_smoke_skipped(environ, docker_available) is skipped


def test_dockerfile_layout_present():
    assert (_DOCKERFILE_DIR / "Dockerfile").exists()
    assert (_DOCKERFILE_DIR / "cowork-entrypoint.sh").exists()
    assert (_DOCKERFILE_DIR / "README.md").exists()


def test_dockerfile_uses_non_root_probos_user():
    text = (_DOCKERFILE_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "useradd" in text and "probos" in text
    assert "USER probos" in text


def test_dockerfile_installs_office_stack():
    # #1905 F3 moved the pins from the Dockerfile into requirements.txt, which the Dockerfile installs, so the
    # cohort is read where it now lives; tests/test_bf1008_c3_pinned_installs.py checks the install line.
    text = (_DOCKERFILE_DIR / "requirements.txt").read_text(encoding="utf-8")
    for pkg in ("python-docx", "openpyxl", "python-pptx", "weasyprint", "playwright"):
        assert pkg in text, f"missing pinned dep: {pkg}"


def test_entrypoint_handles_requirements_and_extras():
    text = (_DOCKERFILE_DIR / "cowork-entrypoint.sh").read_text(encoding="utf-8")
    assert "requirements.txt" in text
    assert "PROBOS_PIP_EXTRAS" in text
    assert "AD-815e: installed extras" in text


def test_entrypoint_uses_no_deps_install():
    text = (_DOCKERFILE_DIR / "cowork-entrypoint.sh").read_text(encoding="utf-8")
    assert "--no-deps" in text


_PASSED = re.compile(r"cowork-smoke: ([1-9][0-9]*)/\1 checks passed")


@_NEED_DOCKER
@pytest.mark.slow
@pytest.mark.timeout(1260)  # the build's 900 s and the smoke's 300 s below, not the suite's 180 s per test
def test_cowork_base_builds_and_passes_its_smoke():
    # #1905 F16: the smoke is smoke/cowork_smoke.py, run as .github/workflows/cowork-image.yml runs it: offline,
    # through the image's entrypoint, with only the script's directory mounted read-only. Its last line is the total.
    build = subprocess.run(
        [_DOCKER, "build", "-t", "probos/cowork-base:test", str(_DOCKERFILE_DIR)],
        capture_output=True,
        text=True,
        timeout=900,
    )
    assert build.returncode == 0, f"docker build failed:\n{build.stderr}"
    run = subprocess.run(
        [
            _DOCKER, "run", "--rm", "--network", "none",
            "-v", f"{_DOCKERFILE_DIR / 'smoke'}:/smoke:ro",
            "probos/cowork-base:test", "python", "/smoke/cowork_smoke.py",
        ],
        capture_output=True,
        text=True,
        timeout=300,
    )
    lines = run.stdout.splitlines()
    assert run.returncode == 0 and lines and _PASSED.fullmatch(lines[-1]), (
        f"smoke failed:\n{run.stdout}\n{run.stderr}"
    )
