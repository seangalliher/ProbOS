"""#1905 C3 (BF-1008 F3, F14, F15): installs outside uv.lock are exact pins in files Dependabot reads, and the
licence register names the models the vessel loads.

- F15: ``.github/workflows/docs.yml`` holds a write token, so its only install is ``pip install
  --require-hashes`` over ``docs/requirements.txt``, compiled with hashes from ``docs/requirements.in``.
- F3: the cowork image's Python cohort is in ``docker/cowork-base/requirements.txt`` as exact pins; the
  Dockerfile copies and installs that file and names no package version itself.
- F14: ``THIRD_PARTY_LICENSES.md`` has an entry for each model the vessel loads by name (Chroma's fallback
  model included), each with exactly one ``- Disposition:`` line, which records the Captain's decision (#1905
  comment 7353462274) and no longer says "pending".

``requirement_problems`` reads requirement-file text and returns one label per breach; each planted REJECT
case is refused by exactly one rule. It defends good-faith edits, not a hostile file.

Run: d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1008_c3_pinned_installs.py -q -n 0
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_YML = REPO_ROOT / ".github" / "workflows" / "docs.yml"
DOCS_IN = REPO_ROOT / "docs" / "requirements.in"
DOCS_TXT = REPO_ROOT / "docs" / "requirements.txt"
COWORK_DIR = REPO_ROOT / "docker" / "cowork-base"
REGISTER = REPO_ROOT / "THIRD_PARTY_LICENSES.md"
EMBEDDINGS_PY = REPO_ROOT / "src" / "probos" / "knowledge" / "embeddings.py"
IDENTITY_PY = REPO_ROOT / "src" / "probos" / "perception" / "identity.py"

DOCS_INSTALL = "pip install --require-hashes -r docs/requirements.txt"
DOCS_DEPLOY = "mkdocs gh-deploy --force"
COWORK_COPY = "COPY requirements.txt /opt/probos-cowork/requirements.txt"
COWORK_INSTALL = "RUN pip install --no-cache-dir -r /opt/probos-cowork/requirements.txt"
# The packages the image installed at C3's base (Dockerfile lines 45-67), by canonical name.
COWORK_NAMES = frozenset({
    "python-docx", "openpyxl", "python-pptx", "xlsxwriter", "weasyprint", "reportlab", "pillow", "pandas",
    "markdown", "beautifulsoup4", "lxml", "pyyaml", "jinja2", "httpx", "requests", "playwright",
    "pytest", "pytest-asyncio",  # AD-1335
})

_CONTINUATION = re.compile(r"\\\r?\n")
_COMMENT = re.compile(r"(?:^|\s)#.*$")
_HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")


def _logical_lines(text: str) -> list[str]:
    """Requirement-file lines with backslash continuations joined and comments dropped; blanks skipped."""
    lines = []
    for raw in _CONTINUATION.sub(" ", text).splitlines():
        line = _COMMENT.sub("", raw).strip()
        if line:
            lines.append(line)
    return lines


def _split(line: str) -> tuple[str, list[str]]:
    """A logical line's requirement text and its trailing ``--`` options."""
    tokens = line.split()
    cut = next((index for index, token in enumerate(tokens) if token.startswith("--")), len(tokens))
    return " ".join(tokens[:cut]), tokens[cut:]


def _exact(requirement: Requirement) -> bool:
    specifiers = list(requirement.specifier)
    return len(specifiers) == 1 and specifiers[0].operator == "==" and "*" not in specifiers[0].version


def requirement_problems(text: str, *, hashed: bool) -> list[str]:
    """One label per entry that is not an exact pin from the default index (and, if ``hashed``, unhashed)."""
    problems: list[str] = []
    for line in _logical_lines(text):
        if line.startswith("-"):
            problems.append(f"option: {line.split()[0]}")
            continue
        spec, options = _split(line)
        try:
            requirement = Requirement(spec)
        except InvalidRequirement:
            problems.append(f"not-a-requirement: {spec}")
            continue
        name = canonicalize_name(requirement.name)
        hashes = [token for token in options if token.startswith("--hash=")]
        others = [token for token in options if not token.startswith("--hash=")]
        if others:
            problems.append(f"option: {others[0]}")
        elif requirement.url:
            problems.append(f"url: {name}")
        elif not _exact(requirement):
            problems.append(f"not-exact: {name}")
        elif any(not _HASH.fullmatch(token) for token in hashes):
            problems.append(f"bad-hash: {name}")
        elif hashed and not hashes:
            problems.append(f"unhashed: {name}")
    return problems


