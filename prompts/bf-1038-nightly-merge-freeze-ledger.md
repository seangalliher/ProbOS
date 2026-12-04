# BF-1038 -- the nightly merge check reads the ledger's newest line too

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 (#1968 F5 repaired in passing: Section 8a, R-13 and R-14, T12, rows M12 and M13; ruling s6followup, #1968 comment 7400697571); P-3 and P-4, #2044's tracker bullets (ruling flakedocs, #1967 comment 7403095292)
**Status:** ready to build (S6 merged at `1dda87fb`): next after the #1967 flake pull request (#2044) merges and before C3 of #1905, by the Architect's order of 2026-12-04 (#2040 comment 7401539592). **Issue:** #2040 (`Refs #2040`; the orchestrator closes it). **Dependencies:** none in code; #2044 merged (P-3 and P-4 name it). **Estimated tests:** 19 new nodes (18 in `tests/test_ad1391_nightly_status.py`, 1 in `tests/test_ad1391_nightly_gate.py`); no existing assertion changes.

## 1. Problem

`scripts/nightly_gate.py` records a night in two steps: `record_night` (:795-798) runs `ns.append_ledger(...)` and then `ns.write_status(...)`. `_record_under_lock` (:801-817) catches any exception from the two steps, logs "the night could not be recorded" and returns `EXIT_RECORD_FAILED` (6, :118). `write_status` (`scripts/nightly_status.py:353-384`) retries a `PermissionError` up to `_REPLACE_ATTEMPTS` (5, :95) times; if the fifth attempt fails, or any other error occurs, the error propagates. After that failure the ledger holds the new night and `status.json` still holds the previous night, or does not exist on the first night.

`main` (:735-774) reads only `status.json` (`read_status`, :756). If the file is missing it prints "no status ... not blocking" and exits 0 (:761-763). Only `payload["verdict"] == "red"` gives exit 3 (:769-771). So when the ledger's newest night is red and `status.json` is behind it, `--check-merge` exits 0 and merges continue on a red main. The orchestrator reproduced this at `4089fb44` (#2040, the probe's steps 1 to 4). The run stage does not bisect such a night either: it bisects only after `EXIT_RECORDED` (:831).

## 2. Solution and decisions

On the reading side only, `main` also reads the ledger's newest valid row through a new pure function, `ledger_ahead(payload, rows)`. When that row is ahead of `status.json`, the command prints a `LEDGER AHEAD` line, and under `--check-merge` a red row exits 3.

- **D1. "Newest" means the last valid row in file order.** `read_ledger` (:427) returns the valid rows in file order. The run stage appends under `nightly.lock`, ledger first. `nightly_bisect.choose_range` (:176-190) already treats the last red row as the newest. A row that is not valid is skipped and counted, never read: a torn last line, invalid JSON or a field outside the schema.
- **D2. "Ahead" is decided by `started_at`, compared as times with a zone.** The row is ahead when there is no record, or when its `started_at` is strictly later than the record's. `validate_status` refuses a `started_at` without a zone (:277-279), so both values in a valid pair parse.
  - An equal time is the record's own night, and the record stands.
  - An earlier time is an older night, for example after the record's own ledger line was damaged, and the record stands.
  - A time that does not parse is never ahead.
  - Rejected: `run_id` (a local time, `nightly_gate.py:499`, which repeats an hour when the clock is set back), and "the newest row is not the record's night" (an older red row would freeze main falsely).
- **D3. The ledger only adds a block.**
  - A red `status.json` blocks as today, whatever the ledger holds.
  - A ledger that cannot be read (`OSError`) is reported on one line and `status.json` decides alone. A missing or empty ledger gives no rows.
  - An unreadable `status.json` (exit 2) returns before the ledger is read, as today. The standing order's fallback by hand stays the procedure for exit 2.
- **D4. Output.** The `LEDGER AHEAD` line names both files' nights, or says there is no `status.json`. It is printed with or without `--check-merge`; without `--check-merge` the exit code stays 0.
  - The block line is `check-merge: BLOCKED (the ledger's newest night <id> is red and status.json does not hold it)`.
  - The exit codes stay 0, 2 and 3. Every line printed today for files that agree is unchanged.
- **D5. The writer is unchanged.** `nightly_gate.py` keeps its order. Writing `status.json` first was rejected: a failed ledger append would then lose a night from the history. A marker file for a failed write was rejected: it is a second write that can fail the same way.
- **D6. #1968 F5, repaired in passing.** `_say` (:729-732) reads `sys.stdout.encoding` directly. An in-process caller whose writer has no `encoding` attribute therefore gets `AttributeError` instead of the line, and that includes BF-1038's new lines. `_say` now has the form `scripts/bf_corpus.py:1390` already uses: `getattr(sys.stdout, "encoding", None) or "utf-8"`. A writer that has an `encoding` behaves as before.

## 3. Shape and sequencing

