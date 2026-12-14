# BF-1060: the trickle-provider doctor test holds its clock until doctor's listing is counted (#1967)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Number:** BF-1060, allocated by the orchestrator on 2026-12-13 at 21:30Z: `git log --all` subjects max BF-1057; issue titles in all states max BF-1057; `prompts/bf-*.md` across every worktree max BF-1059 (BF-1058 and BF-1059 in flight); roadmap Bug Tracker max BF-927. Re-checked here: `git log --all -i --oneline --grep=BF-1060` returns nothing, and a Grep for `BF-1060` over this worktree finds nothing (A5). No AD number is allocated.
**Owning issue:** #1967 (gate flakes). Also recorded on #2116 (comment 7680062988) and #1967 (comment 7680063606).
**Decision source:** the Architect's flake consult of 2026-12-13 20:40Z (session 3ba0db0c), option Q2. A BF inside the Delegated AD Execution envelope; it weakens no security, governance or audit control. No Captain decision is needed.
**Base read:** main `b5cfc9a7b5f90545039500c6a2be6a2e44bcf270`. Every line number below is of that commit (the consult was written against `6c414438`; every line was re-read here and is unchanged).
**Dependencies:** none. Independent of BF-1058 and BF-1059; no file in common.
**Estimated tests:** 0 new, 1 edited (`test_llm_check_returns_within_its_budget_while_a_provider_trickles`); `tests/test_ad1137_doctor.py` keeps its function count.
**Scope:** one commit: `tests/test_ad1137_doctor.py` (P-TST-1, P-TST-2), `PROGRESS.md`, `DECISIONS.md`, the ledger `scripts/gen_ad_ledger.py` writes, and this prompt. No `src/` change, no roadmap row, no `process_timing` mark, no flake-record entry (D4).
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `tests/test_ad1137_doctor.py`, `PROGRESS.md`, `DECISIONS.md`. The blocks are LF; match after normalising line endings. Every block is ASCII.
**Design verdict:** `Design: holds: the hold is keyed on the asserted observable itself (_Trickle.connections, test :769/:784); llm_check._clock has exactly three readers, all deadline arithmetic (llm_check.py:168, :244, :249), and the setup probe reads none (A1); so holding it until the count orders the deadline after both suspected late events (the hand-over, llm_check.py:128-134; the accept count, test :781-784).`

---

## 1. Problem

Canonical gate `b15-a` (3 workers, 2026-12-13, failed tree `96b98a81`) failed `tests/test_ad1137_doctor.py::test_llm_check_returns_within_its_budget_while_a_provider_trickles` at `:908`, `assert provider.connections == 2` reading `assert 1 == 2`. The host's commit charge peaked at 83.8% (baseline about 68%); scratch pytest runs overlapped part of the window (not shown to be the cause). The test passed in b12-a, b13-a and b14-a.

The test runs doctor against a real socket provider with `LLM_CHECK_BUDGET_S = 0.4` (`:894`) on the real clock (`llm_check._clock`, `llm_check.py:82-84`). Its deadline is set at `check_tiers` entry (`:244`), and `_bounded` abandons the probe when `_clock()` reaches it (`:168-172`). Two orderings read `connections == 1` after the check returns, and a stalled host can produce either:

1. **Hand-over after the deadline.** `_bounded` calls `abort.close()` (`:170-171`) before the probe thread reaches `on_client` (`provider_setup.py:455-456`). `_Abort.__call__` then sees `_closed` and closes the client before `client.get` (`llm_check.py:131-134`; `provider_setup.py:505-507`): no connection is made.
2. **Late count.** Doctor's listing connects (the kernel backlog completes the handshake), but the provider's accept thread (`test :781-784`) has not run `self.connections += 1` when `:908` is read.

Line `:905` (`waited < 1.4`) precedes `:908`, so in the failing run the wall-clock bound held under the same load.

## 2. Solution

Hold the clock on the event the assertion counts. A test helper `_HeldClock(provider, connections=2, cap_s=5.0)` replaces `llm_check._clock` through the test's existing `monkeypatch` argument, after the setup probe: until `provider.connections >= 2` it returns its start time; afterwards, or once 5 s of real time have passed, it returns `time.monotonic()`. The deadline then cannot pass before doctor's listing has connected and been counted, under either ordering. After release the clock is real, so a request started after the deadline is still counted by `:908`.

