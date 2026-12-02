#!/usr/bin/env python3
"""#1905 C2b (BF-1008 residual finding F13): the ML path on the locked dependencies, outside the test shard.

The shard sets ``PROBOS_EMBEDDINGS=local`` (``.github/workflows/ci.yml``), so ProbOS's embedding function returns
none there and no CI test loads a model. ``.github/workflows/ml-path.yml`` runs this script instead:

    fetch [--cache-root DIR]   (online) load the embedding model through ``get_embedding_function`` and the face
        models through ``IdentityResolver``'s loader, so both land in the cache; download one small file of the
        embedding model into an empty cache through huggingface-hub, which takes its download lock (filelock); with
        ``--cache-root``, check that the cache stays within its size bound.
    check [--out FILE] [--reference FILE]   (offline in CI) compute the rows and compare each with the reference.
    write-reference [--reference FILE]   compute the rows and write the reference (once by the Builder; again only
        when a model changes on purpose).

Exit 0: every row and check holds. Exit 1: a row differs, the embedding function is a fallback, the lock check
fails or the cache is over its bound; an unexpected exception also exits 1, with its traceback. Exit 2: usage, or
the reference is missing, unreadable or malformed: not a file, not UTF-8, not JSON, nested deeper than the JSON
decoder reads, or a payload ``reference_problems`` refuses (every row value a finite float, as ``write-reference``
writes it).

Models (both are the vessel's own; this script adds none):
- ``sentence-transformers/multi-qa-MiniLM-L6-cos-v1`` (``probos.knowledge.embeddings._MODEL_NAME``): sentence-
  transformers fetches its ``model.safetensors`` (90,868,376 bytes), tokenizer and configs, about 92 MB.
- facenet-pytorch's MTCNN (``pnet.pt``, ``rnet.pt``, ``onet.pt``, inside the facenet-pytorch wheel) and
  InceptionResnetV1 ``vggface2`` (``20180402-114759-vggface2.pt``, from the facenet-pytorch v2.2.9 GitHub release,
  kept in ``$TORCH_HOME/checkpoints``).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import logging
import math
import platform
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

REFERENCE_PATH = REPO_ROOT / "scripts" / "ml_path_reference.json"
SCHEMA = 1
# The models production loads; tests/test_bf1008_c2_ml_path.py checks both names against the source.
EMBEDDING_MODEL = "multi-qa-MiniLM-L6-cos-v1"
EMBEDDING_REPO = f"sentence-transformers/{EMBEDDING_MODEL}"
EMBEDDING_BACKEND = "sentence_transformer"  # chromadb's SentenceTransformerEmbeddingFunction.name()
FACE_MODEL_ID = "facenet-pytorch-vggface2-1.0"
LOCK_PROBE_FILE = "config.json"
SENTENCES = (
    "The Captain reviews the duty roster before the watch changes.",
    "How does the ship's computer remember what the crew experienced?",
    "Engineering reports the warp core is stable at ninety percent.",
)
# NCHW synthetic inputs: MTCNN's PNet is fully convolutional, RNet takes 24x24 crops and ONet 48x48, and
# InceptionResnetV1 takes 160x160 faces.
FACE_INPUTS: dict[str, tuple[int, int, int, int]] = {
    "face:resnet": (1, 3, 160, 160),
    "face:pnet": (1, 3, 24, 24),
    "face:rnet": (1, 3, 24, 24),
    "face:onet": (1, 3, 48, 48),
}
EXPECTED_DIMS: dict[str, int] = {
    **{f"embedding:{index}": 384 for index in range(len(SENTENCES))},
    "face:resnet": 512,  # probos.perception.identity.EMBEDDING_DIM
    "face:pnet": 294,  # (4 + 2) x 7 x 7
    "face:rnet": 6,  # 4 + 2
    "face:onet": 16,  # 4 + 10 + 2
}
# A different model or a broken load moves these vectors far past both bounds; the same model on another
# platform is expected to stay well inside them (the pull request's Linux run against the Windows-made reference
# measures it). A row must satisfy both.
ATOL = 1e-3
MIN_COSINE = 0.999
CACHE_LIMIT_BYTES = 400 * 1024 * 1024
VERSION_PACKAGES = (
    "torch", "transformers", "sentence-transformers", "huggingface-hub", "filelock", "facenet-pytorch", "chromadb",
    "numpy",
)


@dataclass(frozen=True)
class RowResult:
    name: str
    expected_dim: int | None
    actual_dim: int | None
    max_abs_diff: float | None
    cosine: float | None
    problem: str | None


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def compare_rows(
    reference: Mapping[str, Sequence[float]],
    actual: Mapping[str, Sequence[float]],
    atol: float = ATOL,
    min_cosine: float = MIN_COSINE,
) -> list[RowResult]:
    """One result per row name in either mapping; ``problem`` is None when the row matches its reference."""
    results: list[RowResult] = []
    for name in sorted(set(reference) | set(actual)):
        ref, got = reference.get(name), actual.get(name)
        if got is None:
            results.append(RowResult(name, len(ref or []), None, None, None, "missing"))
            continue
        if ref is None:
            results.append(RowResult(name, None, len(got), None, None, "not in the reference"))
            continue
        if len(ref) != len(got):
            results.append(RowResult(name, len(ref), len(got), None, None, "dimension"))
            continue
        if not all(math.isfinite(value) for value in got):
            results.append(RowResult(name, len(ref), len(got), None, None, "not finite"))
            continue
        diff = max((abs(x - y) for x, y in zip(ref, got)), default=0.0)
        cosine = _cosine(ref, got)
        problem = "max_abs_diff" if diff > atol else "cosine" if cosine < min_cosine else None
        results.append(RowResult(name, len(ref), len(got), diff, cosine, problem))
    return results


def backend_problem(embedding_function: Any) -> str | None:
    """None when ``get_embedding_function()`` gave the sentence-transformers model production names, else why not.

    ``get_embedding_function`` falls back silently: to Chroma's default ONNX model, then to none (and at once to none
    under ``PROBOS_EMBEDDINGS=local``). A fallback must fail this job, not pass it with other vectors.
    """
    if embedding_function is None:
        return "get_embedding_function() returned None (PROBOS_EMBEDDINGS=local, or no model loaded)"
    name = embedding_function.name()
    if name != EMBEDDING_BACKEND:
        return f"the embedding function is {name!r}, not {EMBEDDING_BACKEND!r}"
    model = embedding_function.get_config().get("model_name")
    if model != EMBEDDING_MODEL:
        return f"the embedding model is {model!r}, not {EMBEDDING_MODEL!r}"
    return None


def cache_size(root: Path) -> int:
    """Bytes of the regular files under ``root``; symlinks (the hub cache's snapshot links) are not counted twice."""
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file() and not path.is_symlink())


