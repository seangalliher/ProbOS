"""AD-1332 S1 (#1535): the apply_patch tool, its gate parity with write_file and edit_file, and its guidance.

Tool-level cases run on a checkout under tmp_path: ``swe_tools._PROJECT_ROOT`` is pointed at ``<checkout>/src``, as
tests/test_bf943_captain_document_write_refusal.py does, so the tool's root (that directory's parent) is the temporary
checkout and nothing in the repository can be written. Engine-level cases call ``apply_patch_text`` with
``root=tmp_path`` and no write rule. A step that must fail late is a test double over the engine's own
``write_atomic`` or ``remove_file``; every other step is the real one.
"""

from __future__ import annotations

import logging
import os
import re
import stat
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import agentic_dispatch
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.builder import BuildSpec
from probos.cognitive.swe_harness import apply_patch as engine
from probos.cognitive.swe_harness import native_builder
from probos.cognitive.swe_harness import tools as swe_tools
from probos.cognitive.swe_harness.agentic_loop import PARALLEL_SAFE_TOOL_IDS, AgenticResult
from probos.cognitive.swe_harness.policies import make_blocked_paths_hook
from probos.cognitive.swe_harness.tool_call import ToolCallRequest, ToolCallResult
from probos.cognitive.swe_harness.tools import ApplyPatchTool, register_native_swe_tools
from probos.config import NativeSWEHarnessConfig
from probos.execution.effect_adapters import APPLY_PATCH_DENIAL_REASON, _EffectAdapterRegistry
from probos.execution.effect_broker import GovernedEffectBroker
from probos.fault_detection import collect_tool_fault_batch
from probos.fault_report import detect_tool_defect
from probos.tools.effect_tiers import TIER_CRITICAL, tool_tier
from probos.tools.executor import ToolExecutor
from probos.tools.protocol import ToolPermission, ToolResult, is_caller_input_error
from probos.tools.registry import ToolRegistry
from tests.test_ad546_native_builder_harness import _make_harness
from tests.test_ad1328_s2a_run_command_tool import _invoke, strict_runtime  # noqa: F401 (pytest injects strict_runtime by name)

_WRITE_NEXT = (
    "Do not repeat this call: leave this file as it is, go on with the rest of your task, "
    "and say in your reply what change you wanted."
)
_RULE = "RULE-TEXT-1332"
_RULES = ("constitution_write_refusal", "captain_document_write_refusal", "protected_write_refusal")
_GUIDANCE = (
    "Prefer one `apply_patch` call per logical change over many `edit_file` calls; "
    "it changes several files at once, all or nothing. "
)
_DOUBLE = "disk full (test double)"
_BROKER_CONTEXT = {"_protected_agent_id": "agent-1", "_protected_parameter_shape_sha256": "0" * 64}


def _patch(*lines: str, joiner: str = "\n") -> str:
    return joiner.join(["*** Begin Patch", *lines, "*** End Patch"]) + joiner


#: An update, an add, a delete and a move with a hunk: writes a.txt, b.txt, e.txt, then deletes c.txt and d.txt.
_PATCH_FOUR = _patch(
    "*** Update File: a.txt", "@@", "-a", "+A",
    "*** Add File: b.txt", "+b",
    "*** Delete File: c.txt",
    "*** Update File: d.txt", "*** Move to: e.txt", "@@", "-d", "+D",
)


def _checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, bytes]) -> Path:
    """A checkout under ``tmp_path`` holding ``files``; the tool's root is pointed at it."""
    root = tmp_path / "checkout"
    (root / "src").mkdir(parents=True)
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    monkeypatch.setattr(swe_tools, "_PROJECT_ROOT", root / "src")
    return root


def _tree(root: Path) -> dict[str, bytes]:
    """Every file below ``root`` (with no link below it), by relative POSIX path, with its bytes."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


async def _apply(patch: str, context: dict[str, Any] | None = None) -> Any:
    return await ApplyPatchTool(SimpleNamespace()).invoke({"patch": patch}, context)


def _engine(root: Path, patch: str) -> list[engine.FileChange]:
    return engine.apply_patch_text(patch, root=root, refuse=lambda _path: None, refuse_read=lambda _path: None)


def _link(link: Path, target: Path) -> None:
    """A directory link: a junction on Windows (no privilege needed), a symlink elsewhere."""
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _unlink(link: Path) -> None:
    if os.name == "nt":
        link.rmdir()
    else:
        link.unlink()


def _run_of(*results: ToolResult) -> AgenticResult:
    """An agentic run of apply_patch calls answered by ``results`` in order, as the loop records them."""
    calls = [ToolCallRequest(name="apply_patch", arguments={"patch": "x"}, id=f"call-{n}") for n in range(len(results))]
    answers = [ToolCallResult.from_tool_result(f"call-{n}", result, 0.0) for n, result in enumerate(results)]
    return AgenticResult(tool_calls=calls, tool_results=answers)


def _defect_evidence(run: Any) -> tuple[bool, tuple[str, ...]]:
    """What the two fault detectors make of ``run``: a same-run defect or not, and the tools with batch evidence."""
    batch = collect_tool_fault_batch(run, classify_error=agentic_dispatch.classify_tool_fault_error)
    return detect_tool_defect(run) is not None, tuple(evidence.tool_id for evidence in batch.tools)


def _executor(runtime: Any) -> ToolExecutor:
    """Round 2: the native tools behind a plain executor with the default AD-548 blocked-paths hook, as finalize.py
    wires them (no strict broker)."""
    registry = ToolRegistry()
    register_native_swe_tools(registry, runtime)
    executor = ToolExecutor(registry=registry)
    executor.add_pre_hook(make_blocked_paths_hook(NativeSWEHarnessConfig().blocked_paths))
    return executor


async def _call(executor: ToolExecutor, tool_id: str, params: dict[str, Any]) -> ToolResult:
    """One call as an engineering lieutenant: read_file needs read, apply_patch needs write (the registered maps)."""
    required = ToolPermission.READ if tool_id == "read_file" else ToolPermission.WRITE
    return await executor.invoke(
        "lt-1", tool_id, params, required=required, agent_rank="lieutenant", agent_department="engineering", context={},
    )


# --- T1 to T4: acceptance 1 to 3 ---------------------------------------------------------------------------------


async def test_a_three_file_patch_applies_in_one_call_and_keeps_crlf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T1, acceptance 1: an add, an update with two hunks in a CRLF file and a delete, in one call."""
    crlf = b"".join(b"line %d\r\n" % n for n in range(1, 9))
    root = _checkout(tmp_path, monkeypatch, {"src/app.py": crlf, "docs/old.md": b"old\n"})
    result = await _apply(_patch(
        "*** Add File: src/new.py", "+VALUE = 1", "+",
        "*** Update File: src/app.py", "@@", " line 1", "-line 2", "+line two", " line 3",
        "@@", " line 6", "-line 7", "+line seven", " line 8",
        "*** Delete File: docs/old.md",
    ))
    assert result.error is None, result.error
    assert _tree(root) == {
        "src/app.py": b"line 1\r\nline two\r\nline 3\r\nline 4\r\nline 5\r\nline 6\r\nline seven\r\nline 8\r\n",
        "src/new.py": b"VALUE = 1\n\n",
    }
    assert result.output == "\n".join([
        "apply_patch applied 3 file change(s), all of them:",
        "added src/new.py (endings: lf)",
        "updated src/app.py (endings: crlf): hunk 1 exact at line 1; hunk 2 exact at line 6",
        "deleted docs/old.md",
    ])


