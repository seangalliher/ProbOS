"""AD-822b: structural HNSW file validation tests.

Synthesize valid and corrupted HNSW directory layouts under ``tmp_path``.
The fake ``header.bin`` writer must match the struct layout pinned in
:data:`probos.episodic_health.HNSW_HEADER_STRUCT_FMT` (verified against
the preserved corrupted dir on 2026-05-23 \u2014 see
``prompts/ad-822b/ad-822b-hnsw-validation.md`` Step R2).
"""

from __future__ import annotations

import builtins
import io
import os
import statistics
import struct
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from probos.episodic_health import (
    HNSW_HEADER_BYTES,
    HNSW_HEADER_STRUCT_FMT,
    HNSW_LENGTH_ENTRY_BYTES,
    check_episodic_health,
    validate_hnsw_files,
)


def _build_test_header(
    *,
    max_elements: int,
    cur_element_count: int,
    size_data_per_element: int,
) -> bytes:
    """Emit a 100-byte chroma-hnswlib ``header.bin`` matching the
    production parser. Only the three fields the validation reads are
    meaningful; everything else uses plausible defaults so the bytes
    decode cleanly.
    """
    return struct.pack(
        HNSW_HEADER_STRUCT_FMT,
        1,                          # version (u32)
        0,                          # offsetLevel0_
        max_elements,               # max_elements_
        cur_element_count,          # cur_element_count
        size_data_per_element,      # size_data_per_element_
        max(0, size_data_per_element - 8),   # label_offset_ (placeholder)
        0,                          # offsetData_
        0,                          # maxlevel_ (i32)
        0,                          # enterpoint_node_ (u32)
        16,                         # maxM_
        32,                         # maxM0_
        16,                         # M_
        0.36,                       # mult_
        100,                        # ef_construction_
    )


def _write_valid_hnsw_dir(
    parent: Path,
    *,
    max_elements: int = 100,
    cur_element_count: int = 50,
    size_data_per_element: int = 1676,
) -> Path:
    """Construct a structurally valid HNSW segment dir.

    BF-298: data_level0.bin and length.bin are sized to cur_element_count
    (the actual count), NOT max_elements (the allocation capacity). hnswlib
    only writes up to the actual count; a real healthy HNSW with headroom
    has data files smaller than max_elements * size_data_per_element.
    """
    seg = parent / "deadbeef-0000-0000-0000-000000000000"
    seg.mkdir()
    header_bytes = _build_test_header(
        max_elements=max_elements,
        cur_element_count=cur_element_count,
        size_data_per_element=size_data_per_element,
    )
    assert len(header_bytes) == HNSW_HEADER_BYTES
    (seg / "header.bin").write_bytes(header_bytes)
    (seg / "data_level0.bin").write_bytes(
        b"\x00" * (size_data_per_element * cur_element_count)
    )
    (seg / "length.bin").write_bytes(
        b"\x00" * (cur_element_count * HNSW_LENGTH_ENTRY_BYTES)
    )
    (seg / "link_lists.bin").write_bytes(b"\x00" * 64)
    return seg


_BUDGET_MS = 50  # AD-822b acceptance criterion 7, kept; judged on the median of _TIMED_CALLS calls (#1876 G3)
_TIMED_CALLS = 7


def _median_ms(call: Callable[[], object], calls: int = _TIMED_CALLS) -> tuple[float, list[float]]:
    """The median wall time of ``calls`` calls of ``call`` in ms, and every time: a call stalled by gate load (a
    descheduled worker) moves the median by one rank only."""
    times: list[float] = []
    for _ in range(calls):
        start = time.perf_counter()
        call()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times), times


def test_validate_healthy_dir_returns_ok(tmp_path: Path) -> None:
    _write_valid_hnsw_dir(tmp_path)
    result = validate_hnsw_files(tmp_path)
    assert result.ok
    assert result.errors == ()
    assert result.dirs_checked == 1


@pytest.mark.process_timing(
    reason="AD-822b criterion 7: validating a healthy directory takes under 50 ms (median of 7 calls)"
)
def test_validate_healthy_dir_meets_the_criterion_7_budget(tmp_path: Path) -> None:
    """Acceptance criterion 7, on its own (BF-1030, #1967), so the correctness assertions above never wait on the
    host's scheduler. Judged on the median, so one call stalled by gate load cannot fail it (#1876 G3: one call took
    58.75 ms in a 16-worker gate); what the budget stands for is pinned without a clock by the header-only test."""
    _write_valid_hnsw_dir(tmp_path)
    assert validate_hnsw_files(tmp_path).ok, "premise: the directory is healthy"
    median, times = _median_ms(lambda: validate_hnsw_files(tmp_path))
    print(f"validate_hnsw_files median {median:.2f}ms of {[round(t, 2) for t in times]}")
    assert median < _BUDGET_MS, f"validation took a median {median:.2f}ms (>{_BUDGET_MS}ms budget): {times}"


