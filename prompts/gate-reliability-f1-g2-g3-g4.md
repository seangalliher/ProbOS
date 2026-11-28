# Gate reliability (#1820 bf-983 F1, #1876 G2, G3, G4): four test-only repairs for failures seen under gate load

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Amended by:** `claude-architect` (read-only consult, 2026-11-28, session `38099b1e`), applied by the orchestrator. F1's proof is a per-probe file count, with 3 rounds (the rounds measurement of section 9.1 found the lost-record check alone does not kill the shared-file mutant). The orchestrator also made two consistent wording edits, in section 2 and in the section 16 blind spots, so that nothing still says the kill depends on the race or on Windows, and replaced the loss rate "about 1 in 80 rounds" (the orchestrator's own estimate in its request, not supported by the counts) with the measured run counts: the lost-record check failed 3 of 30 trial runs.
**Amended by:** `claude-architect` (read-only consult, 2026-11-28, review round 1), applied by the orchestrator. Repairs the five round-1 findings (`logs/grb-evidence/review-r1.txt`): F1's test meets through files, not pipes, bounds every wait and reaps every child on every path; the partition test reads its exact lane counts only after a bounded wait for the relay; `explain` renders a part it cannot read or serialize as unavailable; the nested-run wording says what it does not load. Adds two G4 seam tests and seven mutation rows; section 9.1 is rerun on the amended test.
**Amended by:** `claude-architect` (read-only consult, 2026-11-28, review round 2), applied by the orchestrator. Repairs the six round-2 findings (`logs/grb-evidence/review-r2.txt`): the late-request seam sends only after the wait's first empty look; the nested run's conftest boundary is set with `--confcutdir`; the harness's node-free seams move to an unmarked module, `tests/test_ad1198_cluster_harness_seams.py`; `wait_seen`'s docstring states its configured-lane precondition; F1's cleanup ends each probe in its own guard and closes the sinks in their own `finally`; `explain` guards its run reads, its formatting and the text of an exception. Adds one `explain` seam test, one G2 argv check and seven mutation rows (F1-M6, G4-M10 to G4-M14, G2-M4), and corrects two labels.
**Amended by:** `claude-architect` (read-only consult, 2026-11-28, review round 3), applied by the orchestrator. Repairs the round-3 finding (`logs/grb-evidence/review-r3.txt`): `explain`'s `unavailable` renders an exception in one guard, falls back to its name alone and then to a constant, so the fallback quotes nothing that can raise; the claim names what it covers. Adds one `explain` seam test and two mutation rows (G4-M15, G4-M16).
**Status:** ready to build. **Owning issues:** #1820 (item bf-983 F1) and #1876 (items G2, G3, G4). Both stay open; the orchestrator ticks the four items after the merge. No commit or PR closes either issue.
**Base:** main `c65fb896` plus PR #1813's prose (this draft was verified on that tree; once #1813 merges, main's tree equals it). **Number:** none. These are filed items with test-only repairs, recorded without a number like the note-taker entry of 2026-11-14. AD ceiling AD-1364 (GitHub issue titles, `scripts/ad_ceiling.py`); nothing is allocated.
**Dependencies:** none. BF-1006 slice 2 (the 12-worker default) is merged.
**Estimated tests:** 10 new tests:
- F1: 1.
- G4: 4, in the new unmarked module `tests/test_ad1198_cluster_harness_seams.py` (budget plumbing, the proxy wait seam, two `explain` seams), plus a regression check inside the existing partition test.
- G3: 2.
- G2: 3.

1 test changed (G3's healthy-dir test). The assertion messages of the success-path forwards change in 5 gate files. 0 tests removed.
**Line endings:** the working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf` for every file touched here) and the blocks below are LF, so match after normalising. All new hand-written text is ASCII. One SEARCH carries a non-ASCII character: P-T2 has the em dash of `## Era V — Civilization`. Type it exactly as the file has it. The regenerated ledger pair is generator output and is never hand-edited.
**Scope:** one candidate, six commits, one review, one canonical gate at the default 12 workers. Nothing under `src/probos` changes (G3-M1 below edits production code only inside the mutation campaign, and the edit is reverted).

## 1. Problem

| Item | Seen | Failure | Cause |
|---|---|---|---|
| bf-983 F1 | 3 workers twice (2026-11-18, -19); 12 workers once (2026-11-28, `bf-932-batch2`) | `test_live_shell_agrees[S07-pwsh]` (twice) and `[C06-cmd]` (once): "the probe started 1 times, the row records 2" | `tests/fixtures/ad1328_argv_probe.py:11-12`: both probe processes of a pipeline append to one `AD1328_PROBE_LOG`. On Windows an append is a seek then a write, not atomic across processes (reproduced: 5 of 120 two-process trials lost a line; control with one file per process lost 0 of 120). |
| G4 | 12 workers (`bf-1006-s2`) | `tests/test_ad1198_cluster_gate.py:118`: `answered`, `admitted` = 0 after node-1 waited its whole `forward_timeout_ms` = 2000 (`tests/fixtures/federation_cluster.py:119`) | Not proven. The message `out` is a dict, so pytest `saferepr`s it to 240 characters (`_pytest/assertion/rewrite.py:455-474`, `_get_maxsize_for_saferepr` returns 240 at verbosity 0), and `seconds` and `results` were lost. Nothing logs the forward's start or end. |
| G3 | 16 workers (`bf-1006-r4`) | `tests/test_ad822b_hnsw_validation.py:102`: `assert elapsed_ms < 50` with 58.75 ms | One `perf_counter` window around one call. One descheduling under gate load exceeds it. |
| G2 | 16 workers (`bf-1006-r2`) | `test_the_guard_runs_no_automatic_collection_during_the_test`: the nested pytest's `socketpair()` raised `OSError: [WinError 10055]` building a `ProactorEventLoop` | Transient. The nested run (`tests/test_bf986_recursion_limit_gc_guard.py:158-175`), with its temp directory outside the repository as in the gate and CI, loads neither `tests/conftest.py` nor `tests/fixtures/abortive_self_pipe.py`. A probe made 147,062 `socketpair()` calls during a 16-worker run with 0 failures. |

## 2. Solution

- **F1.** Each probe appends to its own `<log>.<pid>` (mode "a", so a reused pid only appends). `_read_log` reads every `<log>.*`.
  - The live comparisons already ignore order: `_distinct_admission` at `:524` and `sorted(...)` at `:529`.
  - One new test releases 8 probes at one instant per round, for 3 rounds, and checks that each probe wrote its own file holding one record. That file count kills the shared-file mutant in round 0 on any platform; the lost-record check pins the symptom. Parent and probes meet through files, not pipes (POSIX `Popen.communicate()` flushes stdin first, and a pipe read has no portable deadline). Every wait is bounded, and a round's cleanup ends each probe in its own guard, so one failure to end a probe neither stops the others nor replaces the failure reported.
- **G4 (a), diagnosability.**
  - `ClusterHarness.explain(out)` returns a string, so pytest never shortens it. It holds the whole outcome as JSON and, in the mitm topology, the proxy thread's liveness and the `1to2 intent_request` and `2to1 intent_response` counts. While node-2 runs, it adds node-2's `intents_received`. Then come the last 40 lines of each node's current run log.
  - Each part of `explain` is read and rendered inside its own guard: a part that raises an `Exception` (a circular outcome, a failed status or run read) is rendered as unavailable in its place (with its name and text, its name alone, or a fixed text, whichever renders), and the other parts are still assembled.
  - The partition test reads its exact lane counts only after `WireProxy.wait_seen` (bounded, 10 s) has seen the relay record the partitioned request: node-1's timeout does not prove that the relay thread has recorded it.
  - `ClusterHarness.forward_ok(...)` forwards and asserts `ok` with that explanation.
  - The node runner prints the forward's start and its end, with seconds and counts, to stderr. The parent sends stderr to the run log.
  - Every success-path forward assertion in `tests/test_ad1198_*_gate.py` carries the explanation.
  - The harness's node-free seam tests live in `tests/test_ad1198_cluster_harness_seams.py`, which carries no marks: none boots a node, and the cluster gate's module-level `slow`/`heavy_fixture` would drop them from a `-m "not slow"` run.
  - The explanation is built when the assertion fails, not before it. Reading it before every assert would add a node-2 control op between forwards on the green path, and the failure is judged at the same instant either way.
- **G4 (b), budget.** Tests whose forwards all expect an answer give node-1 (the sender of every forward) `{"federation": {"forward_timeout_ms": 10000}}` through `extras`. The precedent is `tests/test_ad1198_peer_http_gate.py:44`. The other tests keep 2000:
  - tests with a forward that must go unanswered, because that forward waits out its whole budget;
  - the squatter test, whose comment at `:270` pins that the unhardened path times out, so its budget is part of what it tests (BF-981 D1: a bound under test keeps its value).
- **G3.** Acceptance criterion 7's 50 ms stays and is judged on the median of 7 calls. A new test pins the property the budget stands for without a clock: the call opens `header.bin` and nothing else.
- **G2.** `_run` reruns the nested pytest when its output holds `WinError 10055`: at most 3 attempts in all, 2 s apart. It returns the last attempt's output and report, after one note line per retried attempt. Dive lines from earlier attempts are never mixed in, because `_dives` and `_restore` parse the output. The nested run's conftest boundary is set to its temp directory (`--confcutdir`), so it loads no conftest above that directory wherever it lies.

Heavier designs rejected (one line each):
- A lock around the probe's append: it adds a coordination step to the very processes under test (the item's ruling).
- A harness-wide 10 s budget: up to 8 s more per unanswered forward, and it weakens the squatter test.
- Retry in `abortive_self_pipe.py`: it does not reach the nested run that failed.
- Removing the 50 ms clock entirely: the clock still catches a slow header path, which the spy cannot see.
- G4 (c), `install_no_commit_flush()` in the node runner: needs the storm measurement first (section 11).

## 3. Refusal or success: the 28 `forward(` lines (the Builder confirms this table against the tree and copies it into the build report)

| File:line | Expects | Test keeps / takes |
|---|---|---|
| cluster_gate:116 | answer | T1 m6_pinned_cluster: 10000 |
| cluster_gate:146, :155 | answer | T2 partition: 2000 (its :150 is a refusal) |
| cluster_gate:150 | **no answer** (`cut`, drop) | T2: 2000 |
| cluster_gate:169, :172, :173, :183, :186 | answer | T3 duplicate: 10000 |
| cluster_gate:197, :203, :206 | answer | T4 stale key: 10000 |
| cluster_gate:241 | answer | T5 malicious peers: 10000 |
| cluster_gate:256, :268 | answer | T6 squatter: 2000 (budget under test, `:270` comment) |
| fork_recovery_gate:116, :137, :142 | answer | 2000 (its :134 is a refusal) |
| fork_recovery_gate:134 | **no answer** (`refused`, `unknown` 1, `:170`) | 2000 |
| identity_gate:48, :58, :67 | answer | 2000 (its :53 is a refusal) |
| identity_gate:53 | **no answer** (`missed`, `unknown` 1, `:60`) | 2000 |
| peer_http_gate:90 | answer | already 10000 (`:44`) |
| peer_reset_gate:60, :84 | answer | 2000 (its :71, :76 are refusals) |
| peer_reset_gate:71, :76 | **no answer** (`refused`, `still`, `:89`) | 2000 |

Five forwards expect no answer; 23 expect an answer. Every forward is sent by node-1 (no call passes `sender`).

## 4. Operation order and commits

Apply the pairs in this order. After each commit's pairs: `ast.parse` every changed `.py`, run that item's focused tests (section 8), then commit with explicit paths. Never `git add -A`.

1. This contract. Subject: `Build prompt for the gate reliability batch (four test-only repairs)`. Path: `prompts/gate-reliability-f1-g2-g3-g4.md`. Body ends with the two lines `Refs #1820.` and `Refs #1876.`
2. G4: pairs P-G4-1 to P-G4-15 (P-G4-6 is withdrawn). Subject: `Cluster gate forwards explain a missing reply in full, and success-only tests give node-1 a 10 s budget`. Paths:
   - `tests/fixtures/federation_cluster.py`
   - `tests/fixtures/federation_cluster_node.py`
   - `tests/test_ad1198_cluster_gate.py`
   - `tests/test_ad1198_cluster_harness_seams.py` (new)
   - `tests/test_ad1198_fork_recovery_gate.py`
   - `tests/test_ad1198_identity_gate.py`
   - `tests/test_ad1198_peer_http_gate.py`
   - `tests/test_ad1198_peer_reset_gate.py`

   Body ends `Refs #1876.`
3. F1: pairs P-F1-1 to P-F1-5, then the rounds measurement (section 9.1). Subject: `Shell oracle probes each append to their own log, so a pipeline loses no record`. Paths: `tests/fixtures/ad1328_argv_probe.py`, `tests/test_ad1328_s1_shell_oracle.py`. Body ends `Refs #1820.`
4. G3: pairs P-G3-1, P-G3-2. Subject: `HNSW validation budget is judged on the median of seven calls, and the header-only read is pinned without a clock`. Path: `tests/test_ad822b_hnsw_validation.py`. Body ends `Refs #1876.`
5. G2: pairs P-G2-1 to P-G2-3. Subject: `Recursion-limit guard tests rerun a nested run that ran out of socket buffer space`. Path: `tests/test_bf986_recursion_limit_gc_guard.py`. Body ends `Refs #1876.`
6. Trackers: P-T1, P-T2 and the ledger. Subject: `Trackers: the gate reliability batch`. Paths:
   - `PROGRESS.md`
   - `DECISIONS.md`
   - `docs/development/ad-ledger-snapshot.json`
   - `docs/development/open-ads-report.md`

   Body ends with the two lines `Refs #1820.` and `Refs #1876.`