async def test_a_patch_whose_last_hunk_fails_changes_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T2, acceptance 2: the first file's hunk and the second file's first hunk match; its second does not."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"one\ntwo\nthree\n", "b.txt": b"alpha\nbeta\ngamma\ndelta\n"})
    before = _tree(root)
    result = await _apply(_patch(
        "*** Update File: a.txt", "@@", " one", "-two", "+2",
        "*** Update File: b.txt", "@@", " alpha", "-beta", "+BETA", "@@", " gamma", "-epsilon", "+E",
    ))
    assert result.error == (
        "apply_patch_invalid: b.txt hunk 2 of 2: its context is not in the file at or after line 3. "
        "Nothing was written: read the files again and send the whole patch again."
    )
    assert is_caller_input_error("apply_patch", result.error)
    assert _tree(root) == before


@pytest.mark.parametrize(("phase", "failing"), [("write", "e.txt"), ("delete", "c.txt")])
async def test_a_late_failure_undoes_every_change_already_made(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str, failing: str,
) -> None:
    """T3, acceptance 3: a test double fails the last write, or the first delete; the files already written are
    rewritten from their snapshots and the added and moved-to files are removed."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n", "c.txt": b"c\n", "d.txt": b"d\n"})
    before = _tree(root)
    real_write, real_remove = engine.write_atomic, engine.remove_file

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if phase == "write" and target.name == failing:
            raise OSError(_DOUBLE)
        real_write(target, data, mode)

    def remove(path: Path) -> None:
        if phase == "delete" and path.name == failing:
            raise OSError(_DOUBLE)
        real_remove(path)

    monkeypatch.setattr(engine, "write_atomic", write)
    monkeypatch.setattr(engine, "remove_file", remove)
    result = await _apply(_PATCH_FOUR)
    done = 2 if phase == "write" else 3
    assert result.error == (
        f"apply_patch failed: {failing}: OSError: {_DOUBLE}; the {done} change(s) already made were undone, "
        "so every file is as it was."
    )
    assert _tree(root) == before


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to replace a read-only file")
@pytest.mark.parametrize("cleanup_fails", [False, True], ids=["temporary-removed", "temporary-named"])
def test_a_failed_replace_removes_its_temporary_file_or_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cleanup_fails: bool,
) -> None:
    """T3b (round 1, finding 4): a read-only target makes the real os.replace fail after the temporary file took the
    target's read-only mode. The temporary file is made writable and removed, and the target keeps its bytes and its
    read-only mode; when the removal fails too (test double), the error names the temporary file as left behind."""
    target = tmp_path / "a.txt"
    target.write_bytes(b"a\n")
    os.chmod(target, stat.S_IREAD)
    real_remove = engine.remove_file

    def remove(path: Path) -> None:
        if cleanup_fails and path.name.endswith(".tmp"):
            raise OSError(_DOUBLE)
        real_remove(path)

    monkeypatch.setattr(engine, "remove_file", remove)
    try:
        with pytest.raises((engine.PatchFailed, engine.PatchRestoreError)) as caught:
            _engine(tmp_path, _patch("*** Update File: a.txt", "@@", "-a", "+b"))
        message = str(caught.value)
        left = sorted(path.name for path in tmp_path.iterdir() if path.name != "a.txt")
        assert target.read_bytes() == b"a\n" and not os.access(target, os.W_OK)
        assert message.startswith("a.txt: PermissionError: "), message
        if cleanup_fails:
            assert type(caught.value) is engine.PatchRestoreError
            assert len(left) == 1 and re.fullmatch(r"\.apply_patch-[0-9a-f]{32}\.tmp", left[0]), left  # round 2, finding 3
            assert message.endswith(
                f"; its temporary file {left[0]} could not be removed (OSError: {_DOUBLE}); these files could not be "
                f"restored and are left changed: {left[0]}"
            ), message
            assert caught.value.left_changed == [left[0]]
        else:
            assert type(caught.value) is engine.PatchFailed and left == []
            assert message.endswith("; no file had been changed yet, so every file is as it was"), message
    finally:
        for path in tmp_path.iterdir():
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE)


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to remove a read-only file")
@pytest.mark.parametrize(
    "lines",
    [("*** Update File: a.txt", "*** Move to: moved.txt"), ("*** Delete File: a.txt",)],
    ids=["move-source", "delete"],
)
def test_a_read_only_file_is_not_moved_or_deleted_on_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...],
) -> None:
    """T3c (round 2, finding 2, rescoped by round 3, finding 3): Windows does not remove a read-only file, so a move
    of one, or a delete, could never complete, and the engine changes no pre-existing file's mode. It is refused in
    planning: no write starts, the file keeps its bytes and its read-only mode, and no destination appears. On POSIX
    removing a read-only file needs only a writable directory (T3e)."""
    source = tmp_path / "a.txt"
    source.write_bytes(b"a\n")
    os.chmod(source, stat.S_IREAD)
    started: list[Path] = []
    monkeypatch.setattr(engine, "write_atomic", lambda target, _data, _mode: started.append(target))
    try:
        with pytest.raises(engine.PatchRefused) as caught:
            _engine(tmp_path, _patch(*lines))
        assert str(caught.value) == (
            "a.txt is read-only; Windows cannot remove it, so this tool does not delete or move it"
        )
        assert started == [] and sorted(path.name for path in tmp_path.iterdir()) == ["a.txt"]
        assert source.read_bytes() == b"a\n" and not os.access(source, os.W_OK)
    finally:
        os.chmod(source, stat.S_IREAD | stat.S_IWRITE)


def test_a_long_target_basename_still_updates(tmp_path: Path) -> None:
    """T3d (round 2, finding 3): the temporary file's name does not grow with the target's. A 240-character basename
    (valid: a component holds at most 255) updates and leaves no temporary file; the earlier pattern
    .<name>.<hex>.tmp made a 278-character component here and failed."""
    name = "n" * 236 + ".txt"
    (tmp_path / name).write_bytes(b"a\n")
    _engine(tmp_path, _patch(f"*** Update File: {name}", "@@", "-a", "+b"))
    assert [path.name for path in tmp_path.iterdir()] == [name]
    assert (tmp_path / name).read_bytes() == b"b\n"


@pytest.mark.skipif(os.name == "nt", reason="Windows refuses a read-only move in planning (T3c)")
def test_a_read_only_file_moves_on_posix_and_keeps_its_mode(tmp_path: Path) -> None:
    """T3e (round 3, finding 3): on POSIX removing a read-only file needs only a writable directory, so the move
    of a 0o444 file applies and its new name keeps the mode."""
    source = tmp_path / "a.txt"
    source.write_bytes(b"a\n")
    os.chmod(source, 0o444)
    _engine(tmp_path, _patch("*** Update File: a.txt", "*** Move to: moved.txt"))
    assert sorted(path.name for path in tmp_path.iterdir()) == ["moved.txt"]
    assert (tmp_path / "moved.txt").read_bytes() == b"a\n"
    assert stat.S_IMODE(os.lstat(tmp_path / "moved.txt").st_mode) == 0o444


def test_an_undo_changes_the_mode_of_no_file_swapped_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T3f (round 3, finding 3): before the undo walk another process swaps the file this call added for a hard
    link to a file outside the patch and makes that file read-only (the attribute is the file's, so the link shares
    it). The undo changes no mode: the outside file keeps its bytes and stays read-only. Windows does not remove the
    read-only link, so the error names it as left changed; POSIX removes the link and the error says every file is
    as it was. Without a hard link on this file system the case cannot be set up and is skipped."""
    outside = tmp_path / "orig.txt"
    outside.write_bytes(b"o\n")
    try:
        os.link(outside, tmp_path / "probe.txt")
    except OSError as exc:
        pytest.skip(f"this file system makes no hard link: {exc}")
    os.unlink(tmp_path / "probe.txt")
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if target.name == "other.txt":
            os.unlink(tmp_path / "new.txt")
            os.link(outside, tmp_path / "new.txt")
            os.chmod(outside, stat.S_IREAD)
            raise OSError(_DOUBLE)
        real_write(target, data, mode)

    monkeypatch.setattr(engine, "write_atomic", write)
    try:
        if os.name == "nt":
            with pytest.raises(engine.PatchRestoreError) as caught:
                _engine(tmp_path, _patch("*** Add File: new.txt", "+n", "*** Add File: other.txt", "+t"))
            assert str(caught.value) == (
                f"other.txt: OSError: {_DOUBLE}; these files could not be restored and are left changed: new.txt"
            )
        else:
            with pytest.raises(engine.PatchFailed) as caught:
                _engine(tmp_path, _patch("*** Add File: new.txt", "+n", "*** Add File: other.txt", "+t"))
            assert str(caught.value) == (
                f"other.txt: OSError: {_DOUBLE}; the 1 change(s) already made were undone, so every file is as it was"
            )
        assert outside.read_bytes() == b"o\n" and not os.lstat(outside).st_mode & stat.S_IWRITE
    finally:
        for path in tmp_path.iterdir():
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE)