**Heavier or other designs rejected (one line each):**
- `process_timing` mark: a per-change gate runs marked tests in its parallel run (`docs/development/engineering-principles.md:54`), so it protects nothing here.
- A larger budget: moves the race window, does not remove it, and lengthens the test.
- A source change to `llm_check`: the product behaviour under test is correct; only the test's ordering is host-dependent.
- A readiness event inside `_Trickle`: needs the same wait plus a new hook; the counter already is the event.

## 3. Decisions

**D1. Red-first is deterministic by injected stall, not by load.** Two scratch stalls of 0.7 s (S1 at the hand-over, S2 at the accept count; section 7) each reproduce `:908`'s `assert 1 == 2` on the unrepaired test and pass the repaired one. 0.7 s is chosen against the timings: the unrepaired check returns at about 0.4 s + one 0.05 s `_POLL_S` (`llm_check.py:69`) + one asyncio poll, about 0.5 s, so a count at 0.7 s is 0.2 s late; the repaired check returns at about 0.7-0.8 s, 0.6 s inside `:905`'s 1.4 s.

**What the repair does NOT make deterministic:**
- `:905 waited < 1.4`. Real time from the check's start until the listing is counted, plus one poll, must stay under 1.4 s. A host stall of more than about 1.3 s before the count now fails at `:905` instead of `:908`; a run whose count never arrives fails at `:905` after about 5 s (the cap), not at pytest's 180 s timeout (`pyproject.toml:190`).
- `:911 _until(..., within=1.5)`: the abandoned request must end and the probe thread exit within 1.5 s.
- The "none starts after the deadline" half of `:908` for a hypothetical third request: it is counted only if the accept thread runs before `:908` is read, as on main.
- `:893`'s premise (`>= 1.9`) is a lower bound; load only lengthens it. Unaffected.

**D2. Mutations** (section 7): 8 mutants. The shipped test kills M3-M6; the repaired red-first cells kill M2; scratch probe K1 kills M1 and M7; scratch probe K2 kills M8. M1, M7 and M8 are survivors of the shipped suite, each named with its scratch kill.

**D3. Location and restoration.** `_HeldClock` is a module-level class directly after `_Trickle` (after `:813-815`, before `_probe_threads` at `:818`), beside the file's other clock stand-in `_Clock` (`:643-650`). It is installed by `monkeypatch.setattr(llm_check, "_clock", ...)` on the test's `monkeypatch: pytest.MonkeyPatch` parameter (`:886`), which pytest undoes at teardown, as the six other `_clock` patches in the file do (`:675`, `:704`, `:723`, `:842`, `:859`, `:1272`). Three tests read the real `llm_check._clock()` (`:991`, `:1038`, `:1057`).

