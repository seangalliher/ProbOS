# BF-1196: two flaky tests no longer share one connection identity or a one-second read limit

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect`, 2027-01-01, after review round 1
**Status:** written by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Neither flake is reproduced. Section 4 is the orchestrator's to run. **Owning issue:** #1523, the register that holds the finding; it stays as it is (`Refs #1523`).
**Dependencies:** none. **Read at:** `origin/main`, commit `ba171fd12ddbaeac6c35ee69c04390e08c32ca33`, tree `4411dec29e0d6d31e2a2e9a3402d09cbc7de6245` (2026-12-31). **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1196, given by the orchestrator (git subjects, issue titles in all states and prompt files enumerated on 2026-12-31 at 22:25Z).
**Kind:** tests and one record. Nothing under `src/` changes, no new file beside this contract, no setting. **Size:** 8 edit blocks in `tests/` (six files), 2 in `docs/`, 2 tracker blocks; one new test function, one case.

Design: holds: each repair takes away the one thing that a test shared with something it does not ask about (an identity, a time limit), and no assertion about behaviour changes.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

**Flake 1, seen once in CI.** `tests/test_ad1198_cluster_harness_seams.py::test_g5_the_proxy_marks_each_copy_it_sends_and_no_payload_it_drops` failed with `assert 2 == 3` (`:245`) in `python-tests-shard (2)` of pull request #2361. The re-run of the same head passed.

**Flake 2, seen once in a canonical gate.** `tests/test_bf1028_junk_vision_output_is_discarded.py::test_a_strategy_without_a_baseline_goes_on` (`:195`) failed in gate `ad1440` at 4 workers and passed in `ad1440r2` on the same tested tree, `b244b704979182f4f8382e627d075d3ae817f63d`. The gate flake record does not hold the pair.

## 2. Decisions

### 2.1 Flake 1: each send gets an identity of its own

**The mechanism, from reading.** The test sends three payloads. Each goes through `_send_raw` on a new connection that claims the identity `node-1`. The proxy's front socket is a ROUTER without `ROUTER_HANDOVER`, and libzmq does not take a connection whose identity another one still holds. `_send_raw` returns when its payload is flushed, not when the relay has let the connection go. On a loaded runner the next connection can come first, and then its payload is never delivered. A longer wait does not help.

**What the code shows:**

| Question | Answer |
|---|---|
| What does `_send_raw` do with its identity? | It sets it on the DEALER (`dealer.setsockopt(zmq.IDENTITY, identity)`) and nothing else |
| Does the proxy use it? | No. The relay keeps the last frame only (`ready.recv_multipart()[-1]`). `seen`, `sent` and `wait_seen` hold and count payloads. What goes out carries the proxy's own `mitm-<lane>` |
| Does the test assert it? | No. The sink keeps the last frame too (`_sink_payloads`) |

**The repair.** A helper, `_send_from_its_own_peer`, uses the payload's own `message_id` as the identity. The three sends use it; their ids are `first`, `second` and `dropped`. No assertion of the test changes.

**A new test shows that the helper is isolated from a held identity, without a sleep** (T-1.3). It keeps a connection open that holds `node-1`, and a send by the helper, under its own identity, is recorded meanwhile. It does not show the clash: nothing else in it sends under `node-1`.

**The clash itself is M1's question, not the committed test's.** M1 makes the helper send as `node-1`. If the reading above is right for the installed library, that payload is not recorded while the identity is held, and the test is red.

**Two limits.** The test holds the helper, not the three call sites: a later edit that gives the three sends one identity again is not caught for certain, because that failure is timing. And if a later library handed a held identity over, the test would stay green, and M1 would no longer turn it red.

**Every other place that sends under a given identity, or looks as if it did** (none is changed):

| Place | What it sends | The code that holds it |
|---|---|---|
| `test_ad1198_cluster_harness_seams.py:76` | one payload as `node-1`, to a proxy of its own | `:57` makes the proxy, and `:76` is the test's only send |
| `test_ad1198_cluster_harness_seams.py:211` | the same | `:209` makes the proxy, and `:211` is the test's only send |
| `test_ad1198_cluster_gate.py:268` | three payloads in a loop, to node-2's ROUTER | `:266` gives them three identities: `t5-unconfigured`, `t5-impostor`, `t5-unsigned` |
| `test_ad1198_cluster_gate.py:297`, the squatter | one payload as `node-1`, on purpose, to node-2's ROUTER (`:298-299`) | node-1, booted after it, does not claim `node-1`: `src/probos/federation/transport.py:125` gives its connection a fresh routing id. The ROUTER has the handover too (`:117-118`) |
| `test_ad1198_cluster_gate.py:215`, `restart("node-2")` behind the proxy | a restarted node does not claim its earlier identity | `tests/fixtures/federation_cluster.py:128` arms peer admission for every pinned boot, and a restart is one (`:695-698`, `:627`); `src/probos/startup/fleet_organization.py:304` then passes `harden_routing`; `transport.py:125` gives each DEALER a fresh `probos-` id of 32 hex digits |

`tests/test_ad1198_admission_wiring.py:229` holds the rule of the last two rows: no routing id of a hardened transport's first start is used at its second. The relay's own back connection keeps `mitm-1to2` over that restart (`federation_cluster.py:321`), but the ROUTER it then meets belongs to the new process and has the handover.