def cache_size_problem(root: Path, limit: int = CACHE_LIMIT_BYTES) -> str | None:
    size = cache_size(root)
    return f"the model cache holds {size} bytes, over its {limit}-byte bound" if size > limit else None


def reference_problems(payload: Any) -> list[str]:
    """Every defect of a reference payload, as text; [] when it can be compared against.

    A row value must be a finite float: ``write-reference`` writes nothing else, and an integer can lie outside the
    float range (``math.isfinite`` raises ``OverflowError``) or overflow ``compare_rows``' sums of squares.
    """
    if not isinstance(payload, dict):
        return ["the reference is not a JSON object"]
    problems: list[str] = []
    expected = {
        "schema": SCHEMA,
        "embedding_model": EMBEDDING_MODEL,
        "face_model_id": FACE_MODEL_ID,
        "sentences": list(SENTENCES),
    }
    for key, value in expected.items():
        if payload.get(key) != value:
            problems.append(f"{key} is {payload.get(key)!r}, not {value!r}")
    generated = payload.get("generated_with")
    if not isinstance(generated, dict) or not isinstance(generated.get("packages"), dict):
        problems.append("generated_with.packages is missing")
    rows = payload.get("rows")
    if not isinstance(rows, dict):
        return [*problems, "rows is not an object"]
    problems += [f"rows.{name} is missing" for name in sorted(set(EXPECTED_DIMS) - set(rows))]
    problems += [f"rows.{name} is not expected" for name in sorted(set(rows) - set(EXPECTED_DIMS))]
    for name in sorted(set(rows) & set(EXPECTED_DIMS)):
        row = rows[name]
        if not isinstance(row, list) or len(row) != EXPECTED_DIMS[name]:
            problems.append(f"rows.{name} does not hold {EXPECTED_DIMS[name]} numbers")
        elif not all(isinstance(value, float) and math.isfinite(value) for value in row):
            problems.append(f"rows.{name} holds a value that is not a finite float")
    return problems