async def test_a_failed_undo_names_the_files_left_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T4: the undo of a.txt fails too; the error names it, an ERROR is logged, and the error carries no mark, so
    both fault detectors count it."""
    caplog.set_level(logging.ERROR, logger="probos.cognitive.swe_harness.tools")
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n", "c.txt": b"c\n", "d.txt": b"d\n"})
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if target.name == "e.txt" or (target.name == "a.txt" and data == b"a\n"):
            raise OSError(_DOUBLE)
        real_write(target, data, mode)

    monkeypatch.setattr(engine, "write_atomic", write)
    result = await _apply(_PATCH_FOUR)
    assert result.error == (
        f"apply_patch failed: e.txt: OSError: {_DOUBLE}; these files could not be restored and are left changed: "
        "a.txt."
    )
    assert not is_caller_input_error("apply_patch", result.error)
    assert (root / "a.txt").read_bytes() == b"A\n" and not (root / "b.txt").exists()
    assert any(record.levelno == logging.ERROR and "left_changed=1" in record.getMessage() for record in caplog.records)


# --- T5 to T9: paths and the write rules (acceptance 4, gate parity) ---------------------------------------------


@pytest.mark.parametrize("case", ["relative", "absolute", "move-destination", "delete-source"])
async def test_a_path_outside_the_checkout_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T5, acceptance 4: a path outside the checkout, as written, as a move's destination or as a delete, is
    refused, and nothing is written anywhere under tmp_path."""
    _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    (tmp_path / "victim.txt").write_bytes(b"v\n")
    patch = {
        "relative": _patch("*** Add File: ../outside.txt", "+x"),
        "absolute": _patch(f"*** Add File: {tmp_path / 'elsewhere.txt'}", "+x"),
        "move-destination": _patch("*** Update File: inside.txt", "*** Move to: ../moved.txt"),
        "delete-source": _patch("*** Delete File: ../victim.txt"),
    }[case]
    before = _tree(tmp_path)
    result = await _apply(patch)
    assert (result.error or "").startswith("apply_patch refused: "), result.error
    assert f"is outside the project tree. Nothing was written. {_WRITE_NEXT}" in result.error
    assert is_caller_input_error("apply_patch", result.error)
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("case", ["update-through", "add-through", "move-into"])
async def test_a_path_through_a_link_or_reparse_point_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T6, acceptance 4: a directory link below the checkout (a junction on Windows) is refused on an update, an add
    and a move's destination; there is no setting that allows one."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "target.txt").write_bytes(b"t\n")
    _link(root / "linked", outside)
    try:
        result = await _apply({
            "update-through": _patch("*** Update File: linked/target.txt", "@@", "-t", "+T"),
            "add-through": _patch("*** Add File: linked/new.txt", "+n"),
            "move-into": _patch("*** Update File: inside.txt", "*** Move to: linked/moved.txt"),
        }[case])
    finally:
        _unlink(root / "linked")
    assert (result.error or "").startswith("apply_patch refused: "), result.error
    assert "goes through a link or reparse point" in result.error
    assert _tree(outside) == {"target.txt": b"t\n"}
    assert (root / "inside.txt").read_bytes() == b"i\n"