### 2.2 Flake 2: a test that does not ask about the read's limit does not depend on it

**The mechanism.** The consumer reads the live calls in a worker thread and waits at most `_CALL_READ_LIMIT_S = 1.0`. A late read is logged, with `exc_info=True`, and the frame is handled as if no call ran. The test asserts that no record carries exception info, to show that the `always` strategy raises nothing. The failure message of `ad1440` holds exactly that warning. **Why the read was late is not measured.** Load is a reading. The read's first call also imports `probos.cognitive.live_call` inside the timed window.

**What the code shows:**

- `_CALL_READ_LIMIT_S` is a module attribute, and `_live_call_members` looks it up each time it runs (`timeout=_CALL_READ_LIMIT_S`). So a patch of the attribute takes effect.
- The neighbour `test_a_read_that_hangs_does_not_cost_the_frame` patches it to 0.05 with `raising=False`, because the name did not exist on that contract's base (its comment says so). Here the name exists, so the default stays: if it is renamed, the patch raises instead of doing nothing.
- **The raised limit still ends the wait.** `asyncio.wait_for` gives up at 30 s, the warning is logged, and the assertion fails. In this test the read lists the threads of a stand-in that answers at once, and only the second frame reads at all: the first answer is junk and returns before it.

**The repair.** The limit is 30.0 in this test, with `monkeypatch`. That is a margin: a read that takes longer than 30 s fails the test in the same way. The assertion stays. The late read keeps its own test, unchanged.

**My consult did not look for other tests with the same exposure, and there are some.** None has been seen to fail. All four places get the same one-line patch:

| Place | What a late read would do there | Block |
|---|---|---|
| `test_bf1028_junk_vision_output_is_discarded.py`, T7 | the flake | T-2 |
| `test_bf1028_s3_a_failing_vision_model_is_reported.py:204`, A6 | the same assertion, word for word, after a usable fifth answer | T-3 |
| `test_bf1026_s2_frames_and_notices_follow_the_call.py` | nine functions ask who gets a frame or a notice while a call runs; a late read answers as without a call | T-4, one patch for the module |
| `test_bf666_force_describe_cache_expiry.py:871`, the postcheck test | it counts one log record; a late read adds a second | T-5 |

T-4 is an autouse patch. It runs before each test's body, so the 0.05 of the late-read test still wins. T-3, T-4 and T-5 do not depend on the other blocks; if one of them fails to apply, it can be left out without touching the two repairs.

### 2.3 The gate flake record

- **One entry:** class A, `marked` false, issue 1523, `repaired_by` `BF-1196`. The schema takes an unmarked class A entry only as repaired, so the repair and the entry go in one pull request. Entries repaired since BF-1087 name the BF, not a commit that does not exist yet.
- **Q-1 carries the whole entry.** The checker cuts a failure text at 500 characters. This one is shorter and is not cut: the `.failures.jsonl` of `ad1440`, the checker's own output and Q-1 hold the same text. Section 4 compares them by machine.
- **`last_reviewed` moves to 2026-12-31,** the day of this classification. The weekly procedure asks for it with each landing, and the last three landings did it. It does not replace the weekly check that is due on or after Monday 2027-01-04.
- **The record's own test pins the counts** (58 entries, 69 pairs). Both move by one (T-6). Without T-6, `test_the_committed_record_is_valid_canonical_and_holds_the_seed` is red.
- **Flake 1 is not entered.** The record takes pairs of canonical gates only, and this one came from CI.

**Rejected, each heavier or weaker than needed:** `ROUTER_HANDOVER` on the proxy (it changes the harness that other gates use); a wait until the relay has let a connection go (ZeroMQ gives no such signal to the sender); a longer limit in the product (a hung read would hold every frame); the patch in `tests/conftest.py` (it would reach tests that do ask about the limit); dropping the assertion on exception info; the mark `process_timing` (the limit is not what these tests check).

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, T-1 to T-6 and Q-1, subject `BF-1196: two flaky tests no longer share one identity or a one-second limit (#1523)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #1523.`