Ledger: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py` (no `--online`) after P-T1 and P-T2, then the same command with `--check`. After a merge of the base, regenerate rather than resolve by hand.

## 5. Builder: may and may not

- **May:**
  - apply the pairs;
  - run the focused checks and the F1 rounds measurement;
  - fill the placeholder `<K>` in P-T1 and P-T2 from that measurement;
  - run `git diff --check` and `git diff --stat`.
- **May not:**
  - change anything under `src/probos`, or any other test or the gate wrapper;
  - change the harness's 2000 at `federation_cluster.py:119`;
  - add a BF or AD number;
  - mark a test slow;
  - adopt G4 (c).
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising;
  - any focused test red after its item's pairs;
  - F1-M1 surviving any of 20 runs, or failing on any assertion but the file count (section 9.1);
  - F1-M3 or F1-M5 leaving a probe process, or F1-M4 leaving none (section 7, section 9.1);
  - F1-M6 failing with anything but `OSError: F1-M3`, or leaving a probe process after 5 s (section 7);
  - the marks check (section 8) selecting fewer than 4 tests;
  - a `forward(` line whose expectation differs from section 3;
  - a T2 needle (P-G4-9) not found on a green run;
  - an unfilled `<K>` at the trackers commit.

## 6. Implementation

### Section 1: G4, the harness (`tests/fixtures/federation_cluster.py`)

**P-G4-1** (the explanation's log length)

SEARCH:
```
FORWARD_TIMEOUT_S = 30.0
OP_TIMEOUT_S = 60.0

_STRIPPED_PREFIXES = ("PROBOS_", "PYTEST_", "OPENAI_", "OPENROUTER_", "ANTHROPIC_")
```
REPLACE:
```
FORWARD_TIMEOUT_S = 30.0
OP_TIMEOUT_S = 60.0
_EXPLAIN_LOG_LINES = 40  # #1876 G4: the run-log lines an explained forward carries per node

_STRIPPED_PREFIXES = ("PROBOS_", "PYTEST_", "OPENAI_", "OPENROUTER_", "ANTHROPIC_")
```

**P-G4-2** (the proxy thread's liveness)

SEARCH:
```
    def seen(self, lane: str, topic: str | None = None) -> list[bytes]:
        """A copy of every payload ``lane`` received, in order; only those of JSON ``type`` ``topic`` if given."""
        with self._lock:
            payloads = list(self._seen[lane])
        return payloads if topic is None else [payload for payload in payloads if _topic(payload) == topic]
```
REPLACE:
```
    def seen(self, lane: str, topic: str | None = None) -> list[bytes]:
        """A copy of every payload ``lane`` received, in order; only those of JSON ``type`` ``topic`` if given."""
        with self._lock:
            payloads = list(self._seen[lane])
        return payloads if topic is None else [payload for payload in payloads if _topic(payload) == topic]

    def alive(self) -> bool:
        """Whether the relay thread still runs and has recorded no failure (read by ``ClusterHarness.explain``)."""
        return self._thread.is_alive() and not self._failure

    def wait_seen(self, lane: str, topic: str, count: int, timeout: float) -> int:
        """How many payloads of JSON ``type`` ``topic`` the configured ``lane`` has recorded: as soon as that reaches
        ``count``, or at ``timeout`` s if it never does (#1876 G4). A bounded poll that does not raise on timeout; an
        unconfigured ``lane`` raises ``KeyError``, as ``seen`` does. A sender's timeout does not prove that this
        thread has recorded the sender's payload, so a test reads an exact count only after this wait."""
        deadline = time.monotonic() + timeout
        while True:
            seen = len(self.seen(lane, topic))
            if seen >= count or time.monotonic() >= deadline:
                return seen
            time.sleep(0.05)
```

**P-G4-3** (`forward_ok`)

SEARCH:
```
        event = self.control.wait(sender, "forwarded", FORWARD_TIMEOUT_S + 30.0)
        token = self._tokens[path]
        event["ok"] = any(result.get("result") == token for result in event["results"])
        return event

    def status(self, name: str) -> dict[str, Any]:
```
REPLACE:
```
        event = self.control.wait(sender, "forwarded", FORWARD_TIMEOUT_S + 30.0)
        token = self._tokens[path]
        event["ok"] = any(result.get("result") == token for result in event["results"])
        return event

    def forward_ok(self, path: str, sender: str = "node-1", *, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """``forward``, asserting that a result is the token; a failure carries ``explain`` in full (#1876 G4)."""
        event = self.forward(path, sender, params=params)
        assert event["ok"], self.explain(event)
        return event

    def status(self, name: str) -> dict[str, Any]:
```

**P-G4-4** (`explain`)

SEARCH:
```
    def refusal_lines(self, name: str, run: int | None = None) -> list[str]:
        """Every AD-1197 envelope rejection and AD-1198 refusal ``name`` logged."""
        return [line for line in self.log(name, run).splitlines() if _REFUSAL.search(line)]

    def store_rows(self, name: str) -> list[tuple[Any, ...]]:
```
REPLACE:
```
    def refusal_lines(self, name: str, run: int | None = None) -> list[str]:
        """Every AD-1197 envelope rejection and AD-1198 refusal ``name`` logged."""
        return [line for line in self.log(name, run).splitlines() if _REFUSAL.search(line)]

    def explain(self, out: Mapping[str, Any]) -> str:
        """A forward's whole outcome as text, which pytest never shortens (a dict message is cut to 240 characters),
        and the state that splits a missing reply three ways (#1876 G4): no ``intent_request`` on the 1to2 lane
        (node-1 or the proxy thread), a request node-2 did not receive (the proxy or the ROUTER), or a request
        received with no ``intent_response`` (node-2's loop or its reply). The lane counts run from the proxy's start.
        Then the tail of each node's current run log, which holds the node runner's forward lines. Each part is read
        and rendered inside its own guard: one that raises an ``Exception`` (a circular outcome, a failed status or
        run read) is rendered as unavailable in its place, and the other parts are still assembled. The exception is
        rendered with its type name and text; if that raises, with its name alone; if that raises too, as a fixed
        text. So no ``Exception`` raised while reading or rendering a part masks the assertion it explains. (The
        harness's own ``proxy`` and ``_runs``, which choose the parts, are read as they are.)"""

        def unavailable(error: Exception) -> str:
            try:
                return f"unavailable ({type(error).__name__}: {error})"
            except Exception:  # noqa: BLE001 -- its text (or its formatting) raises: try its name alone
                pass
            try:
                return f"unavailable ({type(error).__name__}: its text could not be rendered)"
            except Exception:  # noqa: BLE001 -- nor its name: a constant, which cannot raise
                return "unavailable (an exception whose name and text could not be rendered)"

        try:
            outcome = json.dumps(out, sort_keys=True, default=str)
        except Exception as error:  # noqa: BLE001 -- rendered in place of the outcome, never raised over the assertion
            outcome = unavailable(error)
        parts = [f"forward outcome {outcome}"]
        if self.proxy is not None:
            try:
                parts.append(
                    f"proxy alive {self.proxy.alive()}: "
                    f"1to2 intent_request {len(self.proxy.seen('1to2', 'intent_request'))}, "
                    f"2to1 intent_response {len(self.proxy.seen('2to1', 'intent_response'))}"
                )
            except Exception as error:  # noqa: BLE001 -- rendered in place of the lane counts
                parts.append(f"proxy {unavailable(error)}")
        if "node-2" in self._runs:
            try:
                parts.append(f"node-2 intents_received {self.status('node-2')['federation']['intents_received']}")
            except Exception as error:  # noqa: BLE001 -- rendered in place of the read, never raised over the assertion
                parts.append(f"node-2 intents_received {unavailable(error)}")
        for name in NODES:
            try:
                run = self.run_of(name)
                tail = self.log(name, run).splitlines()[-_EXPLAIN_LOG_LINES:]
                parts.append(f"{name} run {run} log, last {len(tail)} lines:\n" + "\n".join(tail))
            except Exception as error:  # noqa: BLE001 -- rendered in place of the run number and the tail
                parts.append(f"{name} log {unavailable(error)}")
        return "\n".join(parts)

    def store_rows(self, name: str) -> list[tuple[Any, ...]]:
```

### Section 2: G4, the node runner (`tests/fixtures/federation_cluster_node.py`)

**P-G4-5**

SEARCH:
```
    if op == "forward":
        began = time.monotonic()
        outcome = await asyncio.wait_for(
            bridge.forward_intent(IntentMessage(intent=command["intent"], params=command.get("params", {}))),
            timeout=float(command.get("timeout", 30)),
        )
        return "forwarded", {
            "seconds": round(time.monotonic() - began, 2),
            "results": [{"success": result.success, "result": result.result, "error": result.error} for result in outcome],
```
REPLACE:
```
    if op == "forward":
        began = time.monotonic()
        # #1876 G4: the forward's start and end, with its seconds, in the run log (the parent sends stderr there); a
        # forward that raises is logged too, then answered ``error`` by ``main``.
        print(f"cluster node: forward {command['intent']} began", file=sys.stderr, flush=True)
        try:
            outcome = await asyncio.wait_for(
                bridge.forward_intent(IntentMessage(intent=command["intent"], params=command.get("params", {}))),
                timeout=float(command.get("timeout", 30)),
            )
        except BaseException as error:
            print(
                f"cluster node: forward {command['intent']} raised after {round(time.monotonic() - began, 2)} s: "
                f"{type(error).__name__}: {error}",
                file=sys.stderr, flush=True,
            )
            raise
        seconds = round(time.monotonic() - began, 2)
        print(
            f"cluster node: forward {command['intent']} ended in {seconds} s (attempted {outcome.peers_attempted}, "
            f"answered {outcome.peers_answered}, admitted {outcome.peers_admitted}, unknown {outcome.peers_unknown})",
            file=sys.stderr, flush=True,
        )
        return "forwarded", {
            "seconds": seconds,
            "results": [{"success": result.success, "result": result.result, "error": result.error} for result in outcome],
```
Oracle note: the strings `cluster node: forward read_file began` and `cluster node: forward read_file ended in` must appear verbatim in the run log, because P-G4-7's needles are those strings. The markers contain no `AD-` text, so they never match `_REFUSAL` (`federation_cluster.py:70-72`) or the gate files' `not in cluster.log(...)` checks.

### Section 3: G4, the cluster gate (`tests/test_ad1198_cluster_gate.py`)

P-G4-6 is withdrawn (review round 2, finding 3). The `yaml` and `derive_node_config` imports it added served only the budget-plumbing test, which moves to `tests/test_ad1198_cluster_harness_seams.py` (P-G4-15). The cluster gate's imports stay as on main.

**P-G4-7** (constants)

SEARCH:
```
_UNSIGNED_FROM_NODE_1 = "AD-1198: envelope 'ping' from 'node-1' refused (unsigned from a pinned peer)"
_DID_PREFIX = "did:probos:"


def _sealed_wire(
```
REPLACE:
```
_UNSIGNED_FROM_NODE_1 = "AD-1198: envelope 'ping' from 'node-1' refused (unsigned from a pinned peer)"
_DID_PREFIX = "did:probos:"
# #1876 G4 (b): node-1 sends every forward. A test whose forwards all expect an answer gives them 10 s (the precedent is
# tests/test_ad1198_peer_http_gate.py). A test with a forward that must go unanswered keeps the harness's 2 s, since
# that forward waits out its whole budget, and so does the squatter test, whose comment pins that the unhardened path
# times out.
_SUCCESS_BUDGET = {"node-1": {"federation": {"forward_timeout_ms": 10000}}}
# The node runner's forward lines, which an unanswered forward's explanation must carry in full.
_FORWARD_BEGAN = "cluster node: forward read_file began"
_FORWARD_ENDED = "cluster node: forward read_file ended in"


def _sealed_wire(
```

**P-G4-8** (T1)

SEARCH:
```
@pytest.mark.timeout(300)
def test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm") as cluster:
        minted = cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")

        out = cluster.forward(path)

        assert out["ok"] and (out["answered"], out["admitted"], out["unknown"]) == (1, 1, 0), out
        assert _received(cluster) == 1
```
REPLACE:
```
@pytest.mark.timeout(300)
def test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm", extras=_SUCCESS_BUDGET) as cluster:
        minted = cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")

        out = cluster.forward(path)

        assert out["ok"] and (out["answered"], out["admitted"], out["unknown"]) == (1, 1, 0), cluster.explain(out)
        assert _received(cluster) == 1
```

**P-G4-9** (T2: keeps 2000; carries the regression check)

SEARCH:
```
@pytest.mark.timeout(300)
def test_m6_partition_admits_nothing_and_heals_without_rekeying(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm") as cluster:
        minted = cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]  # premise: the proxied path works
        assert _received(cluster) == 1

        _proxy(cluster).set_drop(True)
        cut = cluster.forward(path)

        assert not cut["ok"] and (cut["unknown"], cut["answered"]) == (1, 0), cut
        assert _received(cluster) == 1  # nothing crossed the partition
        _proxy(cluster).set_drop(False)
        healed = cluster.forward(path)
        assert healed["ok"], healed
        assert _received(cluster) == 2
```
REPLACE:
```
@pytest.mark.timeout(300)
def test_m6_partition_admits_nothing_and_heals_without_rekeying(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm") as cluster:
        minted = cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)  # premise: the proxied path works
        assert _received(cluster) == 1

        _proxy(cluster).set_drop(True)
        cut = cluster.forward(path)

        assert not cut["ok"] and (cut["unknown"], cut["answered"]) == (1, 0), cluster.explain(cut)
        # The relay records a payload before it drops it, but node-1's timeout does not prove that the relay thread
        # has recorded this one yet (it polls every 50 ms and can be starved), so the exact lane count below is read
        # only after a bounded wait.
        recorded = _proxy(cluster).wait_seen("1to2", "intent_request", 2, timeout=10.0)
        assert recorded == 2, (
            f"premise: the relay recorded both requests within 10 s, the second while dropping it; it recorded "
            f"{recorded}:\n{cluster.explain(cut)}"
        )
        # #1876 G4 regression check: an unanswered forward (the partition stalls node-2 for node-1) fails with its
        # whole explanation; pytest would cut a dict message to 240 characters.
        with pytest.raises(AssertionError) as unanswered:
            assert cut["ok"], cluster.explain(cut)
        shown = str(unanswered.value)
        for needle in (
            '"unknown": 1', '"seconds": ', '"results": ', "1to2 intent_request 2, 2to1 intent_response 1",
            "node-2 intents_received 1", _FORWARD_BEGAN, _FORWARD_ENDED,
        ):
            assert needle in shown, f"the explanation lacks {needle!r}:\n{shown}"
        assert _received(cluster) == 1  # nothing crossed the partition
        _proxy(cluster).set_drop(False)
        healed = cluster.forward(path)
        assert healed["ok"], cluster.explain(healed)
        assert _received(cluster) == 2
```
Oracle note: the counts are 2 and 1 because the proxy records a dropped payload before it drops it (`federation_cluster.py:269`, `:316-317`) and `seen` filters by JSON `type`, so gossip is not counted. `wait_seen` makes the 2 the protocol's count rather than the scheduler's: node-1's timeout alone does not prove that the relay thread has recorded the second request (review round 1, finding 3).

**P-G4-10** (T3)

SEARCH:
```
@pytest.mark.timeout(300)
def test_m6_duplicate_runs_once_and_restart_refuses_a_pre_restart_replay(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm") as cluster:
        cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]

        _proxy(cluster).duplicate_next("1to2")
        assert cluster.forward(path)["ok"]
        assert cluster.forward(path)["ok"]  # a barrier: node-2 handles its inbound in order

        assert len(_proxy(cluster).seen("1to2", "intent_request")) == 3  # premise: three requests, one doubled
        assert _received(cluster) == 3
        first_run = cluster.run_of("node-2")
        assert cluster.log("node-2", first_run).count(_DUPLICATE) == 1
        pre = _proxy(cluster).seen("1to2", "intent_request")[0]
        cluster.restart("node-2")
        restarted = cluster.run_of("node-2")
        assert restarted == first_run + 1
        assert cluster.forward(path)["ok"]
        assert _received(cluster) == 1  # the counter is per process (H12)
        _proxy(cluster).inject("1to2", pre)
        assert cluster.forward(path)["ok"]  # a barrier
        assert _received(cluster) == 2
        assert _DUPLICATE in cluster.log("node-2", restarted)
```
REPLACE:
```
@pytest.mark.timeout(300)
def test_m6_duplicate_runs_once_and_restart_refuses_a_pre_restart_replay(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm", extras=_SUCCESS_BUDGET) as cluster:
        cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)

        _proxy(cluster).duplicate_next("1to2")
        cluster.forward_ok(path)
        cluster.forward_ok(path)  # a barrier: node-2 handles its inbound in order

        assert len(_proxy(cluster).seen("1to2", "intent_request")) == 3  # premise: three requests, one doubled
        assert _received(cluster) == 3
        first_run = cluster.run_of("node-2")
        assert cluster.log("node-2", first_run).count(_DUPLICATE) == 1
        pre = _proxy(cluster).seen("1to2", "intent_request")[0]
        cluster.restart("node-2")
        restarted = cluster.run_of("node-2")
        assert restarted == first_run + 1
        cluster.forward_ok(path)
        assert _received(cluster) == 1  # the counter is per process (H12)
        _proxy(cluster).inject("1to2", pre)
        cluster.forward_ok(path)  # a barrier
        assert _received(cluster) == 2
        assert _DUPLICATE in cluster.log("node-2", restarted)
```

**P-G4-11** (T4)

SEARCH:
```
@pytest.mark.timeout(300)
def test_m6_stale_key_replay_is_refused_after_rotation(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm") as cluster:
        minted = cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]
        (pre,) = _proxy(cluster).seen("1to2", "intent_request")

        rotated = cluster.rotate("node-1")

        assert rotated["key_seq"] == minted["node-1"].key_seq + 1 and rotated["kid"] != minted["node-1"].kid
        assert cluster.forward(path)["ok"]  # node-2's hold grows to the rotated key
        assert _STALE_KEY not in cluster.log("node-2")  # premise: nothing stale yet
        _proxy(cluster).inject("1to2", pre)
        assert cluster.forward(path)["ok"]  # a barrier
        assert _received(cluster) == 3
        assert _STALE_KEY in cluster.log("node-2")
```
REPLACE:
```
@pytest.mark.timeout(300)
def test_m6_stale_key_replay_is_refused_after_rotation(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="mitm", extras=_SUCCESS_BUDGET) as cluster:
        minted = cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)
        (pre,) = _proxy(cluster).seen("1to2", "intent_request")

        rotated = cluster.rotate("node-1")

        assert rotated["key_seq"] == minted["node-1"].key_seq + 1 and rotated["kid"] != minted["node-1"].kid
        cluster.forward_ok(path)  # node-2's hold grows to the rotated key
        assert _STALE_KEY not in cluster.log("node-2")  # premise: nothing stale yet
        _proxy(cluster).inject("1to2", pre)
        cluster.forward_ok(path)  # a barrier
        assert _received(cluster) == 3
        assert _STALE_KEY in cluster.log("node-2")
```

**P-G4-12** (T5, two pairs: the `with` line is identical in T5 and T6, so each pair is anchored on unique lines)

P-G4-12a SEARCH:
```
def test_m6_malicious_peers_are_refused_and_the_genuine_peer_is_admitted(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="direct") as cluster:
        minted = cluster.mint()
        cluster.boot("node-2")
```
REPLACE:
```
def test_m6_malicious_peers_are_refused_and_the_genuine_peer_is_admitted(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="direct", extras=_SUCCESS_BUDGET) as cluster:
        minted = cluster.mint()
        cluster.boot("node-2")
```
P-G4-12b SEARCH:
```
        assert _received(cluster) == 0
        cluster.boot("node-1")
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]
        assert _received(cluster) == 1
        cluster.stop(*NODES)
```
REPLACE:
```
        assert _received(cluster) == 0
        cluster.boot("node-1")
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)
        assert _received(cluster) == 1
        cluster.stop(*NODES)
```

**P-G4-13** (T6 keeps 2000)

SEARCH:
```
@pytest.mark.timeout(300)
def test_m6_restarted_peer_is_not_locked_out_by_a_routing_id_squatter(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="direct") as cluster:
        cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]
        cluster.stop("node-1")
        context = zmq.Context()
        squatter = context.socket(zmq.DEALER)
        try:
            squatter.setsockopt(zmq.LINGER, 0)
            squatter.setsockopt(zmq.IDENTITY, b"node-1")
            squatter.connect(f"tcp://127.0.0.1:{cluster.router_port('node-2')}")
            squatter.send(_unsigned_ping("t6-squatter"))
            cluster.wait_for_log("node-2", _UNSIGNED_FROM_NODE_1)  # premise: the squatter holds the routing id

            cluster.boot("node-1")
            out = cluster.forward(path)  # while the squatter is still connected

            assert out["ok"] and out["answered"] == 1, out  # without hardening this times out (probe PQ Q-b)
        finally:
            squatter.close(linger=0)
            context.term()
```
REPLACE:
```
@pytest.mark.timeout(300)
def test_m6_restarted_peer_is_not_locked_out_by_a_routing_id_squatter(tmp_path: Path) -> None:
    with ClusterHarness(tmp_path, topology="direct") as cluster:
        cluster.mint()
        cluster.boot()
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)
        cluster.stop("node-1")
        context = zmq.Context()
        squatter = context.socket(zmq.DEALER)
        try:
            squatter.setsockopt(zmq.LINGER, 0)
            squatter.setsockopt(zmq.IDENTITY, b"node-1")
            squatter.connect(f"tcp://127.0.0.1:{cluster.router_port('node-2')}")
            squatter.send(_unsigned_ping("t6-squatter"))
            cluster.wait_for_log("node-2", _UNSIGNED_FROM_NODE_1)  # premise: the squatter holds the routing id

            cluster.boot("node-1")
            out = cluster.forward(path)  # while the squatter is still connected

            assert out["ok"] and out["answered"] == 1, cluster.explain(out)  # without hardening this times out (probe PQ Q-b)
        finally:
            squatter.close(linger=0)
            context.term()
```

### Section 4: G4, the other gate files

**P-G4-14a** (`tests/test_ad1198_fork_recovery_gate.py`, keeps 2000)

SEARCH:
```
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]  # node-2 holds node-1 at its minted key

        cluster.stop("node-1")