async def test_a_link_that_appears_before_a_write_stops_the_patch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T21: the path walk runs again just before each write. A directory swapped for a link after matching stops the
    patch, and the file already added is removed."""
    root = _checkout(tmp_path, monkeypatch, {})
    (root / "sub").mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        real_write(target, data, mode)
        if target.name == "first.txt":
            (root / "sub").rmdir()
            _link(root / "sub", outside)

    monkeypatch.setattr(engine, "write_atomic", write)
    try:
        result = await _apply(_patch("*** Add File: first.txt", "+1", "*** Add File: sub/second.txt", "+2"))
    finally:
        sub = root / "sub"
        if sub.is_symlink() or sub.is_junction():
            _unlink(sub)
    assert (result.error or "").startswith(
        "apply_patch failed: sub/second.txt: 'sub/second.txt' goes through a link or reparse point at "
    ), result.error
    assert result.error.endswith("; the 1 change(s) already made were undone, so every file is as it was.")
    assert not (root / "first.txt").exists() and list(outside.iterdir()) == []


async def test_an_undo_does_not_follow_a_link_swapped_in_after_a_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T21b (round 1, finding 2): after sub/a.txt is written, sub is moved aside and a directory link to an outside
    directory takes its name; the next write fails. The undo walks sub/a.txt again, writes nothing through the link,
    and names the file left changed (its new bytes now sit at the moved name) instead of saying every file is as it
    was."""
    root = _checkout(tmp_path, monkeypatch, {"sub/a.txt": b"inside original\n", "b.txt": b"b\n"})
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "a.txt").write_bytes(b"outside original\n")
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if target.name == "b.txt":
            raise OSError(_DOUBLE)
        real_write(target, data, mode)
        if target.name == "a.txt" and data == b"inside changed\n":
            (root / "sub").rename(root / "moved")
            _link(root / "sub", outside)

    monkeypatch.setattr(engine, "write_atomic", write)
    try:
        result = await _apply(_patch(
            "*** Update File: sub/a.txt", "@@", "-inside original", "+inside changed",
            "*** Update File: b.txt", "@@", "-b", "+B",
        ))
    finally:
        sub = root / "sub"
        if sub.is_symlink() or sub.is_junction():
            _unlink(sub)
    assert result.error == (
        f"apply_patch failed: b.txt: OSError: {_DOUBLE}; these files could not be restored and are left changed: "
        "sub/a.txt."
    )
    assert (outside / "a.txt").read_bytes() == b"outside original\n"
    assert (root / "moved" / "a.txt").read_bytes() == b"inside changed\n"
    assert (root / "b.txt").read_bytes() == b"b\n"


async def test_an_alternate_data_stream_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T7: a ':' after the drive names a stream on Windows and is refused on every platform."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    before = _tree(root)
    result = await _apply(_patch("*** Update File: inside.txt:hidden", "@@", "-i", "+j"))
    assert result.error == (
        "apply_patch refused: 'inside.txt:hidden' holds ':' after its drive, which names an alternate data stream on "
        f"Windows. Nothing was written. {_WRITE_NEXT}"
    )
    assert _tree(root) == before


_POSITIONS = {
    "add": ({}, ("*** Add File: victim.txt", "+x")),
    "update": ({"victim.txt": b"v\n"}, ("*** Update File: victim.txt", "@@", "-v", "+w")),
    "move-destination": ({}, ("*** Update File: inside.txt", "*** Move to: victim.txt")),
    "delete": ({"victim.txt": b"v\n"}, ("*** Delete File: victim.txt",)),
}


@pytest.mark.parametrize("position", list(_POSITIONS))
@pytest.mark.parametrize("rule", _RULES)
async def test_each_write_rule_refuses_every_path_of_a_patch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rule: str, position: str,
) -> None:
    """T8, gate parity: each of write_file's three rules, alone, refuses the patch when it refuses one path, wherever
    that path stands; the file added before it in the same patch is not written, and the rules saw the absolute
    path the engine would write. Round 1, finding 1: every rule judged the path it let through under both roots,
    the checkout and write_file's <checkout>/src, so judging under one root alone fails here."""
    files, lines = _POSITIONS[position]
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n", **files})
    asked: list[tuple[str, str, Path]] = []

    def judge(name: str) -> Any:
        def rule_double(path: str, root: Any = None, **_kwargs: Any) -> str | None:
            asked.append((name, path, Path(root)))
            return _RULE if name == rule and path.endswith("victim.txt") else None

        return rule_double

    for name in _RULES:
        monkeypatch.setattr(swe_tools, name, judge(name))
    before = _tree(root)
    result = await _apply(_patch("*** Add File: first.txt", "+1", *lines))
    assert result.error == f"apply_patch refused: {_RULE}. Nothing was written. {_WRITE_NEXT}"
    assert is_caller_input_error("apply_patch", result.error)
    assert _tree(root) == before
    assert str(root / "victim.txt") in {path for _name, path, _root in asked}
    first = str(root / "first.txt")
    assert {(name, judged) for name, path, judged in asked if path == first} == {
        (name, judged) for name in _RULES for judged in (root, root / "src")
    }