**No generated document changes in C1.**

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a comparison of section 4 that differs; a test, other than those named here, that needs a change to pass; the new test red on C1 (then the helper, or the test's premise, does not hold on the installed library); the new test green under M1 (then the mechanism of section 2.1 is wrong for the installed library); any run that would touch the vessel's live data.

### T-1: `tests/test_ad1198_cluster_harness_seams.py` (3 blocks)

T-1.1 (base `:182`).

SEARCH:
```python
def _sink_payloads(sink: zmq.Socket[bytes], count: int) -> list[bytes]:
```
REPLACE:
```python
def _send_from_its_own_peer(proxy: WireProxy, payload: bytes) -> None:
    """BF-1196: ``payload`` on lane ``1to2``, from a connection whose identity is the payload's own ``message_id``.

    The proxy's front ROUTER takes nothing from a connection that claims an identity another one still holds, and
    ``_send_raw`` returns when its payload is flushed, not when the relay has let the connection go. So two sends in a
    row under one identity can lose the second payload.
    """
    _send_raw(proxy.front_port("1to2"), payload, json.loads(payload)["message_id"].encode())


def _sink_payloads(sink: zmq.Socket[bytes], count: int) -> list[bytes]:
```

T-1.2 (base `:236-242`).

SEARCH:
```python
        _send_raw(proxy.front_port("1to2"), first, b"node-1")
        assert _sink_payloads(sink, 1) == [first]  # relayed before the duplicate is armed
        proxy.duplicate_next("1to2")
        _send_raw(proxy.front_port("1to2"), second, b"node-1")
        assert _sink_payloads(sink, 2) == [second, second]
        proxy.set_drop(True)
        _send_raw(proxy.front_port("1to2"), dropped, b"node-1")
```
REPLACE:
```python
        _send_from_its_own_peer(proxy, first)
        assert _sink_payloads(sink, 1) == [first]  # relayed before the duplicate is armed
        proxy.duplicate_next("1to2")
        _send_from_its_own_peer(proxy, second)
        assert _sink_payloads(sink, 2) == [second, second]
        proxy.set_drop(True)
        _send_from_its_own_peer(proxy, dropped)
```

T-1.3 (base `:259`; the new test stands before the class).

SEARCH:
```python
class _FakeRouter:
```
REPLACE:
```python
def test_bf1196_a_send_from_its_own_peer_arrives_while_another_holds_node_1() -> None:
    """BF-1196 (#1523): the proxy records a payload sent by ``_send_from_its_own_peer`` while another connection holds
    the identity ``node-1``. The holder stays connected until the end, so the identity is held during the send whatever
    the timing. The test does not ask what becomes of a second ``node-1``. No node runs; the back port is not listening
    (port 9)."""
    held, own = (_request(tag) for tag in ("held", "own"))
    context = zmq.Context()
    holder = context.socket(zmq.DEALER)
    holder.setsockopt(zmq.LINGER, 0)
    holder.setsockopt(zmq.IDENTITY, b"node-1")
    proxy: WireProxy | None = None
    try:
        proxy = WireProxy({"1to2": 9})
        holder.connect(f"tcp://127.0.0.1:{proxy.front_port('1to2')}")
        holder.send(held)
        assert proxy.wait_seen("1to2", "intent_request", 1, timeout=10.0) == 1, "premise: the holder has the identity"
        _send_from_its_own_peer(proxy, own)
        assert proxy.wait_seen("1to2", "intent_request", 2, timeout=10.0) == 2
        assert proxy.seen("1to2") == [held, own]
    finally:
        if proxy is not None:
            proxy.close()
        holder.close(linger=0)
        context.term()


class _FakeRouter:
```

### T-2: `tests/test_bf1028_junk_vision_output_is_discarded.py` (1 block)

Base `:195-197`.

SEARCH:
```python
async def test_a_strategy_without_a_baseline_goes_on(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """T7: ``always`` compares nothing and has nothing to forget."""
```
REPLACE:
```python
async def test_a_strategy_without_a_baseline_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T7: ``always`` compares nothing and has nothing to forget."""
    # BF-1196: this test does not ask how long the read of the live calls may take; a late one logs exception info.
    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)
```

### T-3: `tests/test_bf1028_s3_a_failing_vision_model_is_reported.py` (1 block)

Base `:197-199`. This file does not import the consumer module, so the patch names it by its path.

SEARCH:
```python
    tmp_path: Path, caplog: pytest.LogCaptureFixture, missing: str,
) -> None:
    """A6: the control."""
```
REPLACE:
```python
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, missing: str,
) -> None:
    """A6: the control."""
    # BF-1196: as in T7 of slice 1, a late read of the live calls would log exception info.
    monkeypatch.setattr("probos.perception.consumer._CALL_READ_LIMIT_S", 30.0)
```

### T-4: `tests/test_bf1026_s2_frames_and_notices_follow_the_call.py` (1 block)

Base `:46`.

SEARCH:
```python
SESSION = "session-1"
```
REPLACE:
```python
SESSION = "session-1"


@pytest.fixture(autouse=True)
def _time_for_the_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """BF-1196: a read of the live calls that is late counts as no call, and most tests here ask what a call changes.

    D14, the test of the late read, sets a short limit of its own afterwards.
    """
    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)
```

### T-5: `tests/test_bf666_force_describe_cache_expiry.py` (1 block)

Base `:852`. The test already takes `monkeypatch`, and the file imports the consumer as `consumer_module`.

SEARCH:
```python
    runtime = _RuntimeHarness(tmp_path, description="Completed before postcheck error.")
```
REPLACE:
```python
    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)  # BF-1196: a late read would log a second record
    runtime = _RuntimeHarness(tmp_path, description="Completed before postcheck error.")
```

### T-6: `tests/test_bf1030_flake_record.py` (1 block)

Base `:343`. One entry and one pair more.

SEARCH:
```python
    assert len(entries) == 58 and sum(len(entry["evidence"]) for entry in entries) == 69
```
REPLACE:
```python
    assert len(entries) == 59 and sum(len(entry["evidence"]) for entry in entries) == 70
```

### Q-1: `docs/development/gate-flake-record.json` (2 blocks)

Q-1.1 (base `:3`).

SEARCH:
```json
  "last_reviewed": "2026-12-28",
```
REPLACE:
```json
  "last_reviewed": "2026-12-31",
```

Q-1.2 (base `:1045-1046`). The entries are sorted by node id, so the new one stands before the first of `test_bf679`. The text `\u001b` in the message is six plain characters, as the checker writes it.

SEARCH:
```json
    {
      "nodeid": "tests/test_bf679_oracle_records_reader_identity.py::TestPathParity::test_hand_made_notes_are_admitted_alike_after_a_backfill[engineering-captain]",
```
REPLACE:
```json
    {
      "nodeid": "tests/test_bf1028_junk_vision_output_is_discarded.py::test_a_strategy_without_a_baseline_goes_on",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "BF-1196"
      ],
      "issue": 1523,
      "mechanism": "Failed at 4 workers in gate ad1440 and passed in ad1440r2 on the same tree. The consumer reads the live calls in a worker thread and waits at most 1.0 s (_CALL_READ_LIMIT_S, src/probos/perception/consumer.py:55 and :1425). The read did not finish in time, so the consumer logged its declared BF-1026 warning with exception info and handled the frame as if no call ran. The test asserts that no record carries exception info, to show that the always strategy raises nothing, so an unrelated timeout failed it. Why the read was late is not measured: the load of the host is a reading, and the read's first call also imports probos.cognitive.live_call inside the timed window, which may add to the delay. BF-1196 gives this test a limit of 30 s; the product constant stays at 1.0 s, and the late read keeps its own test (test_a_read_that_hangs_does_not_cost_the_frame).",
      "evidence": [
        {
          "tree": "b244b704979182f4f8382e627d075d3ae817f63d",
          "failed": {
            "manifest": "20261231T114128.660272Z-ad1440-a77721e4294f-p25696-98cc8809.json",
            "label": "ad1440",
            "started_at": "2026-12-31T11:41:28.689313+00:00",
            "head": "a77721e4294f39cfc54ee37e839e665352a0c803",
            "workers": 4,
            "message": "assert [<LogRecord: ...if none ran\">] == []\n  \n  Left contains one more item: \u001b[0m<LogRecord: probos.perception.consumer, \u001b[94m30\u001b[39;49;00m, G:\\tmp\\.probos-gate-w6sb3m9b\\src\\probos\\perception\\consumer.py, \u001b[94m1427\u001b[39;49;00m, \u001b[33m\"\u001b[39;49;00m\u001b[33mBF-1026: the live calls could not be read within \u001b[39;49;00m\u001b[33m%.1f\u001b[39;49;00m\u001b[33ms; this frame is handled as if none ran\u001b[39;49;00m\u001b[33m\"\u001b[39;49;00m>\u001b[90m\u001b[39;49;00m\n  Use -v to get more diff"
          },
          "passed": {
            "manifest": "20261231T142947.474890Z-ad1440r2-a77721e4294f-p32336-3decd55f.json",
            "label": "ad1440r2",
            "started_at": "2026-12-31T14:29:47.505739+00:00",
            "head": "a77721e4294f39cfc54ee37e839e665352a0c803",
            "workers": 4
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf679_oracle_records_reader_identity.py::TestPathParity::test_hand_made_notes_are_admitted_alike_after_a_backfill[engineering-captain]",
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1196 (YYYY-MM-DD), #1523 -- two flaky tests no longer share one connection identity or a one-second read limit.** Tests and the gate flake record only; nothing under `src/` changes.
- **Flake 1, once in CI.** A test of the cluster harness's proxy sent three payloads in a row under one ZeroMQ identity. From reading: a connection whose identity is still held is not taken, so a payload can be lost. Each send now has its own identity, and a new test shows that such a send is recorded while another connection holds `node-1`. The loss itself is not tested there; the contract's mutant M1 asks about it.
- **Flake 2, once in gate `ad1440`.** A vision test that asks for no logged exception failed when the consumer's read of the live calls took longer than 1.0 s. The limit is 30 s in that test. The same patch stands in three more test files that a late read could fail; none of them has been seen to.
- **Record.** `docs/development/gate-flake-record.json` holds the pair of flake 2 as class A, repaired.
- **Not reproduced.** Both causes are readings of the code and of one failure each.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1196 -- a test patches a time limit it does not ask about, and the test of the limit keeps its own (YYYY-MM-DD, #1523)

**Decision.** A test whose subject is not the limit of the live-call read gives that read 30 s. The product keeps 1.0 s, because a hung read must not hold a frame, and the test of the late read keeps its short limit.

**Connections in a row get an identity each.** From reading, the cluster harness's proxy does not take a connection whose identity another one still holds, and a sender cannot see when the proxy has let one go.

**Rejected.** A longer limit in the product; a patch for the whole test suite; `ROUTER_HANDOVER` on the proxy; the mark `process_timing`.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

**No red on the base in the usual sense.** Both flakes are timing, and the base passes nearly always. What shows each repair: for flake 1, the new test (a send by the helper is recorded while `node-1` is held) together with M1 (the same send under `node-1` is not); for flake 2, the patch itself, read at the time of the call, and M2. The passing runs alone prove neither.

`RED` is the full path of `20261231T114128.660272Z-ad1440-a77721e4294f-p25696-98cc8809.json`, `GREEN` that of `20261231T142947.474890Z-ad1440r2-a77721e4294f-p32336-3decd55f.json`. Each needs its `.failures.jsonl` and `.passed.jsonl` beside it, as in the orchestrator's folders `gates-ad1440` and `gates-ad1440r2`.

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 | the base | `PY scripts/gate_flake_record.py --check RED GREEN` | exit 1; `2 run(s) with a tested tree, 0 skipped, 0 unreadable; 1 new pair(s)`; one `NEW` line, for flake 2 |
| R2 | the base | copy the record to a scratch file, then `PY scripts/gate_flake_record.py --write --record SCRATCH RED GREEN` | exit 0; `wrote 1 pair(s)` |
| R3 | C1 | `PY scripts/gate_flake_record.py --check RED GREEN` | exit 0; `0 new pair(s)` |
| R4 | C1 | the comparison below | all equal |
| R5 | C1 | `PY -m pytest` on the six files of T-1 to T-6, `-n 0 -q` | all pass; T-1's file has one case more than on the base, the other five have the same number |
| R6 | C1 | section 6, each mutant alone, with the file in its row | the Red column. Under M1 the new test waits out its 10 s bound, and up to 5 s of linger can come before it, so the time limit of that run allows for both |
| R7 | C1 | G1 to G5 of section 7 | all pass |

**R4, a script file of the build, not committed.** It loads the base's record, the scratch record of R2 and C1's record, and compares:

1. The entry of flake 2 in the scratch record and in C1: `nodeid`, `marked` and `evidence` are equal, and `json.dumps(evidence, indent=2, ensure_ascii=False)` is the same text. Only `status`, `class`, `repaired_by`, `issue` and `mechanism` differ.
2. C1's record without that entry, with `last_reviewed` set back to `2026-12-28`, equals the base's record.
3. C1's file is the writer's form of its own content: `json.dumps(record, indent=2, ensure_ascii=False)` and one line end (T-6's test asks this too).

If 1 differs, the checker's text wins over Q-1: stop and report both.

## 5. Tests

| Test | What it shows |
|---|---|
| `test_bf1196_a_send_from_its_own_peer_arrives_while_another_holds_node_1` (new, 1 case) | a send by the helper, under its own identity, is recorded while another connection holds `node-1` |
| `test_g5_the_proxy_marks_each_copy_it_sends_and_no_payload_it_drops` | its own subject, with every assertion as before |
| `test_a_strategy_without_a_baseline_goes_on` | its own subject; a read that is late even after 30 s still fails it |
| `test_a_read_that_hangs_does_not_cost_the_frame` (unchanged) | a late read ends in the declared warning with a `TimeoutError`, and the frame is delivered |
| `test_without_an_alert_path_the_frames_go_on`, the nine functions of M4, `test_unexpected_postcheck_error_warns_preserves_and_returns_description` | their own subjects, without the one-second limit |
| `test_the_committed_record_is_valid_canonical_and_holds_the_seed` | the record is valid, sorted, in the writer's form, with 59 entries and 70 pairs |

**The new test waits on the relay's own record, not on a clock.** Its 10 s are bounds: on a pass each wait ends once its payload is recorded. It makes no claim about a second connection under `node-1`. A payload that is missing from the list would not show that the library turned it away, because nothing orders the receipt of two connections and `_send_raw` gets no acknowledgement.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs the file in its Run column)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. A mutant that was not applied is reported as inert and is not counted as killed.

| # | File | Old | New | Run | Red |
|---|---|---|---|---|---|
| M1 | `tests/test_ad1198_cluster_harness_seams.py` | `_send_raw(proxy.front_port("1to2"), payload, json.loads(payload)["message_id"].encode())` | `_send_raw(proxy.front_port("1to2"), payload, b"node-1")` | the same file | `test_bf1196_a_send_from_its_own_peer_arrives_while_another_holds_node_1` |
| M2 | `tests/test_bf1028_junk_vision_output_is_discarded.py` | `monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)` | `monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 0.0)` | the same file | `test_a_strategy_without_a_baseline_goes_on` |
| M3 | `tests/test_bf1028_s3_a_failing_vision_model_is_reported.py` | `monkeypatch.setattr("probos.perception.consumer._CALL_READ_LIMIT_S", 30.0)` | `monkeypatch.setattr("probos.perception.consumer._CALL_READ_LIMIT_S", 0.0)` | the same file | `test_without_an_alert_path_the_frames_go_on` |
| M4 | `tests/test_bf1026_s2_frames_and_notices_follow_the_call.py` | `monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)` | `monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 0.0)` | the same file | `test_the_member_in_the_call_gets_a_frame_bound_to_another`, `test_an_unbound_frame_in_a_call_tells_only_the_member_in_it`, `test_a_member_without_vision_gets_nothing_from_a_call`, `test_a_call_does_not_undo_a_revoke`, `test_a_bound_screen_stays_with_its_binding`, `test_the_members_own_source_binding_still_holds`, `test_a_forced_describe_without_a_binding` (`session`), `test_each_member_in_a_call_gets_the_frame_and_the_notice`, `test_from_the_upload_to_what_the_member_is_shown` |
| M5 | `tests/test_bf666_force_describe_cache_expiry.py` | `monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)` | `monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 0.0)` | the same file | `test_unexpected_postcheck_error_warns_preserves_and_returns_description` |
| M6 | `docs/development/gate-flake-record.json` | `"BF-1196"` | `""` | `tests/test_bf1030_flake_record.py` | `test_the_committed_record_is_valid_canonical_and_holds_the_seed` |
| M7 | `docs/development/gate-flake-record.json` | `"tree": "b244b704979182f4f8382e627d075d3ae817f63d"` | `"tree": "b244b704"` | `tests/test_bf1030_flake_record.py` | `test_the_committed_record_is_valid_canonical_and_holds_the_seed` |
| control | `tests/test_bf1028_s3_a_failing_vision_model_is_reported.py` | `# BF-1196: as in T7 of slice 1, a late read of the live calls would log exception info.` | `# BF-1196: a late read of the live calls would log exception info.` | the same file | `none` |