```
REPLACE:
```
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)  # node-2 holds node-1 at its minted key

        cluster.stop("node-1")
```
**P-G4-14b** (same file)

SEARCH:
```
    # node-2: one refusal and one resync; identity.db moved first and marked the transfer in its unit, then the hold moved
    assert (refused["ok"], refused["unknown"]) == (False, 1), refused
    assert served["ok"] is True and again["ok"] is True, (served, again)
    assert node_2_refusals == [held_history] and node_1_refusals == []
```
REPLACE:
```
    # node-2: one refusal and one resync; identity.db moved first and marked the transfer in its unit, then the hold moved
    assert (refused["ok"], refused["unknown"]) == (False, 1), refused
    assert served["ok"] is True and again["ok"] is True, cluster.explain(served) + "\n" + cluster.explain(again)
    assert node_2_refusals == [held_history] and node_1_refusals == []
```
(This assertion runs after the harness closed. `explain` then reads no live state, because `_runs` is empty and the topology is direct: it renders the JSON and the logs only.)

**P-G4-14c** (`tests/test_ad1198_identity_gate.py`, keeps 2000)

SEARCH:
```
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]  # node-2 holds node-1 at its minted key, and node-1 holds node-2
        for _ in range(_GAP):
```
REPLACE:
```
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)  # node-2 holds node-1 at its minted key, and node-1 holds node-2
        for _ in range(_GAP):
```
**P-G4-14d** (same file)

SEARCH:
```
        assert (missed["ok"], missed["unknown"]) == (False, 1), missed
        assert again["ok"] is True, again
        restarted = cluster.restart("node-2")  # A-1: the resynchronised hold is judged at start on identity.db's chain
```
REPLACE:
```
        assert (missed["ok"], missed["unknown"]) == (False, 1), missed
        assert again["ok"] is True, cluster.explain(again)
        restarted = cluster.restart("node-2")  # A-1: the resynchronised hold is judged at start on identity.db's chain
```
**P-G4-14e** (same file)

SEARCH:
```
        after = cluster.forward(path)
        assert after["ok"] is True, after
        cluster.stop(*NODES)
```
REPLACE:
```
        after = cluster.forward(path)
        assert after["ok"] is True, cluster.explain(after)
        cluster.stop(*NODES)
```
**P-G4-14f** (`tests/test_ad1198_peer_http_gate.py`, already 10000)

SEARCH:
```
        out = cluster.forward(token_path, params={"attachment_ref": sha})

        assert out["ok"], out
        assert cluster.has_attachment("node-2", sha)
```
REPLACE:
```
        out = cluster.forward(token_path, params={"attachment_ref": sha})

        assert out["ok"], cluster.explain(out)
        assert cluster.has_attachment("node-2", sha)
```
**P-G4-14g** (`tests/test_ad1198_peer_reset_gate.py`, keeps 2000)

SEARCH:
```
        path, _ = cluster.write_token("node-2")
        assert cluster.forward(path)["ok"]  # node-2 holds node-1 at its minted key
        first = cluster.transfer("node-1", "node-2")  # node-2's identity.db now stores node-1's chain
```
REPLACE:
```
        path, _ = cluster.write_token("node-2")
        cluster.forward_ok(path)  # node-2 holds node-1 at its minted key
        first = cluster.transfer("node-1", "node-2")  # node-2's identity.db now stores node-1's chain