@pytest.mark.parametrize(
    ("lines", "files", "start"),
    [
        (
            ("*** Update File: inside.txt", "*** Move to: CLAUDE.md"), {},
            "apply_patch refused: Captain document write refused (BF-943)",
        ),
        (
            ("*** Delete File: credential_vault.json",), {"credential_vault.json": b"{}\n"},
            "apply_patch refused: Protected write refused (BF-911)",
        ),
        (
            ("*** Add File: src/AGENTS.md", "+x"), {},
            "apply_patch refused: Captain document write refused (BF-943)",
        ),
    ],
    ids=["captain-document-move-destination", "credential-file-delete", "captain-document-below-src"],
)
async def test_the_real_write_rules_refuse_a_move_destination_and_a_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...], files: dict[str, bytes], start: str,
) -> None:
    """T9: the real BF-943 and BF-911 rules, under the checkout and under <checkout>/src. Round 1, finding 1:
    src/AGENTS.md is a Captain document only under write_file's root, so it is refused only when both roots judge."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n", **files})
    before = _tree(root)
    result = await _apply(_patch(*lines))
    assert (result.error or "").startswith(start), result.error
    assert _tree(root) == before


# --- T10 to T12: matching and bytes ----------------------------------------------------------------------------


def test_trailing_whitespace_is_the_loosest_match(tmp_path: Path) -> None:
    """T10a: a context line that differs only in trailing whitespace matches, reported as such."""
    (tmp_path / "f.py").write_bytes(b"def f():\n    x = 1   \n    return x\n")
    [change] = _engine(tmp_path, _patch("*** Update File: f.py", "@@", " def f():", "-    x = 1", "+    x = 2"))
    assert (tmp_path / "f.py").read_bytes() == b"def f():\n    x = 2\n    return x\n"
    assert change.hunks == ("hunk 1 trailing-whitespace at line 1",)


def test_a_hunk_differing_in_indentation_does_not_match(tmp_path: Path) -> None:
    """T10b: nothing looser than trailing whitespace: leading indentation is meaning in Python."""
    (tmp_path / "f.py").write_bytes(b"if a:\n    b = 1\n")
    message = "f.py hunk 1 of 1: its context is not in the file at or after line 1"
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        _engine(tmp_path, _patch("*** Update File: f.py", "@@", " if a:", "-b = 1", "+b = 2"))
    assert (tmp_path / "f.py").read_bytes() == b"if a:\n    b = 1\n"


@pytest.mark.parametrize(
    ("data", "lines", "message"),
    [
        (b"x = 1\ny = 2\nx = 1\ny = 2\n", ("@@", " x = 1", "-y = 2", "+y = 3"), "matches at lines 1, 3 (exact)"),
        (b"x = 1 \nx = 1\t\n", ("@@", "-x = 1", "+z"), "matches at lines 1, 2 (trailing-whitespace)"),
    ],
    ids=["exact", "trailing-whitespace"],
)
def test_a_hunk_that_matches_in_two_places_fails(
    tmp_path: Path, data: bytes, lines: tuple[str, ...], message: str,
) -> None:
    """T10c: at the first level that matches at all, two matches fail with both places named."""
    (tmp_path / "f.py").write_bytes(data)
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        _engine(tmp_path, _patch("*** Update File: f.py", *lines))
    assert (tmp_path / "f.py").read_bytes() == data


_BYTE_CASES = [
    pytest.param(b"a\nb\nc\n", ("@@", " a", "-b", "+B", " c"), "\n", b"a\nB\nc\n", id="lf"),
    pytest.param(b"a\r\nb\r\nc\r\n", ("@@", " a", "-b", "+B", " c"), "\n", b"a\r\nB\r\nc\r\n", id="crlf"),
    pytest.param(b"a\r\nb\nc\r\nd\n", ("@@", " a", "-b", "+B", " c"), "\n", b"a\r\nB\nc\r\nd\n", id="mixed-tie-takes-lf"),
    pytest.param(b"a\r\nb\r\nc\n", ("@@", " a", "-b", "+B"), "\n", b"a\r\nB\r\nc\n", id="mixed-crlf-majority"),
    pytest.param(b"\xef\xbb\xbfa\r\nb\r\n", ("@@", " a", "-b", "+B"), "\n", b"\xef\xbb\xbfa\r\nB\r\n", id="bom"),
    pytest.param(b"a\nb", ("@@", " a", "-b", "+B", "*** End of File"), "\n", b"a\nB", id="no-last-line-break"),
    pytest.param(b"a", ("@@", " a", "+b", "*** End of File"), "\n", b"a\nb", id="append-after-unbroken-last-line"),
    pytest.param(b"a\n", ("@@", "+b", "*** End of File"), "\n", b"a\nb\n", id="insert-at-end"),
    pytest.param(b"a\nb\n", ("@@", " a", "-b", "+B"), "\r\n", b"a\nB\n", id="crlf-patch-text"),
    pytest.param(
        b"def f():\n    return 1\ndef g():\n    return 1\n", ("@@ def g():", "-    return 1", "+    return 2"), "\n",
        b"def f():\n    return 1\ndef g():\n    return 2\n", id="anchor",
    ),
    pytest.param(
        b"a\n*** End of File\nb\n", ("@@", " a", " *** End of File", "-b", "+B"), "\n",
        b"a\n*** End of File\nB\n", id="context-line-reading-end-of-file",
    ),
]


@pytest.mark.parametrize(("data", "lines", "joiner", "expected"), _BYTE_CASES)
def test_endings_bom_and_last_line_break_are_kept(
    tmp_path: Path, data: bytes, lines: tuple[str, ...], joiner: str, expected: bytes,
) -> None:
    """T11: untouched lines keep their bytes, an added line takes the majority ending (LF on a tie), the BOM and the
    last line break are kept, the patch text's own endings do not matter, and an @@ line picks one of two places."""
    (tmp_path / "f.txt").write_bytes(data)
    _engine(tmp_path, _patch("*** Update File: f.txt", *lines, joiner=joiner))
    assert (tmp_path / "f.txt").read_bytes() == expected


def test_a_move_without_hunks_reports_the_files_endings_and_bom(tmp_path: Path) -> None:
    """T11b (round 1, finding 3): a move with no hunk keeps the bytes and reports the file's endings and BOM."""
    data = b"\xef\xbb\xbfa\r\nb\r\n"
    (tmp_path / "f.txt").write_bytes(data)
    [change] = _engine(tmp_path, _patch("*** Update File: f.txt", "*** Move to: g.txt"))
    assert (change.endings, change.bom, change.hunks) == ("crlf", True, ())
    assert _tree(tmp_path) == {"g.txt": data}
    assert engine.render_changes([change]) == (
        "apply_patch applied 1 file change(s), all of them:\nmoved f.txt -> g.txt (endings: crlf, BOM kept): content unchanged"
    )


@pytest.mark.parametrize(
    ("data", "lines", "offset"),
    [
        (b"caf\xe9\n", ("*** Update File: f.txt", "@@", "-caf", "+cafe"), 3),
        (b"\xef\xbb\xbfcaf\xe9\n", ("*** Update File: f.txt", "@@", "-caf", "+cafe"), 6),
        (b"caf\xe9\n", ("*** Delete File: f.txt",), 3),
        (b"caf\xe9\n", ("*** Update File: f.txt", "*** Move to: g.txt"), 3),
    ],
    ids=["update", "bom", "delete", "move"],
)
async def test_a_file_that_is_not_utf8_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, data: bytes, lines: tuple[str, ...], offset: int,
) -> None:
    """T12: a file that does not decode as UTF-8 is refused with its byte offset in the file, whatever the patch does
    with it (round 1, findings 3 and 8: a delete and a move are checked too, and a BOM counts in the offset); nothing
    is written."""
    root = _checkout(tmp_path, monkeypatch, {"f.txt": data})
    before = _tree(root)
    result = await _apply(_patch(*lines))
    assert result.error == (
        f"apply_patch refused: f.txt is not UTF-8 text (byte {offset}); this tool changes UTF-8 text files only. "
        f"Nothing was written. {_WRITE_NEXT}"
    )
    assert _tree(root) == before


# --- T13 to T16: registration, broker, tier ----------------------------------------------------------------------


def test_registration_gives_apply_patch_the_write_ladder() -> None:
    """T13: registered with exactly write_file's rank-keyed permissions."""
    registry = ToolRegistry()
    assert register_native_swe_tools(registry, SimpleNamespace()) == 13
    patch, write = registry.get("apply_patch"), registry.get("write_file")
    assert patch is not None and write is not None
    assert patch.domain == "engineering"
    assert patch.default_permissions == write.default_permissions == {
        "ensign": "none", "lieutenant": "write", "commander": "write", "senior_officer": "full",
    }


def test_the_dedicated_adapter_refuses_apply_patch_at_prepare() -> None:
    """T14a: the strict broker's adapter for the real tool: filesystem, opaque kind, not idempotent, not retried,
    refused."""
    adapter = _EffectAdapterRegistry().for_tool(ApplyPatchTool(SimpleNamespace()), "apply_patch")
    prepared = adapter.prepare(tool_id="apply_patch", params={"patch": "x"}, context={})
    assert type(adapter).__name__ == "_ApplyPatchEffectAdapter"
    assert (
        prepared.effect_class, prepared.adapter_kind, prepared.idempotency, prepared.retry_disposition,
        prepared.denial_reason,
    ) == ("filesystem", "opaque", "non_idempotent", "blocked", "patch_targets_unsupported")