def test_validate_reads_only_the_header_and_never_opens_data_level0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What criterion 7's budget stands for, pinned without a clock (#1876 G3; ``validate_hnsw_files``' docstring):
    a healthy-dir validation opens one file, the 100-byte ``header.bin``. The sizes of ``data_level0.bin`` and
    ``length.bin`` come from ``stat``, and ``link_lists.bin`` is checked for existence only."""
    seg = _write_valid_hnsw_dir(tmp_path)
    assert (seg / "data_level0.bin").stat().st_size > 0  # premise: there is data a read would touch
    opened: set[str] = set()
    real_open = io.open

    def recording_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(file, (str, os.PathLike)):
            path = Path(os.fspath(file))
            if tmp_path in path.parents:
                opened.add(path.relative_to(tmp_path).as_posix())
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(io, "open", recording_open)  # Path.open (so read_bytes) calls io.open
    monkeypatch.setattr(builtins, "open", recording_open)
    result = validate_hnsw_files(tmp_path)

    assert result.ok and result.dirs_checked == 1, result
    assert opened == {f"{seg.name}/header.bin"}, opened


def test_one_stalled_call_cannot_fail_the_median_budget() -> None:
    """#1876 G3's seam: one call stalled past the budget, as gate load stalls a descheduled worker, moves the median by
    one rank only. The 16-worker condition is not reproduced here: this proves the measure, not the host."""
    stalls = iter([3 * _BUDGET_MS / 1000])

    def call() -> None:
        time.sleep(next(stalls, 0.0))

    median, times = _median_ms(call)
    assert max(times) >= 2 * _BUDGET_MS, times  # premise: the stall was measured
    assert median < _BUDGET_MS, times


def test_validate_truncated_data_level0_returns_error(tmp_path: Path) -> None:
    seg = _write_valid_hnsw_dir(tmp_path)
    # Truncate data_level0.bin to half its expected size
    f = seg / "data_level0.bin"
    f.write_bytes(b"\x00" * (f.stat().st_size // 2))

    result = validate_hnsw_files(tmp_path)
    assert not result.ok
    assert any("data_level0.bin" in e for e in result.errors)


def test_validate_missing_header_skipped(tmp_path: Path) -> None:
    """A dir without header.bin is not an HNSW segment dir \u2014 skip it."""
    seg = tmp_path / "not-an-hnsw-segment"
    seg.mkdir()
    (seg / "random.txt").write_text("hi")

    result = validate_hnsw_files(tmp_path)
    assert result.ok
    assert result.dirs_checked == 0


def test_validate_cur_element_count_exceeds_max_returns_error(
    tmp_path: Path,
) -> None:
    seg = tmp_path / "deadbeef-0000-0000-0000-000000000000"
    seg.mkdir()
    # Hand-build a header where cur > max but data/length files match
    # max (so the only triggered error is the cur > max check).
    header_bytes = _build_test_header(
        max_elements=100,
        cur_element_count=999,
        size_data_per_element=1676,
    )
    (seg / "header.bin").write_bytes(header_bytes)
    (seg / "data_level0.bin").write_bytes(b"\x00" * (1676 * 100))
    (seg / "length.bin").write_bytes(
        b"\x00" * (100 * HNSW_LENGTH_ENTRY_BYTES)
    )
    (seg / "link_lists.bin").write_bytes(b"\x00" * 64)

    result = validate_hnsw_files(tmp_path)
    assert not result.ok
    assert any("cur_element_count" in e for e in result.errors)


def test_validate_returns_ok_on_first_boot_missing_data_dir(
    tmp_path: Path,
) -> None:
    """First boot: data_dir doesn't exist yet \u2014 treat as healthy."""
    nonexistent = tmp_path / "never-created"
    result = validate_hnsw_files(nonexistent)
    assert result.ok
    assert result.dirs_checked == 0


def test_probe_subprocess_returns_exit_code_5_on_validation_failure(
    tmp_path: Path,
) -> None:
    """End-to-end: torn HNSW dir \u2192 probe subprocess exits 5."""
    seg = _write_valid_hnsw_dir(tmp_path)
    # Need a chroma.sqlite3 marker for the probe to advance past the
    # 'no-chroma-sqlite' early exit.
    (tmp_path / "chroma.sqlite3").write_bytes(b"\x00" * 4096)
    # Truncate data_level0.bin so validation fires.
    f = seg / "data_level0.bin"
    f.write_bytes(b"\x00" * 16)

    proc = subprocess.run(
        [sys.executable, "-m", "probos._episodic_probe", str(tmp_path)],
        capture_output=True,
        timeout=30,
    )
    assert proc.returncode == 5, (
        f"expected exit 5; got {proc.returncode}\n"
        f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    )
    assert b"hnsw-validation" in proc.stderr


def test_propagates_through_check_episodic_health(tmp_path: Path) -> None:
    """exit code 5 \u2192 EpisodicHealthResult.file_validation_failed=True."""
    seg = _write_valid_hnsw_dir(tmp_path)
    (tmp_path / "chroma.sqlite3").write_bytes(b"\x00" * 4096)
    (seg / "data_level0.bin").write_bytes(b"\x00" * 16)

    result = check_episodic_health(tmp_path, timeout_s=30.0)
    assert not result.ok
    assert result.file_validation_failed is True
    assert "hnsw-validation" in (result.error or "")