```
**P-G4-14h** (same file)

SEARCH:
```
        cluster.stop(*NODES)

        assert (refused["ok"], still["ok"], after["ok"]) == (False, False, True)
        assert (unauthorised.status_code, wrong.status_code) == (401, 422)
```
REPLACE:
```
        cluster.stop(*NODES)

        assert (refused["ok"], still["ok"], after["ok"]) == (False, False, True), "\n".join(
            cluster.explain(event) for event in (refused, still, after)
        )
        assert (unauthorised.status_code, wrong.status_code) == (401, 422)
```

### Section 4b: G4, the harness seams (`tests/test_ad1198_cluster_harness_seams.py`, new)

**P-G4-15** (new module; review round 2, findings 1, 3 and 6)

CREATE: tests/test_ad1198_cluster_harness_seams.py
```
"""AD-1198 (#1135) M6 and #1876 G4: the cluster harness's own seams, checked with no node running.

``tests/test_ad1198_cluster_gate.py`` marks its whole module ``slow`` and ``heavy_fixture``, because each of its tests
boots two real ProbOS processes. The tests here boot none (a derived config, a proxy relaying to a closed port, a
harness that is never entered), so they carry no mark and a ``-m 'not slow'`` run keeps them. No test reaches the
real OS keyring (AD-1196's autouse guard is imported, H5).
"""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.fixtures.federation_cluster import NODES, ClusterHarness, WireProxy, derive_node_config
from tests.test_ad1196_did_key_binding import (  # noqa: F401 -- importing the autouse guard applies it here (H5)
    _no_real_os_keyring,
)
from tests.test_ad1198_cluster_gate import _SUCCESS_BUDGET, _send_raw


def test_m6_a_pinned_extra_overrides_the_harness_forward_budget(tmp_path: Path) -> None:
    """#1876 G4 (b): ``_SUCCESS_BUDGET`` reaches node-1 only because a pinned boot merges its extras after the harness's
    own ``forward_timeout_ms=2000`` (``derive_node_config``); without extras the harness's value stands."""
    kept = derive_node_config(
        "node-1", tmp_path / "kept", bind_port=50001, peer_port=50002, phase="pinned", pinned_public_key="pin",
    )
    raised = derive_node_config(
        "node-1", tmp_path / "raised", bind_port=50001, peer_port=50002, phase="pinned", pinned_public_key="pin",
        extra=_SUCCESS_BUDGET["node-1"],
    )
    assert yaml.safe_load(kept.read_text(encoding="utf-8"))["federation"]["forward_timeout_ms"] == 2000
    assert yaml.safe_load(raised.read_text(encoding="utf-8"))["federation"]["forward_timeout_ms"] == 10000


def test_m6_the_proxy_wait_counts_a_request_the_relay_records_late(monkeypatch: pytest.MonkeyPatch) -> None:
    """#1876 G4: ``WireProxy.wait_seen`` returns once the relay thread has recorded the counted payload, even one that
    arrives after the wait began (a sender's timeout does not prove the relay has recorded its request), and returns
    the short count at its deadline when the payload never arrives. The request is sent only after the wait has looked
    once and seen nothing, so the late arrival is what is tested whatever the scheduling (a sleep before the send did
    not prove that the waiting thread had started). No node runs: the partition is on, so nothing is relayed to the
    back port, which is closed (port 9, as ``CLOSED_PORT_URL``)."""
    proxy = WireProxy({"1to2": 9})
    try:
        proxy.set_drop(True)
        # Before the spy is installed, so that this wait's empty looks cannot release the send below.
        assert proxy.wait_seen("1to2", "intent_request", 1, timeout=0.2) == 0  # never sent: the short count, no raise
        request = json.dumps({"type": "intent_request", "message_id": "late"}).encode()
        recorded = proxy.seen
        looked_empty = threading.Event()

        def seen(lane: str, topic: str | None = None) -> list[bytes]:
            payloads = recorded(lane, topic)
            if not payloads:
                looked_empty.set()
            return payloads

        monkeypatch.setattr(proxy, "seen", seen)
        with ThreadPoolExecutor(max_workers=1) as pool:
            waiting = pool.submit(proxy.wait_seen, "1to2", "intent_request", 1, 10.0)
            assert looked_empty.wait(10.0), "premise: the wait saw nothing before the request was sent"
            _send_raw(proxy.front_port("1to2"), request, b"node-1")
            assert waiting.result(timeout=20.0) == 1
        assert recorded("1to2", "intent_request") == [request]
    finally:
        proxy.close()


def test_m6_explain_renders_an_outcome_it_cannot_serialize_and_assembles_the_rest(tmp_path: Path) -> None:
    """#1876 G4: ``explain`` renders a part it cannot read or serialize as unavailable and still assembles the others,
    so the assertion it explains is never masked (a circular outcome made ``json.dumps`` raise before any evidence was
    assembled). The harness is not entered: no node or proxy runs, and each node's log tail is empty."""
    circular: dict[str, Any] = {"unknown": 1}
    circular["self"] = circular
    shown = ClusterHarness(tmp_path, topology="direct").explain(circular)
    assert shown.startswith("forward outcome unavailable (ValueError: "), shown
    for name in NODES:
        assert f"{name} run 0 log, last 0 lines:" in shown, shown


class _TextRaises(Exception):
    """An exception whose own text raises."""

    def __str__(self) -> str:
        raise RuntimeError("exception text unavailable")


class _Unrenderable:
    """An outcome value whose ``str`` (``json.dumps``'s ``default``) raises ``_TextRaises``."""

    def __str__(self) -> str:
        raise _TextRaises


class _FormatRaises(str):
    """A ``str`` whose ``__format__`` raises: an f-string that interpolates it raises."""

    def __format__(self, spec: str) -> str:
        raise RuntimeError("diagnostic text formatting failed")


class _TextFormatRaises(Exception):
    """An exception whose own text is a ``_FormatRaises`` (review round 3)."""

    def __str__(self) -> str:
        return _FormatRaises("original diagnostic")


class _Unformattable:
    """An outcome value whose ``str`` (``json.dumps``'s ``default``) raises ``_TextFormatRaises``."""

    def __str__(self) -> str:
        raise _TextFormatRaises


class _NameFormatRaises(Exception):
    """An exception whose type name is a ``_FormatRaises``: nothing that quotes its name can be interpolated."""


_NameFormatRaises.__name__ = _FormatRaises("_NameFormatRaises")


def test_m6_explain_survives_a_failed_run_read_and_an_exception_whose_text_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1876 G4: an outcome whose conversion raises an exception whose own text raises, and a run-number read that
    raises, are each rendered as unavailable, and the rest is still assembled: neither escapes ``explain``."""
    harness = ClusterHarness(tmp_path, topology="direct")

    def run_of(name: str) -> int:
        raise RuntimeError(f"no run number for {name}")

    monkeypatch.setattr(harness, "run_of", run_of)
    shown = harness.explain({"unknown": 1, "value": _Unrenderable()})
    assert shown.startswith("forward outcome unavailable (_TextRaises: its text could not be rendered)\n"), shown
    for name in NODES:
        assert f"{name} log unavailable (RuntimeError: no run number for {name})" in shown, shown


def test_m6_explain_survives_an_exception_whose_text_or_name_cannot_be_formatted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1876 G4 (review round 3): an exception whose text is a ``str`` subtype that cannot be formatted is rendered
    with its text, and one whose type name cannot be formatted is rendered as a fixed text; neither escapes
    ``explain``, and the rest is still assembled."""
    with pytest.raises(RuntimeError, match="diagnostic text formatting failed"):
        f"{str(_TextFormatRaises())}"  # premise: the round-3 body's interpolation of the converted text raises
    assert type(_NameFormatRaises.__name__) is _FormatRaises  # premise: the type name kept its subtype
    harness = ClusterHarness(tmp_path, topology="direct")

    def run_of(name: str) -> int:
        raise _NameFormatRaises(f"no run number for {name}")

    monkeypatch.setattr(harness, "run_of", run_of)
    shown = harness.explain({"unknown": 1, "value": _Unformattable()})
    assert shown.startswith("forward outcome unavailable (_TextFormatRaises: original diagnostic)\n"), shown
    for name in NODES:
        assert f"{name} log unavailable (an exception whose name and text could not be rendered)" in shown, shown
```

Oracle notes:
- `monkeypatch.setattr` on an instance works because neither class declares `__slots__` (`federation_cluster.py:270-286`, `:406-438`). `wait_seen` calls `self.seen(...)`, so it reads the instance attribute first.
- The spy sets the event only after a snapshot that came back empty, so that snapshot happens before the send, and the send happens before the relay records the request.
- Python 3.12's one-shot C encoder (`json/encoder.py:247`) passes `default`'s exception through unchanged; there is no `add_note` in that file.
- Importing private helpers from the gate module follows the precedent at `test_ad1198_a2a_peer_gate.py:31`. No `test_*` name and no `pytestmark` is imported, so nothing is collected twice and no mark is inherited.

### Section 5: F1, the probe (`tests/fixtures/ad1328_argv_probe.py`)

**P-F1-1** (whole file)

SEARCH:
```
"""AD-1328 S1 repair (R6): the argv probe the shell oracle runs.

Appends the arguments this process received, as one JSON line, to the file named by
``AD1328_PROBE_LOG``; prints nothing. Started by the shells under test, never imported.
"""

import json
import os
import sys