def _pins(text: str) -> dict[str, str]:
    """Canonical name -> pinned version; call only on text requirement_problems accepts."""
    pins: dict[str, str] = {}
    for line in _logical_lines(text):
        requirement = Requirement(_split(line)[0])
        [specifier] = list(requirement.specifier)
        pins[canonicalize_name(requirement.name)] = specifier.version
    return pins


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _section(text: str, heading_prefix: str) -> list[str]:
    """The body lines of the one ``## `` section whose heading starts with ``heading_prefix``."""
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line.startswith(heading_prefix)]
    assert len(starts) == 1, f"{heading_prefix!r}: {len(starts)} headings"
    body: list[str] = []
    for line in lines[starts[0] + 1:]:
        if line.startswith("## "):
            break
        body.append(line)
    return body


# -- the planted cases: each ACCEPT gives [], each REJECT exactly one label --------------------------------

_A = "a" * 64
_B = "b" * 64


@pytest.mark.parametrize(
    ("text", "hashed"),
    [
        pytest.param(
            f"mkdocs==1.6.1 \\\n    --hash=sha256:{_A} \\\n    --hash=sha256:{_B}\n    # via mkdocs-material\n",
            True, id="hashed-entry-with-via",
        ),
        pytest.param(f"colorama==0.4.6 ; sys_platform == 'win32' \\\n    --hash=sha256:{_A}\n", True, id="marker"),
        pytest.param(f"mkdocs==1.6.1 \\\r\n    --hash=sha256:{_A}\r\n", True, id="crlf"),
        pytest.param("# a comment\n\nPillow==10.4.0  # Images\n", False, id="unhashed-when-not-required"),
    ],
)
def test_an_accepted_requirement_file_has_no_problem(text: str, hashed: bool) -> None:
    assert requirement_problems(text, hashed=hashed) == []


@pytest.mark.parametrize(
    ("text", "hashed", "expected"),
    [
        pytest.param("mkdocs==1.6.1\n", True, ["unhashed: mkdocs"], id="unhashed"),
        pytest.param(f"mkdocs>=1.6 --hash=sha256:{_A}\n", True, ["not-exact: mkdocs"], id="range"),
        pytest.param(f"mkdocs==1.6.* --hash=sha256:{_A}\n", True, ["not-exact: mkdocs"], id="wildcard"),
        pytest.param(
            f"mkdocs @ https://example.invalid/mkdocs-1.6.1-py3-none-any.whl --hash=sha256:{_A}\n",
            True, ["url: mkdocs"], id="url",
        ),
        pytest.param(
            "--extra-index-url https://example.invalid/simple\n", True, ["option: --extra-index-url"],
            id="index-option",
        ),
        pytest.param("-e .\n", False, ["option: -e"], id="editable"),
        pytest.param(
            f"mkdocs==1.6.1 --hash=sha256:{_A} --no-binary mkdocs\n", True, ["option: --no-binary"],
            id="trailing-option",
        ),
        pytest.param("mkdocs==1.6.1 --hash=sha256:abc\n", True, ["bad-hash: mkdocs"], id="short-hash"),
        pytest.param("!!!\n", False, ["not-a-requirement: !!!"], id="not-a-requirement"),
        pytest.param("Pillow>=10.4.0\n", False, ["not-exact: pillow"], id="cowork-range"),
    ],
)
def test_each_rejected_requirement_breaks_exactly_one_rule(text: str, hashed: bool, expected: list[str]) -> None:
    assert requirement_problems(text, hashed=hashed) == expected


# -- F15: the docs job ----------------------------------------------------------------------------------------


def test_docs_job_installs_only_the_hash_locked_requirements() -> None:
    workflow = _load_yaml(DOCS_YML)
    job = workflow["jobs"]["deploy"]
    runs = [step["run"].strip() for step in job["steps"] if "run" in step]

    assert runs == [DOCS_INSTALL, DOCS_DEPLOY]
    pip_keys = []
    for layer in [workflow, job, *job["steps"]]:
        env = layer.get("env") or {}
        assert isinstance(env, dict), f"an env that is not a mapping cannot be checked: {env!r}"
        pip_keys += [key for key in env if str(key).upper().startswith("PIP_")]
    assert pip_keys == [], "a PIP_ variable could point the install at another index"


