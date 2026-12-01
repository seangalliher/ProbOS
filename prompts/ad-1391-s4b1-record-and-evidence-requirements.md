# AD-1391 S4b1 (#1968): the record and the gate evidence hold their types (S4b-R1 to S4b-R4)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01 about 06:15Z, the B2 batching decision (read-only consult b2plan)

**File in the repository:** `prompts/ad-1391-s4b1-record-and-evidence-requirements.md`. It is the first slice of batch **B2a** of AD-1391 part 1: **S4b1** (this prompt), then **S3a2** (`prompts/ad-1391-s3a2-gate-balance-serial-evidence.md`). Batch B2b, after B2a merges, is **S4b2** (`prompts/ad-1391-s4b-nightly-run-stage.md`) and **S4c** (`prompts/ad-1391-s4c-nightly-launcher.md`). The slicing into the two batches is decided in S4b2's section 2; B2a's gate is section 8 here.
**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`. **Number:** none allocated; AD-1391 is #1968's own.
**What it builds:** the four merge requirements carried to S4b by the S4a and S3a1 reviews (#1968 comments `7297493348`, `7299955572`, `7300903779`). The first writer of the record (S4b2) must not merge without S4b-R1 and S4b-R2, so this slice comes first.
**Base:** `526fbb3d8689e5779af9fd2b37533e71bf8ac5c4` (tree `d06eaf1acec424eebd60c6f4c697c938b2037b75`), the head of batch B1 (S4a and S3a1, merged with `main` at `efc50d4b`), not yet merged to `main`. Blobs at the base:
- `scripts/nightly_status.py` `5ebebcd7c9574e2b5fccc3d9c9cc708f3942fb78` (P-1, P-2, P-5 to P-7)
- `tests/test_ad1391_nightly_status.py` `d5f9dad20b11e0df6e61d7ffb886f4a57dce9c46` (P-3, P-4, P-8 to P-10)
- `scripts/run_test_gate.py` `1ae178ec6544102b99670746d0023fbdbb394648` (P-11 to P-13, P-16, P-17)
- `tests/test_ad1391_serial_pass.py` `0f51200582688db004a1bc2905a2d73c300f2efb` (P-14, P-15, P-18, P-19)
- `PROGRESS.md` `a7ad3c5ee5959c247e03a0b4852a9cb9d5ca6517` (P-20), `DECISIONS.md` `123e47150d1e71402aeffb8146128e771b715d57` (P-21)

**Estimated tests:** `tests/test_ad1391_nightly_status.py` 23 functions, **101 collected** (from 20 and 66); `tests/test_ad1391_serial_pass.py` 19 functions, **49 collected** (from 17 and 42). No other test file changes.
**Line endings:** every file above is `i/lf w/crlf` (`git ls-files --eol`). The blocks below are LF: match after normalising. All text is ASCII.

---

## 1. Problem

Four defects were found in review and carried to S4b, none reachable before S4b's writer exists or before a damaged evidence file appears:

- **S4b-R1.** `classify_manifest` returns green for exit 0 with `failed_nodeids` null (`scripts/nightly_status.py:179-184`: `if failed:` is false for None). `validate_status` then refuses that record (`:274-275`, "a green night records failed nodes"), so a classified green night cannot be written. Null is the wrapper's "unknown": its controller record was missing or unreadable (`scripts/run_test_gate.py:226-233`).
- **S4b-R2.** `validate_status` (`:228-281`) reads every field with `payload.get`, checks only some fields, and compares `schema_version` with `!=` (`:233`), so a record missing `receipt`, or holding `schema_version: True`, `tree: 17` or `started_at: "not a time"`, validates as `[]`. `read_ledger` (`:378`) keeps such a row, `last_green` (`:385-390`) returns it, and a caller that indexes its `receipt` raises `KeyError`.
- **S4b-R3.** Undecodable worker evidence raises `UnicodeDecodeError` instead of `RuntimeError`: `_count_lost_workers` catches only `OSError` on the read (`run_test_gate.py:1329-1332`) and only `json.JSONDecodeError` on each line (`:1336-1339`); the worker-file read in `_validate_collection_manifests` catches `(OSError, json.JSONDecodeError)` (`:1469-1474`). The serial worker-exit-log reader is the same function: `_validate_serial_pass` calls `_count_lost_workers(serial.worker_exit_log, expected_workers=1)` (`:1433`). The wrapper exits 5 either way (the outer `except Exception`, `:2695-2703`), but the error escapes the validator's `except RuntimeError` (`:2640-2642`), and a too-deeply nested line escapes as `RecursionError` the same way.
- **S4b-R4.** `_discard_controller_records` swallows an `OSError` from an unlink (`:1939-1943`) so it cannot replace the exception that ended the serial pass. No test plants a failing unlink, so no mutation row covers the `except OSError: pass`, and two code texts state the removal unconditionally: its docstring ("remove the run's controller records", `:1932-1938`) and `main`'s comment above the pre-assigned block ("leaves this block and no controller record", `:2553-2554`).

## 2. Solution

| Requirement | Change | Reach |
|---|---|---|
| S4b-R1 | `classify_manifest`: after the failed-nodes check, `if failed != []:` returns error, "the gate exited 0 without its failure record". Green needs `failed_nodeids == []`. | injected-only (an unreadable controller record at exit 0) |
| S4b-R2 | `validate_status` is rewritten: a record that lacks any of the 25 fields is refused on that alone (one problem, so no later rule indexes a missing key); every field holds its type (`schema_version` the int 1, no `bool` for any int, `started_at` parsed like `finished_at`, `tree` an object id, `vouched_from` a run id, the text, exit-code, seconds and sha256 fields by type, and the `map` block's four keys and types). Extra keys are not refused (a reader of a later schema version still reads `schema_version` first). | injected-only (a hand-edited record or a mistyped writer) |
| S4b-R3 | `_count_lost_workers` catches `(OSError, ValueError)` on the read and `(ValueError, RecursionError)` per line; the worker-file read catches `(OSError, ValueError, RecursionError)`. `UnicodeDecodeError` and `JSONDecodeError` are `ValueError`s. Messages are unchanged. | injected-only (a damaged worker file or log) |
| S4b-R4 | A test plants `unittest.mock.patch.object(Path, "unlink", side_effect=OSError)` inside `_discard_controller_records` and asserts the original exception, exit code and error survive, both records are tried, no receipt is written and the record stays. The two texts say "best-effort". | injected-only |

No requirement is added beyond the four. `RECORD_FIELDS` and `MAP_FIELDS` are new public constants (derived from the dataclasses, so they cannot drift); S4b2 does not use them, and a test pins them.

**Heavier designs rejected:** a JSON Schema or validation library (the record is 25 fields read by our own code, S4a section 2); reconstructing `NightlyStatus(**row)` in `read_ledger` (it would refuse extra keys, which a later schema may add); catching `Exception` in the evidence readers (it would turn a programming error into a refusal message).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On the base, apply P-1 to P-19 in order. Each SEARCH occurs once (section 13). |
| 2 | Builder | Run the focused command (section 6). |
| 3 | Builder | Run the mutation campaign (section 7); record each changed file's sha256 first. |
| 4 | Builder | Apply P-20 and P-21, regenerate the AD ledger pair (section 9), commit with explicit paths: `AD-1391 S4b1: the record and the gate evidence hold their types (Refs #1968)`. Run `git diff --cached --stat` first; stop on any unexpected file or one with more than 200 deletions. |
| 5 | Orchestrator | One consolidated focused check on the frozen candidate, then the Diff Reviewer (section 10). |

## 4. Builder: may and may not

**May:** wrap long lines; adjust comment and docstring wording, keeping every fact; order the new tests within their files.

**May not:**
- change a verdict rule, a problem string, an exit code, a field or a message to make a test pass (a mismatch is a hard stop for the Architect, with the actual and expected values);
- edit any file outside the header's list (plus the ledger pair), or any existing test outside P-3, P-4, P-8 to P-10, P-14, P-15, P-18 and P-19;
- create `scripts/nightly_gate.py` or touch `scripts/select_tests.py` (S4b2, S3a2);
- commit a mutant, a `.mutbak` file or a measurement file; stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop.

## 5. Implementation

### Section 1: S4b-R1, green only on an empty failure list (`scripts/nightly_status.py`, `tests/test_ad1391_nightly_status.py`)

**P-1** (`scripts/nightly_status.py`, the docstring of `classify_manifest`)

SEARCH:
```
    Error: an interrupted run, a changed tree, or a green exit that records failed nodes or
    wrote no receipt. Red: pytest exited 1 (failures) or 2 (a collection error), or the
    controller recorded failed nodes. Anything else that is not green is error.
```
REPLACE:
```
    Error: an interrupted run, a changed tree, or a green exit that records failed nodes, has
    no failure record or wrote no receipt. Red: pytest exited 1 (failures) or 2 (a collection
    error), or the controller recorded failed nodes. Anything else that is not green is error.
```

**P-2** (`scripts/nightly_status.py`)

SEARCH:
```
    if wrapper == 0:
        if failed:
            return Classification("error", "a green gate records failed nodes")
        if not receipt_written:
```
REPLACE:
```
    if wrapper == 0:
        if failed:
            return Classification("error", "a green gate records failed nodes")
        if failed != []:
            # AD-1391 S4b-R1 (#1968): null is the wrapper's "unknown" (its failure record was
            # missing or unreadable); only [] means that no node failed.
            return Classification("error", "the gate exited 0 without its failure record")
        if not receipt_written:
```

**P-3** (`tests/test_ad1391_nightly_status.py`, one classify case and the round-trip test)

SEARCH:
```
    pytest.param(
        _manifest(failed_nodeids=[NODE_A]), True, "error", "records failed nodes",
        id="green-exit-with-failures",
    ),
```
REPLACE:
```
    pytest.param(
        _manifest(failed_nodeids=[NODE_A]), True, "error", "records failed nodes",
        id="green-exit-with-failures",
    ),
    pytest.param(
        _manifest(failed_nodeids=None), True, "error", "without its failure record",
        id="green-exit-without-failure-record",
    ),
```

**P-4** (`tests/test_ad1391_nightly_status.py`, after `test_classify_reads_each_manifest_outcome`)

SEARCH:
```
    result = ns.classify_manifest(manifest, receipt_written=receipt)
    assert result.verdict == verdict
    assert reason in result.reason
```
REPLACE:
```
    result = ns.classify_manifest(manifest, receipt_written=receipt)
    assert result.verdict == verdict
    assert reason in result.reason


RECORDABLE = [case for case in CLASSIFY_CASES if case.values[2] != "busy"]


@pytest.mark.parametrize(("manifest", "receipt", "verdict", "reason"), RECORDABLE)
def test_every_classified_manifest_can_be_recorded(
    tmp_path: Path, manifest: dict[str, Any], receipt: bool, verdict: str, reason: str
) -> None:
    # AD-1391 S4b-R1 (#1968): every verdict classify_manifest gives is one the record accepts,
    # so the nightly can always write the night it classified.
    result = ns.classify_manifest(manifest, receipt_written=receipt)
    failed = manifest["failed_nodeids"]
    green = result.verdict == "green"
    status = _status(
        verdict=result.verdict,
        wrapper_exit_code=manifest["wrapper_exit_code"],
        pytest_exit_code=manifest["pytest_exit_code"],
        failed_nodeids=failed if isinstance(failed, list) else None,
        receipt=_status().receipt if green else None,
        receipt_sha256=RECEIPT_SHA if green else None,
        consecutive_error=1 if result.verdict == "error" else 0,
        error="" if green else result.reason,
    )
    ns.write_status(tmp_path / ns.STATUS_NAME, status)
    assert ns.read_status(tmp_path / ns.STATUS_NAME) == (status.payload(), [])
```

### Section 2: S4b-R2, the record holds every field and its type (`scripts/nightly_status.py`, `tests/test_ad1391_nightly_status.py`)

**P-5** (`scripts/nightly_status.py`, the import)

SEARCH:
```
from dataclasses import asdict, dataclass
```
REPLACE:
```
from dataclasses import asdict, dataclass, fields
```

**P-6** (`scripts/nightly_status.py`, the field constants, before `_is_object_id`)

SEARCH:
```
def _is_object_id(value: object) -> bool:
```
REPLACE:
```
#: AD-1391 S4b-R2 (#1968): the record's keys (``NightlyStatus``'s fields, in order: 25) and the
#: ``map`` block's. ``validate_status`` refuses a record that lacks any of them.
RECORD_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(NightlyStatus))
MAP_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(MapOutcome))


def _is_seconds(value: object) -> bool:
    """A JSON number of seconds: no ``bool``, not negative, finite (NaN fails every comparison)."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value < float("inf")
    )


def _is_object_id(value: object) -> bool:
```

**P-7** (`scripts/nightly_status.py`, `validate_status` whole)

SEARCH:
```
def validate_status(payload: object) -> list[str]:
    """Every rule the record breaks, one line each; [] when it is valid."""
    if not isinstance(payload, dict):
        return ["the record is not a JSON object"]
    problems: list[str] = []
    if payload.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version is not {SCHEMA_VERSION}")
    verdict = payload.get("verdict")
    if verdict not in VERDICTS:
        problems.append(f"verdict {verdict!r} is not one of {', '.join(VERDICTS)}")
    trigger = payload.get("trigger")
    if trigger not in TRIGGERS:
        problems.append(f"trigger {trigger!r} is not one of {', '.join(TRIGGERS)}")
    run_id = payload.get("run_id")
    if not (isinstance(run_id, str) and _RUN_ID.fullmatch(run_id)):
        problems.append("run_id is not YYYYMMDD-HHMMSS")
    commit = payload.get("commit")
    if commit is not None and not _is_object_id(commit):
        problems.append("commit is not an object id")
    for name in ("failed_nodeids", "flake_listed"):
        value = payload.get(name)
        if value is not None and not (
            isinstance(value, list) and all(isinstance(node, str) for node in value)
        ):
            problems.append(f"{name} is not a list of node ids")
    if _parse_time(payload.get("finished_at")) is None:
        problems.append("finished_at is not an ISO 8601 time with a zone")
    if not isinstance(payload.get("gate_ran"), bool):
        problems.append("gate_ran is not a boolean")
    if not isinstance(payload.get("error"), str):
        problems.append("error is not a string")
    for field, counted in _STREAKS:
        count = payload.get(field)
        if type(count) is not int or count < 0:
            problems.append(f"{field} is not a count")
        elif (verdict == counted) != (count > 0):
            problems.append(f"{field} does not match the verdict")
    block = payload.get("map")
    map_status = block.get("status") if isinstance(block, dict) else None
    if map_status not in MAP_STATUSES:
        problems.append(f"map status {map_status!r} is not one of {', '.join(MAP_STATUSES)}")
    elif map_status in VOUCHED_MAP_STATUSES and verdict != "green":
        problems.append("a map is vouched on a night that is not green")
    if verdict == "green":
        if not _is_object_id(commit):
            problems.append("a green night names no commit")
        if payload.get("failed_nodeids") != []:
            problems.append("a green night records failed nodes")
        sha = payload.get("receipt_sha256")
        if not (isinstance(sha, str) and _SHA256.fullmatch(sha)):
            problems.append("a green night has no receipt sha256")
    elif verdict == "red" and not _is_object_id(commit):
        problems.append("a red night names no commit")
    return problems
```
REPLACE:
```
def validate_status(payload: object) -> list[str]:
    """Every rule the record breaks, one line each; [] when it is valid.

    AD-1391 S4b-R2 (#1968): a record that lacks a field is refused on that alone, so every other
    rule reads a complete record, and every field must hold its type (no ``bool`` passes for an
    ``int``). Keys beyond the schema's are not refused.
    """
    if not isinstance(payload, dict):
        return ["the record is not a JSON object"]
    missing = [name for name in RECORD_FIELDS if name not in payload]
    if missing:
        return [f"the record lacks {', '.join(missing)}"]
    problems: list[str] = []
    schema = payload["schema_version"]
    if type(schema) is not int or schema != SCHEMA_VERSION:
        problems.append(f"schema_version is not {SCHEMA_VERSION}")
    verdict = payload["verdict"]
    if verdict not in VERDICTS:
        problems.append(f"verdict {verdict!r} is not one of {', '.join(VERDICTS)}")
    trigger = payload["trigger"]
    if trigger not in TRIGGERS:
        problems.append(f"trigger {trigger!r} is not one of {', '.join(TRIGGERS)}")
    run_id = payload["run_id"]
    if not (isinstance(run_id, str) and _RUN_ID.fullmatch(run_id)):
        problems.append("run_id is not YYYYMMDD-HHMMSS")
    for name in ("started_at", "finished_at"):
        if _parse_time(payload[name]) is None:
            problems.append(f"{name} is not an ISO 8601 time with a zone")
    for name in ("duration_seconds", "lock_wait_seconds"):
        if not _is_seconds(payload[name]):
            problems.append(f"{name} is not a number of seconds")
    if payload["gate_seconds"] is not None and not _is_seconds(payload["gate_seconds"]):
        problems.append("gate_seconds is not a number of seconds")
    commit = payload["commit"]
    for name in ("commit", "tree"):
        if payload[name] is not None and not _is_object_id(payload[name]):
            problems.append(f"{name} is not an object id")
    if not isinstance(payload["gate_ran"], bool):
        problems.append("gate_ran is not a boolean")
    vouched_from = payload["vouched_from"]
    if vouched_from is not None and not (
        isinstance(vouched_from, str) and _RUN_ID.fullmatch(vouched_from)
    ):
        problems.append("vouched_from is not a run id")
    for name in ("label", "receipt", "manifest"):
        if payload[name] is not None and not isinstance(payload[name], str):
            problems.append(f"{name} is not a string")
    for name in ("wrapper_exit_code", "pytest_exit_code"):
        if payload[name] is not None and type(payload[name]) is not int:
            problems.append(f"{name} is not an exit code")
    for name in ("failed_nodeids", "flake_listed"):
        value = payload[name]
        if value is not None and not (
            isinstance(value, list) and all(isinstance(node, str) for node in value)
        ):
            problems.append(f"{name} is not a list of node ids")
    sha = payload["receipt_sha256"]
    if sha is not None and not (isinstance(sha, str) and _SHA256.fullmatch(sha)):
        problems.append("receipt_sha256 is not a sha256")
    if not isinstance(payload["error"], str):
        problems.append("error is not a string")
    for field, counted in _STREAKS:
        count = payload[field]
        if type(count) is not int or count < 0:
            problems.append(f"{field} is not a count")
        elif (verdict == counted) != (count > 0):
            problems.append(f"{field} does not match the verdict")
    block = payload["map"]
    if not (isinstance(block, dict) and set(block) == set(MAP_FIELDS)):
        problems.append(f"map is not an object of {', '.join(MAP_FIELDS)}")
    else:
        map_status = block["status"]
        if map_status not in MAP_STATUSES:
            problems.append(f"map status {map_status!r} is not one of {', '.join(MAP_STATUSES)}")
        elif map_status in VOUCHED_MAP_STATUSES and verdict != "green":
            problems.append("a map is vouched on a night that is not green")
        if not isinstance(block["detail"], str):
            problems.append("map detail is not a string")
        for name in ("path", "vouched_at"):
            if block[name] is not None and not isinstance(block[name], str):
                problems.append(f"map {name} is not a string")
    if verdict == "green":
        if not _is_object_id(commit):
            problems.append("a green night names no commit")
        if payload["failed_nodeids"] != []:
            problems.append("a green night records failed nodes")
        if not (isinstance(sha, str) and _SHA256.fullmatch(sha)):
            problems.append("a green night has no receipt sha256")
    elif verdict == "red" and not _is_object_id(commit):
        problems.append("a red night names no commit")
    return problems
```

**P-8** (`tests/test_ad1391_nightly_status.py`, the sentinel, then the new single-rule cases)

SEARCH:
```
FACTORIES = {"green": _status, "red": _red, "skipped": _skipped, "error": _error}
```
REPLACE:
```
#: A VALIDATE_CASES value that deletes the field instead of setting it (S4b-R2).
MISSING = object()
FACTORIES = {"green": _status, "red": _red, "skipped": _skipped, "error": _error}
```

**P-9** (`tests/test_ad1391_nightly_status.py`, the end of `VALIDATE_CASES` and the test body)

SEARCH:
```
    pytest.param("green", "gate_ran", "yes", "gate_ran is not a boolean", id="gate-ran"),
]


@pytest.mark.parametrize(("base", "field", "value", "fragment"), VALIDATE_CASES)
def test_validate_status_refuses_one_rule_at_a_time(
    base: str, field: str, value: Any, fragment: str
) -> None:
    payload = FACTORIES[base]().payload()
    assert ns.validate_status(payload) == []
    payload[field] = value
    problems = ns.validate_status(payload)
    assert len(problems) == 1 and fragment in problems[0], problems
```
REPLACE:
```
    pytest.param("green", "gate_ran", "yes", "gate_ran is not a boolean", id="gate-ran"),
    # AD-1391 S4b-R2 (#1968): every field is present and holds its type.
    pytest.param("green", "receipt", MISSING, "the record lacks receipt", id="missing-key"),
    pytest.param("green", "schema_version", True, "schema_version is not 1", id="schema-bool"),
    pytest.param(
        "green", "started_at", "not a time", "started_at is not an ISO 8601 time with a zone",
        id="started-at",
    ),
    pytest.param("green", "tree", 17, "tree is not an object id", id="tree"),
    pytest.param(
        "green", "duration_seconds", True, "duration_seconds is not a number of seconds",
        id="duration-bool",
    ),
    pytest.param(
        "skipped", "lock_wait_seconds", -1.0, "lock_wait_seconds is not a number of seconds",
        id="lock-wait-negative",
    ),
    pytest.param(
        "green", "gate_seconds", "1500", "gate_seconds is not a number of seconds",
        id="gate-seconds",
    ),
    pytest.param(
        "green", "wrapper_exit_code", True, "wrapper_exit_code is not an exit code",
        id="wrapper-exit-bool",
    ),
    pytest.param(
        "red", "pytest_exit_code", "1", "pytest_exit_code is not an exit code",
        id="pytest-exit-text",
    ),
    pytest.param(
        "green", "vouched_from", "yesterday", "vouched_from is not a run id", id="vouched-from"
    ),
    pytest.param("green", "label", 7, "label is not a string", id="label"),
    pytest.param("green", "receipt", 7, "receipt is not a string", id="receipt"),
    pytest.param("error", "manifest", ["m.json"], "manifest is not a string", id="manifest"),
    pytest.param("red", "receipt_sha256", "abc", "receipt_sha256 is not a sha256", id="receipt-sha"),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": ""},
        "map is not an object of status, detail, path, vouched_at", id="map-keys",
    ),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": None, "path": None, "vouched_at": None},
        "map detail is not a string", id="map-detail",
    ),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": "", "path": 7, "vouched_at": None},
        "map path is not a string", id="map-path",
    ),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": "", "path": None, "vouched_at": 7},
        "map vouched_at is not a string", id="map-vouched-at",
    ),
    pytest.param(
        "skipped", "consecutive_skipped", True, "consecutive_skipped is not a count",
        id="streak-bool",
    ),
]


@pytest.mark.parametrize(("base", "field", "value", "fragment"), VALIDATE_CASES)
def test_validate_status_refuses_one_rule_at_a_time(
    base: str, field: str, value: Any, fragment: str
) -> None:
    payload = FACTORIES[base]().payload()
    assert ns.validate_status(payload) == []
    if value is MISSING:
        del payload[field]
    else:
        payload[field] = value
    problems = ns.validate_status(payload)
    assert len(problems) == 1 and fragment in problems[0], problems
```

**P-10** (`tests/test_ad1391_nightly_status.py`, two tests at the end of the file)

SEARCH:
```
    assert imported <= ALLOWED_IMPORTS, sorted(imported - ALLOWED_IMPORTS)
```
REPLACE:
```
    assert imported <= ALLOWED_IMPORTS, sorted(imported - ALLOWED_IMPORTS)


def test_a_ledger_row_missing_a_field_is_not_read(tmp_path: Path) -> None:
    # AD-1391 S4b-R2 (#1968): a row without its receipt used to validate, and a caller that
    # indexed its receipt raised KeyError. It is a bad line now, and last_green skips it.
    path = tmp_path / ns.LEDGER_NAME
    ns.append_ledger(path, _status(run_id="20261130-010000"))
    broken = _status(run_id="20261201-010000").payload()
    del broken["receipt"]
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(broken) + "\n")
    rows, bad = ns.read_ledger(path)
    assert bad == 1 and [row["run_id"] for row in rows] == ["20261130-010000"]
    assert ns.last_green(rows)["receipt"] == _status().receipt


def test_the_record_has_the_schemas_25_fields() -> None:
    names = tuple(field.name for field in dataclasses.fields(ns.NightlyStatus))
    assert ns.RECORD_FIELDS == names and len(names) == 25
    assert ns.MAP_FIELDS == ("status", "detail", "path", "vouched_at")
```

Section 1's P-3 and P-4 come before P-8 to P-10 in the file; each anchor is distinct, so the order of application does not matter.

### Section 3: S4b-R3, undecodable worker evidence is a `RuntimeError` (`scripts/run_test_gate.py`, `tests/test_ad1391_serial_pass.py`)

**P-11** (`scripts/run_test_gate.py`, `_count_lost_workers`, the read)

SEARCH:
```
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise RuntimeError(f"pytest wrote no readable worker exit log: {path}: {exc}") from exc
```
REPLACE:
```
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError) as exc:
        # AD-1391 S4b-R3 (#1968): an undecodable log (UnicodeDecodeError) is unreadable too.
        raise RuntimeError(f"pytest wrote no readable worker exit log: {path}: {exc}") from exc
```

**P-12** (`scripts/run_test_gate.py`, `_count_lost_workers`, each line)

SEARCH:
```
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"worker exit log line {number} is not JSON: {path}") from exc
```
REPLACE:
```
        try:
            record = json.loads(line)
        except (ValueError, RecursionError) as exc:
            # AD-1391 S4b-R3 (#1968): a line nested too deeply to parse is not JSON either.
            raise RuntimeError(f"worker exit log line {number} is not JSON: {path}") from exc
```

**P-13** (`scripts/run_test_gate.py`, the worker-file read in `_validate_collection_manifests`)

SEARCH:
```
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(
                f"pytest collection evidence is unreadable: {path}: {exc}"
            ) from exc
```
REPLACE:
```
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError) as exc:
            # AD-1391 S4b-R3 (#1968): undecodable or too deeply nested evidence is refused here,
            # as unreadable evidence is, not by the decoder's own exception.
            raise RuntimeError(
                f"pytest collection evidence is unreadable: {path}: {exc}"
            ) from exc
```

The serial worker-exit-log reader needs no change of its own: `_validate_serial_pass` reads that log through `_count_lost_workers` (`run_test_gate.py:1433`), so P-11 and P-12 cover it. Its gw0 read already catches `(OSError, ValueError, RecursionError)` (`:1394-1399`).

**P-14** (`tests/test_ad1391_serial_pass.py`, `_validate` breaks one file after writing a valid run)

SEARCH:
```
def _validate(gate: ModuleType, tmp_path: Path, spec: dict[str, Any]) -> Any:
    parallel = tmp_path / "run.collection-workers"
    for worker_id, worker in spec["parallel"].items():
        _write_worker(gate, parallel, worker_id, collected=COLLECTED, **worker)
    serial_dir = tmp_path / "run-serial.collection-workers"
    _write_worker(gate, serial_dir, "gw0", **spec["serial"])
    if spec["serial_extra_worker"]:
        _write_worker(gate, serial_dir, "gw1", **spec["serial"])
    serial_log = _exit_log(
        tmp_path / "run-serial.workers.jsonl", "gw0", error="Not properly terminated" if spec["serial_lost"] else None
    )
    serial = (
        gate.SerialEvidence(
            collection_dir=serial_dir, worker_exit_log=serial_log, junit_totals=_totals(gate, spec["serial_junit"])
        )
        if spec["serial_given"]
        else None
    )
    return gate._validate_collection_manifests(
        parallel,
        tmp_path / "run.collection.json",
        expected_workers=2,
        required_test_files=set(),
        junit_totals=_totals(gate, spec["merged_junit"]),
        worker_exit_log=_exit_log(tmp_path / "run.workers.jsonl", "gw0", "gw1"),
        serial=serial,
        serial_process_timing=spec["requested"],
    )
```
REPLACE:
```
def _validate(
    gate: ModuleType,
    tmp_path: Path,
    spec: dict[str, Any],
    *,
    plant: Callable[[Path], object] | None = None,
) -> Any:
    parallel = tmp_path / "run.collection-workers"
    for worker_id, worker in spec["parallel"].items():
        _write_worker(gate, parallel, worker_id, collected=COLLECTED, **worker)
    serial_dir = tmp_path / "run-serial.collection-workers"
    _write_worker(gate, serial_dir, "gw0", **spec["serial"])
    if spec["serial_extra_worker"]:
        _write_worker(gate, serial_dir, "gw1", **spec["serial"])
    serial_log = _exit_log(
        tmp_path / "run-serial.workers.jsonl", "gw0", error="Not properly terminated" if spec["serial_lost"] else None
    )
    serial = (
        gate.SerialEvidence(
            collection_dir=serial_dir, worker_exit_log=serial_log, junit_totals=_totals(gate, spec["serial_junit"])
        )
        if spec["serial_given"]
        else None
    )
    worker_exit_log = _exit_log(tmp_path / "run.workers.jsonl", "gw0", "gw1")
    if plant is not None:
        plant(tmp_path)  # AD-1391 S4b-R3: break one evidence file of an otherwise valid run
    return gate._validate_collection_manifests(
        parallel,
        tmp_path / "run.collection.json",
        expected_workers=2,
        required_test_files=set(),
        junit_totals=_totals(gate, spec["merged_junit"]),
        worker_exit_log=worker_exit_log,
        serial=serial,
        serial_process_timing=spec["requested"],
    )
```

**P-15** (`tests/test_ad1391_serial_pass.py`, the R3 test after the refusal test)

SEARCH:
```
@pytest.mark.parametrize("case", sorted(_REFUSALS))
def test_the_partition_proof_refuses_each_broken_premise(gate: ModuleType, tmp_path: Path, case: str) -> None:
    breaks, message = _REFUSALS[case]
    spec = _spec()
    breaks(spec)

    with pytest.raises(RuntimeError) as refused:
        _validate(gate, tmp_path, spec)

    assert message in str(refused.value), str(refused.value)
```
REPLACE:
```
@pytest.mark.parametrize("case", sorted(_REFUSALS))
def test_the_partition_proof_refuses_each_broken_premise(gate: ModuleType, tmp_path: Path, case: str) -> None:
    breaks, message = _REFUSALS[case]
    spec = _spec()
    breaks(spec)

    with pytest.raises(RuntimeError) as refused:
        _validate(gate, tmp_path, spec)

    assert message in str(refused.value), str(refused.value)


# AD-1391 S4b-R3 (#1968): worker evidence that cannot be decoded or parsed is refused as RuntimeError, never by
# the decoder's own exception. Each case: (the planted file, its bytes, the head of the refusal).
_TOO_DEEP = b"[" * 100_000 + b"\n"
_UNDECODABLE_LOG = b'{"event": "down", "worker": "gw0", "error": null}\n\xff\xfe\n'
_EVIDENCE_FAULTS: dict[str, tuple[str, bytes, str]] = {
    "worker-file-undecodable": (
        "run.collection-workers/gw1.json",
        b"\xff\xfe",
        "pytest collection evidence is unreadable",
    ),
    "worker-file-too-deep": ("run.collection-workers/gw1.json", _TOO_DEEP, "pytest collection evidence is unreadable"),
    "exit-log-undecodable": ("run.workers.jsonl", _UNDECODABLE_LOG, "pytest wrote no readable worker exit log"),
    "exit-log-too-deep": ("run.workers.jsonl", _TOO_DEEP, "worker exit log line 1 is not JSON"),
    "serial-exit-log-undecodable": (
        "run-serial.workers.jsonl",
        _UNDECODABLE_LOG,
        "pytest wrote no readable worker exit log",
    ),
}


@pytest.mark.parametrize("case", sorted(_EVIDENCE_FAULTS))
def test_undecodable_worker_evidence_is_refused_as_a_runtime_error(
    gate: ModuleType, tmp_path: Path, case: str
) -> None:
    relative, content, message = _EVIDENCE_FAULTS[case]

    with pytest.raises(RuntimeError) as refused:
        _validate(gate, tmp_path, _spec(), plant=lambda root: (root / relative).write_bytes(content))

    assert str(refused.value).startswith(message), str(refused.value)
    assert Path(relative).name in str(refused.value)
```

### Section 4: S4b-R4, the record removal is best-effort, and a test says so (`scripts/run_test_gate.py`, `tests/test_ad1391_serial_pass.py`)

**P-16** (`scripts/run_test_gate.py`, the docstring of `_discard_controller_records`)

SEARCH:
```
    """AD-1391 S3a (#1968): remove the run's controller records after a serial pass that did not complete.

    The parallel run's records alone are not the run's, and a merge may have been cut short, so the run has
    no record (property (d)). Called while an exception propagates, so an OSError here is swallowed: it must
    not replace that exception (an interruption stays an interruption), and the gate fails with no receipt
    either way.
    """
```
REPLACE:
```
    """AD-1391 S3a (#1968): try to remove the run's controller records after a serial pass that did not complete.

    The parallel run's records alone are not the run's, and a merge may have been cut short, so the run should
    have no record (property (d)). The removal is best-effort (S4b-R4): it runs while an exception propagates,
    so an OSError from an unlink is swallowed rather than replace that exception (an interruption stays an
    interruption), and a record it could not remove stays on disk. The gate fails with no receipt either way.
    """
```

**P-17** (`scripts/run_test_gate.py`, `main`'s comment above the pre-assigned block)

SEARCH:
```
                                # A serial pass that raises (an interruption, a fault) leaves this block and no
                                # controller record: the parallel run's records alone are not the run's.
```
REPLACE:
```
                                # A serial pass that raises (an interruption, a fault) leaves this block, and its
                                # controller records are removed best-effort: the parallel run's alone are not the
                                # run's.
```

**P-18** (`tests/test_ad1391_serial_pass.py`, the import)

SEARCH:
```
from typing import Any
```
REPLACE:
```
from typing import Any
from unittest import mock
```

**P-19** (`tests/test_ad1391_serial_pass.py`, the R4 test after the raised-pass test)

SEARCH:
```
    assert _lines(manifest_path.with_name(f"{stem}-serial.passed.jsonl")) == [
        "tests/test_timed.py::test_timed_marked",
        "tests/test_whole.py::test_whole_one",
        "tests/test_whole.py::test_whole_two",
    ], "the serial pass ran to its end before the exception"
```
REPLACE:
```
    assert _lines(manifest_path.with_name(f"{stem}-serial.passed.jsonl")) == [
        "tests/test_timed.py::test_timed_marked",
        "tests/test_whole.py::test_whole_one",
        "tests/test_whole.py::test_whole_two",
    ], "the serial pass ran to its end before the exception"


@pytest.mark.parametrize(
    ("raised", "wrapper_exit", "error"),
    [(KeyboardInterrupt, 130, "Interrupted"), (OSError, 5, "OSError: planted")],
    ids=["interrupted", "faulted"],
)
def test_a_failing_record_removal_keeps_the_serial_pass_exception(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    raised: type[BaseException],
    wrapper_exit: int,
    error: str,
) -> None:
    # AD-1391 S4b-R4 (#1968): removing the controller records is best-effort. An unlink that fails while the
    # serial pass's exception propagates must not replace that exception: the run keeps its exit code and its
    # error, tries both records and writes no receipt.
    repo = _planted_repo(tmp_path, PLAIN, TIMED, WHOLE)
    real_run = gate._run_streaming_command
    real_discard = gate._discard_controller_records
    attempts: list[int] = []

    def run_then_raise(command: list[str], **kwargs: Any) -> int:
        exit_code = real_run(command, **kwargs)
        if any(part.startswith("--junitxml=") and part.endswith("-serial.xml") for part in command):
            raise raised("planted")
        return exit_code

    def discard_with_a_failing_unlink(collection_dir: Path) -> None:
        with mock.patch.object(Path, "unlink", side_effect=OSError) as unlink:
            real_discard(collection_dir)
        attempts.append(unlink.call_count)

    monkeypatch.setattr(gate, "_run_streaming_command", run_then_raise)
    monkeypatch.setattr(gate, "_discard_controller_records", discard_with_a_failing_unlink)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(
        gate, repo, monkeypatch, "unlink-fails", serial=True
    )

    assert attempts == [2], "both records were tried, the second after the first unlink failed"
    assert exit_code == wrapper_exit and not receipt_path.exists()
    assert (manifest["wrapper_exit_code"], manifest["pytest_exit_code"]) == (wrapper_exit, wrapper_exit)
    assert manifest["interrupted"] is (raised is KeyboardInterrupt)
    assert manifest["error"] == error
    stem = manifest_path.name[: -len(".json")]
    assert manifest_path.with_name(f"{stem}.passed.jsonl").exists(), "a record it could not remove stays"
```

The label is `unlink-fails`, not one holding `-serial`: a label that holds `-serial` makes every file of the run match a `<stem>-serial` prefix test (S3a1's first build stopped on it). The patch is active only inside the planted `_discard_controller_records`, so no other unlink of the run is affected.

## 6. Tests (named) and the focused command

| Test | Property | Kills |
|---|---|---|
| `test_classify_reads_each_manifest_outcome[green-exit-without-failure-record]` | exit 0 with null failed nodes is error | M1 |
| `test_every_classified_manifest_can_be_recorded` (13 cases) | every non-busy verdict round-trips through `write_status` and `read_status` | M1 |
| `test_validate_status_refuses_one_rule_at_a_time` (19 new cases) | one single-rule case per added check; each base is valid first | M2 to M15, M20 to M22 |
| `test_a_ledger_row_missing_a_field_is_not_read` | the motivating repro of S4b-R2 | M2 |
| `test_the_record_has_the_schemas_25_fields` | `RECORD_FIELDS` and `MAP_FIELDS` follow the dataclasses | (pin) |
| `test_undecodable_worker_evidence_is_refused_as_a_runtime_error` (5 cases) | each reader of S4b-R3, undecodable and too deep | M16 to M18 |
| `test_a_failing_record_removal_keeps_the_serial_pass_exception` (2 cases) | S4b-R4 | M19 |

Counts: `tests/test_ad1391_nightly_status.py` collects 66 at the base; the classify test gains 1 case and the validate test 19 (86), and the three new functions add 13 + 1 + 1: **101**. `tests/test_ad1391_serial_pass.py`: 42 + 5 + 2 = **49**.

**Focused command** (Builder after section 5; orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_status.py tests/test_ad1391_serial_pass.py tests/test_bf1006_gate_worker_exit_log.py tests/test_run_test_gate.py tests/test_ad1270f_duration_scheduler.py tests/test_standing_orders_layout.py -q -n 0 -p no:randomly
```
Expected: all pass; the two edited files collect 101 and 49. `tests/test_bf1006_gate_worker_exit_log.py:131-138` pins `_count_lost_workers`' refusal texts (unchanged); `tests/test_run_test_gate.py` and `tests/test_ad1270f_duration_scheduler.py` are the other callers of `_validate_collection_manifests`; `tests/test_standing_orders_layout.py` scans `scripts/` and `tests/` for retired names (`:161`).

## 7. Mutation rows

The Architect did not run these (a drafting call, no pytest). Mutate one line in place, keeping a `.mutbak`, run the focused command's first two files (plus `tests/test_bf1006_gate_worker_exit_log.py` for M16 and M17), and restore. A cell names the tests the row is expected to fail: the row is killed by at least those. **One campaign of record:** record the sha256 of the four edited files first; if the committed files match, the orchestrator does not repeat it.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S4b1-M0 | none | all pass (101 and 49) |
| S4b1-M1 | P-2: `if failed != []:` becomes `if False:` | `green-exit-without-failure-record` in both the classify and the recordable test |
| S4b1-M2 | P-7: `if missing:` becomes `if False:` | `missing-key` (a `KeyError`), the ledger test |
| S4b1-M3 | P-7: `if type(schema) is not int or schema != SCHEMA_VERSION:` becomes `if schema != SCHEMA_VERSION:` | `schema-bool` |
| S4b1-M4 | P-7: `for name in ("started_at", "finished_at"):` becomes `for name in ("finished_at",):` | `started-at` |
| S4b1-M5 | P-6: delete `and not isinstance(value, bool)` | `duration-bool` |
| S4b1-M6 | P-6: `and 0 <= value < float("inf")` becomes `and value < float("inf")` | `lock-wait-negative` |
| S4b1-M7 | P-7: the `gate_seconds` condition becomes `if False:` | `gate-seconds` |
| S4b1-M8 | P-7: `for name in ("commit", "tree"):` becomes `for name in ("commit",):` | `tree` |
| S4b1-M9 | P-7: `if vouched_from is not None and not (` becomes `if False and not (` | `vouched-from` |
| S4b1-M10 | P-7: `for name in ("label", "receipt", "manifest"):` becomes `for name in ("label", "receipt"):` | `manifest` |
| S4b1-M11 | P-7: `type(payload[name]) is not int` becomes `not isinstance(payload[name], int)` | `wrapper-exit-bool` |
| S4b1-M12 | P-7: `if sha is not None and not (` becomes `if False and not (` | `receipt-sha` |
| S4b1-M13 | P-7: `isinstance(block, dict) and set(block) == set(MAP_FIELDS)` becomes `isinstance(block, dict)` | `map-keys` (a `KeyError`) |
| S4b1-M14 | P-7: `if not isinstance(block["detail"], str):` becomes `if False:` | `map-detail` |
| S4b1-M15 | P-7: `for name in ("path", "vouched_at"):` becomes `for name in ("path",):` | `map-vouched-at` |
| S4b1-M16 | P-11: `except (OSError, ValueError) as exc:` becomes `except OSError as exc:` | `exit-log-undecodable`, `serial-exit-log-undecodable` |
| S4b1-M17 | P-12: `except (ValueError, RecursionError) as exc:` becomes `except json.JSONDecodeError as exc:` | `exit-log-too-deep` |
| S4b1-M18 | P-13: `except (OSError, ValueError, RecursionError) as exc:` becomes `except (OSError, json.JSONDecodeError) as exc:` | `worker-file-undecodable`, `worker-file-too-deep` |
| S4b1-M19 | `_discard_controller_records`: the `pass` under `except OSError:` becomes `raise` | both cases of the R4 test (`attempts` stays empty; `interrupted` exits 5; `faulted` records `OSError: `) |
| S4b1-M20 | S4a-M16 at its new place: `elif (verdict == counted) != (count > 0):` becomes `elif False:` | `skipped-zero`, `green-counted`, `error-zero`, `green-error-counted` |
| S4b1-M21 | S4a-M23 at its new place: delete `if payload["failed_nodeids"] != []:` and its `append` | `green-failures` |
| S4b1-M22 | S4a-M25: delete `("consecutive_error", "error"),` from `_STREAKS` | `error-zero`, `green-error-counted`, `error-count` |

M20 to M22 rerun S4a's rows whose lines P-7 rewrote; the other S4a rows stand.

## 8. Gate and completion (batch B2a)

Batch B2a is this slice, then S3a2 (S4b2's section 2). The orchestrator runs every step here, once both slices are reviewed and committed and `main` is merged in.

1. **The batch's broad gate, once, without the flag**, as every per-change gate runs:
   `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-b2a --receipt logs/gates/ad-1391-b2a.receipt.json`
   with the default 12 workers, or a lower count (8) only when the orchestrator's **Gate workers** rule (`.github/agents/orchestrator.agent.md`) calls for it on the host's commit charge, with the count and its reason recorded in the gate report. Accept only exit 0, a valid receipt, `failed_nodeids == []` and `tested_tree` equal to `git rev-parse HEAD^{tree}`.
2. **S3a2 on real flagged artefacts:** S3a2's section 8 (B1's demo gate, kept outside the repository). It reads them and writes nothing into the worktree, so the gate of step 1 stands; `git status --porcelain` is empty after it.
3. **Then** push one PR for B2a (`Refs #1968`). **#1968:** S4b-R1 to S4b-R4 and S3a2 are ticked when B2a merges. B2b (S4b2, S4c) starts from `main` after that merge.

## 9. Tracking

**P-20** (`PROGRESS.md`; the SEARCH is two lines, the empty line 25 and line 26, so the bullet joins the end of AD-1391's entry whatever bullets precede it)

SEARCH:
```

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```
REPLACE:
```
- **S4b1, the record and the gate evidence hold their types (the S4a and S3a1 review carry-overs).** `classify_manifest` reads green only when the gate recorded `failed_nodeids == []`; exit 0 with no failure record is error. `validate_status` refuses a record that lacks any of its 25 fields or holds a value outside its type, so a ledger row without its receipt is a bad line, never a row a caller indexes. Undecodable or too deeply nested worker evidence is refused as `RuntimeError`, as unreadable evidence already was, and a test pins that a failing unlink after a serial pass that raised keeps the original exception. Contract `prompts/ad-1391-s4b1-record-and-evidence-requirements.md`.

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```

**P-21** (`DECISIONS.md`, before the `Shadow-only` bullet of AD-1391)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S4b1: a record is checked whole before anything reads it.* A record that lacks a field is refused on that alone, and every field must hold its type, so `read_ledger` never returns a row a caller cannot index. A green night needs `failed_nodeids == []`: null is the wrapper's "unknown", and an unknown failure list is no evidence of a green night.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

**The AD ledger pair** is regenerated, never hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: the `PROGRESS.md:<line>` references P-20 shifts and the snapshot's `captured_at`, `head` and `subject_count`. Anything else is a hard stop. `docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

- **(a) R1.** Exit 0 classifies green only with `failed_nodeids == []` and the receipt; null or a non-list is error with "without its failure record"; a non-empty list keeps "records failed nodes".
- **(b) R2.** `validate_status` returns exactly one problem when keys are missing; every other rule indexes the payload only after that check; `RECORD_FIELDS` and `MAP_FIELDS` derive from the dataclasses; no `bool` passes an int or seconds field; extra keys pass. Every case in `VALIDATE_CASES` breaks one rule on a valid base.
- **(c) R3.** The three `except` clauses widen only to `ValueError` and `RecursionError`; the refusal texts are unchanged, so `test_bf1006_gate_worker_exit_log.py` and S3a1's refusal tests still match. `json` stays imported and used.
- **(d) R4.** Only the docstring and comment change in the wrapper's R4 code; the test's patch is scoped to the planted discard call; the mutant `raise` is killed.
- **(e) Consumers.** S4b2's `nightly_gate.py` builds every record through `NightlyStatus` and must pass the stricter `validate_status`; S4a's CLI and `--check-merge` read `status.json` through it (an invalid record exits 2, unchanged).
- **(f) Scope.** No other file; no test outside the listed hunks; trackers and ledger pair only as section 9 says.

## 11. What this does NOT change

The record's schema, `schema_version`, the verdict table outside the exit-0 branch, the CLI, exit codes, `write_status`, `append_ledger`; the wrapper's behaviour on valid evidence, its exit codes, receipt, manifest and lock; `scripts/select_tests.py`; any standing order; nothing under `src/probos` (no vessel restart).

## 12. Acceptance criteria

1. P-1 to P-21 each match once at the base; the ledger regenerates with `--check` exit 0 and `tests/test_ad1184_ad_ledger.py` passes.
2. The focused command passes; the two edited test files collect 101 and 49.
3. S4b1-M1 to M22 are killed as section 7 says (the campaign of record).
4. Only the six files of the header and the ledger pair change; no `.mutbak` remains.
5. Section 8's steps 1 and 2 pass, run by the orchestrator, for batch B2a.
6. Section 10's properties hold.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-01, at `526fbb3d`)

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs | `git rev-parse HEAD HEAD^{tree} HEAD:<each file>` | as in the header |
| line endings | `git ls-files --eol <the six files>` | `i/lf w/crlf` for all |
| R1 defect | read `scripts/nightly_status.py:179-184`, `:274-275` | `if failed:` then `if not receipt_written:` then green; `a green night records failed nodes` |
| null means unknown | read `scripts/run_test_gate.py:226-233` | "null when pytest did not run or left no record" |
| R2 defect | read `nightly_status.py:228-281`, `:362-390` | `payload.get` throughout; `!= SCHEMA_VERSION`; `read_ledger` keeps rows `validate_status` passes; `last_green` returns the row |
| fields of the record | read `nightly_status.py:95-146` | `MapOutcome` 4 fields; `NightlyStatus` 25 with `schema_version` last |
| test imports | read `tests/test_ad1391_nightly_status.py:9-20` | `dataclasses`, `json` imported |
| existing cases | read `tests/test_ad1391_nightly_status.py:147-224`, `:389-452` | 14 classify cases (2 busy), 19 validate cases |
| R3 readers | read `run_test_gate.py:1319-1357`, `:1394-1399`, `:1433`, `:1468-1474` | `except OSError`, `except json.JSONDecodeError`; the serial log via `_count_lost_workers`; gw0 read catches `(OSError, ValueError, RecursionError)` |
| where R3's exception lands | read `run_test_gate.py:2624-2642`, `:2695-2703` | the validator call catches only `RuntimeError`; the outer `except Exception` gives exit 5 |
| R4 texts and code | read `run_test_gate.py:1931-1943`, `:2552-2579` | docstring "remove the run's controller records"; `except OSError: pass`; comment "leaves this block and no controller record"; `except BaseException: _discard_controller_records(collection_dir); raise` |
| raised-pass exit codes | read `run_test_gate.py:2315-2351`, `:991-994`, `:2685-2703` | `_execute_phase` records 130 or 5 and re-raises; `error = f"{type(exc).__name__}: {_exception_text(exc)}"`; `"Interrupted"` |
| the existing raised-pass test | read `tests/test_ad1391_serial_pass.py:353-400` | `run_then_raise` on `-serial.xml`; label `serial-raised`; asserts `<stem>.passed.jsonl` removed |
| test helpers and counts | read `tests/test_ad1391_serial_pass.py:12-26`, `:151-170`, `:475-502`, `:600-609`, `:690-715` | `Callable` imported; `_run_gate`; `_validate`; 16 refusals and 9 record cases: 13 + 2 + 16 + 2 + 9 = 42 |
| the R3 log refusal pins | read `tests/test_bf1006_gate_worker_exit_log.py:131-138` | `pytest.raises(RuntimeError, match=match)` |
| retired-name scan covers scripts and tests | read `tests/test_standing_orders_layout.py:154`, `:161` | `_SCANNED_TREES = (".github", "scripts", "src", "tests")` |
| tracker anchors | grep `^\*\*#1905 F5 \(2026-11-30\)` and `^- \*Shadow-only\.\* No gate` in `*.md` | `PROGRESS.md:26`, `DECISIONS.md:60` (the other hits are in `prompts/`) |

**Each SEARCH occurs exactly once at the base** (grep, this worktree):
- P-1 `a green exit that records failed nodes or` (`nightly_status.py:162`); P-2 `return Classification("error", "a green gate records failed nodes")` (`:181`); P-5 `from dataclasses import asdict, dataclass` (`:33`); P-6 `def _is_object_id(value: object) -> bool:` (`:213`); P-7 `def validate_status(payload: object) -> list[str]:` (`:228`).
- P-3 `id="green-exit-with-failures"` (test `:152`); P-4 `assert reason in result.reason` (`:233`); P-8 `FACTORIES = {"green": _status` (`:389`); P-9 `id="gate-ran"` (`:440`); P-10 `assert imported <= ALLOWED_IMPORTS` (`:571`).
- P-11 `pytest wrote no readable worker exit log` (`run_test_gate.py:1332`); P-12 `except json.JSONDecodeError as exc:` (`:1338`); P-13 `except (OSError, json.JSONDecodeError) as exc:` (`:1471`); P-16 `remove the run's controller records after a serial pass` (`:1932`); P-17 `A serial pass that raises (an interruption, a fault)` (`:2553`).
- P-14 `def _validate(gate: ModuleType, tmp_path: Path, spec` (serial test `:475`; `return gate._validate_collection_manifests(` occurs once, `:493`); P-15 `def test_the_partition_proof_refuses_each_broken_premise` (`:601`); P-18 `from typing import Any` (`:24`); P-19 `the serial pass ran to its end before the exception` (`:400`).
- P-20 and P-21 as in the table.

## 14. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no test pins the two R4 texts | grep `no controller record\|remove the run's controller records\|leaves this block` in `tests/`, `scripts/` | only `run_test_gate.py:1932`, `:2553` | yes |
| `UnicodeDecodeError` is not caught in the wrapper | grep `UnicodeDecodeError` in `scripts/run_test_gate.py` | none | yes |
| `_count_lost_workers` has two callers | grep `_count_lost_workers` in `scripts/`, `tests/` | `run_test_gate.py:1433`, `:1625`; tests in `test_bf1006_gate_worker_exit_log.py` | yes |
| no `RECORD_FIELDS` or `MAP_FIELDS` yet | grep in `scripts/` | none | yes |

**Not verified (no command was run):** that the tests pass and the rows die as section 7 says (no pytest in a drafting call); that `json.loads(b"[" * 100_000)` raises `RecursionError` on this interpreter (CPython 3.12.13, `D:\ProbOS\.venv\pyvenv.cfg:4`; documented C-scanner behaviour; the Builder's M0 run is the check).

## 15. Prior Art and Blind Spots

Bug-fix requirements with no outside analogue worth a search; `docs/research/reference-projects.md` has no CI or gate row (S4a section 14). Blind spots:
1. **Extra keys pass.** A record from a later schema version is still read, and `schema_version` refuses it first when the number moves.
2. **The `mock.patch` window.** The planted unlink failure is active for the length of one call; a background thread of the wrapper that unlinks in that window would fail too. None is known to (the janitor runs before the serial pass).
3. **M20 to M22** rerun S4a rows on rewritten lines; S4a's other rows are not rerun.

## 16. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless) at `526fbb3d`, as the first slice of batch B2. Not run: pytest, the mutation rows, any script.
- **Revision (2026-12-01, about 06:15Z): the B2 batching decision (read-only consult b2plan; recorded on #1968, comment `7302476812`).** Decided: B2 splits into B2a (S4b1, S3a2) and B2b (S4b2, S4c) for the three-item WIP limit. Dispositions: the header names batch B2a; section 8 now holds B2a's own unflagged broad gate (`ad-1391-b2a`, 12 workers or a recorded lower count), the S3a2 demo-artefact step and the push, in place of the pointer to S4b2's section 8. No SEARCH, REPLACE, test, mutation row or tracker hunk changed; P-1 to P-21 are as drafted.