with open(os.environ["AD1328_PROBE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
```
REPLACE:
```
"""AD-1328 S1 repair (R6): the argv probe the shell oracle runs.

Appends the arguments this process received, as one JSON line, to its own file ``<AD1328_PROBE_LOG>.<pid>``; prints
nothing. Started by the shells under test, never imported. One file per process (#1820 bf-983 F1): the probes of a
pipeline start at about the same instant, and on Windows two appends to one file can lose one of the lines. Mode "a"
still appends when a later probe of the same row reuses the pid of one that has exited.
"""

import json
import os
import sys

with open(f"{os.environ['AD1328_PROBE_LOG']}.{os.getpid()}", "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
```

### Section 6: F1, the oracle test (`tests/test_ad1328_s1_shell_oracle.py`)

**P-F1-2** (docstring)

SEARCH:
```
  the row's real text; what the probe received is admitted by the policy's reading of that same text and, where the
  row records it, equals the recorded argv.

A live row that fails is a finding for the Architect
```
REPLACE:
```
  the row's real text; what the probe received is admitted by the policy's reading of that same text and, where the
  row records it, equals the recorded argv;
* ``test_probes_started_at_once_each_leave_their_record``: probes released at one instant against one log path each
  leave their record (#1820 bf-983 F1: each probe appends to its own ``<log>.<pid>``).

A live row that fails is a finding for the Architect
```
**P-F1-3** (import)

SEARCH:
```
import shutil
import subprocess
import sys
from collections.abc import Sequence
```
REPLACE:
```
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
```
**P-F1-4** (`_read_log`)

SEARCH:
```
def _read_log(log: Path) -> list[list[str]]:
    """The argv lists the probe appended, one JSON line per invocation; none when no probe ran."""
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _expected_live(row: dict[str, Any], shell: str) -> list[list[str]] | None:
```
REPLACE:
```
def _read_log(log: Path) -> list[list[str]]:
    """The argv lists the probes recorded, one JSON line per invocation, read from every ``<log>.<pid>`` file (each
    probe appends to its own: #1820 bf-983 F1); none when no probe ran. Files are read in name order, which is not the
    start order; no comparison depends on order (``_distinct_admission`` and the sorted ``live`` check)."""
    return [
        json.loads(line)
        for path in sorted(log.parent.glob(f"{log.name}.*"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _expected_live(row: dict[str, Any], shell: str) -> list[list[str]] | None:
```
**P-F1-5** (the concurrency test, between `test_live_shell_agrees` and the P11/P17 test)

SEARCH:
```
    expected = _expected_live(row, shell)
    if expected is not None:
        assert sorted(observed) == sorted(expected), f"the row records the argv lists {expected!r}: {context}"


@pytest.mark.parametrize("row_id", ["P11", "P17"])
```
REPLACE:
```
    expected = _expected_live(row, shell)
    if expected is not None:
        assert sorted(observed) == sorted(expected), f"the row records the argv lists {expected!r}: {context}"


# #1820 bf-983 F1: each child marks itself ready with a file, waits for the parent's release file, spins to the instant
# it holds and runs the probe's own code, so the probes' appends meet as a pipeline's do. Files, not pipes: a pipe read
# has no portable deadline (Windows cannot select() a pipe), and POSIX Popen.communicate() flushes stdin first, which
# raises once stdin is closed. A child released as "abort", or not released within its wait argument, exits by itself
# whatever its process tree; the spin is capped at 1 s, so nothing depends on perf_counter() agreeing across processes.
_RELEASED_PROBE = """\
import os
import runpy
import sys
import time

probe, tag, ready, release_file, wait_s = sys.argv[1:6]
deadline = time.monotonic() + float(wait_s)
open(ready, "w").close()
while not os.path.exists(release_file):
    if time.monotonic() > deadline:
        sys.exit(f"probe {tag}: not released within {wait_s} s")
    time.sleep(0.001)
with open(release_file, encoding="ascii") as handle:
    instant = handle.read()
if instant == "abort":
    sys.exit(f"probe {tag}: the round was abandoned")
release = float(instant)
spin_cap = time.monotonic() + 1.0
while time.perf_counter() < release and time.monotonic() < spin_cap:
    pass
sys.argv = [probe, tag]
runpy.run_path(probe, run_name="__main__")
"""
_CONCURRENT_PROBES = 8
# Chosen by measurement (2026-11-28, with the earlier stdin barrier): with one shared file, the lost-record check
# failed 0 of 20 runs at 10 rounds, 1 of 5 at 20 and 2 of 5 at 40, so rounds cannot carry the kill. The per-round
# file count fails the shared file in round 0. Three rounds keep the symptom check short (a 10-round run took 4.6 s).
_CONCURRENT_ROUNDS = 3
_RELEASE_LEAD_S = 0.05
# Per round: every probe ready within _PROBE_READY_S of the last spawn, every probe exited within _PROBE_FINISH_S of
# the release, every child reaped within _PROBE_REAP_S of the round's end; a probe never released exits by itself
# after _PROBE_WAIT_S. Two slow passing rounds and one failing round stay under 100 s, inside the 180 s test timeout.
_PROBE_READY_S = 20.0
_PROBE_FINISH_S = 10.0
_PROBE_REAP_S = 5.0
_PROBE_WAIT_S = 30.0


def _publish(path: Path, text: str) -> None:
    """``text`` written to ``path`` atomically (``os.replace``), so a probe that sees the file reads all of it."""
    pending = path.with_name(f"{path.name}.tmp")
    pending.write_text(text, encoding="ascii")
    os.replace(pending, path)


def _probe_stderr(barrier: Path, tag: str) -> str:
    path = barrier / f"stderr.{tag}"
    return path.read_text(encoding="utf-8", errors="replace")[-500:] if path.exists() else ""


def _abandon(children: Sequence[subprocess.Popen[bytes]], release_file: Path) -> None:
    """End a round's probes within ``_PROBE_REAP_S`` once its ``try`` exits. An unreleased round is released as
    ``abort`` first, so a waiting probe exits by itself whatever its process tree; then every child still running is
    killed and waited for. Each step is guarded on its own: an ``Exception`` while releasing the round or ending one
    child is swallowed and the next child is still ended, so none replaces the failure being reported. A child left
    running that way still exits by itself: on its release, or at its own deadline (``_PROBE_WAIT_S``)."""
    try:
        if not release_file.exists():
            _publish(release_file, "abort")
    except Exception:  # noqa: BLE001 -- swallowed: the kills below and each probe's own deadline still end the round
        pass
    deadline = time.monotonic() + _PROBE_REAP_S
    for child in children:
        try:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=max(0.0, deadline - time.monotonic()))
        except Exception:  # noqa: BLE001 -- swallowed per child: raising here would replace the failure being reported
            pass


def test_probes_started_at_once_each_leave_their_record(tmp_path: Path) -> None:
    """#1820 bf-983 F1: ``_CONCURRENT_PROBES`` probes released at one instant against one log path each write their
    own file holding one record, and ``_read_log`` returns one record per probe, in every one of
    ``_CONCURRENT_ROUNDS`` rounds. The file count does not depend on the race: probes sharing one file fail it in
    round 0. When the probes shared one file, two-process trials lost a line in 5 of 120 on Windows (the item's
    reproduction). Every wait is bounded. A round's cleanup ends each probe in its own guard, so one that cannot be
    ended neither stops the others nor replaces the failure reported, and it still exits by itself."""
    for round_number in range(_CONCURRENT_ROUNDS):
        round_dir = tmp_path / f"round{round_number}"
        barrier = round_dir / "barrier"
        barrier.mkdir(parents=True)
        log = round_dir / "ad1328_probe.log"
        release_file = barrier / "release"
        tags = [f"r{round_number}p{index}" for index in range(_CONCURRENT_PROBES)]
        env = {**os.environ, "AD1328_PROBE_LOG": str(log)}
        children: list[subprocess.Popen[bytes]] = []
        sinks: list[Any] = []
        try:
            for tag in tags:
                sinks.append(open(barrier / f"stderr.{tag}", "wb"))
                children.append(subprocess.Popen(
                    [sys.executable, "-c", _RELEASED_PROBE, str(_PROBE_PATH), tag, str(barrier / f"ready.{tag}"),
                     str(release_file), str(_PROBE_WAIT_S)],
                    cwd=round_dir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=sinks[-1],
                ))
            ready_by = time.monotonic() + _PROBE_READY_S
            while missing := [tag for tag in tags if not (barrier / f"ready.{tag}").exists()]:
                exited = [
                    (tag, child.returncode, _probe_stderr(barrier, tag))
                    for tag, child in zip(tags, children) if child.poll() is not None
                ]
                assert not exited, f"round {round_number}: premise: a probe exited before its release: {exited}"
                assert time.monotonic() < ready_by, (
                    f"round {round_number}: premise: probes not ready within {_PROBE_READY_S:g} s: {missing}"
                )
                time.sleep(0.005)
            _publish(release_file, repr(time.perf_counter() + _RELEASE_LEAD_S))
            finish_by = time.monotonic() + _PROBE_FINISH_S
            for tag, child in zip(tags, children):
                try:
                    child.wait(timeout=max(0.0, finish_by - time.monotonic()))
                except subprocess.TimeoutExpired:
                    raise AssertionError(
                        f"round {round_number}: probe {tag} did not exit within {_PROBE_FINISH_S:g} s of its release"
                    ) from None
        finally:
            try:
                _abandon(children, release_file)
            finally:
                for sink in sinks:
                    sink.close()
        failed = [
            (tag, child.returncode, _probe_stderr(barrier, tag)) for tag, child in zip(tags, children) if child.returncode
        ]
        assert not failed, f"round {round_number}: a probe failed: {failed}"
        files = sorted(log.parent.glob(f"{log.name}.*"))
        per_file = [path.read_text(encoding="utf-8").splitlines() for path in files]
        assert len(files) == len(tags) and all(len(lines) == 1 for lines in per_file), (
            f"round {round_number}: one file per probe, one record each, from {len(tags)} probes: "
            f"{[(path.name, len(lines)) for path, lines in zip(files, per_file)]!r}"
        )
        observed = _read_log(log)
        assert sorted(observed) == [[tag] for tag in sorted(tags)], (
            f"round {round_number}: {len(observed)} records from {len(tags)} probes released at one instant: {observed!r}"
        )


@pytest.mark.parametrize("row_id", ["P11", "P17"])
```
Section 9.1 confirms the kill count.

### Section 7: G3 (`tests/test_ad822b_hnsw_validation.py`)

**P-G3-1** (imports)

SEARCH:
```
from __future__ import annotations

import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest
```
REPLACE:
```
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
```
**P-G3-2** (the budget, the spy and the seam)

SEARCH:
```
def test_validate_healthy_dir_returns_ok(tmp_path: Path) -> None:
    _write_valid_hnsw_dir(tmp_path)
    # Acceptance criterion 7: validation runs in <50ms on healthy dir.
    start = time.perf_counter()
    result = validate_hnsw_files(tmp_path)
    elapsed_ms = (time.perf_counter() - start) * 1000
    print(f"validate_hnsw_files elapsed: {elapsed_ms:.2f}ms")
    assert result.ok
    assert result.errors == ()
    assert result.dirs_checked == 1
    assert elapsed_ms < 50, f"validation took {elapsed_ms:.2f}ms (>50ms budget)"


def test_validate_truncated_data_level0_returns_error(tmp_path: Path) -> None:
```
REPLACE:
```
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
    # Acceptance criterion 7: validation runs in <50ms on healthy dir -- judged on the median, so one call stalled by
    # gate load cannot fail it (#1876 G3: one call took 58.75 ms in a 16-worker gate).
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
```
Oracle note: on Python 3.12 (`d:\ProbOS\.venv\pyvenv.cfg`: `version_info = 3.12.13`), `Path.read_bytes` calls `self.open`, and `Path.open` calls `io.open(self, ...)` (`pathlib.py:1013`, `:1019`). Patching `io.open` therefore records the header read.

### Section 8: G2 (`tests/test_bf986_recursion_limit_gc_guard.py`)

**P-G2-1** (imports)

SEARCH:
```
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
```
REPLACE:
```
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from typing import Any
```
**P-G2-2** (`_run` with the bounded rerun)

SEARCH:
```
    ("tests.test_ad1127_crew_session_lifecycle_recovery", "test_install_recovery_plan_rejects_hostile_metadata_before_await"),
)


def _run(tmp: Path, source: str, *, collector_off: bool) -> tuple[str, dict[str, Any]]:
    (tmp / "test_nested.py").write_text(source, encoding="utf-8")
    if collector_off:
        (tmp / "conftest.py").write_text("import gc\n\ngc.disable()  # nothing collects between tests\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT"))}
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT), env.get("PYTHONPATH", "")])
    report = tmp / "report.xml"
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "test_nested.py", "-q", "-s", "-n", "0", "-p", "no:cacheprovider",
         "-p", "no:randomly", "-o", "addopts=", "-o", "timeout=120", "-o", "timeout_method=thread",
         "-p", "tests.fixtures.recursion_limit_gc", "-W", "error::pytest.PytestUnraisableExceptionWarning",
         "--junitxml", str(report), "--rootdir", str(tmp)],
        cwd=tmp, env=env, capture_output=True, text=True, timeout=300, check=False,
    )
    output = completed.stdout + completed.stderr
    assert report.exists(), output
    cases = {case.get("name"): case for case in ET.parse(report).getroot().iter("testcase")}
    return output, cases


def _failure(case: Any) -> str | None:
```
REPLACE:
```
    ("tests.test_ad1127_crew_session_lifecycle_recovery", "test_install_recovery_plan_rejects_hostile_metadata_before_await"),
)

_NO_BUFFER_SPACE = "WinError 10055"  # #1876 G2: Windows lacked buffer space for the socketpair() of an asyncio loop
_NESTED_ATTEMPTS = 3
_RETRY_PAUSE_S = 2.0


def _run(
    tmp: Path, source: str, *, collector_off: bool, pause_s: float = _RETRY_PAUSE_S,
) -> tuple[str, dict[str, Any]]:
    """Run ``source`` as a nested real pytest under the guard plugin; its output and its JUnit cases by name.

    #1876 G2: a nested run whose output holds ``WinError 10055`` (seen once in a 16-worker gate) is run again, at
    most ``_NESTED_ATTEMPTS`` times in all, ``pause_s`` apart. Its root and its conftest boundary are both ``tmp``
    (``--rootdir``, ``--confcutdir``; without the second an ancestor ``pyproject.toml`` sets the boundary), so it
    loads no conftest above ``tmp`` wherever ``tmp`` lies: never the repository's ``tests/conftest.py``, whose
    abortive self-pipe so never reaches its loops, and with ``collector_off`` only ``tmp``'s own one. Any other
    output is returned as it is, so a rerun never hides a failure of the guard. The output returned is the last
    attempt's, after one note line per rerun attempt; dive lines of earlier attempts are never mixed in."""
    (tmp / "test_nested.py").write_text(source, encoding="utf-8")
    if collector_off:
        (tmp / "conftest.py").write_text("import gc\n\ngc.disable()  # nothing collects between tests\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT"))}
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT), env.get("PYTHONPATH", "")])
    report = tmp / "report.xml"
    notes: list[str] = []
    for attempt in range(1, _NESTED_ATTEMPTS + 1):
        report.unlink(missing_ok=True)  # an attempt never reads the report of the one before
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "test_nested.py", "-q", "-s", "-n", "0", "-p", "no:cacheprovider",
             "-p", "no:randomly", "-o", "addopts=", "-o", "timeout=120", "-o", "timeout_method=thread",
             "-p", "tests.fixtures.recursion_limit_gc", "-W", "error::pytest.PytestUnraisableExceptionWarning",
             "--junitxml", str(report), "--rootdir", str(tmp), "--confcutdir", str(tmp)],
            cwd=tmp, env=env, capture_output=True, text=True, timeout=300, check=False,
        )
        output = completed.stdout + completed.stderr
        if _NO_BUFFER_SPACE not in output or attempt == _NESTED_ATTEMPTS:
            break
        notes.append(f"[nested attempt {attempt} of {_NESTED_ATTEMPTS} hit {_NO_BUFFER_SPACE}; run again]\n")
        time.sleep(pause_s)
    output = "".join(notes) + output
    assert report.exists(), output
    cases = {case.get("name"): case for case in ET.parse(report).getroot().iter("testcase")}
    return output, cases


def _failure(case: Any) -> str | None:
```
Oracle note: the note line holds no `DIVE `, `GC_DURING=` or `GC_AFTER=` text, so `_dives` (`:185-189`) and `_restore` (`:257`) parse only the last attempt.

**P-G2-3** (seam tests at the end of the file)

SEARCH:
```
def test_every_test_that_overflows_the_python_stack_asks_for_the_guard(module: str, name: str) -> None:
    function = getattr(importlib.import_module(module), name)
    marks = [mark for mark in getattr(function, "pytestmark", []) if mark.name == "usefixtures"]
    assert any(guard.GUARD_FIXTURE in mark.args for mark in marks), f"{module}::{name} runs to the recursion limit without the guard"