def test_a_class_of_that_name_elsewhere_falls_to_the_opaque_adapter() -> None:
    """T14b: the adapter is chosen by module and class name. Without its branch a patch tool would be the opaque
    class "tool", which authorizes no target, so the branch is required."""

    class ApplyPatchTool:
        tool_id = "apply_patch"

    adapter = _EffectAdapterRegistry().for_tool(ApplyPatchTool(), "apply_patch")
    prepared = adapter.prepare(tool_id="apply_patch", params={"patch": "x"}, context={})
    assert type(adapter).__name__ == "_OpaqueEffectAdapter"
    assert (prepared.effect_class, prepared.denial_reason) == ("tool", "")


async def test_the_broker_request_carries_the_refusal() -> None:
    """T14c: through the broker's own prepare_tool, the request is refused before any invocation."""
    broker = GovernedEffectBroker(authority=object(), runtime_session_id="session-1", lease_seconds=30, max_attempts=1)
    request = await broker.prepare_tool(
        tool=ApplyPatchTool(SimpleNamespace()), requested_tool_id="apply_patch", resolved_tool_id="apply_patch",
        params={"patch": "x"}, context=dict(_BROKER_CONTEXT),
    )
    assert (request.effect_class, request.adapter_kind, request.preflight_denial_reason) == (
        "filesystem", "opaque", "patch_targets_unsupported",
    )


def test_the_classifier_names_apply_patch_a_filesystem_effect() -> None:
    """T14d: a broker without prepare_tool classes the tool by id, as it does write_file."""
    broker = GovernedEffectBroker(authority=object(), runtime_session_id="session-1", lease_seconds=30, max_attempts=1)
    request = broker.classify_tool("apply_patch", {"patch": "x"}, ToolPermission.WRITE, dict(_BROKER_CONTEXT))
    assert (request.effect_class, request.idempotency) == ("filesystem", "non_idempotent")