One commit and one pull request (`Refs #2040`). It is built after AD-1391 S6 (#1968) and #2044 merge, because this contract carries mutation rows: merged before S6 declares its corpus, it would add a candidate to S6's walk. It lands before the pull request that puts the selected gate in effect (S5's activation clause). Its gate is the full canonical one, without `--select`.

## 4. Builder: may and may not

- **May:** apply Sections 1 to 9 (8a included) as written; regenerate the AD ledger pair (section 9); run the focused command and the mutation rows.
- **May not:**
  - change `scripts/nightly_gate.py`, any existing test assertion or `ALLOWED_IMPORTS`;
  - add an import;
  - edit line 164 of the orchestrator profile (its exit 0 and exit 3 belong to `run_test_gate.py`, not this check);
  - edit BF-913's dated text in either tracker or its contract rows (history; P-3 and P-4 supersede D7 in new bullets);
  - edit DECISIONS.md:155 (a historical record).
- **Hard stop, back to the Architect:** a SEARCH that does not match exactly once, an existing test that fails, a mutation row that survives, or #2044 not merged into origin/main at step 4.

## 5. Implementation

### Section 1: the module docstring (`scripts/nightly_status.py`)

**R-1**

SEARCH:
```
* The command line prints the latest record. With ``--check-merge`` it exits 3 when the last
  night is red. Green, skipped, error and a missing record do not block (exit 0); a record
  that cannot be read or is invalid exits 2.
```
REPLACE:
```
* The command line prints the latest record. With ``--check-merge`` it exits 3 when
  ``status.json`` holds a red night. Green, skipped, error and a missing record do not block
  (exit 0); a record that cannot be read or is invalid exits 2, and the ledger is not read.
* BF-1038 (#2040): it also reads the ledger's newest valid row (``ledger_ahead``). When that
  row started after the night in ``status.json``, or there is no ``status.json``, it prints a
  ``LEDGER AHEAD`` line, and with ``--check-merge`` a red row exits 3 as well. The ledger only
  adds a block: it never lifts a red ``status.json``, and an unreadable ledger is reported and
  leaves the decision to ``status.json``.
```

### Section 2: `ledger_ahead` (`scripts/nightly_status.py`)

**R-2**

SEARCH:
```
def last_green(rows: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The newest green row, or None."""
    for row in reversed(rows):
        if row.get("verdict") == "green":
            return row
    return None
```
REPLACE:
```
def last_green(rows: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The newest green row, or None."""
    for row in reversed(rows):
        if row.get("verdict") == "green":
            return row
    return None


def ledger_ahead(
    payload: Mapping[str, Any] | None, rows: Sequence[Mapping[str, Any]]
) -> Mapping[str, Any] | None:
    """BF-1038 (#2040): the ledger's newest row when ``status.json`` is behind it, else None.

    ``rows`` are ``read_ledger``'s valid rows in file order, so the newest is the last. It is
    ahead when there is no record (``payload`` is None) or when its ``started_at`` is later than
    the record's, compared as times. An equal time is the record's own night and an earlier one
    an older night: the record stands. A time that does not parse is never ahead
    (``validate_status`` refuses one, so a valid row and record always parse).
    """
    if not rows:
        return None
    newest = rows[-1]
    if payload is None:
        return newest  # no status.json: the ledger's newest night is ahead
    row_started = _parse_time(newest.get("started_at"))
    status_started = _parse_time(payload.get("started_at"))
    if row_started is None or status_started is None:
        return None
    return newest if row_started > status_started else None
```

### Section 3: the disagreement line (`scripts/nightly_status.py`)

**R-3**

SEARCH:
```
def _say(line: str) -> None:
    """Print ``line``, writing a character the console's encoding lacks as an escape."""
```
REPLACE:
```
def _ahead_line(
    path: Path, payload: Mapping[str, Any] | None, ahead: Mapping[str, Any]
) -> str:
    """BF-1038 (#2040): the line naming the two files' disagreement; it never blocks by itself."""
    newest = f"LEDGER AHEAD: the ledger's newest night {ahead['run_id']} ({ahead['verdict']})"
    if payload is None:
        return f"{newest}; there is no {path} (see nightly-gate.log)"
    return (
        f"{newest} started after the night in {path}, "
        f"{payload['run_id']} ({payload['verdict']}) (see nightly-gate.log)"
    )


def _say(line: str) -> None:
    """Print ``line``, writing a character the console's encoding lacks as an escape."""
```

### Section 4: `main` and the help string (`scripts/nightly_status.py`)

**R-4**

SEARCH:
```
    parser.add_argument(
        "--check-merge", action="store_true", help="exit 3 when the last night is red"
    )
```
REPLACE:
```
    parser.add_argument(
        "--check-merge",
        action="store_true",
        help=(
            "exit 3 when status.json holds a red night, or when the ledger's newest night is "
            "red and started after it (or there is no status.json)"
        ),
    )
```

**R-5**

SEARCH:
```
        return EXIT_UNREADABLE
    if payload is None:
        _say(f"nightly: no status at {path} (the nightly has not run); not blocking")
        return EXIT_OK
    for line in describe(payload, now=now or datetime.now(timezone.utc)):
        _say(line)
    if payload["verdict"] == "red":
        for line in _bisect_report(root, payload["run_id"]):
            _say(line)
    if args.check_merge and payload["verdict"] == "red":
        _say("check-merge: BLOCKED (the last nightly is red)")
        return EXIT_RED
```
REPLACE:
```
        return EXIT_UNREADABLE
    ledger = root / LEDGER_NAME
    try:
        rows, _unreadable = read_ledger(ledger)
    except OSError as exc:  # log-and-degrade: the ledger only adds a block
        rows = []  # no ledger evidence: status.json decides alone
        _say(f"nightly: the ledger is unreadable ({ledger}: {exc}); {STATUS_NAME} decides alone")
    ahead = ledger_ahead(payload, rows)
    if payload is None and ahead is None:
        _say(f"nightly: no status at {path} (the nightly has not run); not blocking")
        return EXIT_OK
    if payload is not None:
        for line in describe(payload, now=now or datetime.now(timezone.utc)):
            _say(line)
        if payload["verdict"] == "red":
            for line in _bisect_report(root, payload["run_id"]):
                _say(line)
    if ahead is not None:
        _say(_ahead_line(path, payload, ahead))
    if args.check_merge and payload is not None and payload["verdict"] == "red":
        _say("check-merge: BLOCKED (the last nightly is red)")
        return EXIT_RED
    if args.check_merge and ahead is not None and ahead["verdict"] == "red":
        _say(
            f"check-merge: BLOCKED (the ledger's newest night {ahead['run_id']} is red "
            f"and {STATUS_NAME} does not hold it)"
        )
        return EXIT_RED
```

### Section 5: the reader's tests (`tests/test_ad1391_nightly_status.py`, appended)

**R-6**

SEARCH:
```
def test_the_record_has_the_schemas_25_fields() -> None:
    names = tuple(field.name for field in dataclasses.fields(ns.NightlyStatus))
    assert ns.RECORD_FIELDS == names and len(names) == 25
    assert ns.MAP_FIELDS == ("status", "detail", "path", "vouched_at")
```
REPLACE:
```
def test_the_record_has_the_schemas_25_fields() -> None:
    names = tuple(field.name for field in dataclasses.fields(ns.NightlyStatus))
    assert ns.RECORD_FIELDS == names and len(names) == 25
    assert ns.MAP_FIELDS == ("status", "detail", "path", "vouched_at")


# BF-1038 (#2040): the merge check reads the ledger's newest row too.
LATER = "2026-12-02T00:00:00+00:00"
LATER_ID = "20261202-010000"


def _later(factory: Any) -> Any:
    """``factory``'s night, one day after the default one."""
    return factory(run_id=LATER_ID, started_at=LATER, finished_at="2026-12-02T04:30:00+00:00")


def _record_both(root: Path, *nights: Any) -> None:
    """Each night as the run stage records it: its ledger line, then status.json."""
    for night in nights:
        ns.append_ledger(root / ns.LEDGER_NAME, night)
        ns.write_status(root / ns.STATUS_NAME, night)


def _ledger_only(root: Path, night: Any) -> None:
    """A night whose status.json write failed: only its ledger line exists."""
    ns.append_ledger(root / ns.LEDGER_NAME, night)


def _ledger_ids(root: Path) -> list[tuple[str, str]]:
    rows, _bad = ns.read_ledger(root / ns.LEDGER_NAME)
    return [(row["run_id"], row["verdict"]) for row in rows]


def _status_id(root: Path) -> tuple[str, str] | None:
    payload, problems = ns.read_status(root / ns.STATUS_NAME)
    assert problems == []
    return None if payload is None else (payload["run_id"], payload["verdict"])


def _run(root: Path, capsys: pytest.CaptureFixture[str], *, check: bool = True) -> tuple[int, str]:
    arguments = ["--state-root", str(root)] + (["--check-merge"] if check else [])
    code = ns.main(arguments, environ={}, now=NOW)
    return code, capsys.readouterr().out


def test_bf1038_a_newer_red_ledger_row_blocks_a_stale_green_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record_both(tmp_path, _status())
    _ledger_only(tmp_path, _later(_red))
    assert _ledger_ids(tmp_path) == [("20261201-010000", "green"), (LATER_ID, "red")], "premise"
    assert _status_id(tmp_path) == ("20261201-010000", "green"), "premise: status.json is behind"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_RED
    assert f"check-merge: BLOCKED (the ledger's newest night {LATER_ID} is red" in out
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} (red) started after" in out
    assert "20261201-010000 (green)" in out and "check-merge: not blocked" not in out


def test_bf1038_a_red_ledger_row_without_a_status_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _ledger_only(tmp_path, _red())
    assert _ledger_ids(tmp_path) == [("20261201-010000", "red")], "premise"
    assert not (tmp_path / ns.STATUS_NAME).exists(), "premise: the first status.json was never written"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_RED
    assert "check-merge: BLOCKED (the ledger's newest night 20261201-010000 is red" in out
    assert "LEDGER AHEAD: the ledger's newest night 20261201-010000 (red); there is no" in out
    assert "(the nightly has not run)" not in out


@pytest.mark.parametrize(
    ("kind", "code", "text"),
    [
        pytest.param("green", 0, "check-merge: not blocked", id="green"),
        pytest.param("skipped", 0, "check-merge: not blocked", id="skipped"),
        pytest.param("error", 0, "check-merge: not blocked", id="error"),
        pytest.param("red", 3, "check-merge: BLOCKED (the last nightly is red)", id="red"),
    ],
)
def test_bf1038_agreeing_files_behave_as_today(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str, code: int, text: str
) -> None:
    # A guard: it passes on main's code too, and must keep passing.
    _record_both(tmp_path, WRITERS[kind]())
    assert _ledger_ids(tmp_path) == [_status_id(tmp_path)], "premise: the two files agree"
    got, out = _run(tmp_path, capsys)
    assert got == code and text in out and "LEDGER AHEAD" not in out


@pytest.mark.parametrize("kind", ["green", "skipped", "error"])
def test_bf1038_a_newer_night_that_is_not_red_does_not_block(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    _record_both(tmp_path, _status())
    _ledger_only(tmp_path, _later(WRITERS[kind]))
    assert _ledger_ids(tmp_path)[-1] == (LATER_ID, kind), "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_OK and "check-merge: not blocked" in out
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} ({kind}) started after" in out


def test_bf1038_the_ledger_never_lifts_a_red_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record_both(tmp_path, _red())
    _ledger_only(tmp_path, _later(_status))
    assert _status_id(tmp_path) == ("20261201-010000", "red"), "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_RED and "check-merge: BLOCKED (the last nightly is red)" in out
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} (green) started after" in out


def test_bf1038_an_unreadable_ledger_hides_no_red_status_and_never_blocks_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    red_root = tmp_path / "red"
    ns.write_status(red_root / ns.STATUS_NAME, _red())
    (red_root / ns.LEDGER_NAME).mkdir()
    with pytest.raises(OSError):
        ns.read_ledger(red_root / ns.LEDGER_NAME)  # premise: reading it fails
    code, out = _run(red_root, capsys)
    assert code == ns.EXIT_RED and "check-merge: BLOCKED (the last nightly is red)" in out
    assert "nightly: the ledger is unreadable" in out
    empty_root = tmp_path / "empty"
    (empty_root / ns.LEDGER_NAME).mkdir(parents=True)
    code, out = _run(empty_root, capsys)
    assert code == ns.EXIT_OK and "nightly: the ledger is unreadable" in out
    assert "no status at" in out


def test_bf1038_an_unreadable_status_still_exits_2_without_the_ledger(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A guard: exit 2 sends the orchestrator to the ledger by hand (Nightly merge freeze).
    _ledger_only(tmp_path, _later(_red))
    (tmp_path / ns.STATUS_NAME).write_text("{", encoding="utf-8")
    assert _ledger_ids(tmp_path) == [(LATER_ID, "red")], "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_UNREADABLE and "NIGHTLY STATUS UNREADABLE" in out
    assert "LEDGER AHEAD" not in out and "BLOCKED" not in out


def test_bf1038_a_torn_last_line_is_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    torn = json.dumps(_later(_red).payload())[:-20]  # an append in progress, or cut short
    agree = tmp_path / "agree"
    _record_both(agree, _status())
    with (agree / ns.LEDGER_NAME).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(torn)
    assert ns.read_ledger(agree / ns.LEDGER_NAME)[1] == 1, "premise: one torn line"
    code, out = _run(agree, capsys)
    assert code == ns.EXIT_OK and "LEDGER AHEAD" not in out
    behind = tmp_path / "behind"
    _record_both(behind, _status())
    _ledger_only(behind, _later(_red))
    with (behind / ns.LEDGER_NAME).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(torn)
    rows, bad = ns.read_ledger(behind / ns.LEDGER_NAME)
    assert bad == 1 and rows[-1]["run_id"] == LATER_ID, "premise: a complete red line, then a torn one"
    code, out = _run(behind, capsys)
    assert code == ns.EXIT_RED


@pytest.mark.parametrize(
    "ledger_night",
    [
        pytest.param(
            lambda: _red(run_id="20261130-010000", started_at="2026-11-30T00:00:00+00:00"),
            id="older",
        ),
        pytest.param(_red, id="equal-start"),
    ],
)
def test_bf1038_an_older_or_equal_ledger_row_does_not_block(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], ledger_night: Any
) -> None:
    # A guard: the record stands for its own night and for any later one.
    _ledger_only(tmp_path, ledger_night())
    ns.write_status(tmp_path / ns.STATUS_NAME, _status())
    assert _ledger_ids(tmp_path)[-1][1] == "red", "premise: the ledger's only row is red"
    assert _status_id(tmp_path) == ("20261201-010000", "green"), "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_OK and "LEDGER AHEAD" not in out


def test_bf1038_the_plain_print_names_the_disagreement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record_both(tmp_path, _status())
    _ledger_only(tmp_path, _later(_red))
    code, out = _run(tmp_path, capsys, check=False)
    assert code == ns.EXIT_OK
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} (red)" in out
    assert "check-merge" not in out


def test_bf1038_ledger_ahead_orders_by_the_started_instant() -> None:
    record = _status().payload()
    assert ns.ledger_ahead(record, []) is None and ns.ledger_ahead(None, []) is None
    first, second = _red().payload(), _later(_red).payload()
    assert ns.ledger_ahead(None, [first, second]) is second
    shifted = {**record, "started_at": "2026-12-01T01:00:00+01:00"}
    assert shifted["started_at"] > record["started_at"], "premise: its text sorts later"
    assert ns.ledger_ahead(record, [shifted]) is None  # the same instant in another zone
    assert ns.ledger_ahead(record, [{**record, "started_at": "not a time"}]) is None
```

### Section 6: the probe's regression form (`tests/test_ad1391_nightly_gate.py`)

**R-7**

SEARCH:
```
    assert len(ns.read_ledger(state / ns.LEDGER_NAME)[0]) == 1, "the ledger is written first"
    assert "the night could not be recorded" in (state / ng.LOG_NAME).read_text(encoding="utf-8")
```
REPLACE:
```
    assert len(ns.read_ledger(state / ns.LEDGER_NAME)[0]) == 1, "the ledger is written first"
    assert "the night could not be recorded" in (state / ng.LOG_NAME).read_text(encoding="utf-8")


def test_bf1038_a_red_night_whose_status_write_fails_still_blocks_merges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # BF-1038 (#2040): the probe's four steps through the real writers and the real retry loop.
    state = tmp_path / "state"
    green = _row("green", "20261201-010000", started_at="2026-12-01T01:00:00+01:00",
                 finished_at="2026-12-01T01:40:00+01:00")
    red = _row("red", "20261202-010000", started_at="2026-12-02T01:00:00+01:00",
               finished_at="2026-12-02T01:40:00+01:00")
    check = ["--check-merge", "--state-root", str(state)]
    ng.record_night(state, green)
    assert ns.read_status(state / ns.STATUS_NAME)[0]["run_id"] == green.run_id, "premise 1"
    assert ns.main(check, environ={}) == ns.EXIT_OK, "premise 1: a green night does not block"
    capsys.readouterr()

    attempts: list[Path] = []
    real_write = ns.write_status

    def denied(source: Path, target: Path) -> None:
        attempts.append(target)
        raise PermissionError(13, "the replace is denied")

    def write_denied(path: Path, status: Any) -> None:
        real_write(path, status, replace=denied, sleep=lambda _seconds: None)

    monkeypatch.setattr(ns, "write_status", write_denied)
    code = ng._record_under_lock(state, lambda: red)
    assert len(attempts) == ns._REPLACE_ATTEMPTS, "premise 2: write_status's retry loop ran"
    assert code == ng.EXIT_RECORD_FAILED, "premise 2: the run stage reports exit 6"
    rows, bad = ns.read_ledger(state / ns.LEDGER_NAME)
    assert bad == 0 and [(row["run_id"], row["verdict"]) for row in rows] == [
        (green.run_id, "green"), (red.run_id, "red")
    ], "premise 2: the ledger holds the red night"
    assert ns.read_status(state / ns.STATUS_NAME)[0]["run_id"] == green.run_id, "premise 2"

    code = ns.main(check, environ={})  # step 3: main's code exits 0 here
    out = capsys.readouterr().out
    assert code == ns.EXIT_RED
    assert f"check-merge: BLOCKED (the ledger's newest night {red.run_id} is red" in out
    assert f"LEDGER AHEAD: the ledger's newest night {red.run_id} (red) started after" in out

    monkeypatch.undo()
    control = tmp_path / "control"  # step 4: both writes succeed
    ng.record_night(control, green)
    ng.record_night(control, red)
    assert ns.main(["--check-merge", "--state-root", str(control)], environ={}) == ns.EXIT_RED
    out = capsys.readouterr().out
    assert "check-merge: BLOCKED (the last nightly is red)" in out and "LEDGER AHEAD" not in out
```

### Section 7: the standing order (`.github/agents/orchestrator.agent.md`, line 166)

**R-8**

SEARCH:
```
or there is no `status.json` yet): merge; a `REPORT` or `STALE` line in its output goes to the Captain, and neither blocks. **3** (`status.json` holds a red night): main is frozen.
```
REPLACE:
```
or there is no `status.json` yet, and the ledger adds no block as **3** says): merge; a `REPORT`, `STALE` or `LEDGER AHEAD` line in its output goes to the Captain, and none of them blocks. **3** (`status.json` holds a red night, or the newest valid line of `nightly-ledger.jsonl` is a red night that started after the night in `status.json` or has no `status.json` beside it; BF-1038): main is frozen.
```

**R-9**

SEARCH:
```
prints under the red night; the other lane checks and waits.
```
REPLACE:
```
prints under the red night; when the `BLOCKED` line names the ledger instead, no bisect line is printed and the run stage bisects only a night whose `status.json` it wrote, so start with `--stage bisect` (*The automated bisect* on the nightly page; it bisects the ledger's newest red night) and tell the Captain that `status.json` is behind the ledger. The other lane checks and waits.
```

### Section 8: the nightly page (`docs/development/nightly-gate.md`)

**R-10**

SEARCH:
```
in `status.json` and appends the same record to `nightly-ledger.jsonl`.
```
REPLACE:
```
in `nightly-ledger.jsonl` first, then writes the same record to `status.json`; if that second write fails, the run stage exits 6 and the night is in the ledger only, where `--check-merge` reads it (BF-1038).
```

**R-11**

SEARCH:
```
`--check-merge` exits 3 when the last night is red; green, skipped, error and no record exit 0; an unreadable record exits 2. It also prints a `REPORT` line after two skipped or two error nights in a row and a `STALE` line when the last night finished more than 30 hours ago. None of those lines blocks.
```
REPLACE:
```
`--check-merge` exits 3 when `status.json` holds a red night, and also when the newest valid line of `nightly-ledger.jsonl` is a red night that started after the night in `status.json` or there is no `status.json` (BF-1038). Otherwise green, skipped, error and no record exit 0. An unreadable `status.json` exits 2 and the ledger is not read; an unreadable ledger is reported and `status.json` decides alone; the ledger never lifts a red `status.json`. It also prints a `REPORT` line after two skipped or two error nights in a row, a `STALE` line when the last night finished more than 30 hours ago, and, with or without `--check-merge`, a `LEDGER AHEAD` line when the ledger's newest night started after the one in `status.json` or there is no `status.json`. None of those lines blocks by itself.
```

**R-12**

SEARCH:
```
The red night is recorded first, so `--check-merge` blocks before the bisect starts, and nothing the bisect does changes the night's record or the task's exit code.
```
REPLACE:
```
The red night is recorded first, so `--check-merge` blocks before the bisect starts, and nothing the bisect does changes the night's record or the task's exit code. If `status.json` cannot be written (exit 6), the run stage starts no bisect; `--check-merge` still blocks on the ledger's line (BF-1038), and `--stage bisect` (below) bisects that night, the ledger's newest red one.
```

### Section 8a: #1968 F5, `_say` takes a writer without an `encoding` (`scripts/nightly_status.py`, `tests/test_ad1391_nightly_status.py`)

Repaired in passing, by the Architect's ruling s6followup (#1968 comment 7400697571); D6. (#1968's F5 is not #1905's F5.)

**R-13**

SEARCH:
```
    """Print ``line``, writing a character the console's encoding lacks as an escape."""
    encoding = sys.stdout.encoding or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))
```
REPLACE:
```
    """Print ``line``, writing a character the console's encoding lacks as an escape.

    A writer with no ``encoding`` attribute (an in-process caller's) is taken as UTF-8, as
    ``bf_corpus._say`` does (#1968 F5, repaired in BF-1038).
    """
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))
```

**R-14** (`tests/test_ad1391_nightly_status.py`; the six characters `\u2192` stay an ASCII escape in the source; property 4)

SEARCH:
```
    ns.write_status(root / ns.STATUS_NAME, _red())
    assert ns.main(["--check-merge"], environ={"LOCALAPPDATA": str(tmp_path)}, now=NOW) == 3


ALLOWED_IMPORTS = frozenset(
```
REPLACE:
```
    ns.write_status(root / ns.STATUS_NAME, _red())
    assert ns.main(["--check-merge"], environ={"LOCALAPPDATA": str(tmp_path)}, now=NOW) == 3


def test_bf1038_f5_a_writer_without_an_encoding_prints_as_utf_8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #1968 F5 (comment 7400697571), repaired in BF-1038: an in-process caller's writer may have no
    # ``encoding`` attribute; _say takes it as UTF-8 instead of raising AttributeError.
    class WriteOnly:
        def __init__(self) -> None:
            self.text = ""

        def write(self, text: str) -> int:
            self.text += text
            return len(text)

        def flush(self) -> None:
            return None

    root = tmp_path / "state \u2192"
    root.mkdir()
    only = WriteOnly()
    assert not hasattr(only, "encoding"), "premise: this writer has no encoding attribute"
    monkeypatch.setattr(sys, "stdout", only)
    code = ns.main(["--check-merge", "--state-root", str(root)], environ={}, now=NOW)
    assert code == ns.EXIT_OK
    assert only.text == f"nightly: no status at {root / ns.STATUS_NAME} (the nightly has not run); not blocking\n"


ALLOWED_IMPORTS = frozenset(
```

### Section 9: tracking (`PROGRESS.md`, `DECISIONS.md`)

**P-1** (`PROGRESS.md`: a bullet after the AD-1391 entry's last bullet, which is S3b's at `1dda87fb`: S6 added its bullet before S5's, so this anchor stands)

SEARCH:
```
receipt are unchanged. Contract `prompts/ad-1391-s3b-selected-gate.md`.
```
REPLACE:
```
receipt are unchanged. Contract `prompts/ad-1391-s3b-selected-gate.md`.
- **BF-1038 (#2040), the merge check reads the ledger's newest line too.** The run stage writes a night to `nightly-ledger.jsonl` first and `status.json` second; when the second write failed (exit 6), `--check-merge` read only the older `status.json` and exited 0 on a red night. `scripts/nightly_status.py` now also reads the ledger's newest valid row (`ledger_ahead`): when it started after the night in `status.json` (compared as `started_at` times), or there is no `status.json`, the command prints a `LEDGER AHEAD` line, and with `--check-merge` a red row exits 3. The ledger only adds a block: it never lifts a red `status.json`, an unreadable ledger is reported and leaves the decision to `status.json`, and an unreadable `status.json` still exits 2 without reading it. `nightly_gate.py`'s write order is unchanged. **Nightly merge freeze** and the nightly page name the ledger. It also repairs #1968 F5: `_say` takes a writer without an `encoding` attribute as UTF-8 (the form of `bf_corpus._say`), with a write-only writer test. Contract `prompts/bf-1038-nightly-merge-freeze-ledger.md`.
```

**P-2** (`DECISIONS.md`: a bullet after the S5 freeze bullet in the AD-1391 section)

SEARCH:
```
neither hides a red night nor freezes main on an infrastructure fault; if both are unreadable, nothing merges and the Captain is told.
```
REPLACE:
```
neither hides a red night nor freezes main on an infrastructure fault; if both are unreadable, nothing merges and the Captain is told.
- *BF-1038 (#2040): the merge check reads the ledger's newest line too.* The run stage keeps its order (the ledger line, then `status.json`), so a night whose `status.json` write fails (exit 6) is in the ledger only. `--check-merge` exits 3 when the ledger's newest valid line is red and started after the night in `status.json` (zone-aware `started_at` times; an equal time is the same night), or when there is no `status.json`. The ledger only adds a block: it never lifts a red `status.json`, an unreadable ledger leaves the decision to `status.json`, and an unreadable `status.json` still exits 2 without reading it. Rejected: `status.json` first (a failed ledger append would lose a night from the history), a marker for a failed write (a second write that can fail the same way), and ordering by `run_id` (a local time).
```

**P-3** (`PROGRESS.md`: a bullet after the last bullet of the BF-1030 entry, line 130)

SEARCH:
```
(25 pairs from 183 full gates; 6 open). No flake-specific retry and no new dependency. Contract `prompts/bf-1030-flaky-tests-and-flake-record.md`.
```
REPLACE:
```
(25 pairs from 183 full gates; 6 open). No flake-specific retry and no new dependency. Contract `prompts/bf-1030-flaky-tests-and-flake-record.md`.
- **Soak run 1's pairs (#2044).** Two tests that failed in soak run 1 of the #1967 watch and passed on its tree gave discovery pairs and are class A `watch` entries of the record (owner #1523); `tests/test_bf1030_flake_record.py` pins 27 entries and 34 pairs. `test_red_team_rerun_timeout_ends_the_grandchild`'s control step has its own 30 s deadline (it shared the timed phase's 7.0 s). `test_m1_long_run_promotes_keeps_running_and_reports_once` no longer needs a beat by the 2.0 s promotion: it asserts the acknowledgement at least 1.9 s after the call, under 50 beats and one active run, superseding BF-913 D7's `1 <= beats_at_ack < 50`.
```

**P-4** (`DECISIONS.md`: a bullet after the last bullet of `### BF-1030`, line 215)

SEARCH:
```
not a TEMP rule in the wrapper, which would constrain every run for one mock's tokenizer.
```
REPLACE:
```
not a TEMP rule in the wrapper, which would constrain every run for one mock's tokenizer.
- *#1967 soak run 1, two discovery pairs (#2044).* Both tests are class A `watch` entries of the record (owner #1523); the count pin is 27 entries and 34 pairs. `test_red_team_rerun_timeout_ends_the_grandchild`'s control step shared the 7.0 s limit of the timed phase; it now has its own 30 s deadline and reports the DEBUG log of `probos.agents.red_team`, and the timed phase is unchanged. `test_m1_long_run_promotes_keeps_running_and_reports_once` had no beat at the 2.0 s promotion; it now asserts the acknowledgement at least 1.9 s after the call (without that bound BF-913's row P1, a zero-wait promotion, survives), fewer than 50 beats and one active run, then waits up to 15 s for a later beat. This supersedes BF-913 D7's `1 <= beats_at_ack < 50`; BF-913's dated text stays as history.
```

## 6. Tests

| # | Test | Acceptance bullet | On main's code |
|---|---|---|---|
| T1 | `test_bf1038_a_newer_red_ledger_row_blocks_a_stale_green_status` | stale green + newer red exits 3 | fails (exit 0) |
| T2 | `test_bf1038_a_red_ledger_row_without_a_status_blocks` | missing status + red exits 3 | fails (exit 0) |
| T3 | `test_bf1038_agreeing_files_behave_as_today` (4) | agreeing files as today | passes (guard) |
| T4 | `test_bf1038_a_newer_night_that_is_not_red_does_not_block` (3) | newer green/skipped/error do not block | fails (no `LEDGER AHEAD`) |
| T5 | `test_bf1038_the_ledger_never_lifts_a_red_status` | D3 | fails (no `LEDGER AHEAD`) |
| T6 | `test_bf1038_an_unreadable_ledger_hides_no_red_status_and_never_blocks_alone` | unreadable ledger | fails (no unreadable line) |
| T7 | `test_bf1038_an_unreadable_status_still_exits_2_without_the_ledger` | exit 2 falls back | passes (guard) |
| T8 | `test_bf1038_a_torn_last_line_is_skipped` | D1 | fails (second half exits 0) |
| T9 | `test_bf1038_an_older_or_equal_ledger_row_does_not_block` (2) | D2 | passes (guard) |
| T10 | `test_bf1038_the_plain_print_names_the_disagreement` | D4 | fails |
| T11 | `test_bf1038_ledger_ahead_orders_by_the_started_instant` | D2 | fails (no `ledger_ahead`) |
| T12 | `test_bf1038_f5_a_writer_without_an_encoding_prints_as_utf_8` | #1968 F5: a writer without an encoding (crosses `main` -> `_say`) | fails (AttributeError) |
| G1 | `test_bf1038_a_red_night_whose_status_write_fails_still_blocks_merges` (gate file) | probe steps 1-4, crosses the writer-reader seam | fails (step 3 exits 0) |

T3, T7 and T9 are guards: they pass on main's code and fail on M1, M2, M5 or a regression. Every test asserts its premises before its claim.

**Focused command** (the Builder after each section; the main session once on the frozen candidate):
`d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_status.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_bisect.py tests/test_ad1391_s5_standing_orders.py tests/test_standing_orders_layout.py tests/test_ad1184_ad_ledger.py -q -n 0`

## 7. Mutation

Every row edits `scripts/nightly_status.py` after Sections 1 to 4 and 8a, one row at a time. Run `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_status.py tests/test_ad1391_nightly_gate.py -q -n 0 -k bf1038`; the named killer must fail. Then restore, and check the file's sha256 against the pre-campaign value. Rows M1, M2 and M11 share one original line, and rows M12 and M13 share another.

| M | mutant | replacement | killer |
|---|---|---|---|
| M1 | `    return newest if row_started > status_started else None` | `    return newest if row_started >= status_started else None` | T9[equal-start] |
| M2 | `    return newest if row_started > status_started else None` | `    return newest if row_started != status_started else None` | T9[older] |
| M3 | `        return newest  # no status.json: the ledger's newest night is ahead` | `        return None  # no status.json: the ledger's newest night is ahead` | T2 |
| M4 | `    newest = rows[-1]` | `    newest = rows[0]` | T1 |
| M5 | `    if args.check_merge and ahead is not None and ahead["verdict"] == "red":` | `    if args.check_merge and ahead is not None:` | T4[green] |
| M6 | `    if args.check_merge and ahead is not None and ahead["verdict"] == "red":` | `    if False and args.check_merge and ahead is not None and ahead["verdict"] == "red":` | T1, G1 |
| M7 | `        rows = []  # no ledger evidence: status.json decides alone` | `        raise` | T6 |
| M8 | `    if ahead is not None:` | `    if args.check_merge and ahead is not None:` | T10 |
| M9 | `    if payload is None and ahead is None:` | `    if payload is None:` | T2 |
| M10 | `        f"{payload['run_id']} ({payload['verdict']}) (see nightly-gate.log)"` | `        "(see nightly-gate.log)"` | T1 |
| M11 | `    return newest if row_started > status_started else None` | `    return newest if newest["started_at"] > payload["started_at"] else None` | T11 |
| M12 | `    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"` | `    encoding = sys.stdout.encoding or "utf-8"` | T12 |
| M13 | `    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"` | `    encoding = getattr(sys.stdout, "encoding", None) or "ascii"` | T12 |

## 8. Gate and completion

1. The Builder applies Sections 1 to 9 (8a included), regenerates the ledger pair (section 9), runs the focused command, then runs the mutation campaign and reports each row's result, with the base tree and the file's sha256 as the campaign of record.
2. The Diff Reviewer reviews the change against section 16. Findings are repaired before the commit.
3. One local commit, after the pre-commit deletion check.
4. Merge `origin/main` (after S6 and #2044) into the branch, then run the one canonical full gate: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1038 --receipt logs/gates/bf-1038.receipt.json` (no `--select`; workers per **Gate workers**).
5. Push; the pull request body says `Refs #2040` (no `Closes` or `Fixes`) and names the gate as `full`. It also says: "Also repairs #1968 F5 in passing: `_say` in `scripts/nightly_status.py` takes a writer without an `encoding` attribute as UTF-8, recorded on #1968 (comment 7400697571)." It also says: "Records #2044's tracker bullets (P-3, P-4)." The merge waits on `--check-merge` per **Nightly merge freeze**.

## 9. Tracking

- P-1 to P-4 above. `docs/development/roadmap.md`: none (no BF-10xx row exists there; this follows the precedent of BF-1035 and BF-1037).
- **The AD ledger pair** is regenerated, never edited by hand:
  1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
  2. the same command with `--check` (exit 0);
  3. `tests/test_ad1184_ad_ledger.py` (in the focused command).
- The Builder lists every changed derived field in the build report. Expected: the snapshot's `captured_at`, `head` and `subject_count`, the report rows that repeat them, `PROGRESS.md:<line>` references shifted by one between P-1 (line 92) and P-3 (line 130) and by two below P-3; `DECISIONS.md:<line>` references shifted by one between P-2 (line 194) and P-4 (line 215) and by two below P-4, and possibly the BF ceiling row if the generator counts the DECISIONS bullet. Any non-derived change is a hard stop.

## 10. Verified Against Codebase (2026-12-03)

Read at worktree HEAD `16fe1bc6`. `git diff --stat 4089fb44 HEAD` shows only `scripts/bf_corpus.py` and `tests/test_ad1391_s6_bf_corpus.py`, so every cite below holds at `4089fb44`. The three rows at the end of the table were read at `1dda87fb` (2026-12-04).

| Cite | Evidence |
|---|---|
| `scripts/nightly_status.py:18-20` | docstring "With ``--check-merge`` it exits 3 when the last night is red" |
| `:49-53` | `STATUS_NAME = "status.json"`, `LEDGER_NAME = "nightly-ledger.jsonl"`, `EXIT_OK/EXIT_UNREADABLE/EXIT_RED` 0/2/3 |
| `:95` | `_REPLACE_ATTEMPTS = 5` |
| `:241-249` | `_parse_time`: None for a non-string, bad ISO or no zone |
| `:277-279` | `validate_status` refuses a `started_at` without a zone |
| `:353-384` | `write_status(path, status, *, replace=os.replace, sleep=time.sleep)`, retry loop |
| `:387-406` | `append_ledger`/`_append_line`; a torn tail is closed by the next append |
| `:409-424` | `read_status` returns `(None, [])` for a missing file |
| `:427-455` | `read_ledger` -> `_read_rows`: `errors="replace"`, missing file -> `([], 0)`, bad lines counted; other `OSError` propagates |
| `:458-463` | `last_green` (Section 2 anchor) |
| `:671-677` | `_bisect_report` catches `OSError` for the bisect ledger |
| `:729-732` | `_say` (Section 3 anchor) |
| `:744-746` | `--check-merge` help "exit 3 when the last night is red" |
| `:755-774` | `main`: status only; missing -> exit 0; `payload["verdict"] == "red"` -> 3 |
| `scripts/nightly_gate.py:84` | `ns = _load("_nightly_gate_status", ...)` |
| `:118` | `EXIT_RECORD_FAILED = 6` |
| `:493`, `:499` | `_begin` reads `status.json`; `run_id=started.strftime("%Y%m%d-%H%M%S")` |
| `:795-798` | `record_night`: `append_ledger` then `write_status` |
| `:801-817` | `_record_under_lock`: `except Exception` -> log, `EXIT_RECORD_FAILED` |
| `:830-833` | bisect only `if code == EXIT_RECORDED ... verdict == "red"` |
| `:989-992`, `:1240-1257` | `--stage bisect` reads the ledger, `nb.choose_range(rows, options.red_run_id)` |
| `scripts/nightly_bisect.py:176-190` | `choose_range`: the newest red row in file order when `red_run_id` is None |
| `tests/test_ad1391_nightly_status.py:36,44,56-131` | `ns`, `NOW`, `_status`, `_red`, `_skipped`, `_error` (`**changes`) |
| `:545-574` | `WRITERS`; `CHECK_CASES` "missing" -> "no status at"; `"check-merge" not in out` without the flag |
| `:678-681` | last test (Section 5 anchor) |
| `tests/test_ad1391_nightly_gate.py:40-41,230-260` | `ng`, `ns = ng.ns`; `_row(verdict, run_id, *, commit, **changes)` |
| `:721-734` | exit-6 test; its last two lines are the Section 6 anchor |
| `tests/test_ad1391_nightly_bisect.py:373-406` | `ns.main` on `status.json` only; `"bisect" not in out` for green |
| `tests/test_ad1391_s5_standing_orders.py:55,83,240,258` | rule `scripts/nightly_status.py --check-merge` exactly once; title `- **Nightly merge freeze (`; page pointer |
| `tests/test_standing_orders_layout.py:50,386-394` | governed files; duplicate-sentence detector |
| `.github/agents/orchestrator.agent.md:164` | "An exit 0 that writes ..." is `run_test_gate.py`'s, not this check's |
| `:166` | Section 7's two fragments, each found once (`grep -o`) |
| `docs/development/nightly-gate.md:9,20,114` | Section 8's three fragments, each found once; `:28` log path; `:86` exit 6; `:133-137` `--stage bisect` |
| `PROGRESS.md:82`, `DECISIONS.md:176` | P-1 and P-2 anchors, each found once |
| `docs/development/open-ads-report.md:32` | `BF-1037 \| BF-1038`: BF-1038 next and free |
| `scripts/bf_corpus.py:1390` | the `getattr` form |
| `tests/test_ad1391_s6_bf_corpus.py:1391-1406` | the `WriteOnly` precedent |
| `tests/test_ad1391_nightly_status.py:640-641`, `:644` | R-14's anchor, each line once (Grep count 2 for the two lines) |

## 11. Absence Verified (2026-12-03)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other code reads `status.json` for a merge decision | Grep `STATUS_NAME\|LEDGER_NAME` in `scripts/` | `nightly_gate.py:493` (streak counts), `:622`, `:797`, `:798`, `:989`; `nightly_status.py:49`, `:50`, `:755` | yes |
| No script, workflow or task calls `--check-merge` besides the orchestrator | Grep `check-merge\|check_merge` outside `prompts/` | CLAUDE.md:26, profile:166, DECISIONS:155,176, PROGRESS:72,81, nightly_status.py, nightly-gate.md:20,100,114, tests (bisect, status, s5:55) | yes: no `.ps1` or `.github/workflows` hit |
| No existing `ns.main` test writes a nightly ledger | Grep `ns\.main\(` in `tests/` (13 hits: bisect 4, status 9), each read at :373-406 and :558-641 | `write_status`/bisect ledger only | yes |
| The new names are free | Grep `LEDGER AHEAD\|ledger_ahead\|_ahead_line\|BF-1038` | only `open-ads-report.md:32` (ceiling row) | yes |
| `roadmap.md` has no BF-10xx row | Grep `BF-10[0-9][0-9]` count | 0 | yes |
| `bf_corpus.py`, `nightly_bisect.py` do not call the check | Grep `nightly_status` | comments only (`bf_corpus.py:1384`, `nightly_bisect.py:19`) | yes |
| No test pins `_say`'s line or calls `ns._say` | Grep `stdout\.encoding or\|nightly_status\._say\|ns\._say` outside `prompts/` | `nightly_status.py:731`, `run_test_gate.py:1040`, `gate_flake_record.py:402`, `bf_corpus.py:1384` (docstring) | yes |

## 12. Prior Art and Blind Spots

- **Internal.** DECISIONS.md:176 (S5) already sends exit 2 to the ledger's newest line by hand; this change applies the same rule in code, for a `status.json` that is readable but behind. P2a's `choose_range` (`nightly_bisect.py:176`) defines "newest" as the last row in file order; it is adopted (D1).
- **External.** The ledger is a write-ahead log and `status.json` a snapshot derived from it. A reader that trusts only the snapshot misses the log's tail, and the textbook remedy is to read the tail. No web search: this is ProbOS plumbing. `reference-projects.md` was not examined (a BF, not a design AD).
- **Blind spots, decided:**
  - A reader during an append sees a torn line, skips it, and agrees with `status.json`. If it reads in the milliseconds between the append and the replace, it blocks, which is correct: the red night is recorded.
  - A night that dies before its ledger line is complete is in neither file. This is pre-existing and unchanged; exit 6 or 1 in the task log is its only trace.
  - After an exit 6, the next night's `_begin` (:493) counts its streaks from the stale `status.json`. These are report-only counts. Considered, deferred: a note on #2040, no new BF.
  - If the clock is set back by more than a day, a red row can start before the record's night and does not block. This is accepted (D2).
  - The same direct `sys.stdout.encoding` read at `scripts/run_test_gate.py:1040` and `scripts/gate_flake_record.py:402`: not searched for callers. Considered, deferred: recorded on #1968 beside F2 to F4 and F7, to go with the next change to each file.

## 13. License posture

No new dependency. Standard library only; `ALLOWED_IMPORTS` (`tests/test_ad1391_nightly_status.py:644`) is unchanged.

## 14. What this does NOT change

`scripts/nightly_gate.py` (its write order, exit codes and bisect trigger); `describe`; the bisect report; the exit-2 path; `validate_status` and the record schema; the selected gate and the S5 status line; orchestrator line 164; DECISIONS.md:155; the live state root (`%LOCALAPPDATA%\ProbOS-gate`), which no test touches; `scripts/run_test_gate.py:1040` and `scripts/gate_flake_record.py:402` (the same direct `sys.stdout.encoding` read; outside #1968 F5).

## 15. Acceptance criteria

- A stale green `status.json` with a newer red ledger line exits 3 (T1, G1); a missing `status.json` with a red ledger line exits 3 (T2).
- Files that agree behave as today (T3). A newer ledger line that is green, skipped or error does not block (T4). An unreadable ledger does not hide a red `status.json` and never blocks alone (T6). An unreadable `status.json` still exits 2 without the ledger (T7).
- A writer without an `encoding` attribute prints `main`'s line as UTF-8 (T12; #1968 F5).
- Each behavior-changing case (T1, T2, T4-T6, T8, T10-T12, G1) fails on main's code and passes with the repair. T3, T7 and T9 are guards.
- All 13 mutation rows are killed by their named killer.
- P-3 and P-4 each land once, below their entry's last bullet.
- The focused command passes. The full gate `bf-1038` is green with its receipt. The PR body says `Refs #2040`.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Diff Reviewer: properties to verify

1. Under `--check-merge`, readable files containing a red night give exit 0 only when that red row is the ledger's and started at or before the night in `status.json`.
2. The ledger gives exit 3 only when its newest valid row is red; a missing, empty or unreadable ledger never gives 3 by itself. The exit-2 path returns before `read_ledger`.
3. For files that agree, every line printed is byte-identical to main's.
4. `nightly_gate.py` and existing test assertions are unchanged; no new import; ASCII only.
5. Every sentence in Sections 1, 7, 8 and 9 states only what the placed code checks (P-3 and P-4: what #2044's tests assert and its record holds; neither contains close, fix or resolve). The S5 rule `scripts/nightly_status.py --check-merge` still occurs exactly once in the profile, and no new sentence duplicates one in a governed file.
6. In Section 8a only `_say` changes: its encode/decode line is byte-identical, and the encoding is `getattr(sys.stdout, "encoding", None) or "utf-8"`. T12 asserts its writer has no `encoding`, goes through `main`, and keeps `\u2192` as an ASCII escape.