**D4. Flake record: no entry in this PR.** The record holds tests that failed and passed on one tested tree (`scripts/gate_flake_record.py:1-9`). Every entry needs a non-empty `evidence` list (`:163-165`) of pairs with one `tree` and a failed and a passed side (`:112-121`). The failed tree `96b98a81` will not be gated again (BF-1058's slice is gated in a batch, a different tree), and the passing runs b12-a to b14-a are other trees, so a hand-written pair would assert a same-tree pass that never happened. The failure and its class stay recorded on #1967 and #2116. If a same-tree pair ever appears, `--check` lists it and `--write` adds it as `open` for classification (class A, `repaired_by` BF-1060).

## 4. Consumers

- `llm_check._clock` readers: `_bounded` (`:168`), `check_tiers` (`:244`, `:249`). No other reader in `src/` or `tests/` (A1, A2).
- `tests/test_bf886_model_routing_config.py:758` imports `_LLMCheck` only; `tests/test_ad801_doctor.py:64-69` names the check module in the registry. Neither touches `_clock`; both are in the focused command as module importers.

## 5. Tests

**Edited:** `test_llm_check_returns_within_its_budget_while_a_provider_trickles` gains one `monkeypatch.setattr` after `build_context` (P-TST-2). Its assertions (`:905-911`) are unchanged. The other two trickle tests (`:919-942`, `:945-965`) are unchanged.

**Focused command** (every test file that imports the `llm_check` module; no other test file names `_clock` on it, A2):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1137_doctor.py tests/test_ad801_doctor.py tests/test_bf886_model_routing_config.py -q -n 0
```

Node id used below: `T = "tests/test_ad1137_doctor.py::test_llm_check_returns_within_its_budget_while_a_provider_trickles"`.

## 6. Implementation

### Section 1: `tests/test_ad1137_doctor.py`

**P-TST-1** (`:813-818`, the helper after `_Trickle`)

SEARCH:
```python
    def close(self) -> None:
        self._stop.set()
        self._server.close()


def _probe_threads() -> list[threading.Thread]:
```
REPLACE:
```python
    def close(self) -> None:
        self._stop.set()
        self._server.close()


class _HeldClock:
    """Stands in for llm_check._clock: holds at its start until ``provider`` has counted ``connections``.

    BF-1060 (#1967): a gate once read a count of 1 here. A stalled host can let doctor's deadline pass before its
    listing is counted: the abandoned listing then sends nothing, or the provider counts it after the check returns.
    Held, the deadline cannot pass first. Once the count is reached, or ``cap_s`` s of real time have passed, it reads
    the real clock, so a run whose count never arrives still ends in about ``cap_s`` s.
    """

    def __init__(self, provider: _Trickle, connections: int = 2, cap_s: float = 5.0) -> None:
        self._provider, self._connections = provider, connections
        self._start = time.monotonic()
        self._cap = self._start + cap_s

    def __call__(self) -> float:
        now = time.monotonic()
        if self._provider.connections >= self._connections or now >= self._cap:
            return now
        return self._start


def _probe_threads() -> list[threading.Thread]:
```

**P-TST-2** (`:897-901`, inside the trickle test, after the setup probe)

SEARCH:
```python
        path = _write(tmp_path / "trickle.yaml", {"cognitive": cognitive})
        ctx = build_context(home_dir=tmp_path / "home", data_dir=tmp_path / "data", config_path=path)

        started = time.monotonic()
        result = await llm_check._LLMCheck().run(ctx)
```
REPLACE:
```python
        path = _write(tmp_path / "trickle.yaml", {"cognitive": cognitive})
        ctx = build_context(home_dir=tmp_path / "home", data_dir=tmp_path / "data", config_path=path)
        # BF-1060 (#1967): a stalled host can let the deadline pass before doctor's listing is counted; held until it
        # is, the deadline cannot pass first. Installed after the setup probe, which never reads llm_check._clock.
        monkeypatch.setattr(llm_check, "_clock", _HeldClock(provider))

        started = time.monotonic()
        result = await llm_check._LLMCheck().run(ctx)
```

(P-TST-2's SEARCH is unique: its 8-space `path = _write(tmp_path / "trickle.yaml"` line occurs only at `:897`; `:834` is 4-space and returns `build_context`. No import changes: `time` `:22`, `threading` `:21`.)

## 7. Red-first, loops and mutation campaign (to execute; not run)

All scratch edits are local, never committed, and reverted before the commit (Acceptance 6). "Unrepaired" is main's test file; "repaired" is the file after P-TST-1/2. In each stalled run, also add the scratch line `print(f"BF1060 waited={waited:.3f} connections={provider.connections}")` directly after `waited = time.monotonic() - started` and run with `-s`.

**S1, hand-over stall.** Insert directly after `monkeypatch.setattr(ps, "MODELS_PROBE_TIMEOUT_S", 0.2)` in the test:
```python
        handover = llm_check._Abort.__call__
        monkeypatch.setattr(llm_check._Abort, "__call__", lambda self, client: (time.sleep(0.7), handover(self, client))[1])
```
**S2, accept-count stall.** Insert as the first statements of the test body, before `provider = _Trickle(...)`:
```python
    def late_count(self: _Trickle) -> None:
        while True:
            try:
                conn, _ = self._server.accept()
            except OSError:
                return
            threading.Thread(target=self._answer, args=(conn,), daemon=True).start()
            time.sleep(0.7)
            self.connections += 1

    monkeypatch.setattr(_Trickle, "_serve", late_count)
```
(S1 cannot touch the setup probe, which passes no `on_client`. S2 delays the setup probe's count too, but not its answer: the answer thread starts before the stall, so the setup probe's 0.2 s read timeouts and the `>= 1.9` premise are unaffected.)

| Cell | Tree + stall | Runs (`pytest T -q -n 0 -s`) | Expected | Proves |
|---|---|---|---|---|
| R1 | unrepaired + S1 | 3 | 3 failed, each at `assert provider.connections == 2` with `assert 1 == 2`; `:905-907` pass | ordering 1 reproduces the gate failure deterministically |
| R2 | repaired + S1 | 3 | 3 passed; printed `waited` < 1.0, `connections=2` | the hold covers ordering 1 |
| R3 | unrepaired + S2 | 3 | 3 failed, same assertion and message | ordering 2 reproduces it |
| R4 | repaired + S2 | 3 | 3 passed; printed `waited` < 1.0 | the hold covers ordering 2 |
| L1 | repaired, no stall | 30 consecutive (a PowerShell loop over `pytest T -q -n 0`) | 30 passed | the unstalled path still releases and passes on a quiet host; says nothing about load |
| L2 | repaired, no stall | the focused command once; `pytest tests/test_ad1137_doctor.py -q` once at the repo default (`-n 16 --dist=loadfile`, `pyproject.toml:196`) | all pass | the helper coexists with the file's six `_clock` patches and three real-clock readers in one process |

Quote one R1 failure in the PR.

**Scratch probes for the mutation table** (repaired tree):
- **K1** = S1 with `time.sleep(12.0)` instead of `0.7`. Expected on the repaired helper: fails at `:905` with printed `waited` in [5.0, 6.0) (released by the cap). Run time about 12 s (the `finally` joins the sleeping probe).
- **K2** = append to the end of the file:
  ```python
  def test_bf1060_scratch_clock_is_restored() -> None:
      assert type(llm_check._clock).__name__ == "function" and llm_check._clock.__name__ == "_clock"
  ```
  Run `pytest T tests/test_ad1137_doctor.py::test_bf1060_scratch_clock_is_restored -q -n 0` (file order). Expected: 2 passed.

**Mutation table** (each applied alone to the repaired helper or call):

| # | Mutant | Killed by |
|---|---|---|
| M1 | cap removed: delete `or now >= self._cap` | K1: printed `waited` >= 12 (released only by the count). Survivor of the shipped suite: the cap is reached only when the count never arrives |
| M2 | count wrong low: `_HeldClock(provider, connections=1)` (or default `connections: int = 1`) | R2 and R4: fail at `:908` with `assert 1 == 2`, as unrepaired (the setup probe already counted 1) |
| M3 | count wrong high: `connections=3` | shipped test, unstalled (L1 run 1): the count never reaches 3, so the deadline is held until the trickle itself ends (about 2 s), fails `:905` with `waited` about 2 |
| M4 | wrong counter: `self._provider.open` for `self._provider.connections` | shipped test: `open` never reaches 2, so the deadline is held until the trickle ends (about 2 s), fails `:905` |
| M5 | never released: `__call__` returns `self._start` unconditionally | shipped test: the deadline never passes, the listing completes after about 2 s, fails `:905` |
| M6 | inverted: return `self._start` when the condition holds, `now` otherwise | shipped test: held from the count on, the deadline never passes, fails `:905` |
| M7 | installed before the setup probe: move the `monkeypatch.setattr(...)` line above `listing = ps.probe_models(...)` | K1: printed `waited` below 4.5 (about 2 s of the cap spent on setup). Survivor of the shipped suite: equivalent in verdict, because `ps.probe_models` never reads `llm_check._clock` (A1) |
| M8 | not restored: `llm_check._clock = _HeldClock(provider)` instead of `monkeypatch.setattr` | K2 fails. Survivor of the shipped suite: once released, the leaked object returns `time.monotonic()`, the real `_clock`'s value (`llm_check.py:82-84`) |

**Totals:** 8 mutants, all killed: M3-M6 by the shipped test, M2 by R2/R4, M1/M7 by K1, M8 by K2. Named shipped-suite survivors: M1, M7, M8.

## 8. What This Does NOT Change

- `src/probos/doctor/checks/llm_check.py`, `src/probos/provider_setup.py`: no source change.
- `_Trickle`, `_Clock`, `_until`, `_probe_threads`, and the two other trickle tests (`:919-942`, `:945-965`).
- `docs/development/gate-flake-record.json` (D4), its `last_reviewed`, and `docs/development/roadmap.md`.
- No `process_timing` mark; `tests/test_bf1030_process_timing_marker.py` is untouched.

## 9. Acceptance Criteria

1. The commit's `git diff` touches only `tests/test_ad1137_doctor.py` (exactly P-TST-1 and P-TST-2), `PROGRESS.md`, `DECISIONS.md`, the ledger output and this prompt. Nothing under `src/`.
2. The focused command (section 5) passes at `-n 0`; nothing is skipped.
3. R1-R4 executed with the expected outcomes; one R1 failure quoted; the R2/R4 printed `waited` values recorded.
4. L1: 30/30 passed. L2: both runs green.
5. The mutation table executed: M1-M8 killed by the named runs.
6. Scratch reverted: a Grep for `BF1060 waited|late_count|handover = llm_check|test_bf1060_scratch` over `tests/` returns 0.
7. Ruff and pyflakes on `tests/test_ad1137_doctor.py` report nothing at the head that the base does not (the orchestrator runs both; delta, not a clean claim).
8. `scripts/check_architecture_principles.py --check` prints the same counts at base and head (test-only change).
9. PROGRESS.md and DECISIONS.md carry the section 12 entries; `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` passes after regenerating.
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, main `b5cfc9a7b5f90545039500c6a2be6a2e44bcf270`)

```
git rev-parse HEAD -> b5cfc9a7b5f90545039500c6a2be6a2e44bcf270
Read tests/test_ad1137_doctor.py
  21: import threading; 22: import time; 40: from probos.doctor.checks import extras_check, llm_check, python_check
  643-650: class _Clock (stands in for llm_check._clock)
  675, 704, 723, 842, 859, 1272: monkeypatch.setattr(llm_check, "_clock", clock)
  760-815: class _Trickle; 769 self.connections = 0; 770 self.open = 0; 776 accept thread started in __init__
  781-785: conn, _ = self._server.accept(); self.connections += 1; answer thread
  813-815: def close: self._stop.set(); self._server.close()     818: def _probe_threads
  834: (4-space) path = _write(tmp_path / "trickle.yaml", ...) in _trickle_ctx
  885-916: the trickle test; 886 monkeypatch param; 888 _Trickle(gap=0.05, for_s=2.0); 891-893 setup probe, >= 1.9
           894 LLM_CHECK_BUDGET_S 0.4; 895 MODELS_PROBE_TIMEOUT_S 0.2; 897-898 path/ctx; 900-902 started/run/waited
           905 waited < 1.4; 906-907 WARN message; 908 provider.connections == 2; 911 _until(gone ..., within=1.5)
  919-942, 945-965: the other two trickle tests
  991, 1038, 1057: llm_check._clock() + LLM_CHECK_BUDGET_S (real clock)
Read src/probos/doctor/checks/llm_check.py
  67: LLM_CHECK_BUDGET_S = 60.0; 69: _POLL_S = 0.05; 82-84: def _clock -> time.monotonic()
  128-134: _Abort.__call__: _closed = _closed or stop set; if closed: client.close()
  136-140: _Abort.close; 166-172: worker thread; while alive and (left := deadline - _clock()) > 0: join; abort.close(); None
  244: deadline = _clock() + LLM_CHECK_BUDGET_S; 249: admits reads _clock()
Read src/probos/provider_setup.py
  454-457: with _probe_client(...) as client: on_client(client); client.get/post
  505-507: a request started after the close raises httpx's RuntimeError (probos doctor, AD-1137 A-4)
Read scripts/gate_flake_record.py
  1-9 docstring (same-tested-tree pairs); 112-121 _pair_problems (tree, failed, passed); 163-165 evidence non-empty list
Read docs/development/engineering-principles.md:54 (held clock preferred; per-change gate runs marked tests in parallel)
Grep pyproject.toml: 190 timeout = 180; 196 addopts = "-n 16 --dist=loadfile"
git ls-files --eol: i/lf w/crlf for tests/test_ad1137_doctor.py, PROGRESS.md, DECISIONS.md
Grep PROGRESS.md:1 "# ProbOS Progress"; DECISIONS.md:11 the "## Era V" (Civilization, Phases 31-36) heading
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: only llm_check's deadline code reads llm_check._clock; the setup probe (ps.probe_models) never does
   RUN:   Grep '_clock' src/probos/doctor ; Grep 'llm_check|doctor' src/probos/provider_setup.py ;
          Grep 'from probos\.doctor\.checks\.llm_check import|from probos\.doctor\.checks import .*llm_check' *.py
   FOUND: llm_check.py:68 (comment), :82 (def), :146 (docstring), :168, :244, :249 ;
          provider_setup.py:6, :387, :507 (docstrings only) ; test_ad1137_doctor.py:40, test_bf886:758 (_LLMCheck)
   HOLDS: yes
A2 CLAIM: no test outside test_ad1137_doctor.py patches or reads llm_check._clock
   RUN:   Grep '"_clock"|\._clock\b' tests (excluding test_ad1137_doctor.py)
   FOUND: test_ad1159 (WorkPermitStore), test_ad1198_identity_continuity, test_ad1346, test_ad1323, test_ad598 -- none on llm_check
   HOLDS: yes
A3 CLAIM: test_ad1137_doctor.py carries no process_timing mark
   RUN:   Grep 'process_timing' tests/test_ad1137_doctor.py -> 0
   HOLDS: yes
A4 CLAIM: the flake record has no entry for this test
   RUN:   Grep 'ad1137' docs/development/gate-flake-record.json -> 0
   HOLDS: yes
A5 CLAIM: BF-1060 and _HeldClock are unused
   RUN:   git log --all -i --oneline --grep=BF-1060 -> nothing ; Grep '_HeldClock|BF-1060' (worktree) -> nothing
   HOLDS: yes
```

## 12. Rollout

**Commit:** one commit with P-TST-1, P-TST-2 and the trackers. Put each entry at the top of its log: PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under the `## Era V` heading at `DECISIONS.md:11` (Civilization, Phases 31-36). Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` then `... --check`, and commit what it writes. Stage explicit paths only. No roadmap row.

PROGRESS.md entry:
```
**BF-1060 (2026-12-13), #1967 -- the trickle-provider doctor test holds its clock until doctor's listing is counted.**
- **Cause (inferred, not reproduced under load).** `tests/test_ad1137_doctor.py::test_llm_check_returns_within_its_budget_while_a_provider_trickles` read `provider.connections` as 1, not 2, in canonical gate `b15-a` (3 workers, host commit charge at 83.8%). Its 0.4 s deadline ran on the real clock, so a stalled host could let it pass before doctor's listing had connected and been counted: the probe thread took its client after the deadline and sent nothing, or the provider's accept thread counted the connection after the check returned. It passed in b12-a, b13-a and b14-a.
- **Change.** Test only: `_HeldClock` replaces `llm_check._clock` through `monkeypatch`, after the setup probe, and holds at its start until the provider has counted two connections or 5 s of real time pass, then reads the real clock. The assertions are unchanged; no `process_timing` mark; no source change.
- **Evidence.** A 0.7 s scratch stall at the client hand-over, and separately at the accept count, makes the unrepaired test fail at the connection assertion and the repaired one pass; the PR carries those runs, a 30-run serial loop and the mutation record. Still on the real clock: `waited < 1.4` and the 1.5 s wait for the abandoned request to end.
- **Flake record.** No entry: the failed tree will not be gated again, so no same-tree pair exists; the failure stays recorded on #1967 and #2116.
- Contract `prompts/bf-1060-doctor-trickle-test-held-clock.md`.
```

DECISIONS.md entry:
```
### BF-1060 -- a held clock, not a mark, for the trickle-provider doctor test (2026-12-13, #1967)

- **The rule.** A doctor test whose deadline must not pass before a provider event holds `llm_check._clock` on that event: `_HeldClock`, keyed on the provider's own counter with a real-time cap, installed through `monkeypatch` after any setup that does not read the clock. The assertions stay as they were.
- **Why.** The remaining wall-clock bound (`waited < 1.4` against a 0.4 s budget) held in the failing run, which stopped at the later connection assertion; a `process_timing` mark would not protect a per-change gate, which runs marked tests in its parallel run (`docs/development/engineering-principles.md`, BF-1030).
- **Rejected.** A `process_timing` mark (no protection on per-change gates); a larger budget (moves the race, does not remove it); a change to `llm_check` (the behaviour under test is right); a hand-written flake-record entry (the record holds same-tree pairs only).
```

**The PR:** title `BF-1060 (#1967): the trickle-provider doctor test holds its clock until doctor's listing is counted`. Body: `Refs #1967` and `Refs #2116` (both stay open), the R1-R4 and L1-L2 record, the mutation record, the focused result and the gate receipt.

**What the PR proves:** with a 0.7 s stall at either suspected point, the unrepaired test fails exactly as `b15-a` did and the repaired one passes; the held clock is restored at teardown; each helper mutant is killed by a named run.

**What it does not prove:** that `b15-a` failed by either ordering (inferred); that the test now passes under any host load (`:905` and `:911` stay on the real clock).

## 13. Prior Art and Blind Spots

- **BF-1030** (`engineering-principles.md:54`): **adopted**; it names a held clock as the preferred remedy over a mark.
- **`_Clock`** (`:643-650`): **adapted**; the same stand-in idea, here held on a real event instead of advanced by a fake provider, because this test needs real sockets.
- **External prior art:** skipped; this is test-ordering plumbing with no outside analogue worth the search. `docs/research/reference-projects.md` not consulted (a BF, not a design AD).
- **Blind spot 1:** the test's deadline is now event-ordered, so a regression that only slows doctor's connect (not stops it) is visible at `:905`, not `:908`.
- **Blind spot 2:** `test_llm_check_leaves_no_request_to_log_after_it_returns` (`:919-942`) also runs a 0.4 s budget on the real clock; it asserts on httpx log records, not connections, and has no recorded failure. Considered, deferred.

## Revision (2026-12-13, build time, by the orchestrator: corrections before the build; no design change)

Measured by the orchestrator on 2026-12-13 against main `b5cfc9a7` (the draft's base).

1. **The oracle.** Section 6 applies to main as 2 edits and no new file; `tests/test_ad1137_doctor.py` grows by 24 lines. Each SEARCH block occurs exactly once.
2. **Lint and architecture (Acceptance 7, 8).** `uvx ruff check --no-cache --output-format concise tests/test_ad1137_doctor.py` reports 3 diagnostics at main and 3 at the head, the same rules and messages (I001, ISC004, RUF100); pyflakes reports 0 at both; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.
3. **Two comments claimed more than the evidence.** The helper's docstring (P-TST-1) and the comment at the install line (P-TST-2) said a loaded host "let" the deadline pass, which states the inferred cause as fact; the PROGRESS entry itself says the cause is inferred and was not reproduced under load. Both now say a stalled host "can" let it pass and that a gate "once read a count of 1 here". No code changes.
4. **The pull request title** carries no `BF-` token (the public-text rule for subjects): `#1967: the trickle-provider doctor test holds its clock until doctor's listing is counted`. The contract's title line in section 12 is replaced by it.
5. **Section 7 was run, and S2 was wrong as drafted.** On a scratch checkout of main with the emit laid (one process at a time, below normal priority): R1 (unrepaired + S1, 3 runs) 3 failed at `assert provider.connections == 2` with `assert 1 == 2`, `waited` 0.406 to 0.407; R2 (repaired + S1) 3 passed, `waited` 0.735 to 0.750. S2 as drafted started the answer thread after the 0.7 s stall, so the setup probe's answer came 0.7 s late, its 0.2 s read timeout fired and the premise at line 893 failed first (R3 and R4, 6 runs of 6, never reaching line 908): the draft's sentence that S2 only lengthens the `>= 1.9` premise was wrong. S2 now starts the answer thread before the stall (only the count is late), and section 7's text says so. With it: R3 (unrepaired + S2) 3 failed at line 908 with `assert 1 == 2`, `waited` 0.406 to 0.407; R4 (repaired + S2) 3 passed, `waited` 0.735 to 0.750.
6. **Probes, mutants and loops.** K1 (S1 with a 12 s stall, repaired) failed at line 905 with `waited` 5.0; K2 gives 2 passed. M1 (cap removed, K1) `waited` 12.016; M2 (count low) fails at line 908 under S1 and under S2; M3 to M6 fail at line 905 with `waited` 2.03 to 2.08, because a held clock keeps the deadline from passing until the trickle itself ends after 2 s, not "about 5" as the table said (rows M3 and M4 corrected); M7 (K1) `waited` 2.984, below 4.5; M8 is killed by K2. L1: 30 consecutive runs of the repaired test, 30 passed. L2: the focused command (3 files, `-n 0`) 190 passed, the doctor file at the repo default (`-n 16`) 124 passed. All eight mutants are killed by the named runs; M1, M7 and M8 are survivors of the shipped suite, as the table says.

**Unchanged:** D1-D4, the helper and the install line, the tests' assertions, the cells, loops, probes and mutants of section 7 (apart from the order inside S2 and the two corrected rows M3 and M4, items 5 and 6), the focused command and the acceptance criteria apart from the numbers above.