Seven mutants and the control.

**M1 is what shows the clash on the installed library.** The holder has `node-1` until the test ends, so the helper's payload, sent as `node-1`, is not recorded. `wait_seen(..., 2)` returns 1 at its 10 s bound, and `assert 1 == 2` fails. A slow host cannot turn that into a pass while the library keeps its rule on a held identity. If a later library handed the identity over, M1 would leave the test green, and the committed test would not notice the change.

M2 to M5 make every read late: with a limit of 0, `asyncio.wait_for` ends a read that is not done at once. They show that each patch takes effect when the consumer runs, and which tests a late read fails.

**No mutant for two things, because they are timing.** Setting a limit back to 1.0 passes nearly always. Giving the three sends of flake 1 one identity again does too; under M1 that test can also fail by timing, and then it is reported and not counted. The Red column is a reading: another red case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the five test files of M1 to M5 and of the record.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. `PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7.

| Group | Files |
|---|---|
| G1 the proxy's seams | `test_ad1198_cluster_harness_seams` |
| G2 the live-call read | `test_bf1028_junk_vision_output_is_discarded`, `test_bf1028_s3_a_failing_vision_model_is_reported`, `test_bf1026_s2_frames_and_notices_follow_the_call`, `test_bf666_force_describe_cache_expiry`, `test_bf1026_ambient_vision_live`, `test_ad733a_vision_consumer` |
| G3 the record | `test_bf1030_flake_record` |
| G4 the tests that read every test file as text | `test_ad1248_slice_c_one_shape`, `test_ad1270e2g_crew_models`, `test_ad1270f_shutdown_grace`, `test_bf1030_process_timing_marker` |
| G5 the tests that load the record's checker or name the record's path | `test_ad1391_selected_gate`, `test_run_test_gate` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** By name: the changed files' names in `tests/`, `scripts/`, `src/`, `config/`, `ui/` and `.github/`. Two hits outside the files themselves: a docstring of `tests/fixtures/federation_cluster_node.py`, and a duration of `test_bf666` in `tests/fixtures/file_durations.json`, which no edit here needs to change. By path: `gate-flake-record` and `gate_flake_record` in `tests/`, and the tests that walk `tests/` with `rglob`. Only G3 reads the committed record; G5's files build their own. `test_ad1198_cluster_gate`, from which `_send_raw` is imported, is not changed, boots real nodes and is left to the broad gate.

**Repository checks:** `compileall` on the six test files; `scripts/check_architecture_principles.py --check`; `gen_ad_ledger.py --check` (C2). No other generator reads a path of C1.

**Reviewer's checklist (properties to verify).** (a) No assertion about behaviour changed: in T-1 to T-5 only sends, patches and the new test, in T-6 two counts. (b) Nothing under `src/` or `tests/fixtures/` changed. (c) The late read keeps a test with its short limit, and T-4's patch does not override it. (d) The record's evidence is the checker's, byte for byte (R4). (e) No text says that a flake was reproduced, that its cause is proven, that the new test shows the clash (only the run of M1 does), or that a later failure has another cause.

## 8. Pull request paragraph

> **Two flaky tests no longer share one connection identity or a one-second read limit.** Tests and the gate flake record only.
>
> A test of the cluster harness's proxy sent three payloads in a row under one ZeroMQ identity, and failed once in CI with two of three recorded. From reading: the proxy does not take a connection whose identity is still held, and the sender cannot see when it has been let go. Each send now has its own identity, and a new test shows that such a send is recorded while another connection holds `node-1`. What becomes of a second send under a held identity is asked by the contract's mutant M1, not by the committed test.
>
> A vision test that asks for no logged exception failed once in a gate, because the consumer's read of the live calls took longer than its 1.0 s. The limit is 30 s in that test, and in three more test files that a late read could fail. The product keeps 1.0 s, and the test of the late read keeps its own short limit.
>
> The flake record holds the gate's pair as class A. Neither flake was reproduced.
>
> BF-1196. Refs #1523.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> BF-1196, merged by pull request [number], merge commit [commit]. It repairs the CI failure recorded in the comment of 2026-12-31, 22:27Z, and one flake of the canonical gate.
>
> - **`test_g5_the_proxy_marks_each_copy_it_sends_and_no_payload_it_drops` (once in CI):** each of its three sends now has its own identity; no assertion changed. A new test keeps a connection open under `node-1` and shows that a send under an identity of its own is recorded meanwhile ([read from R5]). It does not test the clash. The mutation run does: there the same send was made under the held `node-1`, and [read from R6, M1: whether it was recorded, and whether the test was red]. The limit: if a later ZeroMQ library handed a held identity over, the committed test would stay green, and so would that mutant. That the clash caused the CI failure is still a reading: the failure itself was not reproduced. The other reading, a sender's linger of 5 s that runs out before it connects, is not excluded.
> - **`test_a_strategy_without_a_baseline_goes_on` (gate `ad1440`, passed in `ad1440r2` on the same tree):** the consumer's read of the live calls took longer than 1.0 s, as the failure text shows. Why is not measured. The test now gives it 30 s. The late read keeps its own test.
> - **Found on the way, never seen to fail:** the same exposure in `test_bf1028_s3_a_failing_vision_model_is_reported.py`, `test_bf1026_s2_frames_and_notices_follow_the_call.py` and `test_bf666_force_describe_cache_expiry.py`. They have the same patch.
> - **Recorded:** the pair of `ad1440` and `ad1440r2` is in `docs/development/gate-flake-record.json` as class A, repaired by BF-1196. The CI failure is not: the record takes pairs of canonical gates only.
>
> [read from R6] of 7 mutants turned the named tests red.
>
> **No further work on these two findings is planned.** The rest of this register is not touched. If either test fails again, that failure is classified from its own traceback, and the causes above are not ruled out. For the first, the run's duration helps: near 15 s would fit the linger. For the second, 30 s is the test's margin: a read that takes longer fails it in the same way.

## 10. Acceptance criteria

- [ ] The three sends of flake 1 have three identities, and the new test passes on C1 and is red under M1.
- [ ] The limit is 30.0 in the four test files of section 2.2, and the late read's own test is unchanged.
- [ ] The record holds the entry of Q-1, R1 to R4 gave the named results, and 59 entries and 70 pairs are pinned.
- [ ] R5 to R7 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eight paths: this contract, six under `tests/`, one under `docs/`. None is under `src/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] The broad gate of the batch on the merged tree, then the pull request.
- [ ] #1523 has the comment of section 9 and stays as it is.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 12 SEARCH/REPLACE blocks: 0 in `src/`, 2 in `docs/` (Q-1 two), 8 in `tests/` (T-1 three, T-2 one, T-3 one, T-4 one, T-5 one, T-6 one) and 2 trackers (Q-GK1, Q-GK2). No new file beside this contract. Paths: eight in C1, four in C2, twelve in all. Generated files in C1: none. Date placeholders 2 in the tracker blocks. New test functions 1, cases 1; mutants 7 (M1 to M7; every anchor is one line), control 1, slow 0. Focused groups 6 (G1 to G6), with 1, 6, 1, 4, 2 and 1 files.

