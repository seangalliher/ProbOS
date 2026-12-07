"""AD-1391 S2b (#1968): the test map's host store, its vouching, and the nightly's map hook.

The store is ``%LOCALAPPDATA%\\ProbOS-gate\\maps`` (``select_tests.default_map_store``),
outside both repositories and the vessel's data. It holds immutable maps named
``testmap-<UTC capture time>-<commit12>.json`` and one vouch, ``current.json``, written last,
that binds the newest map to its commit and tree and to the green full-gate receipt of that
commit. The selector reads only through the vouch (``select_tests.load_vouched_map``).

``CaptureHook`` is the nightly's map hook (``nightly_gate.MapHook``). After a green night it
takes the gate lock, captures on the night's commit and publishes; on a re-vouch night it
renews the vouch of the map captured on that commit. A refusal or a failure is the night's
``map`` outcome and never its verdict.

One writer at a time, by the caller (S2b D20): :func:`publish` and :func:`revouch` take no
lock of their own. Their only caller is ``CaptureHook``, which the nightly's run stage calls
while it holds ``nightly.lock``, and ``publish`` also runs under the gate lock. A second
writer at the same moment needs a second nightly (another ``--state-root``, or another
clone's nightly on this host, which shares the store). Its worst case: a re-vouch that
checked the vouch before a publish replaced it writes the older vouch back, and when that
publish pruned the map the older vouch names, the selector refuses the store (an
unreadable map: fail-broad) until the next publish; and of two publishes of one commit in
one second, the second is refused (a stored name is written once, D21). No interleaving
makes the selector use a map other than the one the vouch names, bound to its receipt: it
reads each file once and parses the bytes it checked (``select_tests.load_vouched_map``).
Recorded as S2b-R3.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent


def _load(name: str, path: Path) -> ModuleType:
    """A sibling script, loaded by path under a private name (``scripts/`` is not a package)."""
    loaded = sys.modules.get(name)
    if loaded is not None:
        return loaded
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


selector = _load("_testmap_store_selector", _SCRIPTS / "select_tests.py")

#: Stored maps kept (the vouched one always among them). Frozen from the
#: measurement (S2b section 10, A14): three maps of the 26,341,910-byte size of
#: record stay under 1 GiB.
MAPS_KEPT = 3
#: The capture's figures, written into the night's archive directory.
CENSUS_NAME = "testmap-census.json"


def default_store(environ: Mapping[str, str]) -> Path | None:
    """The host store; ``None`` when ``LOCALAPPDATA`` is unset."""
    return selector.default_map_store(environ)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_atomic(path: Path, data: bytes) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _store_new(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` once (S2b P-24b, D21): created exclusively and
    written in full before any vouch names it, never replaced. ``ValueError``
    when ``path`` already holds other bytes; nothing is written when it holds
    exactly ``data``. A file this call created and could not finish is removed."""
    try:
        handle = path.open("xb")
    except FileExistsError:
        try:
            existing = path.read_bytes()
        except OSError as exc:
            raise ValueError(f"{path.name} already exists and cannot be read: {exc}") from exc
        if existing != data:
            raise ValueError(
                f"{path.name} already holds another map; a stored name is written once"
            )
        return
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _write_vouch(store: Path, vouch: Mapping[str, Any]) -> None:
    data = (json.dumps(dict(vouch), indent=2, sort_keys=True) + "\n").encode("utf-8")
    _write_atomic(store / selector.VOUCH_NAME, data)


def prune(store: Path, *, keep: str) -> list[str]:
    """Remove all but the newest ``MAPS_KEPT`` stored maps, never ``keep``: the removed names."""
    names = sorted(
        path.name
        for path in store.iterdir()
        if path.is_file() and selector.STORED_MAP_NAME.fullmatch(path.name)
    )
    kept = set(names[-MAPS_KEPT:]) | {keep}
    removed = [name for name in names if name not in kept]
    for name in removed:
        (store / name).unlink(missing_ok=True)
    return removed


def publish(
    store: Path, *, map_source: Path, commit: str, tree: str, receipt: Path, now: datetime
) -> tuple[Path, str]:
    """Store ``map_source`` and vouch for it: the stored path and ``vouched_at``.

    ``ValueError`` when the map is over ``select_tests.MAP_MAX_BYTES``, unreadable, not
    captured on ``commit`` and ``tree``, or ``receipt`` is not their green full receipt.
    The map is written before the vouch, so a reader sees the old vouch or the new one.
    """
    # S2b P-24c (D21): each input is read once; the bytes validated are the
    # bytes stored and hashed into the vouch.
    try:
        data = map_source.read_bytes()
        receipt_data = receipt.read_bytes()
    except OSError as exc:
        raise ValueError(f"an input could not be read: {exc}") from exc
    size = len(data)
    if size > selector.MAP_MAX_BYTES:
        raise ValueError(f"the map is {size} bytes, over {selector.MAP_MAX_BYTES}")
    test_map, errors = selector.parse_map(data, map_source)
    if test_map is None:
        raise ValueError("; ".join(errors))
    if (test_map.base_commit, test_map.base_tree) != (commit, tree):
        raise ValueError(f"the map's base {test_map.base_commit} is not the night's commit {commit}")
    problems = selector.receipt_bytes_problems(receipt_data, receipt=receipt, commit=commit, tree=tree)
    if problems:
        raise ValueError("; ".join(problems))
    store.mkdir(parents=True, exist_ok=True)
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"testmap-{stamp}-{commit[:12]}.json"
    _store_new(store / name, data)
    moment = _iso(now)
    _write_vouch(
        store,
        {
            "schema_version": selector.VOUCH_SCHEMA_VERSION,
            "map": name,
            "map_sha256": _sha256_bytes(data),
            "commit": commit,
            "tree": tree,
            "receipt": str(receipt.resolve()),
            "receipt_sha256": _sha256_bytes(receipt_data),
            "captured_at": moment,
            "vouched_at": moment,
        },
    )
    prune(store, keep=name)
    return store / name, moment