async def test_the_strict_route_denial_never_counts_as_a_tool_defect(
    strict_runtime: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T14e (round 1, finding 7), across the executor: under the real broker, executor and authority
    (test_ad1328_s2a's strict_runtime), the dedicated adapter's denial comes back as the bare reason code and the tool
    never runs. The raw run would be a same-run defect and batch evidence (the premise); the never-ran strip the native
    build and the DM route apply leaves neither detector anything."""
    _layout, _authority, _broker, registry, executor = strict_runtime
    root = _checkout(tmp_path, monkeypatch, {})
    registry.register(ApplyPatchTool(SimpleNamespace()), default_permissions=None)
    results: list[ToolResult] = []
    for n in range(2):
        results.append(await _invoke(
            executor, "apply_patch", {"patch": _patch("*** Add File: x.txt", "+x")}, f"key-{n}", provider_id=f"call-{n}",
        ))
    for result in results:
        assert result.error == APPLY_PATCH_DENIAL_REASON == "patch_targets_unsupported"
        assert (result.metadata["effect_outcome"], result.metadata["reason_code"]) == (
            "denied", "patch_targets_unsupported",
        )
    assert _tree(root) == {}
    run = _run_of(*results)
    assert _defect_evidence(run) == (True, ("apply_patch",))
    assert _defect_evidence(agentic_dispatch.without_never_ran_refusals(run)) == (False, ())


def test_apply_patch_is_critical_sequential_and_outside_plan_mode() -> None:
    """T15: unlisted in the tier table, so critical; off the parallel allowlist; not a plan-mode read."""
    assert tool_tier("apply_patch", reads_confined=True) == TIER_CRITICAL
    assert tool_tier("apply_patch", reads_confined=False) == TIER_CRITICAL
    assert "apply_patch" not in PARALLEL_SAFE_TOOL_IDS
    assert "apply_patch" not in PLAN_MODE_TOOL_IDS


async def test_a_call_with_a_dispatch_context_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T16: a call that reaches the tool with a strict dispatch context is refused and writes nothing."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n"})
    result = await _apply(_patch("*** Update File: a.txt", "@@", "-a", "+b"), {"_effect_dispatch_context": object()})
    assert result.error == (
        f"apply_patch refused: the strict effect broker cannot yet authorize the files of a patch. {_WRITE_NEXT}"
    )
    assert (root / "a.txt").read_bytes() == b"a\n"


# --- T17: interface and the format -------------------------------------------------------------------------------


def test_the_tool_interface() -> None:
    """T17a: one required text parameter; the description holds every marker and the patch bound (round 1, finding
    9) and stays under 2,000 characters."""
    tool = ApplyPatchTool(SimpleNamespace())
    assert (tool.tool_id, tool.name) == ("apply_patch", "Apply Patch")
    assert tool.input_schema == {"type": "object", "properties": {"patch": {"type": "string"}}, "required": ["patch"]}
    assert len(tool.description) <= 2000
    assert "A patch holds at most 262,144 characters." in tool.description
    for marker in (engine.BEGIN, engine.ADD, engine.UPDATE, engine.MOVE, engine.DELETE, engine.END_OF_FILE, engine.END):
        assert marker.strip() in tool.description, marker


async def test_an_undeclared_parameter_or_a_patch_that_is_not_text_is_refused() -> None:
    """T17b: an extra key and a patch that is not text are the caller's input. Round 1, finding 6: the extra key's
    answer carries the mark, so two of them in one run are neither a same-run defect nor batch evidence, while the
    shared helper's unmarked text would be both."""
    tool = ApplyPatchTool(SimpleNamespace())
    unknown = await tool.invoke({"patch": "x", "path": "a.txt"})
    assert unknown.error == "apply_patch_invalid: apply_patch: unknown parameter(s) path. Accepted: patch."
    assert _defect_evidence(_run_of(unknown, unknown)) == (False, ())
    unmarked = ToolResult(error=unknown.error[len("apply_patch_invalid: "):])
    assert _defect_evidence(_run_of(unmarked, unmarked)) == (True, ("apply_patch",))  # premise
    not_text = await tool.invoke({"patch": 7})
    assert not_text.error == (
        "apply_patch_invalid: patch must be the patch text, from '*** Begin Patch' to '*** End Patch'."
    )


_PARSE_CASES = [
    pytest.param("*** Add File: a\n+x\n*** End Patch\n", "the first line must be '*** Begin Patch'", id="no-begin"),
    pytest.param("*** Begin Patch\n*** Add File: a\n+x\n", "the last line must be '*** End Patch'", id="no-end"),
    pytest.param("*** Begin Patch\n*** End Patch\n", "the patch names no file", id="no-file"),
    pytest.param(
        "*** Begin Patch\nhello\n*** End Patch\n",
        "line 2: expected '*** Add File:', '*** Delete File:', '*** Update File:' or '*** End Patch', found 'hello'",
        id="unknown-line",
    ),
    pytest.param(
        "*** Begin Patch\n*** Add File: a.txt\nx\n*** End Patch\n",
        "line 3: each line of an added file starts with '+'", id="add-line-without-plus",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n@@\n*x\n*** End Patch\n",
        "line 4: a hunk line starts with ' ', '-' or '+', found '*x'", id="bad-hunk-line",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n*** End Patch\n",
        "line 2: a.txt has no hunk and no '*** Move to:' line", id="update-with-nothing",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n@@\n@@\n-a\n*** End Patch\n", "line 4: hunk 1 has no lines",
        id="empty-hunk",
    ),
    pytest.param(
        "*** Begin Patch\n*** Delete File: \n*** End Patch\n", "line 2: '*** Delete File:' names no path",
        id="header-without-path",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n*** End of File\n*** End Patch\n",
        "line 3: '*** End of File' follows no hunk line", id="end-of-file-without-hunk",
    ),
]


@pytest.mark.parametrize(("text", "message"), _PARSE_CASES)
def test_text_outside_the_format_is_refused(text: str, message: str) -> None:
    """T17c: each format error names its patch line."""
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        engine.parse_patch(text)


_PLAN_CASES = [
    pytest.param(
        {"a.txt": b"a\n"}, _patch("*** Update File: a.txt", "@@", "-a", "+b", "*** Delete File: a.txt"),
        "a.txt is named twice in the patch (also as a.txt)", id="named-twice",
    ),
    pytest.param(
        {"a.txt": b"a\n"}, _patch("*** Add File: a.txt", "+x"),
        "a.txt already exists; change it with '*** Update File:'", id="add-onto-existing",
    ),
    pytest.param(
        {"a.txt": b"a\n", "b.txt": b"b\n"}, _patch("*** Update File: a.txt", "*** Move to: b.txt"),
        "b.txt already exists; a move needs a new path", id="move-onto-existing",
    ),
    pytest.param({"d/keep.txt": b"k\n"}, _patch("*** Delete File: d"), "d is not a regular file", id="delete-a-directory"),
    pytest.param(
        {}, _patch("*** Update File: missing.txt", "@@", "-a", "+b"), "missing.txt does not exist", id="missing-file",
    ),
    pytest.param(
        {}, _patch(*[line for n in range(65) for line in (f"*** Add File: f{n}.txt", "+x")]),
        "the patch names more than 64 files", id="too-many-files",
    ),
    pytest.param(
        {}, _patch("*** Add File: fresh/child.txt", "+c", "*** Add File: fresh", "+f"),
        "fresh and fresh/child.txt cannot both be files: one would be the other's directory", id="file-and-its-directory",
    ),
]


@pytest.mark.parametrize(("files", "patch", "message"), _PLAN_CASES)
def test_a_patch_the_files_do_not_fit_is_refused(
    tmp_path: Path, files: dict[str, bytes], patch: str, message: str,
) -> None:
    """T17d: plan errors write nothing."""
    for name, data in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(data)
    before = _tree(tmp_path)
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        _engine(tmp_path, patch)
    assert _tree(tmp_path) == before


def test_a_file_over_the_size_bound_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T17e: a file over MAX_FILE_BYTES is refused before it is read."""
    monkeypatch.setattr(engine, "MAX_FILE_BYTES", 4)
    (tmp_path / "a.txt").write_bytes(b"12345")
    with pytest.raises(engine.PatchRefused, match=re.escape("a.txt is 5 bytes; this tool changes files of at most 4 bytes")):
        _engine(tmp_path, _patch("*** Delete File: a.txt"))
    assert (tmp_path / "a.txt").read_bytes() == b"12345"


def test_a_patch_over_the_length_bound_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """T17f: a patch over MAX_PATCH_CHARS is refused before parsing."""
    monkeypatch.setattr(engine, "MAX_PATCH_CHARS", 10)
    text = _patch("*** Delete File: a.txt")
    with pytest.raises(engine.PatchInvalid, match=re.escape(f"the patch is {len(text)} characters; this tool takes at most 10")):
        engine.parse_patch(text)


@pytest.mark.parametrize("last_line", [" *** End Patch", "\t*** End Patch"], ids=["space", "tab"])
@pytest.mark.parametrize(
    ("files", "body", "after"),
    [
        pytest.param({}, "*** Add File: new.txt\n+n\n", {"new.txt": b"n\n"}, id="add-only"),
        pytest.param({"old.txt": b"o\n"}, "*** Delete File: old.txt\n", {}, id="delete-only"),
    ],
)
def test_a_last_line_led_by_whitespace_still_ends_the_patch(
    tmp_path: Path, files: dict[str, bytes], body: str, after: dict[str, bytes], last_line: str,
) -> None:
    """T17g (round 3, finding 2): the first and the last line of a patch are compared with whitespace stripped on
    both sides, as before round 2, so a last line led by a space or a tab still ends the patch: the added file is
    written, the deleted file removed."""
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    _engine(tmp_path, f"*** Begin Patch\n{body}{last_line}\n")
    assert _tree(tmp_path) == after


# --- T18 to T20: guidance, the hash check, blocked paths ---------------------------------------------------------


def test_the_native_builder_offers_apply_patch_and_names_it_once() -> None:
    """T18: the build offers apply_patch after write_file, and its inline prompt holds the guidance sentence once."""
    ids = native_builder._HARNESS_TOOL_IDS_BUILD
    assert ids.index("apply_patch") == ids.index("write_file") + 1
    registry = ToolRegistry()
    register_native_swe_tools(registry, SimpleNamespace())
    harness = _make_harness(registry=registry)
    names = [definition["function"]["name"] for definition in harness._select_build_tools()]
    assert "apply_patch" in names
    assert harness._compose_system_prompt(BuildSpec(title="t", description="d")).count(_GUIDANCE) == 1


async def test_a_file_changed_after_matching_stops_the_patch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T19: b.txt changes on disk while a.txt is written; its hash check stops the patch and a.txt is restored."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n", "b.txt": b"b\n"})
    real_write = engine.write_atomic

    def write_then_change(target: Path, data: bytes, mode: int | None) -> None:
        real_write(target, data, mode)
        if target.name == "a.txt":
            (root / "b.txt").write_bytes(b"changed\n")

    monkeypatch.setattr(engine, "write_atomic", write_then_change)
    result = await _apply(_patch("*** Update File: a.txt", "@@", "-a", "+A", "*** Update File: b.txt", "@@", "-b", "+B"))
    assert result.error == (
        "apply_patch failed: b.txt: b.txt changed on disk after the patch was matched; read it again and send the "
        "patch again; the 1 change(s) already made were undone, so every file is as it was."
    )
    assert (root / "a.txt").read_bytes() == b"a\n" and (root / "b.txt").read_bytes() == b"changed\n"


@pytest.mark.parametrize(
    ("patch", "allowed"),
    [
        (_patch("*** Add File: config/.env", "+A=1"), False),
        (_patch("*** Update File: notes.txt", "*** Move to: src/probos/security/notes.txt"), False),
        (_patch("*** Add File: notes.txt", "+see .env and src/probos/security/ for details"), True),
        ("*** Delete File: .env\n", False),
    ],
    ids=["add", "move-destination", "pattern-in-content-only", "not-a-patch"],
)
def test_the_blocked_paths_hook_reads_each_path_a_patch_names(patch: str, allowed: bool) -> None:
    """T20: the AD-548 hook screens every header path of a patch, even one that does not parse, and not file
    content."""
    hook = make_blocked_paths_hook([".env", "src/probos/security/"])
    assert hook({"tool_id": "apply_patch", "params": {"patch": patch}, "agent_id": "agent-1"}) is allowed


# --- T22 to T24: review round 2 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lines",
    [
        ("*** Update File: data/private.txt", "@@", "-secret", "+public"),
        ("*** Update File: data/private.txt", "*** Move to: public.txt"),
        ("*** Delete File: data/private.txt",),
    ],
    ids=["update", "move-source", "delete"],
)
async def test_a_file_read_file_refuses_is_not_read_moved_or_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...],
) -> None:
    """T22 (round 2, finding 1), across the executor: a runtime data directory below the checkout (--data-dir may
    name one) holds a file read_file refuses. Through a plain executor with the registered permissions and the
    default AD-548 hook, read_file refuses it (the premise), and apply_patch refuses it as an update, a move's source
    and a delete before reading a byte: the file keeps its bytes, the move's destination is absent, the refusal names
    the policy and not the content, and two such refusals in one run are neither a same-run defect nor batch
    evidence."""
    root = _checkout(tmp_path, monkeypatch, {"data/private.txt": b"secret\n"})
    executor = _executor(SimpleNamespace(data_dir=str(root / "data")))
    premise = await _call(executor, "read_file", {"path": str(root / "data" / "private.txt")})
    assert (premise.error or "").startswith("read_file refused: "), premise.error
    before = _tree(root)
    results = [await _call(executor, "apply_patch", {"patch": _patch(*lines)}) for _ in range(2)]
    for result in results:
        assert (result.error or "").startswith(
            "apply_patch refused: data/private.txt: read_file's policy refuses to read it"
        ), result.error
        assert result.error.endswith(f"Nothing was written. {_WRITE_NEXT}") and "secret" not in result.error
        assert is_caller_input_error("apply_patch", result.error)
    assert _tree(root) == before and not (root / "public.txt").exists()
    assert _defect_evidence(_run_of(*results)) == (False, ())


@pytest.mark.parametrize(
    ("lines", "bad"),
    [
        (("*** Add File: fresh", "+f", "*** Add File: fresh /child.txt", "+c"), "fresh /child.txt"),
        (("*** Add File: fresh", "+f", "*** Add File: fresh.../child.txt", "+c"), "fresh.../child.txt"),
        (("*** Add File: note.", "+n"), "note."),
        (("*** Update File: inside.txt", "*** Move to: sub /moved.txt"), "sub /moved.txt"),
    ],
    ids=["inner-space", "inner-dots", "last-dot", "move-destination"],
)
async def test_a_component_ending_in_a_space_or_a_dot_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...], bad: str,
) -> None:
    """T23 (round 2, finding 4): Windows drops a trailing space or dot from the last component and keeps it in an
    inner one, so such a spelling is refused in planning, on every platform, before any path is claimed: no write
    starts and nothing is created."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    before = _tree(root)
    started: list[Path] = []
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        started.append(target)
        real_write(target, data, mode)

    monkeypatch.setattr(engine, "write_atomic", write)
    result = await _apply(_patch(*lines))
    assert result.error == (
        f"apply_patch refused: {bad!r} has a path component that ends in a space or a dot, which Windows does not "
        f"keep. Nothing was written. {_WRITE_NEXT}"
    )
    assert is_caller_input_error("apply_patch", result.error)
    assert started == [] and _tree(root) == before
    assert sorted(path.name for path in root.iterdir()) == ["inside.txt", "src"]


async def test_a_patch_that_is_not_utf8_text_is_the_callers_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T24 (round 2, finding 5), across the executor: a model's JSON can decode an escaped lone surrogate into the
    patch. The engine refuses the text before planning, as the caller's input, so two such answers in one run are
    neither a same-run defect nor batch evidence, and nothing is written."""
    root = _checkout(tmp_path, monkeypatch, {})
    executor = _executor(SimpleNamespace())
    patch = _patch("*** Add File: a.txt", "+caf" + chr(0xD800))
    offset = patch.index(chr(0xD800))
    results = [await _call(executor, "apply_patch", {"patch": patch}) for _ in range(2)]
    for result in results:
        assert result.error == (
            f"apply_patch_invalid: the patch text is not UTF-8 text: it holds a surrogate code point at character "
            f"{offset}. Nothing was written: read the files again and send the whole patch again."
        )
    assert _tree(root) == {}
    assert _defect_evidence(_run_of(*results)) == (False, ())


# --- T25: review round 3 -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("source", [b"a\n", b"\xff\xfe\x00\n"], ids=["text-source", "binary-source"])
def test_a_malformed_move_destination_is_refused_before_any_file_is_read(tmp_path: Path, source: bytes) -> None:
    """T25 (round 3, finding 4): every path and move destination is checked and claimed before any file is read.
    An update of b.txt comes first and a move of a.txt to a malformed destination second: the answer is the
    component refusal whatever a.txt holds (a binary a.txt is not answered with a decode offset), the read policy,
    which the engine asks before each read, is asked about no file, and nothing changes."""
    (tmp_path / "a.txt").write_bytes(source)
    (tmp_path / "b.txt").write_bytes(b"b\n")
    before = _tree(tmp_path)
    reads: list[str] = []

    def refuse_read(path_text: str) -> str | None:
        reads.append(path_text)
        return None

    patch = _patch("*** Update File: b.txt", "@@", "-b", "+B", "*** Update File: a.txt", "*** Move to: sub /moved.txt")
    with pytest.raises(engine.PatchRefused) as caught:
        engine.apply_patch_text(patch, root=tmp_path, refuse=lambda _path: None, refuse_read=refuse_read)
    assert str(caught.value) == (
        "'sub /moved.txt' has a path component that ends in a space or a dot, which Windows does not keep"
    )
    assert reads == [] and _tree(tmp_path) == before