```
REPLACE:
```
def test_every_test_that_overflows_the_python_stack_asks_for_the_guard(module: str, name: str) -> None:
    function = getattr(importlib.import_module(module), name)
    marks = [mark for mark in getattr(function, "pytestmark", []) if mark.name == "usefixtures"]
    assert any(guard.GUARD_FIXTURE in mark.args for mark in marks), f"{module}::{name} runs to the recursion limit without the guard"


# #1876 G2's seam: the nested pytest replaced by a fake that writes a one-case report per attempt. The 16-worker
# condition is not reproduced; these prove when the rerun fires, how often, and what it returns.
_BUFFER_SPACE_OUTPUT = (
    "E   OSError: [WinError 10055] An operation on a socket could not be performed because the system lacked "
    "sufficient buffer space or because a queue was full\n"
)
_ADDRESS_IN_USE_OUTPUT = "E   OSError: [WinError 10048] Only one usage of each socket address is normally permitted\n"


def _fake_nested(outputs: list[str]) -> tuple[list[list[str]], Callable[..., subprocess.CompletedProcess[str]]]:
    calls: list[list[str]] = []

    def run(args: list[str], *, cwd: Path, **_: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        output = outputs[min(len(calls), len(outputs)) - 1]
        (Path(cwd) / "report.xml").write_text(
            f'<testsuites><testsuite><testcase name="attempt_{len(calls)}"/></testsuite></testsuites>', encoding="utf-8",
        )
        return subprocess.CompletedProcess(args, 1, output, "")

    return calls, run


def test_a_nested_run_that_ran_out_of_socket_buffer_space_is_run_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls, run = _fake_nested([_BUFFER_SPACE_OUTPUT, "1 passed\n"])
    monkeypatch.setattr(subprocess, "run", run)
    output, cases = _run(tmp_path, "def test_x():\n    pass\n", collector_off=False, pause_s=0.0)
    assert len(calls) == 2
    # Every attempt's conftest boundary is the temp directory (an in-repository tmp would otherwise take the repo's).
    assert all(call[-2:] == ["--confcutdir", str(tmp_path)] for call in calls), calls
    assert set(cases) == {"attempt_2"}
    assert output.endswith("1 passed\n") and output.count("[nested attempt") == 1, output


def test_a_nested_run_that_keeps_running_out_of_socket_buffer_space_stops_after_three_attempts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls, run = _fake_nested([_BUFFER_SPACE_OUTPUT])
    monkeypatch.setattr(subprocess, "run", run)
    output, cases = _run(tmp_path, "def test_x():\n    pass\n", collector_off=False, pause_s=0.0)
    assert len(calls) == 3
    assert set(cases) == {"attempt_3"}
    assert output.endswith(_BUFFER_SPACE_OUTPUT), output  # the failure stays visible to the test that reads it


def test_a_nested_run_that_fails_for_another_reason_is_not_run_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls, run = _fake_nested([_ADDRESS_IN_USE_OUTPUT, "1 passed\n"])
    monkeypatch.setattr(subprocess, "run", run)
    output, cases = _run(tmp_path, "def test_x():\n    pass\n", collector_off=False, pause_s=0.0)
    assert len(calls) == 1
    assert set(cases) == {"attempt_1"}
    assert "[nested attempt" not in output and output == _ADDRESS_IN_USE_OUTPUT, output
```

### Section 9: trackers

**P-T1** (`PROGRESS.md`; insert above the newest entry at build time. On this tree the newest entry is the design-check entry. If main has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE.)

SEARCH:
```
# ProbOS Progress

**Design check at the round-three brake (2026-11-14) -- the brake now also asks whether the contract's design is the cause, and offers a fourth option, redesign; no AD or BF number.**
```
REPLACE:
```
# ProbOS Progress

**Gate reliability (2026-11-28), #1820 bf-983 F1 and #1876 G2, G3, G4 -- four test-only repairs for failures seen under gate load; no AD or BF number.**
- **F1.** The shell oracle's probe appends to its own `<log>.<pid>` and `_read_log` reads every `<log>.*`: the two probes of a pipeline no longer share one file, where a Windows append could lose a line (`[S07-pwsh]` twice at 3 workers, `[C06-cmd]` once at 12). New `test_probes_started_at_once_each_leave_their_record`: 8 probes released at one instant through a file barrier, 3 rounds, each round checking one file per probe holding its own record; every wait is bounded, and a round's cleanup ends each probe in its own guard. The shared-file mutant fails it in `<K>` of 20 runs, in round 0. A lost record alone was too rare to prove it (3 of 30 trial runs, of 10 to 40 rounds).
- **G4.** Every success-path forward assertion in `tests/test_ad1198_*_gate.py` carries `ClusterHarness.explain`: the whole outcome as text (pytest cut the failing dict to 240 characters), the proxy's lane counts and liveness, node-2's `intents_received` and each node's run-log tail, where the node runner now logs each forward's start and end with seconds. Each part of `explain` is read and rendered in its own guard, so a part that fails is rendered as unavailable (by a fallback that quotes nothing that can raise) and the rest is still assembled. The partition test checks that the explanation renders in full, after a bounded wait until the proxy has recorded the partitioned request. The harness's node-free seam tests live unmarked in `tests/test_ad1198_cluster_harness_seams.py`, so a `-m "not slow"` run keeps them. The four cluster-gate tests whose forwards all expect an answer give node-1 a 10 s `forward_timeout_ms`. Tests with an unanswered forward, and the squatter test, keep 2 s. The 2 s stall itself was not reproduced, so this is diagnosability and margin, not a cure.
- **G3.** AD-822b's 50 ms budget is judged on the median of 7 calls. A new test pins what it stands for without a clock: a healthy-dir validation opens only `header.bin`.
- **G2.** The recursion-limit guard tests rerun their nested pytest when its output holds `WinError 10055`, at most 3 attempts, 2 s apart. Any other failure is returned as it is. The nested run's conftest boundary is its temp directory (`--confcutdir`), wherever that lies.
- **Not claimed.** G2 and G3 were seen only at 16 workers. Their repairs are proved by seam tests that inject the condition, and neither is claimed cured at 16 workers. G4 (c), the no-commit-flush hook in the node runner, waits for a storm measurement. Nothing under `src/probos` changed. Contract `prompts/gate-reliability-f1-g2-g3-g4.md`.

**Design check at the round-three brake (2026-11-14) -- the brake now also asks whether the contract's design is the cause, and offers a fourth option, redesign; no AD or BF number.**
```

**P-T2** (`DECISIONS.md`; insert under the era heading above the newest entry at build time, with the same rule for the third line)

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1006 slice 2 -- the canonical gate defaults to 12 workers, the count measured on this host (2026-11-28, #1870)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### Gate reliability -- four test-only repairs for failures seen under gate load (2026-11-28, #1820 bf-983 F1, #1876 G2, G3, G4)

- *Scope.* Tests only:
  - `tests/fixtures/ad1328_argv_probe.py` and `tests/test_ad1328_s1_shell_oracle.py` (F1);
  - `tests/fixtures/federation_cluster.py`, `tests/fixtures/federation_cluster_node.py`, five `tests/test_ad1198_*_gate.py` files and the new `tests/test_ad1198_cluster_harness_seams.py` (G4);
  - `tests/test_ad822b_hnsw_validation.py` (G3);
  - `tests/test_bf986_recursion_limit_gc_guard.py` (G2).

  Contract `prompts/gate-reliability-f1-g2-g3-g4.md`.
- *D1 (F1).* One probe file per process, `<log>.<pid>`, read back as `<log>.*`. The new test pins it directly: one file per probe, one record each. That check does not depend on the race: the lost-record check alone failed only 3 of 30 trial runs of 10 to 40 rounds. The comparisons already ignored order. Not a lock around the append: it would coordinate the very processes under test. The test's parent and probes meet through files, not pipes: POSIX `Popen.communicate()` flushes stdin first and raises on a closed one, and a pipe read has no portable deadline.
- *D2 (G4).*
  - Assertions carry a text explanation, built when they fail. Reading it before every assertion would add control ops on the green path, and the instant is the same.
  - The partition test reads its exact lane counts only after a bounded wait for the relay to record the partitioned request: a sender's timeout does not prove the relay thread has recorded it. Each part of `explain` is read and rendered in its own guard and rendered as unavailable if it fails, by a fallback that quotes nothing that can raise, so the rest is still assembled. The node-free seam tests sit in an unmarked module: a module-level `pytestmark` marks every test in its module.
  - The 10 s budget is given per test, not raised harness-wide. An unanswered forward waits its whole budget, and the squatter test's 2 s is what its comment pins (BF-981 D1: a bound under test keeps its value).
  - The no-commit-flush hook in the node runner is not adopted without a storm measurement showing that mint and boot times drop.
- *D3 (G3).* Criterion 7 keeps its 50 ms (BF-981 D1), judged on the median of 7 calls. The header-only read is pinned directly by a spy on `open`, which the single clock never did at the test's file size (a read of `data_level0.bin` survived it).
- *D4 (G2).* A bounded rerun of the nested pytest, only on `WinError 10055`. Not the retry in `tests/fixtures/abortive_self_pipe.py`: the nested run's conftest boundary is its temp directory (`--rootdir` and `--confcutdir`; `--rootdir` alone left the boundary at an ancestor `pyproject.toml`'s directory when the temp directory lay inside the repository), so it never loads the repository's `tests/conftest.py`, and that retry never reaches its loops. With `collector_off` it loads only the temp directory's own one-line `conftest.py`.
- *D5.* This does not reverse BF-981 D3. The gate stays at the default 12 workers, and none of these repairs is a lower count. G2 and G3 were seen only at 16 workers, and their tests cannot reproduce that condition. What they prove:
  - G3's seam test: one stalled call cannot fail the median.
  - G3's spy: the header-only property holds without a clock.
  - G2's seam tests: the rerun fires only on `WinError 10055`, at most 3 times, and returns the last attempt's report and output.

  Neither is claimed cured at 16 workers.
- *Numbering.* No number: these are filed items of #1820 and #1876, and each repair is test-only.
- *Proof.* One mutation row per property (the contract's table). F1's shared-file mutant fails the new test in `<K>` of 20 runs at 3 rounds, in round 0 on the file count; its lost-record check alone failed 2 of 5 runs even at 40 rounds. The repairs of review rounds 1 to 3 have their own rows (F1-M3 to F1-M6, G4-M6 to G4-M16, G2-M4).
- *Reversal.* Revert the batch's commits. Nothing persisted changes.

### BF-1006 slice 2 -- the canonical gate defaults to 12 workers, the count measured on this host (2026-11-28, #1870)
```

## 7. Mutation rows (one file edit per row; revert after each)

| Row | File | Edit | Killed by | Without the repair / survives |
|---|---|---|---|---|
| F1-M1 | `tests/fixtures/ad1328_argv_probe.py` | `{os.getpid()}` -> `shared` (one file every probe shares, still read as `<log>.*`) | `test_probes_started_at_once_each_leave_their_record`, in 20 of 20 runs, in round 0 on the file-count assertion (any platform) | survives `test_live_shell_agrees[*]` almost always: this is the original defect, about 1 failure in 70 gates. The new test's lost-record check alone also missed it: 0 of 20 runs at 10 rounds, 1 of 5 at 20, 2 of 5 at 40. |
| F1-M2 | `tests/test_ad1328_s1_shell_oracle.py` | `_read_log` body back to the pre-repair reader of `log` itself | every non-skipped `test_live_shell_agrees` case whose row records at least one run, and the new test in round 0 | - |
| F1-M3 | `tests/test_ad1328_s1_shell_oracle.py` | first statement of the spawn loop's body: `if len(children) == 2: raise OSError("F1-M3: the third spawn fails")` | the new test fails in round 0 with `OSError: F1-M3`; the probe-process count (9.1) right after pytest returns is 0 | the candidate's spawn before `try` left two children running (review r1, finding 2) |
| F1-M4 | same | F1-M3, and replace the `finally`'s `_abandon(children, release_file)` with `pass` | the probe-process count right after pytest returns is nonzero, and 0 within 35 s (each probe's own deadline): the count discriminates | - |
| F1-M5 | same | delete the line `_publish(release_file, repr(time.perf_counter() + _RELEASE_LEAD_S))` | the new test fails in round 0 with `did not exit within 10 s of its release`, in under 15 s plus spawn time; the probe-process count right after is 0 | the candidate's blocking `readline()` would wait out the worker's 180 s |
| F1-M6 | same (campaign only: an injection) | F1-M3, and in `_abandon`'s loop insert, as the first statement inside its `try:`, `if child is children[0]: raise PermissionError("F1-M6: the first kill is refused")` | none in the sense of a kill: the new test still fails in round 0 with `OSError: F1-M3`, not `PermissionError`, and the probe-process count is 0 within 5 s (the second child is killed and reaped; the first exits on `abort`) | review r2, finding 5: the round-2 cleanup reported the `PermissionError` and waited for no child |
| G4-M1 | `tests/fixtures/federation_cluster.py` | `explain` returns `{"explained": "\n".join(parts)}` | `test_m6_partition_admits_nothing_and_heals_without_rekeying` (pytest cuts the dict to 240 characters; the log needles are lost) | before the repair the cut dict was the gate's only evidence |
| G4-M2 | `tests/fixtures/federation_cluster_node.py` | delete the `ended in` print | the partition test (`_FORWARD_ENDED`) | - |
| G4-M3 | `tests/fixtures/federation_cluster.py` | drop the proxy part of `explain` | the partition test (lane-count needle) | - |
| G4-M4 | `tests/fixtures/federation_cluster.py` | after the extras loop in `derive_node_config`'s pinned branch, add `federation["forward_timeout_ms"] = 2000` | `test_ad1198_cluster_harness_seams.py::test_m6_a_pinned_extra_overrides_the_harness_forward_budget` | no boot test sees it at idle (it also silently undoes `peer_http_gate:44`) |
| G4-M5 | `tests/test_ad1198_cluster_gate.py` | T1 drops `extras=_SUCCESS_BUDGET` | none: expected survivor | the budget is a margin and cannot be observed at idle |
| G4-M6 | `tests/fixtures/federation_cluster.py` | `wait_seen`'s body becomes `return len(self.seen(lane, topic))` | `test_ad1198_cluster_harness_seams.py::test_m6_the_proxy_wait_counts_a_request_the_relay_records_late` (`assert 0 == 1` on the wait's result, in any schedule: the request is sent only after the mutant's one look) | - |
| G4-M7 | `tests/fixtures/federation_cluster.py` (campaign only) | in `WireProxy._run`, just before `with self._lock:`, insert `if self._drop and _topic(payload) == "intent_request": time.sleep(3.0)` | none: the partition test passes with the relay delayed past node-1's 2 s, so the repair holds | the candidate failed at the lane-count needle with `1to2 intent_request 1` |
| G4-M8 | two edits | G4-M7, and delete the partition test's `recorded = ...` statement and its `assert recorded == 2` | the partition test, at the needle `1to2 intent_request 2, 2to1 intent_response 1` | - |
| G4-M9 | `tests/fixtures/federation_cluster.py` | `explain`'s outcome back to `parts = [f"forward outcome {json.dumps(out, sort_keys=True, default=str)}"]` (no `try`) | `test_ad1198_cluster_harness_seams.py::test_m6_explain_renders_an_outcome_it_cannot_serialize_and_assembles_the_rest` (`ValueError: Circular reference detected`) | review r1, finding 4 |
| G4-M10 | `tests/fixtures/federation_cluster.py` (campaign only) | insert `time.sleep(0.75)` as `wait_seen`'s first statement | none: the proxy-wait seam passes, because the request is sent only after the wait's first look, whatever the delay | review r2, finding 1: under this delay the round-2 test's first look came after the request |
| G4-M11 | same | `wait_seen`'s body becomes `time.sleep(0.75)` then `return len(self.seen(lane, topic))` | `test_ad1198_cluster_harness_seams.py::test_m6_the_proxy_wait_counts_a_request_the_relay_records_late` (`assert 0 == 1`) | the round-2 test passed this mutant (review r2, finding 1) |
| G4-M12 | same | `explain`'s `unavailable` body back to `return f"unavailable ({type(error).__name__}: {error})"` | `test_ad1198_cluster_harness_seams.py::test_m6_explain_survives_a_failed_run_read_and_an_exception_whose_text_raises` (`RuntimeError: exception text unavailable` escapes) | review r2, finding 6 |
| G4-M13 | same | in `explain`'s node loop, move `run = self.run_of(name)` to just above its `try:` | the same seam (`RuntimeError: no run number for node-1` escapes) | review r2, finding 6 |
| G4-M14 | `tests/test_ad1198_cluster_harness_seams.py` | after the imports, add `pytestmark = [pytest.mark.slow, pytest.mark.heavy_fixture]` | the marks check of section 8 (no test selected, exit 5) | review r2, finding 3: the seams inherited these marks in the gate module |
| G4-M15 | `tests/fixtures/federation_cluster.py` | `unavailable`'s body back to round 3's: `try: text = str(error)` / `except Exception: text = "its text raised"` / `return f"unavailable ({type(error).__name__}: {text})"` | `test_ad1198_cluster_harness_seams.py::test_m6_explain_survives_an_exception_whose_text_or_name_cannot_be_formatted` (`RuntimeError: diagnostic text formatting failed` escapes) | review r3: round 2 rendered this input, round 3 raised |
| G4-M16 | same | in `unavailable`, replace the second `try:`/`except` with its bare `return f"unavailable ({type(error).__name__}: its text could not be rendered)"` (the constant fallback is gone) | the same seam (`RuntimeError: diagnostic text formatting failed` escapes from the node loop) | review r3: a fallback that quotes the name can raise |
| G3-M1 | `src/probos/episodic_health.py` (campaign only) | after `actual = data_level0.stat().st_size` add `data_level0.read_bytes()` | `test_validate_reads_only_the_header_and_never_opens_data_level0` | survives `test_validate_healthy_dir_returns_ok` before and after the repair (an 83,800-byte read is far under 50 ms) |
| G3-M2 | `tests/test_ad822b_hnsw_validation.py` | `_median_ms` returns `max(times), times` | `test_one_stalled_call_cannot_fail_the_median_budget` | - |
| G3-M3 | `tests/test_ad822b_hnsw_validation.py` | `_TIMED_CALLS = 1` | `test_one_stalled_call_cannot_fail_the_median_budget` | this is the pre-repair single-call shape |
| G2-M1 | `tests/test_bf986_recursion_limit_gc_guard.py` | `_NESTED_ATTEMPTS = 1` | `..._is_run_again`, `..._stops_after_three_attempts` | this is the pre-repair shape |
| G2-M2 | same | the break condition becomes `if attempt == _NESTED_ATTEMPTS:` | `..._fails_for_another_reason_is_not_run_again` (3 calls) | - |
| G2-M3 | same | `_NO_BUFFER_SPACE = "WinError"` | `..._fails_for_another_reason_is_not_run_again` (the 10048 output) | - |
| G2-M4 | `tests/test_bf986_recursion_limit_gc_guard.py` | delete `, "--confcutdir", str(tmp)` from `_run`'s argv | `..._is_run_again` (the argv check) | survives every real nested run whose temp directory is outside the repository (the gate, CI), where the flag equals the default (review r2, finding 2) |