def test_docs_workflow_runs_when_its_own_files_change() -> None:
    workflow = _load_yaml(DOCS_YML)
    triggers = workflow.get("on", workflow.get(True))  # PyYAML reads the key `on` as True (YAML 1.1)

    assert {"docs/**", "mkdocs.yml", ".github/workflows/docs.yml"} <= set(triggers["push"]["paths"])


def test_docs_requirements_are_hash_locked() -> None:
    text = DOCS_TXT.read_text(encoding="utf-8")

    assert requirement_problems(text, hashed=True) == []
    assert {"mkdocs-material", "mkdocs"} <= set(_pins(text)), "premise: the compiled set holds the dependencies too"


def test_docs_requirements_pin_the_declared_mkdocs_material() -> None:
    declared = _logical_lines(DOCS_IN.read_text(encoding="utf-8"))

    assert len(declared) == 1 and requirement_problems(declared[0], hashed=False) == [], declared
    [(name, version)] = _pins(declared[0]).items()
    assert name == "mkdocs-material"
    assert _pins(DOCS_TXT.read_text(encoding="utf-8")).get(name) == version


def test_docs_requirements_record_their_compile_command() -> None:
    comments = [line for line in DOCS_TXT.read_text(encoding="utf-8").splitlines() if line.startswith("#")][:5]

    command = re.compile(r"^#\s+uv(?:\s+--\S+)*\s+pip\s+compile\s+docs/requirements\.in\s.*--generate-hashes")
    # uv echoes its whole command line, global flags included: `#    uv --no-config pip compile ...` (W-D1).
    assert any(command.search(line) for line in comments), comments


# -- F3: the cowork image -------------------------------------------------------------------------------------


def test_cowork_image_installs_its_cohort_from_the_requirements_file() -> None:
    lines = [line.strip() for line in (COWORK_DIR / "Dockerfile").read_text(encoding="utf-8").splitlines()]

    assert COWORK_COPY in lines and COWORK_INSTALL in lines
    assert lines.index(COWORK_COPY) < lines.index(COWORK_INSTALL)
    pinned = [line for line in lines if "==" in line and not line.startswith("#")]
    assert pinned == [], "a version pinned in the Dockerfile is invisible to Dependabot"


def test_cowork_requirements_are_exact_pins_of_the_cohort() -> None:
    text = (COWORK_DIR / "requirements.txt").read_text(encoding="utf-8")

    assert requirement_problems(text, hashed=False) == []
    assert set(_pins(text)) == COWORK_NAMES


# -- F14: the register ----------------------------------------------------------------------------------------


def test_the_register_has_an_entry_for_each_model_the_vessel_loads() -> None:
    # Chroma's fallback model is named in chromadb, not here; the import is local to keep collection light.
    from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2

    register = REGISTER.read_text(encoding="utf-8")
    embeddings = EMBEDDINGS_PY.read_text(encoding="utf-8")
    [model] = re.findall(r'^_MODEL_NAME = "([^"]+)"', embeddings, re.MULTILINE)
    [pretrained] = re.findall(r'InceptionResnetV1\(pretrained="([^"]+)"\)', IDENTITY_PY.read_text(encoding="utf-8"))

    assert _section(register, f"## {model} ")  # the space: a heading is the model's name, then its tag
    assert any(f'pretrained="{pretrained}"' in line for line in _section(register, "## facenet-pytorch"))
    assert "DefaultEmbeddingFunction()" in embeddings, "the fallback entry's premise: the vessel can load Chroma's model"
    assert _section(register, f"## {ONNXMiniLM_L6_V2.MODEL_NAME} ")


@pytest.mark.parametrize(
    "heading",
    ["## multi-qa-MiniLM-L6-cos-v1", "## facenet-pytorch", "## all-MiniLM-L6-v2 "],
    ids=["embedding", "facenet", "chroma-fallback"],
)
def test_each_model_entry_has_one_disposition_line(heading: str) -> None:
    body = _section(REGISTER.read_text(encoding="utf-8"), heading)
    dispositions = [line for line in body if line.startswith("- Disposition:")]

    assert len(dispositions) == 1
    assert "pending" not in dispositions[0], "the Captain decided F14 on 2026-12-02 (#1905 comment 7353462274)"