**Batching:** it shares a gate and a pull request with AD-1446 and AD-1447. None of its C1 paths is a path of theirs; the trackers and the ledger pair are shared by all, in merge order.

## 11. What this does not change

The consumer and its limit; `WireProxy`, `_send_raw` and the cluster gates; the record's schema, its notes, its `watch` block and every other entry; the checker; the gate wrapper; the weekly procedure; the test durations; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `ba171fd12ddbaeac6c35ee69c04390e08c32ca33`, tree `4411dec29e0d6d31e2a2e9a3402d09cbc7de6245`)

The two files of the flakes, the checker and the top of both trackers were read with `git show` at the commit. The other files were read in the drafting worktree (`106281711769465e0033e86eccac849bb46714f6`), which is older. For the revision of 2027-01-01 the files of section 2.1's table were read again in the built candidate (commit `e4407b296cf6de3082c98c55b5c1d9d5c2dc596e`); all but the seams file are the same there as at the commit above, and the line numbers of the seams file are the base's.

| Claim | Evidence (file: search string) |
|---|---|
| The worktree's copies are the commit's | `git diff --stat` from the worktree's head to the commit over the two flake files, `test_ad1198_cluster_gate.py`, `test_bf1026_s2_...py`, `federation_cluster.py`, `consumer.py`, the record and `scripts`: one line, `scripts/trust_sources_report.py`. The same over the files of T-3, T-5 and T-6, `transport.py` and the orchestrator's procedure: no line |
| No path of C1 moved with the last merges | `git diff --stat 95c3a5695d85bd3fe43ac235bb82111d73a26d82` to the commit: 29 files, none of C1's |
| The other lane's branch touches none | `git diff --stat` from the commit to `a5dc1899a` over `tests`, `docs/development` and `scripts`: the ledger pair only |
| `_send_raw` sets the identity and returns after the flush | `tests/test_ad1198_cluster_gate.py:88-99`: `dealer.setsockopt(zmq.IDENTITY, identity)`, `dealer.setsockopt(zmq.LINGER, 5_000)`, `context.term()` |
| The relay keeps the last frame and no identity | `tests/fixtures/federation_cluster.py:333`: `payload = ready.recv_multipart()[-1]`; `:321`: the back's own `mitm-{lane}` |
| The front has no handover; a node's hardened ROUTER has | `federation_cluster.py:316-318`: `zmq.ROUTER`, `zmq.LINGER` and the bind, no more; `src/probos/federation/transport.py:118`: `zmq.ROUTER_HANDOVER, 1` |
| A held identity shuts a second one out | libzmq's `router.cpp` on its main branch, `identify_peer`: `if (!_handover)`, `return false;`; and in this repository `test_ad1198_cluster_gate.py:305`: `without hardening this times out (probe PQ Q-b)`. The library version in the venv was not read; M1 asks it, and the committed test does not |
| A pinned node's connection has a fresh routing id at each start | `federation_cluster.py:128`: `peer_admission_enabled=True`; `src/probos/startup/fleet_organization.py:304`: `harden_routing=config.federation.peer_admission_enabled is True`; `transport.py:125`: `f"probos-{secrets.token_hex(16)}" if self._harden_routing else self._node_id`; `tests/test_ad1198_admission_wiring.py:229`: `a restarted node never reuses a routing id` |
| A restart is a pinned boot after an orderly stop | `federation_cluster.py:697-698`: `self.stop(name)`, `return self.boot(name)[name]`; `:627`: `self._spawn(name, "pinned", ` |
| The limit is a module attribute, read at the call | `src/probos/perception/consumer.py:55`: `_CALL_READ_LIMIT_S = 1.0`; `:1425`: `timeout=_CALL_READ_LIMIT_S`; `:1429`: `exc_info=True` |
| The read runs for an unbound frame with a session, after a usable answer | `consumer.py:817-830`: `return None`; `:853`: `(_bound is None and session_id)` |
| The late read has its own test | `tests/test_bf1026_s2_frames_and_notices_follow_the_call.py:263`: `0.05, raising=False)  # absent on the base`; `:275`: `line.exc_info[0] is TimeoutError` |
| A late read changes who gets a frame during a call | `consumer.py:873` and `:920`: `if call_members is not None` |
| The postcheck test counts every record at WARNING | `tests/test_bf666_force_describe_cache_expiry.py:866-871`: `caplog.at_level(logging.WARNING)`, `force_describe_current_frame("s1")`, `assert len(caplog.records) == 1` |
| The counts are pinned | `tests/test_bf1030_flake_record.py:343` |
| Class A, unmarked, is repaired by rule, and names its repair | `scripts/gate_flake_record.py`: `return "watch" if marked else "fixed"`; `names its repair in repaired_by` |
| The failure text is whole | `_MESSAGE_LIMIT = 500`; the one line of `ad1440`'s `.failures.jsonl` and the checker's output end alike, in `Use -v to get more diff` |
| The pair is one by the checker's rule | the two manifests: the same `tested_tree`, `preflight_only` false, no `selection`; the red one lists this node alone; the green one has `wrapper_exit_code` 0, and line 46891 of its `.passed.jsonl` is this node |
| Landings move `last_reviewed` and name a BF | `cc482da98` (BF-1152): `2026-12-26` to `2026-12-28`, `"BF-1152"`, and the two counts by one; the procedure: `.github/agents/orchestrator.agent.md:198` |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other test sends more than one payload under one identity in a row through a raw socket | search in `tests/` for `_send_raw`, `zmq.DEALER`, `zmq.IDENTITY` and `WireProxy(` | the sends of section 2.1's table; a fake context in `test_ad1198_admission_wiring.py`; the proxy's own back socket | yes |
| No other test of the consumer fails on a late read by its log | the 23 files of `tests/` with `VisionConsumer(`; in them, search for `caplog.records`, `caplog.text` and `exc_info` | T-2, T-3, T-5; the others filter by a text of their own, or end before the read | yes, by reading; tests that reach a consumer without that call were not traced |
| No other test asks what a live call changes in the consumer | search in `tests/` for `set_meeting_active`, `_live_call_members`, `is_live_call` | `test_bf1026_s2`; the others test the thread store, the chat route, plan mode and a census | yes |
| The record does not hold the pair | the record: search for `test_bf1028` | no hit | yes |
| No test but G3's reads the committed record | search in `tests/` for `gate-flake-record` | `test_bf1030_flake_record`; `test_run_test_gate` writes its own in a temporary repository; a comment in the seams file | yes |
| The number is free | `git log --all --grep=BF-1196`; `gh issue list --state all --search "BF-1196 in:title"` | no hit in either | yes |

