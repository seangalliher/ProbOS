"""BF-1037 S6 (#2029): orjson leaves the lock, and meteorjson's compatibility extra answers ``import orjson``.

Static half, run in every venv: ``pyproject.toml`` declares ``meteorjson[orjson]`` and tells uv to exclude orjson;
``uv.lock`` holds meteorjson and meteorjson-orjson, records the exclusion, and no entry in it depends on orjson.

Installed half, run only where meteorjson is installed (CI's uv jobs and any venv synced from this lock; a venv
synced from an older lock skips it): ``import orjson`` gives the meteorjson module through the extra's startup
hook, no upstream orjson is on the path, chromadb's HTTP client module and discord.py's JSON helpers are bound to
meteorjson, and an embedded chromadb collection returns what it stored. CI's discord job runs this file and fails
on any skip (``.github/workflows/ci.yml``, ``discord-adapter-tests``).

Run: d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1037_s6_meteorjson.py -q -n 0
"""

from __future__ import annotations

import importlib.machinery
import importlib.metadata
import importlib.util
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from packaging.requirements import Requirement
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"
UV_LOCK = REPO_ROOT / "uv.lock"
HOOK_MODULE = "_meteorjson_orjson"
# chromadb 1.5.8 refuses a collection name shorter than 3 characters.
COLLECTION = "bf1037_s6"

needs_meteorjson = pytest.mark.skipif(
    importlib.util.find_spec("meteorjson") is None,
    reason="meteorjson is not installed here; a venv synced from this uv.lock has it (#2029 S6)",
)


def _pyproject() -> dict[str, Any]:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


def _lock() -> dict[str, Any]:
    return tomllib.loads(UV_LOCK.read_text(encoding="utf-8"))


def _dependency_names(package: dict[str, Any]) -> set[str]:
    """Every name a lock entry depends on: its dependencies, each extra and each dev group."""
    lists = [package.get("dependencies", [])]
    lists += list(package.get("optional-dependencies", {}).values())
    lists += list(package.get("dev-dependencies", {}).values())
    return {item["name"] for items in lists for item in items}


# -- static half ------------------------------------------------------------------------------------------------


def test_pyproject_declares_meteorjson_with_its_orjson_extra() -> None:
    pyproject = _pyproject()
    project = pyproject["project"]
    found = [req for req in map(Requirement, project["dependencies"]) if req.name == "meteorjson"]

    assert len(found) == 1, found
    assert found[0].extras == {"orjson"}
    assert found[0].marker is None
    assert found[0].specifier.contains("3.13.0")
    assert not found[0].specifier.contains("3.12.0") and not found[0].specifier.contains("4.0.0")
    every = list(project["dependencies"])
    for extra in project.get("optional-dependencies", {}).values():
        every.extend(extra)
    for group in pyproject.get("dependency-groups", {}).values():
        every.extend(item for item in group if isinstance(item, str))
    assert not [text for text in every if Requirement(text).name == "orjson"]


def test_uv_excludes_upstream_orjson() -> None:
    assert _pyproject()["tool"]["uv"]["exclude-dependencies"] == ["orjson"]


def test_the_lock_records_the_exclusion_and_no_entry_depends_on_orjson() -> None:
    lock = _lock()
    packages = {package["name"]: package for package in lock["package"]}

    assert lock["manifest"]["excludes"] == ["orjson"]
    assert "orjson" not in packages
    assert not [name for name, package in packages.items() if "orjson" in _dependency_names(package)]
    assert Version("3.13.0") <= Version(packages["meteorjson"]["version"]) < Version("4")
    assert packages["meteorjson"]["optional-dependencies"]["orjson"] == [{"name": "meteorjson-orjson"}]
    assert {"name": "meteorjson"} in packages["meteorjson-orjson"]["dependencies"]
    assert {"name": "meteorjson", "extra": ["orjson"]} in packages["probos"]["dependencies"]


# -- installed half ---------------------------------------------------------------------------------------------


@needs_meteorjson
def test_import_orjson_gives_meteorjson_here_and_in_a_fresh_interpreter(tmp_path: Path) -> None:
    import meteorjson
    import orjson

    assert orjson is meteorjson
    assert any(type(finder).__module__ == HOOK_MODULE for finder in sys.meta_path)
    code = (
        "import sys, orjson, meteorjson; "
        f"print(orjson is meteorjson, any(type(f).__module__ == {HOOK_MODULE!r} for f in sys.meta_path))"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120, check=False
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.split() == ["True", "True"]


@needs_meteorjson
def test_no_upstream_orjson_is_installed() -> None:
    with pytest.raises(importlib.metadata.PackageNotFoundError):
        importlib.metadata.distribution("orjson")
    # The path search alone, without the extra's finder, finds no module named orjson.
    assert importlib.machinery.PathFinder.find_spec("orjson", sys.path) is None
    assert importlib.metadata.version("meteorjson-orjson")


@needs_meteorjson
def test_chromadb_binds_meteorjson_and_a_collection_returns_what_it_stored(tmp_path: Path) -> None:
    import chromadb
    import meteorjson
    from chromadb.api import base_http_client

    from probos.knowledge.embeddings import LocalHashEmbeddingFunction

    assert base_http_client.json is meteorjson
    path = str(tmp_path / "chroma")
    # chromadb shares one System per path, counted per client: release both handles even when an assertion
    # fails, so the worker keeps no database file open and tmp_path can be removed on Windows.
    writer = chromadb.PersistentClient(path=path)
    try:
        collection = writer.get_or_create_collection(
            COLLECTION, embedding_function=LocalHashEmbeddingFunction()
        )
        collection.add(
            ids=["a", "b"],
            documents=["first record", "second record"],
            metadatas=[{"kind": "x", "n": 1}, {"kind": "y", "n": 2}],
        )
        reader = chromadb.PersistentClient(path=path)
        try:
            again = reader.get_collection(
                COLLECTION, embedding_function=LocalHashEmbeddingFunction()
            )
            got = again.get(ids=["a", "b"], include=["documents", "metadatas"])

            assert dict(zip(got["ids"], got["documents"])) == {"a": "first record", "b": "second record"}
            assert dict(zip(got["ids"], got["metadatas"])) == {"a": {"kind": "x", "n": 1}, "b": {"kind": "y", "n": 2}}
            assert again.query(query_texts=["first record"], n_results=1)["ids"] == [["a"]]
        finally:
            reader.close()
    finally:
        writer.close()


@needs_meteorjson
def test_discord_json_helpers_use_meteorjson() -> None:
    pytest.importorskip("discord")
    import meteorjson
    from discord import utils

    payload = {"op": 2, "d": {"content": "hello", "nested": [[1, 2], [3]]}}
    text = utils._to_json(payload)

    assert utils.HAS_ORJSON is True
    assert utils._from_json is meteorjson.loads
    assert text == '{"op":2,"d":{"content":"hello","nested":[[1,2],[3]]}}'
    assert utils._from_json(text) == payload
