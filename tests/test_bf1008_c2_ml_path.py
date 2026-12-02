"""#1905 C2b (BF-1008 residual finding F13): the ML-path workflow and scripts/ml_path_check.py.

The workflow runs only on GitHub. These tests check its parsed shape, the committed reference and the script's
pure rules; they load no model and do not import torch.

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c2_ml_path.py -q -n 0
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
ML_YML = REPO_ROOT / ".github" / "workflows" / "ml-path.yml"
_SCRIPT = REPO_ROOT / "scripts" / "ml_path_check.py"
PATHS = ["uv.lock", ".github/workflows/ml-path.yml", "scripts/ml_path_check.py", "scripts/ml_path_reference.json"]


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_c2b_ml_path_check", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # a dataclass resolves its module through sys.modules
    spec.loader.exec_module(module)
    return module


ml = _load_script()


def _workflow() -> dict[str, Any]:
    return yaml.safe_load(ML_YML.read_text(encoding="utf-8"))


def _triggers(workflow: dict[str, Any]) -> dict[str, Any]:
    # PyYAML reads the bare key `on` as the boolean True (YAML 1.1); GitHub reads it as `on`.
    return workflow[True] if True in workflow else workflow["on"]


def _step_named(job: dict[str, Any], name: str) -> dict[str, Any]:
    steps = [step for step in job["steps"] if step.get("name") == name]
    assert len(steps) == 1, [step.get("name") for step in job["steps"]]
    return steps[0]


# -- the workflow ---------------------------------------------------------------------------------------------


def test_ml_path_workflow_runs_on_a_lock_change_its_own_files_weekly_and_by_hand() -> None:
    workflow = _workflow()
    on = _triggers(workflow)

    assert set(on) == {"pull_request", "push", "schedule", "workflow_dispatch"}
    for event in ("pull_request", "push"):
        assert on[event] == {"branches": ["main"], "paths": PATHS}
    assert ml.REFERENCE_PATH.relative_to(REPO_ROOT).as_posix() in PATHS
    [schedule] = on["schedule"]
    minute, hour, day, month, weekday = schedule["cron"].split()
    assert (day, month) == ("*", "*") and minute.isdigit() and hour.isdigit() and weekday.isdigit()
    assert workflow["permissions"] == {"contents": "read"}


def test_ml_path_job_loads_the_real_models_from_a_cache() -> None:
    workflow = _workflow()
    job = workflow["jobs"]["ml-path"]
    steps = job["steps"]
    cache = _step_named(job, "Restore the model cache")
    fetch = _step_named(job, "Fetch the models and check the download lock")
    check = _step_named(job, "Compare the vectors with the reference")
    upload = _step_named(job, "Upload the computed vectors")
    layers = [workflow.get("env") or {}, job.get("env") or {}, *[step.get("env") or {} for step in steps]]

    assert not [layer for layer in layers if "PROBOS_EMBEDDINGS" in layer]  # the shard's local switch stays off
    assert job["env"] == {
        "HF_HOME": "${{ github.workspace }}/.ml-cache/huggingface",
        "TORCH_HOME": "${{ github.workspace }}/.ml-cache/torch",
    }
    assert cache["uses"].split("@", 1)[0] == "actions/cache"
    assert cache["with"] == {"path": ".ml-cache", "key": "ml-path-models-v1-${{ hashFiles('scripts/ml_path_check.py') }}"}
    assert cache["if"] == "${{ github.event_name != 'schedule' }}"
    assert fetch["run"] == "uv run python scripts/ml_path_check.py fetch --cache-root .ml-cache"
    assert check["run"] == 'uv run python scripts/ml_path_check.py check --out "${{ runner.temp }}/ml-path-vectors.json"'
    assert check["env"] == {"HF_HUB_OFFLINE": "1"}
    assert steps.index(cache) < steps.index(fetch) < steps.index(check) < steps.index(upload)
    assert upload["if"] == "${{ !cancelled() }}"
    assert (job["timeout-minutes"], fetch["timeout-minutes"], check["timeout-minutes"]) == (30, 10, 10)
    assert "continue-on-error" not in job


def test_ml_path_installs_the_committed_lock() -> None:
    install = _step_named(_workflow()["jobs"]["ml-path"], "Install dependencies")

    assert install["run"] == "uv sync --locked"


def test_ml_path_keeps_out_of_the_uv_cache_the_ci_jobs_share() -> None:
    # ml-path.yml keeps out of the setup-uv cache entry the CI uv jobs share (#1905 C2b review round 1; setup-uv
    # @ e58605a9: README L454-456, src/setup-uv.ts L57-58, src/save-cache.ts L18-19).
    setup = _step_named(_workflow()["jobs"]["ml-path"], "Install uv")

    assert setup["with"]["enable-cache"] is False


# -- the reference --------------------------------------------------------------------------------------------


def test_the_reference_file_is_well_formed() -> None:
    assert ml.reference_problems(json.loads(ml.REFERENCE_PATH.read_text(encoding="utf-8"))) == []


def test_the_script_names_the_models_production_loads() -> None:
    from probos.knowledge.embeddings import get_embedding_model_name
    from probos.perception.identity import EMBEDDING_DIM, MODEL_ID

    assert ml.EMBEDDING_MODEL == get_embedding_model_name()
    assert ml.FACE_MODEL_ID == MODEL_ID
    assert ml.EXPECTED_DIMS["face:resnet"] == EMBEDDING_DIM


def _valid_reference() -> dict[str, Any]:
    return {
        "schema": ml.SCHEMA,
        "embedding_model": ml.EMBEDDING_MODEL,
        "face_model_id": ml.FACE_MODEL_ID,
        "sentences": list(ml.SENTENCES),
        "generated_with": {"packages": {}},
        "rows": {name: [0.5] * dim for name, dim in ml.EXPECTED_DIMS.items()},
    }


def _out_of_range(payload: dict[str, Any]) -> None:
    payload["rows"]["face:onet"][0] = 10**400  # an int outside the float range; 401 digits, under int()'s limit


def _reference_bytes(edit: Callable[[dict[str, Any]], Any]) -> bytes:
    payload = _valid_reference()
    edit(payload)
    return json.dumps(payload).encode("utf-8")


_TOO_DEEP = b"[" * 100_000 + b"]" * 100_000  # deeper than the JSON decoder reads


def test_a_valid_reference_has_no_problem() -> None:
    assert ml.reference_problems(_valid_reference()) == []


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        pytest.param(lambda p: p["rows"].pop("face:onet"), "rows.face:onet is missing", id="missing-row"),
        pytest.param(
            lambda p: p["rows"].__setitem__("face:resnet", [0.5] * 511),
            "rows.face:resnet does not hold 512 numbers",
            id="wrong-dimension",
        ),
        pytest.param(
            lambda p: p.__setitem__("embedding_model", "all-MiniLM-L6-v2"),
            "embedding_model is 'all-MiniLM-L6-v2', not 'multi-qa-MiniLM-L6-cos-v1'",
            id="another-model",
        ),
        # Amendment 3: one case for each rule that had none.
        pytest.param(
            lambda p: p.__setitem__("schema", ml.SCHEMA + 1), f"schema is {ml.SCHEMA + 1}, not {ml.SCHEMA!r}",
            id="another-schema",
        ),
        pytest.param(
            lambda p: p.__setitem__("face_model_id", "facenet-pytorch-casia-webface-1.0"),
            f"face_model_id is 'facenet-pytorch-casia-webface-1.0', not {ml.FACE_MODEL_ID!r}",
            id="another-face-model",
        ),
        pytest.param(
            lambda p: p.__setitem__("sentences", p["sentences"][:2]),
            f"sentences is {list(ml.SENTENCES)[:2]!r}, not {list(ml.SENTENCES)!r}",
            id="another-sentence",
        ),
        pytest.param(
            lambda p: p.__setitem__("generated_with", {}), "generated_with.packages is missing", id="no-packages"
        ),
        pytest.param(lambda p: p.__setitem__("rows", []), "rows is not an object", id="rows-not-an-object"),
        pytest.param(
            lambda p: p["rows"].__setitem__("face:extra", [0.5]), "rows.face:extra is not expected", id="unexpected-row"
        ),
        pytest.param(
            _out_of_range, "rows.face:onet holds a value that is not a finite float", id="out-of-range-integer"
        ),
        pytest.param(
            lambda p: p["rows"]["face:onet"].__setitem__(0, float("inf")),
            "rows.face:onet holds a value that is not a finite float",
            id="infinity",
        ),
    ],
)
def test_reference_problems_names_one_defect(edit: Callable[[dict[str, Any]], Any], expected: str) -> None:
    payload = _valid_reference()
    edit(payload)

    assert ml.reference_problems(payload) == [expected]


def test_reference_problems_refuses_a_payload_that_is_not_an_object() -> None:
    assert ml.reference_problems([]) == ["the reference is not a JSON object"]


def test_the_unusable_references_reach_the_exceptions_check_must_catch() -> None:
    # Premises of [too-deep] and [out-of-range-integer] below (rows C2-M31 and C2-M29): the JSON decoder raises
    # RecursionError on the first; the second comes back from JSON as an int that float() (and so math.isfinite)
    # cannot convert.
    with pytest.raises(RecursionError):
        json.loads(_TOO_DEEP)
    value = json.loads(_reference_bytes(_out_of_range))["rows"]["face:onet"][0]
    assert type(value) is int
    with pytest.raises(OverflowError):
        float(value)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="missing"),
        pytest.param(b"\xff", id="not-utf8"),
        pytest.param(b"not json", id="not-json"),
        pytest.param(_TOO_DEEP, id="too-deep"),
        pytest.param(b"[]", id="not-an-object"),
        pytest.param(_reference_bytes(_out_of_range), id="out-of-range-integer"),
    ],
)
def test_check_exits_2_on_an_unusable_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | None
) -> None:
    reference = tmp_path / "reference.json"
    if content is not None:
        reference.write_bytes(content)

    # check reads the reference before it loads any model, so no case here imports torch.
    assert ml.main(["check", "--reference", str(reference)]) == 2
    assert f"the reference {reference} is unusable" in capsys.readouterr().err


# -- the comparison -------------------------------------------------------------------------------------------


def test_compare_accepts_identical_rows() -> None:
    rows = {"a": [0.6, 0.8], "b": [1.0]}

    assert [result.problem for result in ml.compare_rows(rows, rows)] == [None, None]


def test_compare_accepts_a_platform_sized_drift() -> None:
    [result] = ml.compare_rows({"a": [0.6, 0.8, 0.0]}, {"a": [0.6 + 1e-6, 0.8 - 1e-6, 1e-6]})

    assert result.problem is None and result.max_abs_diff < 1e-5 and result.cosine > 0.9999


@pytest.mark.parametrize(
    ("reference", "actual", "problem"),
    [
        pytest.param({"a": [1.0]}, {}, "missing", id="missing"),
        pytest.param({}, {"a": [1.0]}, "not in the reference", id="unexpected"),
        pytest.param({"a": [1.0, 0.0]}, {"a": [1.0]}, "dimension", id="dimension"),
        pytest.param({"a": [1.0, 0.0]}, {"a": [float("nan"), 0.0]}, "not finite", id="not-finite"),
        pytest.param({"a": [1.0, 0.0]}, {"a": [1.01, 0.0]}, "max_abs_diff", id="max-abs-diff"),
        pytest.param({"a": [1e-4, 0.0]}, {"a": [0.0, 1e-4]}, "cosine", id="cosine"),
    ],
)
def test_compare_refuses(
    reference: dict[str, list[float]], actual: dict[str, list[float]], problem: str
) -> None:
    assert [result.problem for result in ml.compare_rows(reference, actual)] == [problem]


# -- the backend rule and the cache bound ---------------------------------------------------------------------


class _FakeFunction:
    def __init__(self, name: str, model: str) -> None:
        self._name, self._model = name, model

    def name(self) -> str:
        return self._name

    def get_config(self) -> dict[str, Any]:
        return {"model_name": self._model}


@pytest.mark.parametrize(
    ("function", "accepted"),
    [
        pytest.param(None, False, id="none"),
        pytest.param("local-hash", False, id="local-hash"),
        pytest.param(_FakeFunction("default", "all-MiniLM-L6-v2"), False, id="chroma-default"),
        pytest.param(_FakeFunction("sentence_transformer", "all-MiniLM-L6-v2"), False, id="another-model"),
        # The production model behind another backend: only the name rule refuses it (C2-M25).
        pytest.param(_FakeFunction("default", "multi-qa-MiniLM-L6-cos-v1"), False, id="another-backend"),
        pytest.param(_FakeFunction("sentence_transformer", "multi-qa-MiniLM-L6-cos-v1"), True, id="production-model"),
    ],
)
def test_backend_rule(function: Any, accepted: bool) -> None:
    if function == "local-hash":
        from probos.knowledge.embeddings import LocalHashEmbeddingFunction

        function = LocalHashEmbeddingFunction()

    assert (ml.backend_problem(function) is None) is accepted


@pytest.mark.parametrize(("limit", "refused"), [(100, False), (5, True)], ids=["under", "over"])
def test_cache_bound(tmp_path: Path, limit: int, refused: bool) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "w.bin").write_bytes(b"0123456789")

    assert ml.cache_size(tmp_path) == 10
    assert (ml.cache_size_problem(tmp_path, limit) is not None) is refused