## 8. Tests and focused checks

| Item | Command (the main session runs each once on the frozen candidate) |
|---|---|
| F1 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1328_s1_shell_oracle.py -q -n 0` |
| G4 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1198_cluster_gate.py tests/test_ad1198_cluster_harness_seams.py tests/test_ad1198_fork_recovery_gate.py tests/test_ad1198_identity_gate.py tests/test_ad1198_peer_http_gate.py tests/test_ad1198_peer_reset_gate.py tests/test_ad1198_a2a_peer_gate.py tests/test_ad1198_admission_wiring.py -q -n 0` (`a2a_peer_gate` and `peer_http_gate` import `_sealed_wire` from the cluster gate, and the seams module imports `_SUCCESS_BUDGET` and `_send_raw` from it; `admission_wiring:318-321` reads the cluster gate's test names, all kept) |
| G4 marks | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1198_cluster_harness_seams.py -m "not slow" -q -n 0`: 5 passed (review r2, finding 3; review r3) |
| G3 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad822b_hnsw_validation.py -q -n 0` |
| G2 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf986_recursion_limit_gc_guard.py -q -n 0` |
| Ledger | `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` |

### 9.1 F1 rounds measurement (on the amended test, before commit 3 or before re-review)

1. Repaired probe: run `-k probes_started_at_once -q -n 0 -p no:randomly` 20 times (a PowerShell `for` loop). It must pass 20 of 20. Record the median wall time (expected about 1.5 s; over 3 s is a build-report finding, not a hard stop).
2. Apply F1-M1 and run the same 20 times. It must fail 20 of 20, each in round 0 on the file-count assertion. Otherwise revert and hard stop.
3. Revert F1-M1. Run F1-M3, F1-M4, F1-M5 and F1-M6 once each (section 7), each followed at once by the probe-process count, for F1-M4 again after 35 s and for F1-M6 again after 5 s; revert each. After review round 2, steps 1, 2 and 4 stand as measured: on both measured paths every probe has exited before the cleanup runs, and there the old and new cleanups do the same (skip the release, poll, reap at once). Step 3 is rerun.
4. Write K (the kills of 20) into P-T1 and P-T2. Put the median from step 1, the counts of step 3, and the earlier 10, 20 and 40 round figures (0 of 20, 1 of 5 and 2 of 5 kills, measured with the earlier stdin barrier) in the build report.

Probe-process count (PowerShell): `@(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -like '*ad1328_argv_probe*' }).Count`. A Windows venv `python.exe` is a launcher, so one probe can show as two processes; any nonzero count means a probe was left.

## 10. Gate and acceptance procedure

1. Commit locally (section 4) and run the pre-commit deletion check (`git diff --cached --stat`; stop on any unexpected file with more than 200 deletions). Merge the base into the branch before the gate. Regenerate the ledger if the merge touched the trackers, and rerun `--check`.
2. One review (Diff Reviewer). Repair its findings, then rerun the focused checks of the changed items.
3. One canonical gate: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label gate-reliability --receipt logs/gates/gate-reliability.receipt.json`. Do **not** pass `--workers`. The receipt must show `collection.totals.workers == 12` and `workers_lost == 0`.
4. A red in one of this batch's repaired tests is a hard stop for the Architect. A red that matches another recorded flake's signature is triaged first-hand, then the same head is rerun. Any other red is a new failure under the Gate workers order. A change after the gate invalidates it.
5. Push one PR whose body says the issues stay open. After the merge the orchestrator ticks #1820 bf-983 F1 and #1876 G2, G3 and G4 with a pointer to the PR, and states on #1876 that G2 and G3 are not claimed cured at 16 workers.

## 11. What this does not change

- Anything under `src/probos`. The product's `forward_timeout_ms` default (`src/probos/config.py:2482`, 5000) and the harness's 2000 (`federation_cluster.py:119`) are unchanged.
- `tests/fixtures/abortive_self_pipe.py`, `tests/fixtures/no_commit_flush.py` and `tests/conftest.py`.
- G4 (c). It would be admitted on one storm measurement on the Captain's host:
  - eight clusters started 12 s apart, at least 3 storms with `install_no_commit_flush()` at the start of the node runner's `main` and at least 3 without;
  - recorded: mint and pinned `boot_s`, and every forward's `seconds`;
  - adopted only if the median mint-plus-boot time drops by 25% or more and the ranges do not overlap;
  - plus a pasted enumeration showing that no cluster test asserts durability across an operating-system crash.
- The gate's worker default (12), `pyproject.toml`'s `-n 16`, and the BF-981 D3 rule.
- The refusal assertions' own messages (`cut`, `missed`, `refused`): out of scope.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row (no BF number).
- GitHub (orchestrator, after the merge): tick the four items. No issue closes.

## 13. Acceptance criteria

1. F1: each probe writes `<log>.<pid>`, and `_read_log` reads `<log>.*`. The new test passes, and F1-M1 fails it in 20 of 20 runs, in round 0 on the file-count assertion. F1-M3 and F1-M5 fail it in round 0 and leave no probe process; F1-M4 leaves one, which exits within 35 s; under F1-M6 the reported failure stays `OSError: F1-M3` and no probe is left after 5 s. All oracle cases pass unchanged.
2. G4:
   - every success-path forward assertion of the 23 in section 3 carries `cluster.explain`;
   - the node runner logs each forward's start and end with seconds;
   - the partition test's regression check passes;
   - the partition test reads its lane counts after `wait_seen`, and passes with the relay delayed (G4-M7);
   - the five seam tests in `tests/test_ad1198_cluster_harness_seams.py` pass, also under `-m "not slow"` (section 8);
   - T1, T3, T4 and T5 take node-1's 10 s budget, and the other tests keep 2 s;
   - the budget-plumbing test passes.