def synthetic_input(torch: Any, shape: tuple[int, ...]) -> Any:
    """A fixed NCHW tensor in [-1, 1], built from sin: no random generator that a torch release could change."""
    count = math.prod(shape)
    return torch.sin(torch.arange(count, dtype=torch.float32) * 0.37).reshape(shape)


def _flat(*tensors: Any) -> list[float]:
    return [float(value) for tensor in tensors for value in tensor.flatten().tolist()]


def load_models() -> tuple[Any, Any, Any]:
    """The embedding function and the face models, as the vessel loads them; ``RuntimeError`` on a fallback."""
    from probos.knowledge.embeddings import get_embedding_function
    from probos.perception.identity import IdentityResolver

    embedding_function = get_embedding_function()
    problem = backend_problem(embedding_function)
    if problem is not None:
        raise RuntimeError(problem)
    # The loader IdentityResolver itself calls (identity.py), so this job loads what the vessel loads. There is no
    # public accessor, and C2 changes no production code.
    mtcnn, resnet = IdentityResolver._load_models()
    return embedding_function, mtcnn, resnet


def compute_rows() -> dict[str, list[float]]:
    """Every reference row, computed on this machine."""
    import torch

    embedding_function, mtcnn, resnet = load_models()
    rows = {
        f"embedding:{index}": [float(value) for value in vector]
        for index, vector in enumerate(embedding_function(list(SENTENCES)))
    }
    with torch.no_grad():
        rows["face:resnet"] = _flat(resnet(synthetic_input(torch, FACE_INPUTS["face:resnet"])))
        rows["face:pnet"] = _flat(*mtcnn.pnet(synthetic_input(torch, FACE_INPUTS["face:pnet"])))
        rows["face:rnet"] = _flat(*mtcnn.rnet(synthetic_input(torch, FACE_INPUTS["face:rnet"])))
        rows["face:onet"] = _flat(*mtcnn.onet(synthetic_input(torch, FACE_INPUTS["face:onet"])))
    return rows