**Not verified:** I ran nothing, so every result above is a reading. That load made the read late, and that the clash of identities caused the CI failure, are readings. That the installed library turns a second `node-1` away is one too, until M1 has run.

**Existing names that hold one of the letter groups this contract avoids:** the record's status value (Q-1 and section 13), `pytest.fixture` (T-4), `pytest.LogCaptureFixture` (T-2, T-3), the directory `tests/fixtures/`, and `close` of a ZeroMQ socket and of the proxy (T-1).

## 15. Prior Art and Blind Spots

One outside source: libzmq's [`router.cpp`](https://raw.githubusercontent.com/zeromq/libzmq/master/src/router.cpp), read for the rule on a duplicate identity. From inside: BF-1152, which gave tests a longer bound and kept the product's, and carried its pair into the record in the same way; BF-1030, the record's rules. No other search: the problem is this repository's own tests. `docs/research/reference-projects.md` was not examined; considered, deferred.

- **A read that never ends** costs such a test 30 s and then fails it. Afterwards the worker thread is waited for as today; no test here but D14 and D10 replaces the read, and both of theirs end.
- **A product question, not raised here:** a late read makes the consumer treat a call as no call for one frame. That is declared behaviour (BF-1026 S2), with a warning.
- **If the other lane lands a record entry first,** the two counts of T-6 and the date of Q-1.1 no longer match, and the build stops. The numbers are then that base's plus one each.
- **The gate's own worker count** decides how often a limit of one second is missed. Nothing here measures it; considered, deferred.