3. G3: the median-of-7 budget, the spy test and the seam test pass, and G3-M1 is killed by the spy.
4. G2: the three seam tests pass, including the `--confcutdir` argv check, and the module's existing tests pass.
5. Every mutation row in section 7 behaves as listed (the campaign of record, with the base tree and each file's sha256).
6. One canonical gate at the default 12 workers is green, with its receipt. No text claims G2 or G3 cured at 16 workers.
7. `gen_ad_ledger.py --check` passes. The PROGRESS and DECISIONS entries have no unfilled placeholder.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-28, tree `f8638925` = main `c65fb896` + PR #1813)

```
Read tests/fixtures/ad1328_argv_probe.py
  11: with open(os.environ["AD1328_PROBE_LOG"], "a", encoding="utf-8") as log:
  12:     log.write(json.dumps(sys.argv[1:]) + "\n")
grep -n "_read_log\|AD1328_PROBE_LOG\|_RUN_TIMEOUT_SECONDS =" tests/test_ad1328_s1_shell_oracle.py
  73: _RUN_TIMEOUT_SECONDS = 60
  323: def _read_log(log: Path) -> list[list[str]]:
  500:     log = tmp_path / "ad1328_probe.log"
  504:         "AD1328_PROBE_LOG": str(log),
  513:             f"observed argv lists so far {_read_log(log)!r}"
  515:     observed = _read_log(log)
  522:     assert len(observed) == runs, ...
  524:     assert _distinct_admission(readings, observed), (
  529:         assert sorted(observed) == sorted(expected), ...
  409: assert _distinct_admission([literal_a, literal_b], [["b"], ["a"]])  # no fixed order
grep -n '"id": "S07"\|"id": "C06"' tests/fixtures/ad1328_shell_oracle.json
  54: C06 "{P} a | {P} b"     68: S07 "{P} a | {P} b"
grep -n "timeout = " pyproject.toml          190: timeout = 180
grep -n "def forward\b\|FORWARD_TIMEOUT_S =\|OP_TIMEOUT_S =\|def seen\|def refusal_lines\|def store_rows\|def log\|def run_of\|_REFUSAL = " tests/fixtures/federation_cluster.py
  64: FORWARD_TIMEOUT_S = 30.0    65: OP_TIMEOUT_S = 60.0    70: _REFUSAL = re.compile(
  351: def seen(...)    677: def forward(...)    767: def run_of    771: def log    788: def refusal_lines    792: def store_rows
  29: import json   42: from collections.abc import Iterable, Mapping
  119:     federation.update(forward_timeout_ms=2000, identity_keys_enabled=True, identity_key_store="plaintext_dev")
  131-135: for section, values in (extra or {}).items(): ... target.update(values)   (after :119)
  269: "Every payload is recorded in ``seen`` before it is dropped"   316-317: self._seen[lane].append(payload); drop = self._drop
  400: extras: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None
  526: log = open(node_dir(self.root, name) / f"run{number}.log", "ab")
  533: stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT
Read tests/fixtures/federation_cluster_node.py
  37: import sys   38: import time   68-79: the forward branch quoted in P-G4-5
  235: logging.basicConfig(level=logging.INFO, stream=sys.stderr, ...)
grep -n "forward(" tests/test_ad1198_*_gate.py   -> 28 lines (section 3)
grep -n "with ClusterHarness(" tests/test_ad1198_cluster_gate.py   -> 111, 142, 165, 193 (mitm); 213, 252 (direct)
grep -n "forward_timeout_ms" tests/test_ad1198_peer_http_gate.py   44: "federation": {"forward_timeout_ms": 10000},
grep -n "forward_timeout_ms" src/probos
  config.py:2482: forward_timeout_ms: int = 5000
  federation/bridge.py:1224 (forward_intent), :2218 (request_chain), :2255 (request_transfer)
  startup/fleet_organization.py:331: timeout_ms=config.federation.forward_timeout_ms,  (IdentityExchange)
grep -n "_GATE\b" tests/test_ad1198_admission_wiring.py
  57: _GATE = ...test_ad1198_cluster_gate.py   320-321: ast.parse(...) ; named <= {function names}
d:\ProbOS\.venv\Lib\site-packages\_pytest\assertion\rewrite.py
  436-452: maxsize = DEFAULT_REPR_MAX_SIZE at verbosity 0; 455-474 _format_assertmsg: non-str -> saferepr(obj, maxsize)
Read tests/test_ad822b_hnsw_validation.py   92-102 (the 50 ms test quoted in P-G3-2); 12-18 imports
grep -n "read_bytes\|stat()" src/probos/episodic_health.py
  177: raw = header_path.read_bytes()   293: length_bin.stat().st_size   334: data_level0.stat().st_size
  231-233: "Read-only: never opens ``data_level0.bin`` ... only reads the 100-byte ``header.bin``. ... <10 ms."
pathlib.py (cpython 3.12): 1013: return io.open(self, mode, ...)   1019: with self.open(mode='rb') as f:
d:\ProbOS\.venv\pyvenv.cfg: version_info = 3.12.13
Read tests/test_bf986_recursion_limit_gc_guard.py
  16-23 imports; 158-175 _run; 185-189 _dives; 200-207 module fixtures; 254-257 _restore parses GC_DURING/GC_AFTER
grep -n "10055\|def make_self_pipe" tests/fixtures/abortive_self_pipe.py   11: (docstring)   73: def make_self_pipe(loop)
git ls-files --eol (13 touched files): i/lf w/crlf
scripts/gen_ad_ledger.py, docs/development/ad-ledger-snapshot.json, docs/development/open-ads-report.md: present
DECISIONS.md:683-707 (BF-981 and part 2: D1 "a bound under test keeps its value", D3); DECISIONS.md:13 newest entry; PROGRESS.md:3 newest entry
Amendment, review round 1 (2026-11-28, staged tree f4c9e0ee):
cpython-3.12 subprocess.py 2062-2074: POSIX _communicate: self.stdin.flush() guarded only by BrokenPipeError
cpython-3.12 subprocess.py 1603-1622, 1140-1163: Windows _communicate calls _stdin_write, which only closes stdin
cpython-3.12 subprocess.py 1580-1595 / 2021-2047: Windows / POSIX _wait(timeout) raise TimeoutExpired
cpython-3.12 subprocess.py 1667-1682: Windows kill = terminate   2194-2205: POSIX send_signal polls first
cpython-3.12 json/encoder.py 285, 341, 437: ValueError("Circular reference detected")   asyncio/threads.py 12: to_thread
cpython-3.12 pathlib.py 1013: Path.open -> io.open (pure Python, the same on POSIX)
_pytest/config/__init__.py 1549-1554: confcutdir defaults to the ini's directory, else the rootpath
tests/conftest.py 30, 65: install_abortive_self_pipe   tests/fixtures/recursion_limit_gc.py 21-24: imports gc, Iterator, pytest only
tests/fixtures/federation_cluster.py 313: poller.poll(50); 316-318: recorded under the lock before the drop; 425-426: _runs {}, _run_counts 0 before __enter__; 782-786: log() of a missing run file is ""
tests/test_ad1198_admission_wiring.py 318-321: the evidence's test names need only be a subset of the gate's functions
.github/workflows/ci.yml 17, 47, 77: ubuntu-latest, Python 3.12, the whole tests/ tree   pyproject.toml 190: timeout = 180
Amendment, review round 2 (2026-11-28, staged tree 139d7e9c):
_pytest/config/__init__.py 617-630: _is_in_confcutdir = path not in confcutdir.parents (the cutoff itself loads); 676-679: applied per parent; 1549-1554: default = ini dir, else rootpath
_pytest/tmpdir.py 153, 156: basetemp and temproot are resolve()d, so tmp_path matches os.getcwd() under cwd=tmp
pyproject.toml 196: addopts -n 16 --dist=loadfile   199-200: slow and heavy_fixture markers
tests/test_ad1198_cluster_gate.py 31: yaml/derive_node_config imported; used only at 303-314 (the moved test); 38: pytestmark; 83-94: _send_raw
tests/fixtures/federation_cluster.py 270-286 WireProxy (no __slots__); 352-356 seen; 362-371 wait_seen; 406-438 ClusterHarness (no __slots__, _runs {}); 789-797 run_of/log; 814-854 explain
tests/test_ad1196_did_key_binding.py 132-140: _no_real_os_keyring autouse   tests/__init__.py, tests/fixtures/__init__.py: empty
tests/fixtures/file_durations.json: no tests/test_ad1198_* key   scripts/ci_shards.py 232-242: unknown file = nodes x known mean
scripts/run_test_gate.py 1216-1242: census = tracked tests/**/test_*.py declaring a test_ function
docs/development/config-profiles.yaml 331: the only cluster-gate test named as evidence (admission_wiring 318-321)
cpython-3.12 json/encoder.py 247: one-shot C encoder; no add_note in the file
```

## 15. Absence Verified (2026-11-28)

```
CLAIM: nothing but the probe writes, and nothing but _read_log reads, the probe log
RUN:   Grep "AD1328_PROBE_LOG|ad1328_argv_probe|_read_log\(" over the repo (excluding *.md)
FOUND: ad1328_argv_probe.py:4,11; test_ad1328_s1_shell_oracle.py:4,46,103,323,424,443,444,504,513,515
HOLDS: yes -- :424/:443/:444 are path strings in the skip-reason helper test

CLAIM: no oracle row creates or globs a file matching ad1328_probe.log.*
RUN:   Grep "\.log|PROBE_LOG" tests/fixtures/ad1328_shell_oracle.json (count) ; Grep for glob texts
FOUND: 0 matches; glob rows P18 (g*.txt, g?.txt), C08 (a*.txt ...), S12 (a*.txt), S24 (quoted literals)
HOLDS: yes

CLAIM: explain, forward_ok, alive, _EXPLAIN_* do not exist yet
RUN:   Grep "explain|forward_ok|def alive|_EXPLAIN" in tests/fixtures/federation_cluster*.py, tests/test_ad1198_*
FOUND: no matches
HOLDS: yes

CLAIM: the new G2/G3/F1 names are free in their files
RUN:   Grep "_median_ms|_BUDGET_MS|_TIMED_CALLS|statistics" test_ad822b; "_NO_BUFFER_SPACE|_NESTED_ATTEMPTS|_RETRY_PAUSE_S|10055|^import time" test_bf986; "_CONCURRENT|_RELEASED_PROBE|^import time" oracle test
FOUND: no matches in each
HOLDS: yes

CLAIM: G3's assertion is the only elapsed_ms bound in tests
RUN:   Grep "elapsed_ms <" tests
FOUND: tests/test_ad822b_hnsw_validation.py:102
HOLDS: yes

CLAIM: no other test imports _run from the BF-986 file, or scans these files' source
RUN:   Grep "test_bf986_recursion|test_ad822b_hnsw_validation|ad1328_s1_shell_oracle|test_ad1198_cluster_gate" in tests
FOUND: file_durations.json:806 (a duration), ad1328_shell_oracle.json:11 (provenance text), federation_cluster.py:1 (docstring), admission_wiring.py:57,318 (function names only), a2a_peer_gate:31 and peer_http_gate:28 (import _sealed_wire)
HOLDS: yes -- every test name is kept; _sealed_wire is unchanged

CLAIM: every forward( is sent by node-1
RUN:   Grep "forward\(" tests/test_ad1198_*_gate.py (28 lines)
FOUND: no call passes a sender argument
HOLDS: yes

CLAIM: nothing selects by heavy_fixture, and no script or workflow selects -m 'not slow'
RUN:   Grep "not slow|-m slow|mark\.slow|\"slow\"" and "heavy_fixture" over the repo (excluding logs/, prompts/)
FOUND: pyproject.toml:199-200; history and docs (PROGRESS.md:850, DECISIONS.md:587, 13293, decisions-era-4-evolution.md:1123, progress-era-5-unification.md:472, roadmap-era-5-completed.md:7047); the six gate pytestmarks; test_task_scheduler.py:12; no hit under .github/ or scripts/
HOLDS: yes -- finding 3's reach is the local fast selection

CLAIM: the cluster gate uses yaml and derive_node_config only in the moved test, and the new module's name is free
RUN:   Grep "yaml\.|derive_node_config" tests/test_ad1198_cluster_gate.py ; Glob tests/test_ad1198_cluster_harness*
FOUND: :31 (import), :303-314 (the budget-plumbing test); no file
HOLDS: yes -- P-G4-6 is withdrawn
```

## 16. Prior Art and Blind Spots

- Prior-art search: skipped. This is test triage of ProbOS-specific plumbing, with no outside analogue worth the searches (the standing order exempts test triage).
- Blind spots covered:
  - pytest cuts non-string messages (verified in the installed pytest);
  - `explain` reading node-2 while node-2 is stalled: the status call can take up to `OP_TIMEOUT_S` = 60 s inside the 300 s cap, and a timeout is itself diagnostic;
  - the shared-file race loses a record only on Windows (POSIX appends this small are atomic), so the F1 kill is the per-probe file count, which fails on any platform, and not a lost record;
  - G2's notes must not feed the dive and GC parsers;
  - the squatter test's budget is part of what it tests.
  - POSIX `Popen._communicate` flushes stdin before anything else (CPython 3.12 `subprocess.py:2062-2069`), which the first F1 test met only off Windows (review r1, finding 1); F1's test now uses no pipes;
  - `perf_counter()` agreeing across processes is not verified from source here (C sources not installed); the probe's spin is capped at 1 s, so no result depends on it;
  - a Windows venv `python.exe` is a launcher with its own child; the `abort` release and each probe's own deadline end a probe whatever its process tree;
  - an exact lane count right after a sender's timeout depended on the relay thread's scheduling (review r1, finding 3); a check that delays the relay must delay it in time (G4-M7), since `wait_seen` makes no node-2 status call.
  - a sleep before a send does not prove that a waiting thread has started; the late-request seam sends only after the wait's first empty look (review r2, finding 1);
  - `--rootdir` does not set pytest's conftest boundary when an ancestor holds an ini file (`_pytest/config/__init__.py:1549-1554`); the nested run passes `--confcutdir` (review r2, finding 2);
  - a module-level `pytestmark` marks every test in its module, node-free ones too; the harness's seams live in an unmarked module (review r2, finding 3);
  - a cleanup that stops at the first failing kill skips the rest; each child is ended in its own guard and the sinks close in their own `finally` (review r2, finding 5);
  - an exception's own `str` can raise; `explain`'s fallback guards it (review r2, finding 6).
- Considered, deferred: gossip-quiet extras for the mitm tests; explanations for the refusal assertions; a gate-level rerun rule (a Captain decision; BF-981's rejected list).