def package_versions() -> dict[str, str]:
    found: dict[str, str] = {}
    for name in VERSION_PACKAGES:
        try:
            found[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            found[name] = "absent"
    return found


def lock_problem() -> str | None:
    """Download one small file of the embedding model into an empty cache; None when it arrives intact.

    In an empty cache neither the blob nor its pointer exists, so ``hf_hub_download`` downloads under huggingface-hub's
    ``WeakFileLock`` (``file_download.py``), which takes filelock's ``FileLock``. The revision is the cached
    snapshot's, so the bytes must equal the cached copy.
    """
    from huggingface_hub import hf_hub_download, try_to_load_from_cache

    cached = try_to_load_from_cache(EMBEDDING_REPO, LOCK_PROBE_FILE)
    if not isinstance(cached, str):
        return f"{EMBEDDING_REPO}/{LOCK_PROBE_FILE} is not in the cache after the model load"
    revision = Path(cached).parent.name
    with tempfile.TemporaryDirectory(prefix="ml-path-lock-") as fresh:
        downloaded = Path(hf_hub_download(EMBEDDING_REPO, LOCK_PROBE_FILE, revision=revision, cache_dir=fresh))
        locks = Path(fresh) / ".locks" / f"models--{EMBEDDING_REPO.replace('/', '--')}"
        if not locks.is_dir():
            return f"no lock directory at {locks}: the download did not take huggingface-hub's lock path"
        if downloaded.read_bytes() != Path(cached).read_bytes():
            return f"the fresh {LOCK_PROBE_FILE} differs from the cached copy at revision {revision}"
    print(f"lock: downloaded {LOCK_PROBE_FILE} at {revision} into an empty cache through huggingface-hub's lock")
    return None


def _fetch(cache_root: Path | None) -> int:
    problems: list[str] = []
    try:
        load_models()
    except RuntimeError as exc:
        problems.append(str(exc))
    else:
        problem = lock_problem()
        if problem is not None:
            problems.append(problem)
    if cache_root is not None:
        print(f"cache: {cache_size(cache_root)} bytes under {cache_root} (limit {CACHE_LIMIT_BYTES})")
        problem = cache_size_problem(cache_root)
        if problem is not None:
            problems.append(problem)
    for problem in problems:
        print(f"ml-path: {problem}", file=sys.stderr)
    print(f"fetch: {'FAILED' if problems else 'ok'}")
    return 1 if problems else 0


def _number(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def _check(reference_path: Path, out: Path | None) -> int:
    try:
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        problems = reference_problems(reference)
        if problems:
            raise ValueError("; ".join(problems))
    except (OSError, ValueError, RecursionError) as exc:  # RecursionError: JSON nested deeper than the decoder reads
        print(f"ml-path: the reference {reference_path} is unusable: {exc}", file=sys.stderr)
        return 2
    try:
        rows = compute_rows()
    except RuntimeError as exc:
        print(f"ml-path: {exc}", file=sys.stderr)
        return 1
    results = compare_rows(reference["rows"], rows)
    for result in results:
        print(
            f"{result.name:<12} dim={result.actual_dim} max_abs_diff={_number(result.max_abs_diff, '.3e')} "
            f"cosine={_number(result.cosine, '.7f')} {result.problem or 'ok'}"
        )
    made = reference["generated_with"]
    print(
        "reference made with: " + ", ".join(f"{k} {v}" for k, v in made["packages"].items())
        + f" on {made.get('platform')}"
    )
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "platform": platform.platform(),
            "packages": package_versions(),
            "results": [asdict(result) for result in results],
            "rows": rows,
        }
        out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    failed = [result.name for result in results if result.problem]
    print(f"check: {len(results) - len(failed)} of {len(results)} rows ok")
    return 1 if failed else 0


def _write_reference(path: Path) -> int:
    try:
        rows = compute_rows()
    except RuntimeError as exc:
        print(f"ml-path: {exc}", file=sys.stderr)
        return 1
    payload = {
        "schema": SCHEMA,
        "embedding_model": EMBEDDING_MODEL,
        "face_model_id": FACE_MODEL_ID,
        "sentences": list(SENTENCES),
        "generated_with": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "packages": package_versions(),
        },
        "rows": rows,
    }
    problems = reference_problems(payload)
    if problems:
        print("ml-path: the computed reference is malformed: " + "; ".join(problems), file=sys.stderr)
        return 1
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"write-reference: wrote {len(rows)} rows to {path}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the ML path on the installed dependencies (#1905 F13).")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch")
    fetch.add_argument("--cache-root", type=Path)
    check = commands.add_parser("check")
    check.add_argument("--out", type=Path)
    check.add_argument("--reference", type=Path, default=REFERENCE_PATH)
    write = commands.add_parser("write-reference")
    write.add_argument("--reference", type=Path, default=REFERENCE_PATH)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    print("packages: " + ", ".join(f"{k} {v}" for k, v in package_versions().items()))
    if args.command == "fetch":
        return _fetch(args.cache_root)
    if args.command == "check":
        return _check(args.reference, args.out)
    return _write_reference(args.reference)


if __name__ == "__main__":
    raise SystemExit(main())