def revouch(
    store: Path, *, commit: str, receipt_sha256: str, now: datetime
) -> tuple[Path, str]:
    """Renew the vouch of the map captured on ``commit``: its path and the new ``vouched_at``.

    ``ValueError`` unless a valid vouch names ``commit`` and that receipt and both still match.
    Its age is not checked: main has not moved, so the commit's green receipt still stands
    (``nightly_gate.revouch_source``).
    """
    vouch, problems = selector.read_vouch(store)
    if vouch is None or problems:
        raise ValueError("; ".join(problems) or "no vouch")
    if vouch["commit"] != commit:
        raise ValueError(f"the vouched map is for {vouch['commit']}, not {commit}")
    if vouch["receipt_sha256"] != receipt_sha256:
        raise ValueError("the vouched map's receipt is not the night's receipt")
    problems = selector.vouch_problems(store, vouch)
    if problems:
        raise ValueError("; ".join(problems))
    renewed = {**vouch, "vouched_at": _iso(now)}
    _write_vouch(store, renewed)
    return store / vouch["map"], renewed["vouched_at"]


class CaptureHook:
    """The nightly's map hook (``nightly_gate.MapHook``), with its collaborators injected."""

    def __init__(
        self,
        *,
        repo_root: Path,
        store: Path | None,
        outcome: Callable[..., Any],
        lock_factory: Callable[[Path], contextlib.AbstractContextManager[Any]],
        capture: Callable[..., tuple[Path | None, list[str]]] | None = None,
        clock: Callable[[], datetime] | None = None,
        python: Path | str | None = None,
    ) -> None:
        self.repo_root = repo_root
        self.store = store
        self.outcome = outcome
        self._lock_factory = lock_factory
        self._capture = capture or selector.capture_map
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        # BF-1045: the interpreter the capture's passes run pytest under; None
        # leaves the capture's default (select_tests.capture_command).
        self.python = python

    def _refused(self, detail: str) -> Any:
        return self.outcome(status="refused", detail=detail)

    def capture(self, *, commit: str, tree: str | None, receipt: Path, archive_dir: Path) -> Any:
        """After a green night: capture on ``commit`` under the gate lock and publish."""
        if self.store is None:
            return self._refused("LOCALAPPDATA is not set: there is no map store")
        if tree is None:
            return self._refused("the night recorded no tree")
        head, head_tree = selector.head_identity(self.repo_root)
        if (head, head_tree) != (commit, tree):
            return self._refused(
                f"the scripts' checkout {self.repo_root} is at {head}, not the night's commit {commit}"
            )
        problems = selector.receipt_problems(receipt, commit=commit, tree=tree)
        if problems:
            return self._refused("; ".join(problems))
        lock_path = selector.gate_lock_path(self.repo_root)
        if lock_path is None:
            return self._refused("git could not name the gate lock")
        with contextlib.ExitStack() as stack:
            try:
                stack.enter_context(self._lock_factory(lock_path))
            except RuntimeError as exc:
                return self._refused(f"the gate lock is held: {exc}")
            scratch = Path(
                stack.enter_context(
                    tempfile.TemporaryDirectory(prefix="probos-nightly-map-", ignore_cleanup_errors=True)
                )
            )
            destination, errors = self._capture(
                repo_root=self.repo_root,
                targets=["tests"],
                output=scratch / "testmap.json",
                census=archive_dir / CENSUS_NAME,
                python=self.python,
            )
            if destination is None:
                refused = bool(errors) and errors[0].startswith(selector.CAPTURE_REFUSED_PREFIX)
                return self.outcome(
                    status="refused" if refused else "error",
                    detail="; ".join(errors[:3]) or "the capture wrote no map",
                )
            try:
                stored, vouched_at = publish(
                    self.store,
                    map_source=destination,
                    commit=commit,
                    tree=tree,
                    receipt=receipt,
                    now=self._clock(),
                )
            except ValueError as exc:
                return self._refused(f"the map was not stored: {exc}")
        test_map, _ = selector.load_map(stored)
        summary = (
            "captured and vouched"
            if test_map is None
            else (
                f"{len(test_map.contexts)} contexts, {len(test_map.data_readers or {})} data paths "
                f"with readers, {len(test_map.data_doubt)} in doubt, children covered: "
                f"{test_map.data_readers_cover_children}"
            )
        )
        return self.outcome(status="captured", detail=summary, path=str(stored), vouched_at=vouched_at)

    def revouch(self, *, commit: str, receipt_sha256: str, vouched_from: str) -> Any:
        """On a re-vouch night: renew the vouch of the map captured on ``commit``."""
        if self.store is None:
            return self._refused("LOCALAPPDATA is not set: there is no map store")
        try:
            path, vouched_at = revouch(
                self.store, commit=commit, receipt_sha256=receipt_sha256, now=self._clock()
            )
        except ValueError as exc:
            return self._refused(f"no map of {commit} to vouch again: {exc}")
        return self.outcome(
            status="revouched",
            detail=f"the map of {commit[:12]} is vouched again (receipt of run {vouched_from})",
            path=str(path),
            vouched_at=vouched_at,
        )
