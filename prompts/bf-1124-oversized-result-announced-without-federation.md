# BF-1124 (#2244): an oversized build or design result is announced as a failure on every ship, not dropped on one without federation

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23 (v2, after review round 1, finding R1: the worst-case measure is kept, stated and pinned at its boundary, D8)
**Status:** v2, ready to build. v2 changes Q-2's docstring, Q-11 (a fourth test), Q-K1, Q-K2, the PR paragraph and the mutation table; no code line of the product differs from v1. What was executed while drafting is listed once, at the end of section 6. **Owning issue:** #2244 (BF-1124). The authored part of each commit body ends with `Refs #1820.`, `Refs #2244.` (`#2244` last; C3 has `Refs #1523.` instead); only the repository's standing attribution trailer follows them.
**Base:** main `63ab5a56a` (the merge of #2243, BF-1117). Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1124, allocated by the orchestrator (2026-12-23 22:16Z; highest BF-1123, in the HXI lane's work trees). No new AD.
**Decision:** measure on every ship and announce (consult `nextitem2`, 2026-12-23).
**Kind:** one item, four commits (contract, change, trackers, gate flake record): one review, one gate, one PR.
**Size:** product `routers/build.py` and `routers/design.py`; one new test file; two cases of one test file changed. Blocks, nodes, mutants and paths are counted once, at the end of section 13.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

The HXI event stream drops a whole event when one string in it passes 65,536 characters or its frame passes 256 KiB (`src/probos/ws_event_stream.py:32`, `:38`, `:416-445`). It logs one line and sends nothing.

BF-1117 made the build and design routers measure an event first, at the longest timestamp and stream position a frame can carry, and send a failure with constant text when that does not fit, but only when the intent bus forwards to peers. `event_reaches_stream` (`src/probos/routers/build.py:421-438`) answers True without measuring on any other bus (`:428-429`). Federation is off by default, so the ordinary ship still has the defect:

- **Build.** The Captain sees "Ready for review" and then nothing: the HXI clears its progress row only on `build_generated`, `build_success` or `build_failure` (`ui/src/store/useStore.ts:3875-3917`).
- **Design.** The same, and the proposal is already in `pending_designs` (`src/probos/routers/design.py:186-191`), so `/api/design/approve` would forward a proposal that was never shown to anyone who holds the id `/submit` returned.
- **Joined errors.** Both routers' failure events have the same gap (`build.py:509`, `design.py:138`).

Reach: ordinary. A visiting build's block holds the whole file twice, as `content` and `base` (`src/probos/cognitive/copilot_adapter.py:840-849`), so a build that changes one file over 65,536 characters is dropped.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | The change | **Remove the early return, and with it the `rt` parameter.** All four call sites then measure on every ship. The measure, the failure events and their text exist already (BF-1117); no new mechanism. The measure is reused as it is, its worst-case reserve included; what that costs is D8. |
| D2 | What the Captain is told | **The existing text:** "Build failed: the result does not fit the HXI event stream", and the same for a design. It is true for both routes and names the cause. The HXI shows a failure event's `message` and clears the progress row (`useStore.ts:3905-3917`, `:4200-4207`), so no UI change. |
| D3 | A design that does not fit | **No pending design is kept.** `_run_design` already measures before it stores (BF-1117), so with the early return gone nothing is stored. Approving that id then answers "not found or already processed" (`design.py:48-49`). |
| D4 | `_with_turn_diff` | **Its federation check stays.** That gate is about whose disk a diff describes, not about size. One docstring clause changes, because it says the stream drops the event "as before S2". |
| D5 | The two cases that pinned the drop | **Changed, with the reason inline:** T37 `no-room` and T39 `event-refused` of `tests/test_ad1332_s2_turn_net_diff.py`. Each keeps what it checked about the turn diff through a direct call of `_with_turn_diff`. No other test pins the drop (A2). |
| D6 | Accepted effects on a single ship | (a) The `build_failure` Night Orders trigger now sees such a build (`src/probos/watch_rotation.py:218-251`), so a watch that escalates on it pages the Captain: intended, the build never reached him. (b) Such a design no longer leaves a durable `design_generated` row (`src/probos/event_persistence.py:59`); nothing in `src/` reads that row by name (A3). BF-1117 accepted both for a federated ship. |
| D7 | Cost | **No new kind of work.** The added measure is the call the federated branch already makes. The stream itself makes the same pass (detach, then compact JSON) twice for each event it sends, in `_prepare_ingress` and in `_finalize_frame`, so a delivered result gains one such pass per result and a refused one is measured by the router in place of the stream. `bench.py` (section 7) states a figure; the orchestrator's run on the v1 candidate gave 0.746 ms against the stream's 1.493 ms. |
| D8 | R1 (round 1): a result just under the frame bound | **Keep the worst-case reserve, state it, pin its boundary.** The event's timestamp and its stream position are set after the router's answer, so `_stream_frame_bytes` measures the longest of both (23 characters, 19 digits). The promise runs one way: a result it admits is never dropped for a bound of one frame. **Accepted cost:** a result whose estimate is over 262,144 bytes and whose real frame is not is announced as a failure, also on a ship without federation, where the base delivered it. The band is at most 38 bytes for any timestamp the stream takes and 29 for a clock time of today (by arithmetic: 20 or 11 characters, and 18 digits); the orchestrator measured 23 at stream position 1 and 14 at a thousand million. The failure's words and the router's log line are then too strict by that much. Why the cost is right: this item exists to end a silent loss, and an answer on today's values could bring one back when other events move the position on before this one is published. T4 pins both sides of the boundary; M11 to M13 break it. |

Heavier designs rejected, one line each:
- **R1, measure with the hub's present position and the clock:** the router would need the hub, a band stays, and an event published in between can turn an admitted result into a silent drop.
- **R1, let the hub answer or announce (`ws_event_stream.py`):** the only exact form is a refusal at publish time that names its failure event; it changes the owner of every client's stream for at most 38 bytes. An item of its own if large results ever matter there.
- **R1, record it as a follow-up and change nothing:** the reach is ordinary and the behaviour is new on the default ship, so it needs this decision, not a note.
- **Trim the file text or `llm_output`:** the Captain would review something other than the build.
- **Raise the stream's bounds:** they protect every client.
- **Send a large result by reference:** a new feature (a store, a route, a UI read); the issue needs the drop to be visible.
- **A guard inside `WSEventStreamHub.ingress`:** the stream does not know which failure event belongs to which result.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for announcing an oversized build or design result on every ship (#2244)`. Path: this file.
1. **C1, the change.** Create Q-11's file first and run it alone on the unchanged product (the red-before run): eight nodes fail and four pass (section 5). Then apply Q-1 to Q-10, stage, and run F1 and `bench.py` (section 7). Subject: `An oversized build or design result is announced as a failure on every ship (#2244)`. Paths: `src/probos/routers/build.py`, `src/probos/routers/design.py`, `tests/test_ad1332_s2_turn_net_diff.py`, `tests/test_bf1124_oversized_result_is_announced_on_every_ship.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1 at `G:\probos-scratch\bf-1124\mut`, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: an oversized build or design result is announced on every ship (#2244)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. **C3, the gate flake record** (made by the orchestrator, not by a block of this contract; the Architect's ruling of 2026-12-23, `nextitem2`). `PY scripts/gate_flake_record.py --write <red manifest> <green manifest>` with the two manifests of tree `6484f9670e5fadde4a87a123da4bc12612772b48`; then set on both new entries class `R`, status `open`, `marked: false`, `repaired_by: []`, `issue: 1523` and the mechanism below; then re-pin `tests/test_bf1030_flake_record.py` (base `:343`) from 52 entries and 63 pairs to 54 and 65. Run F3. Subject: `Gate flake record: two record-reader cases that failed once (#1523)`. Paths: `docs/development/gate-flake-record.json`, `tests/test_bf1030_flake_record.py`.
   - Entries: `tests/test_bf679_oracle_records_reader_identity.py::TestPathParity::test_hand_made_notes_are_admitted_alike_after_a_backfill[engineering-captain]` and `[engineering-erin]`.
   - Mechanism (the consult's text, with "an upsert failure" taken out because the log rules it out): "Cause unknown. The note missing from the semantic set is the last file the test writes and the first of the hand-made notes the backfill reads. A transient read refusal that `list_entries` skips at DEBUG would produce this; a ChromaDB miss is not excluded. The red run's captured log holds no \"failed to backfill\" warning, which rules out an upsert that raised."
5. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**May not:** edit `ws_event_stream.py`, `_stream_frame_bytes`, the code lines of `_with_turn_diff`, `RESULT_DOES_NOT_FIT` or any file under `ui/`; change an event's keys; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run gives anything but eight failed and four passed.
- A mutant cell differs from section 6, or a focused test is red.
- `bench.py` exits nonzero.
- `gate_flake_record.py --write` adds anything but the two named entries, or `--check` afterwards lists a new pair.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Captain boundary.** Inside the Delegated AD Execution envelope: a silent loss becomes a visible failure. No authority, approval rule, default, flag, bound or wire format changes. D8 is inside it too: it keeps the measure BF-1117 shipped, and a result in its band is announced, not lost. It would need the Captain only if review concludes that an oversized result must be delivered, not announced, or that a bound of the stream must move: those are product changes.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests

New file `tests/test_bf1124_oversized_result_is_announced_on_every_ship.py` (Q-11). Each test runs a real `IntentBus` with no federation handler, the real route function, the real `WSEventStreamHub` and a test web socket, and reads the frames the client gets.

| Id | Node(s) | Claim | On the base |
|---|---|---|---|
| T1 (4) | `test_a_result_the_stream_would_drop_is_announced_as_a_failure[string-bound-build]`, `[string-bound-design]`, `[frame-bound-build]`, `[frame-bound-design]` | the client gets every event the router sends; the last one is the constant failure; no pending design | 4 fail |
| T2 (2) | `test_a_result_that_fits_reaches_the_client_unchanged[build]`, `[design]` | control: a text at the string bound arrives whole, and the design is pending | 2 pass |
| T3 (2) | `test_joined_errors_the_stream_would_drop_are_announced_with_constant_text[build]`, `[design]` | the failure events of the no-result path | 2 fail |
| T4 (4) | `test_the_frame_bound_is_judged_at_the_longest_timestamp_and_stream_position[at-the-bound-build]`, `[at-the-bound-design]`, `[one-byte-over-build]`, `[one-byte-over-design]` | D8: a result whose largest possible frame, by the stream's own `_finalize_frame`, is exactly the bound arrives whole; one byte more is announced, and the stream could have carried that one at today's clock and position 1 (the accepted cost) | at-the-bound 2 pass; one-byte-over 2 fail |

T4 takes its boundary from `_finalize_frame`, not from the router's measure, so a measure that reserves less or more turns it red.

Changed in `tests/test_ad1332_s2_turn_net_diff.py` (Q-7 to Q-10):

| Case | Pinned until now | Says now, and why |
|---|---|---|
| T37 `test_the_build_generated_event_with_the_net_diff_passes_the_real_stream[no-room]` | a `build_generated` event that the stream then drops | the router sends the constant failure; the premise (the build's own fields are too large) and "no key" stay |
| T39 `test_a_turn_diff_the_stream_would_refuse_is_left_out[event-refused]` | an event the stream refuses "is emitted as before S2" | the same |

The other cases of both tests keep their assertions. No other test changes (A2).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once (the script asserts the count before writing). In the table, `\n` in Old or New is a line break. One command for every row, with the scratch tree's own `PYTHONPATH`:

`PY -m pytest tests/test_bf1124_oversized_result_is_announced_on_every_ship.py "tests/test_ad1332_s2_turn_net_diff.py::test_the_build_generated_event_with_the_net_diff_passes_the_real_stream" "tests/test_ad1332_s2_turn_net_diff.py::test_a_turn_diff_the_stream_would_refuse_is_left_out" "tests/test_bf1117_federation_ingress_masks_peer_results.py::test_a_result_that_outgrows_the_stream_when_masked_is_announced_as_a_failure" -q -n 0`

It collects 20 nodes: the new file's 12, T37 (2), T39 (2) and BF-1117's T11 (4, called F11 below). The count is pytest's number of failed nodes.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 nothing is measured (what the early return did on a ship without federation) | `routers/build.py` | `    from probos.ws_event_stream import MAX_FRAME_BYTES\n\n    size = _stream_frame_bytes(data, event)` | `    return True\n\n    size = _stream_frame_bytes(data, event)` | T1 (4), T3 (2), T4 one-byte-over (2), T37 no-room, T39 event-refused, F11 (4): 14 |
| M2 the frame bound is not read | same | `    if size is not None and size <= MAX_FRAME_BYTES:\n        return True` | `    if size is not None:\n        return True` | T1 frame-bound (2), T4 one-byte-over (2), T37 no-room: 5 |
| M3 a refused value passes | same | `    if size is not None and size <= MAX_FRAME_BYTES:\n        return True` | `    if size is None or size <= MAX_FRAME_BYTES:\n        return True` | T1 string-bound (2), T3 (2), T39 event-refused, F11 (4): 9 |
| M4 the bound is too strict | same | `    if size is not None and size <= MAX_FRAME_BYTES:\n        return True` | `    if size is not None and size <= MAX_FRAME_BYTES // 4:\n        return True` | T2 (2), T4 (4, since its first run is refused as well), T37 room-for-the-entries, F11 (4): 11 |
| M5 no guard on a generated build | same | `if not event_reaches_stream(EventType.BUILD_GENERATED, generated):` | `if False:` | T1 build (2), T4 one-byte-over build, T37 no-room, T39 event-refused, F11 build-generated: 6 |
| M6 no guard on a build's joined errors | same | `if not event_reaches_stream(EventType.BUILD_FAILURE, failure):` | `if False:` | T3 build, F11 build-failure: 2 |
| M7 a refused build is sent as well | same | `            return\n        rt.emit_event(EventType.BUILD_GENERATED, generated)` | `        rt.emit_event(EventType.BUILD_GENERATED, generated)` | T1 build (2), T4 one-byte-over build, T37 no-room, T39 event-refused, F11 build-generated: 6 |
| M8 no guard on a generated design | `routers/design.py` | `if not event_reaches_stream(EventType.DESIGN_GENERATED, generated):` | `if False:` | T1 design (2), T4 one-byte-over design, F11 design-generated: 4 |
| M9 no guard on a design's joined errors | same | `if not event_reaches_stream(EventType.DESIGN_FAILURE, failure):` | `if False:` | T3 design, F11 design-failure: 2 |
| M10 a refused design is kept as pending | same | `        if not event_reaches_stream(EventType.DESIGN_GENERATED, generated):` | `        pending_designs[design_id] = {}\n        if not event_reaches_stream(EventType.DESIGN_GENERATED, generated):` | T1 design (2), T4 one-byte-over design, F11 design-generated: 4 |
| M11 the measure reserves a short timestamp | `routers/build.py` | `"timestamp": sys.float_info.max,` | `"timestamp": 1.0,` | T4 one-byte-over (2), T37 room-for-the-entries: 3 |
| M12 the measure reserves a small stream position | same | `"sequence": 2**63 - 1}` | `"sequence": 1}` | T4 one-byte-over (2), T37 room-for-the-entries: 3 |
| M13 a frame exactly at the bound is refused | same | `    if size is not None and size <= MAX_FRAME_BYTES:\n        return True` | `    if size is not None and size < MAX_FRAME_BYTES:\n        return True` | T4 at-the-bound (2): 2 |
| N1 no-op control | `routers/build.py` | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 no-op control | `routers/design.py` | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**Campaign of record:** one run of the whole table on C1. Record the C1 tree id, the sha256 of both product files and of the two test files, and the results. A Builder whose files match does not repeat it; if one product file differs later, rerun that file's rows, and if a test file differs, all of them.

**Executed while drafting v2 (2026-12-23, Windows, Python 3.12, `-n 0`):** a scratch `conftest.py` under `G:\tmp\scratch-probes\bf1124` read this file, applied its Q blocks in memory to the sources of this worktree (each SEARCH once) and ran the 20 nodes above. Unmutated: 20 passed. The new file on the base product: eight failed and four passed, as section 5 lists them. Each of the 15 rows alone: the count and the nodes of its cell. This was an overlay in memory, not a commit, so the campaign on C1 stays the record. For v1 the orchestrator built the candidate and ran F1 to F3, `bench.py` and the campaign, all as expected; those counts are v1's.

## 7. Focused commands, gate

One process at a time on a quiet host. If one command passes 10 minutes, split it by file.

- **F1 (C1, staged):** `PY -m pytest tests/test_bf1124_oversized_result_is_announced_on_every_ship.py tests/test_ad1332_s2_turn_net_diff.py tests/test_bf1117_federation_ingress_masks_peer_results.py tests/test_architect_api.py tests/test_builder_api.py tests/test_ad1195_durable_producers.py tests/test_ad1270_night_orders_triggers.py tests/test_ad1270_night_orders_recall.py tests/test_ad1359_followup_review_suggestions.py -q -n 0`. The new file passes whole.
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- **F3 (C3):** `PY -m pytest tests/test_bf1030_flake_record.py -q -n 0`, then `PY scripts/gate_flake_record.py --check <red manifest> <green manifest>`, which must exit 0 and list no new pair.
- `git diff --check` before each commit.
- **`bench.py`** (once, on C1; save it as `G:\probos-scratch\bf-1124\bench.py`, run from the build worktree root with its `PYTHONPATH`). It times the added measure on a visiting-style result of about 250 KB, against the stream's own two passes over the same event. Limits: the measure's median is at most the stream's (basis: one pass against two, by reading), and at most 50 ms (basis: a chosen limit; it runs once per build, on the event loop). Paste its line in the PR.

```python
import statistics
import sys
import time
from types import SimpleNamespace

from probos.events import EventType
from probos.routers.build import event_reaches_stream
from probos.ws_event_stream import WSEventStreamHub, _finalize_frame

text = ("    value = compute(first, second)  # a line of an ordinary module\n" * 1000)[:60_000]
blocks = [{"path": f"src/probos/big_{i}.py", "mode": "modify", "content": text, "base": text} for i in range(2)]
data = {"build_id": "b", "title": "t", "file_changes": blocks, "change_count": 2, "llm_output": "done"}
hub = WSEventStreamHub(SimpleNamespace())


def measure() -> None:
    assert event_reaches_stream(EventType.BUILD_GENERATED, data)


def stream() -> None:
    hub._prepare_ingress({"type": "build_generated", "timestamp": 1.0, "data": data})
    _finalize_frame(event_type="build_generated", data=data, timestamp=1.0, generation="0" * 32, sequence=1)


def median_ms(call) -> float:
    times = []
    for _ in range(200):
        start = time.perf_counter()
        call()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


measure()
stream()
added, own = median_ms(measure), median_ms(stream)
print(f"measure {added:.3f} ms, the stream's own passes {own:.3f} ms (medians of 200)")
sys.exit(0 if added <= own and added <= 50.0 else 1)
```

**Gate (main session):** one full canonical broad gate over all four commits, `PY scripts/run_test_gate.py --label bf-1124 --receipt logs/gates/bf-1124.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`).

## 8. Review brief (GPT Diff Reviewer, round 2, delta review)

A delta is enough: v2 changes no code line of the product and no shared contract. The delta is Q-2's docstring, T4 and three imports in Q-11, one bullet each in `PROGRESS.md` and `DECISIONS.md` (and one reworded clause of the rule there), one sentence of the PR paragraph, and this contract.

"Item #2244, round 2, delta against the round 1 candidate (staged tree 73d3f2e0). Round 1 raised R1 (P2, ordinary reach, regression, property (b)): the router's measure reserves the longest timestamp and the largest stream position, so a result whose estimate is just over 262,144 bytes and whose real frame is not (your case: 262,145 against 262,118) is announced as a failure on a ship where the base delivered it. The Architect's decision is D8 of the contract: the worst-case reserve is kept on purpose, because both values are set after the router's answer and an answer on today's values could turn an admitted result into a silent drop. The cost is a band of at most 38 bytes at the frame bound. It is stated in the docstring of `event_reaches_stream`, in both trackers and in the PR, and T4 pins both sides of the boundary. Property (b) is reworded to that decision; judge the delta against the new wording, and say so if you find D8's reasoning or its numbers wrong. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (b) An event the measure admits is sent unchanged and is never dropped by the stream for a bound of one frame, at any timestamp and stream position up to 2**63 - 1; an event it refuses is announced, never lost; the measure refuses a production result that the stream would take only for size and only within 38 bytes of the frame bound, on the in-memory route and on the NATS route. (b1) T4's boundary comes from the stream's `_finalize_frame` and not from the router's measure; at-the-bound is delivered whole and one byte more is announced, on both routes; its premises can fail; it fails for a measure that reserves less (M11, M12) or refuses the bound itself (M13). (c) T4 leaves a pending design only for the delivered one. (d) The code lines of `_stream_frame_bytes`, `_with_turn_diff` and `event_reaches_stream` are those of the round 1 candidate, and the new docstring is true. (j) The tracker entries and the PR sentence say what D8 says and claim no more. Properties (a) and (e) to (i) passed in round 1 and the delta touches none of their code; recheck one only if the delta reaches it. Not checked in round 1, by your own list: the focused suites, the red-before counts, the campaign, the bench limits, the architecture check, the ledger generation; the orchestrator's records of them are evidence to read, not to repeat. Out of scope: delivering a large result, changing `ws_event_stream.py`, the exception paths' `str(e)`, `_execute_build`'s failure report (a follow-up, section 11), the turn diff's federation check. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Round 1's brief, for the record (whole candidate; its property (b) is replaced by the one above):**

"Item #2244, round 1, whole candidate (four commits). On a ship without federation a build or design event past a bound of the HXI event stream was dropped with a log line only. `event_reaches_stream` returned True without measuring when the bus did not forward to peers. That early return and the `rt` parameter are removed, so all four call sites measure on every ship and send the existing constant failure. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) On a bus that does not forward, every build or design result event and joined-error event of the two routers that the stream would drop because of its data is replaced by one failure event with constant text that the stream takes, and the generated event is not sent as well. (b) [replaced in v2: it promised that no production result is refused by the measure and taken by the stream, which is not so within 38 bytes of the frame bound, D8] An event the measure admits is sent unchanged, on the in-memory route and on the NATS route (which passes the event through JSON). (c) No pending design is kept for a design that was announced as a failure; one that fits is still stored before its event. (d) `_with_turn_diff` changes in its docstring only, and that docstring is true. (e) On a ship with federation wired nothing changes. (f) T37 and T39 still check what they checked about the turn diff, and their premises can fail. (g) No test, UI file or consumer outside the diff relied on the dropped event (contract A2, A3). (h) The added cost is one measure per result. (i) C3 is a JSON record and one test pin: the two entries come from the two manifests of tree 6484f967, their fields and mechanism are as section 3 gives them, and nothing else in the record moved. Listed effects to check, intended: the `build_failure` Night Orders trigger sees such a build, and such a design leaves no durable `design_generated` row (D6). Consumers: `_run_build`, `_run_design`, the HXI store's build and design cases, `watch_rotation.night_order_trigger`, `tests/test_ad1195_durable_producers.py`, `tests/test_ad1270_night_orders_triggers.py`. Out of scope: delivering a large result, the exception paths' `str(e)`, `_execute_build`'s failure report (a follow-up, section 11), the turn diff's federation check. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** the HXI store (a failure event without a `report` shows its `message`); `test_ad1195_durable_producers.py` (needs an emit call whose first argument is `EventType.DESIGN_GENERATED`) and `test_ad1270_night_orders_triggers.py:52` (needs `emit_event(EventType.BUILD_FAILURE, {` in `routers/build.py`), both kept.

## 9. Implementation

### Q-1: `src/probos/routers/build.py` (base `:385`, `_with_turn_diff`'s docstring only)

SEARCH:
```python
    the result has no turn diff, when the stream refuses the event without the key (it drops it as before S2), or when
```
REPLACE:
```python
    the result has no turn diff, when the stream refuses the event without the key (the router then sends a failure
    with constant text instead, ``event_reaches_stream``), or when
```

### Q-2: `src/probos/routers/build.py` (base `:421-430`, the helper)

SEARCH:
```python
def event_reaches_stream(rt: Any, event: EventType, data: dict[str, Any]) -> bool:
    """BF-1117 (#2238): False when ``rt``'s intent bus forwards to peers and the HXI event stream would drop ``event``.

    A peer's result is masked on receipt, and a placeholder can be longer than the value it replaces, so a text that
    fitted when the peer sent it can pass a bound of the stream, which then drops the whole event. The caller sends a
    failure with constant text instead. On a bus that does not forward nothing is measured and the answer is True.
    """
    if rt.intent_bus.forwards_to_peers is False:
        return True
    from probos.ws_event_stream import MAX_FRAME_BYTES
```
REPLACE:
```python
def event_reaches_stream(event: EventType, data: dict[str, Any]) -> bool:
    """BF-1117 (#2238): whether every frame the HXI event stream can publish for ``event`` holding ``data`` is within
    its bounds. When it is not, the caller sends a failure with constant text instead.

    One string or one frame past a bound of the stream drops the whole event with a log line only, and the Captain
    waits for a result that never comes. BF-1124 (#2244): every ship measures, not only one whose bus forwards to
    peers. A visiting build's block holds a whole file, and a peer's text can grow when it is masked on receipt.

    The event's timestamp and its stream position are set after this answer, so the measure takes the longest of both
    (``_stream_frame_bytes``). An event answered True is never dropped for its size. The price: an event within 40
    bytes of the frame bound can be answered False although the stream would have carried it.
    """
    from probos.ws_event_stream import MAX_FRAME_BYTES
```

### Q-3: `src/probos/routers/build.py` (base `:509`)

SEARCH:
```python
            if not event_reaches_stream(rt, EventType.BUILD_FAILURE, failure):
```
REPLACE:
```python
            if not event_reaches_stream(EventType.BUILD_FAILURE, failure):
```

### Q-4: `src/probos/routers/build.py` (base `:549`)

SEARCH:
```python
        if not event_reaches_stream(rt, EventType.BUILD_GENERATED, generated):
```
REPLACE:
```python
        if not event_reaches_stream(EventType.BUILD_GENERATED, generated):
```

### Q-5: `src/probos/routers/design.py` (base `:138`)

SEARCH:
```python
            if not event_reaches_stream(rt, EventType.DESIGN_FAILURE, failure):
```
REPLACE:
```python
            if not event_reaches_stream(EventType.DESIGN_FAILURE, failure):
```

### Q-6: `src/probos/routers/design.py` (base `:177`)

SEARCH:
```python
        if not event_reaches_stream(rt, EventType.DESIGN_GENERATED, generated):
```
REPLACE:
```python
        if not event_reaches_stream(EventType.DESIGN_GENERATED, generated):
```

### Q-7: `tests/test_ad1332_s2_turn_net_diff.py` (base `:1107`, T37's docstring)

SEARCH:
```python
    its final frame at the largest timestamp and stream position; with no room, the event carries no key."""
```
REPLACE:
```python
    its final frame at the largest timestamp and stream position; with no room no key is added, and the router announces
    the build as a failure (BF-1124, #2244)."""
```

### Q-8: `tests/test_ad1332_s2_turn_net_diff.py` (base `:1125-1137`, T37's `no-room` case)

SEARCH:
```python
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    control = {key: value for key, value in payload.items() if key != "turn_diff"}
    hub = WSEventStreamHub(SimpleNamespace())

    def ingress(data: dict[str, Any]) -> None:
        hub._prepare_ingress({"type": "build_generated", "timestamp": time.time(), "data": data})

    if lines == 1_110:
        assert "turn_diff" not in payload
        with pytest.raises(WireValueError, match="wire_json_too_large"):
            ingress(control)  # premise: the stream drops this event without the key as well
        return
    ingress(control)  # premise: the event without the key passes
```
REPLACE:
```python
    hub = WSEventStreamHub(SimpleNamespace())

    def ingress(data: dict[str, Any]) -> None:
        hub._prepare_ingress({"type": "build_generated", "timestamp": time.time(), "data": data})

    if lines == 1_110:
        # BF-1124 (#2244): this case pinned a build_generated event that the stream then dropped, so the Captain never
        # saw a result. The router now measures on every ship and sends a failure with constant text instead.
        reason = build_router.RESULT_DOES_NOT_FIT
        assert EventType.BUILD_GENERATED not in [event for event, _ in events]
        assert events[-1] == (
            EventType.BUILD_FAILURE, {"build_id": "build-1", "message": f"Build failed: {reason}", "error": reason},
        )
        own = {key: result[key] for key in ("file_changes", "llm_output")}
        with pytest.raises(WireValueError, match="wire_json_too_large"):
            ingress(own)  # premise: the stream refuses the build's own fields without the key as well
        assert build_router._with_turn_diff(result, rt, own) is own  # no room: no key is added
        return
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    control = {key: value for key, value in payload.items() if key != "turn_diff"}
    ingress(control)  # premise: the event without the key passes
```

### Q-9: `tests/test_ad1332_s2_turn_net_diff.py` (base `:1190-1192`, T39's docstring)

SEARCH:
```python
    (a tuple is no JSON built-in) is left out; an event the stream refuses without the key gets no key, and is
    emitted as before S2."""
```
REPLACE:
```python
    (a tuple is no JSON built-in) is left out; an event the stream refuses without the key gets no key, and the router
    announces a failure in its place (BF-1124, #2244)."""
```

### Q-10: `tests/test_ad1332_s2_turn_net_diff.py` (base `:1208-1213`, T39's `event-refused` case)

SEARCH:
```python
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    assert "turn_diff" not in payload
    if case == "hand-back-refused":
        assert build_router._stream_frame_bytes(payload) is not None  # premise: the event itself passes
    else:
        assert build_router._stream_frame_bytes(payload) is None  # premise: the stream refuses it without the key
```
REPLACE:
```python
    if case == "event-refused":
        # BF-1124 (#2244): this case pinned the refused event being sent to a stream that then dropped it. The router
        # now measures on every ship and sends a failure with constant text instead.
        reason = build_router.RESULT_DOES_NOT_FIT
        assert EventType.BUILD_GENERATED not in [event for event, _ in events]
        assert events[-1] == (
            EventType.BUILD_FAILURE, {"build_id": "build-1", "message": f"Build failed: {reason}", "error": reason},
        )
        own = {"file_changes": [("a", "tuple")]}
        assert build_router._stream_frame_bytes(own) is None  # premise: the stream refuses it without the key
        assert build_router._with_turn_diff({"turn_diff": net}, rt, own) is own  # no key is added
        return
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    assert "turn_diff" not in payload
    assert build_router._stream_frame_bytes(payload) is not None  # premise: the event itself passes
```

### Q-11: `tests/test_bf1124_oversized_result_is_announced_on_every_ship.py` (new file)

```python
"""BF-1124 (#2244): a build or design result the HXI event stream would drop is announced as a failure on every ship.

The stream drops a whole event for one string or one frame past its bounds, with a log line only. BF-1117 (#2238) made
the two routers measure first, but only on a ship whose bus forwards to peers. These tests run a real intent bus with no
federation handler, the route functions and the real event stream hub, and read what a client receives.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.api_models import BuildRequest, DesignRequest
from probos.events import EventType
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.routers import build as build_router
from probos.routers import design as design_router
from probos.types import IntentMessage, IntentResult
from probos.ws_event_stream import MAX_FRAME_BYTES, MAX_STRING_CHARS, WireValueError, _finalize_frame
from tests.test_ad1133_live_crew_session_refresh import _Runtime, _wait_until
from tests.test_bf997_ws_snapshot_and_work_state_resync import _serve, _stop

ROUTES = ["build", "design"]


def _result(route: str, *texts: str) -> dict[str, Any]:
    """A result that carries ``texts``: a build as the visiting builder makes one (each block holds the file's new text
    and the text it was made against), or a design with the texts among its proposal's risks."""
    if route == "build":
        blocks = [
            {"path": f"src/probos/big_{index}.py", "mode": "modify", "content": text, "base": text}
            for index, text in enumerate(texts)
        ]
        return {
            "file_changes": blocks, "change_count": len(blocks), "llm_output": "done", "builder_source": "visiting",
        }
    return {"proposal": {"title": "t", "risks": list(texts), "build_spec": {"title": "t"}}, "llm_output": texts[0]}


def _announced(route: str) -> tuple[str, dict[str, Any]]:
    reason = build_router.RESULT_DOES_NOT_FIT
    message = f"{route.capitalize()} failed: {reason}"
    return f"{route}_failure", {f"{route}_id": "id-1", "message": message, "error": reason}


async def _run(tmp_path: Path, route: str, **answer: Any) -> SimpleNamespace:
    """Run ``route`` on a ship without federation whose one crew member gives ``answer``: the events the router sent,
    the events a connected client received, and the pending designs."""
    runtime = _Runtime(tmp_path)
    bus = IntentBus(SignalManager())

    async def crew(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="crew-1", **answer)

    bus.subscribe("crew-1", crew, ["build_code", "design_feature"])
    assert bus.forwards_to_peers is False  # premise: no federation handler
    sent: list[tuple[str, dict[str, Any]]] = []
    pending: dict[str, Any] = {}

    def emit_event(event: EventType, data: dict[str, Any]) -> None:
        sent.append((event.value, data))
        runtime.emit(event.value, data)

    rt = SimpleNamespace(intent_bus=bus, emit_event=emit_event)
    hub, socket, connection = await _serve(runtime)
    try:
        await _wait_until(lambda: len(socket.sent) == 1, timeout_s=10.0)  # the snapshot
        if route == "design":
            await design_router._run_design(DesignRequest(feature="f"), "id-1", rt, pending)
        else:
            await build_router._run_build(BuildRequest(title="t", description="d"), "id-1", rt)
        runtime.emit("system_mode", {"mode": "active"})  # frames keep their order, so this one ends the wait
        await _wait_until(lambda: json.loads(socket.sent[-1])["type"] == "system_mode", timeout_s=10.0)
    finally:
        await _stop(hub, connection)
    frames = [json.loads(payload) for payload in socket.sent[1:-1]]
    return SimpleNamespace(sent=sent, received=[(frame["type"], frame["data"]) for frame in frames], pending=pending)


def _names(events: list[tuple[str, dict[str, Any]]]) -> list[str]:
    return [name for name, _ in events]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("bound", ["string-bound", "frame-bound"])
async def test_a_result_the_stream_would_drop_is_announced_as_a_failure(tmp_path: Path, bound: str, route: str) -> None:
    """T1: one text over the string bound, or texts that pass it and are too large together. The client receives every
    event the router sends, and the last one is the failure with constant text; no design is left to approve."""
    texts = ["value = 1\n" * 7_000] if bound == "string-bound" else ["x" * 60_000] * 5
    if bound == "string-bound":
        assert len(texts[0]) > MAX_STRING_CHARS and 2 * len(json.dumps(texts[0])) < MAX_FRAME_BYTES  # premise
    else:
        assert len(texts[0]) < MAX_STRING_CHARS and sum(map(len, texts)) > MAX_FRAME_BYTES  # premise
    run = await _run(tmp_path, route, success=True, result=_result(route, *texts))
    assert _names(run.received) == _names(run.sent)  # nothing was dropped
    assert f"{route}_generated" not in _names(run.sent)
    assert run.received[-1] == _announced(route)
    assert run.pending == {}


@pytest.mark.parametrize("route", ROUTES)
async def test_a_result_that_fits_reaches_the_client_unchanged(tmp_path: Path, route: str) -> None:
    """T2, the control: a text exactly at the string bound arrives whole, and the design waits for approval."""
    result = _result(route, "x" * MAX_STRING_CHARS)
    run = await _run(tmp_path, route, success=True, result=result)
    assert _names(run.received) == _names(run.sent)
    name, data = run.received[-1]
    assert name == f"{route}_generated"
    if route == "build":
        assert data["file_changes"] == result["file_changes"] and run.pending == {}
    else:
        proposal = result["proposal"]
        assert data["risks"] == proposal["risks"] and data["llm_output"] == result["llm_output"]
        assert run.pending == {"id-1": {"proposal": proposal, "build_spec": proposal["build_spec"]}}


@pytest.mark.parametrize("route", ROUTES)
async def test_joined_errors_the_stream_would_drop_are_announced_with_constant_text(tmp_path: Path, route: str) -> None:
    """T3: no crew member succeeded, and the joined errors are over the string bound."""
    run = await _run(tmp_path, route, success=False, error="e" * (MAX_STRING_CHARS + 1))
    assert _names(run.received) == _names(run.sent)  # nothing was dropped
    assert run.received[-1] == _announced(route)
    assert run.pending == {}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("over", [0, 1], ids=["at-the-bound", "one-byte-over"])
async def test_the_frame_bound_is_judged_at_the_longest_timestamp_and_stream_position(
    tmp_path: Path, over: int, route: str,
) -> None:
    """T4: an event's timestamp and stream position are set after the router measured it, so the router measures the
    longest of both. A result whose largest frame is exactly the bound arrives whole. One byte more is announced, though
    the stream could still have carried it now: the cost the contract accepts (D8), so that no admitted result is lost.
    The boundary comes from the stream's own final measure, not from the router's."""
    generated = f"{route}_generated"

    def frame_bytes(data: dict[str, Any], timestamp: float, sequence: int) -> int:
        """The bytes of the stream's final frame; it raises when the frame is over the bound."""
        return _finalize_frame(
            event_type=generated, data=data, timestamp=timestamp, generation="0" * 32, sequence=sequence,
        ).size_bytes

    result = _result(route, *["x" * 60_000] * (2 if route == "build" else 4))
    result["llm_output"] = ""
    first = await _run(tmp_path, route, success=True, result=result)
    name, data = first.sent[-1]
    assert name == generated  # premise: without model output the result fits
    room = MAX_FRAME_BYTES - frame_bytes(data, sys.float_info.max, 2**63 - 1)
    assert 0 < room < MAX_STRING_CHARS  # premise: the model output can fill the frame within the string bound
    result["llm_output"] = "y" * (room + over)
    data = {**data, "llm_output": result["llm_output"]}

    run = await _run(tmp_path, route, success=True, result=result)
    assert _names(run.received) == _names(run.sent)  # nothing was dropped
    if over:
        with pytest.raises(WireValueError, match="wire_json_too_large"):
            frame_bytes(data, sys.float_info.max, 2**63 - 1)  # premise: its largest frame is over the bound
        assert frame_bytes(data, time.time(), 1) <= MAX_FRAME_BYTES  # the accepted cost: today's frame is not
        assert run.received[-1] == _announced(route)
        assert run.pending == {}
    else:
        assert frame_bytes(data, sys.float_info.max, 2**63 - 1) == MAX_FRAME_BYTES  # premise: exactly the bound
        assert run.received[-1] == (generated, data)
        assert list(run.pending) == ([] if route == "build" else ["id-1"])
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2244 (YYYY-MM-DD), BF-1124 -- a build or design result too large for the HXI event stream is announced as a failure on every ship.**
- **Cause.** The stream drops a whole event when one string passes 65,536 characters or the frame passes 256 KiB, with a log line only. After BF-1117 the build and design routers measured an event first only when the intent bus forwards to peers, so on a ship without federation (the default) the Captain saw "Ready for review" and never a result, and a dropped design stayed in the pending list. A visiting build that changes one file over 65,536 characters is enough.
- **Change.** `event_reaches_stream` (`routers/build.py`) measures on every ship. A build or design that does not fit is sent as a failure with the constant text "the result does not fit the HXI event stream", and no pending design is kept for it. Restart; no UI change. Tests: `tests/test_bf1124_oversized_result_is_announced_on_every_ship.py`, and two cases of `tests/test_ad1332_s2_turn_net_diff.py` that pinned the drop. Contract `prompts/bf-1124-oversized-result-announced-without-federation.md`.
- **At the bound.** The measure takes the longest timestamp and stream position a frame can carry, because both are set later. A result it admits is never dropped for its size; one within 40 bytes of the 256 KiB bound can be announced as a failure although the stream would have carried it.
- **Not in this item.** Showing a result that large: the event stream's bounds stay.
- **The Captain sees.** "Build failed: the result does not fit the HXI event stream" (or "Design failed: ...") where nothing came before. A watch whose Night Orders escalate on a build failure pages for it.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2244 -- BF-1124: a result the event stream cannot carry is a visible failure on every ship (YYYY-MM-DD, #2244)
- **The rule.** The build and design routers measure a result's event as the HXI event stream measures one, before they send it, on every ship. One that does not fit is replaced by a failure with constant text. BF-1117's version of this rule covered only a ship whose bus forwards to peers.
- **The measure errs on one side only.** An event's timestamp and stream position are set after the router measured it, so the measure reserves the longest of both. A result it admits is never dropped for its size. The price is a band of under 40 bytes at the 256 KiB bound, in which a result is announced as a failure although the stream would have carried it. A measure on the present clock and position was rejected: an event published in between could turn an admitted result into a silent loss.
- **Why announce and not trim.** A trimmed file or model output would have the Captain review something other than the build. The stream's bounds protect every client and stay as they are.
- **A design that was not shown cannot be approved.** The proposal is stored only after its event is known to fit.
- **What it does not settle.** How to show a result that large. That is a product question for the Captain, not part of this item.

```

## 10. PR body paragraph

> **BF-1124 (#2244): an oversized build or design result is announced as a failure on every ship.** The HXI event stream drops a whole event when one string passes 65,536 characters or the frame passes 256 KiB, with a log line only. The build and design routers measured an event first only when the intent bus forwards to peers, so on a ship without federation the Captain saw "Ready for review" and never a result, and the unseen design could still be approved by its id. The routers now measure on every ship and send the existing failure with constant text; no pending design is kept for it. The measure is BF-1117's: it reserves the longest timestamp and stream position a frame can carry, because both are set later, so an admitted result is never dropped for its size, and a result within 40 bytes of the 256 KiB bound can be announced although the stream would have carried it (a deliberate trade, pinned by a test at the boundary). The stream's bounds, the event keys and the UI are unchanged. Two cases of `tests/test_ad1332_s2_turn_net_diff.py` pinned the drop and are changed with the reason inline; the new tests run both routes through the real event stream to a client on a ship without federation, and each mutant of the contract's table is detected. A separate commit adds two entries to the gate flake record (#1523); the product change does not depend on it. Refs #1820. Refs #2244.

## 11. What this does not change

- The stream (`ws_event_stream.py`), its bounds and its log lines; `_stream_frame_bytes`, its worst-case reserve included (D8: kept on purpose, not overlooked); the router's log line; `RESULT_DOES_NOT_FIT`.
- `_with_turn_diff`'s code, its federation check included; what a ship with federation wired sends.
- `ui/`: the HXI lane's work (BF-1119 to BF-1123) touches no file of this item (A5).
- The order of the events: "Ready for review" is still sent before the measure, so the Captain reads that line and then the failure. BF-1117 did the same.
- **C3 is independent.** The product change does not depend on the gate flake record, and either could be reverted alone.
- **Shared files:** the four tracker files, by top insertion; regenerate the ledger pair after any merge.
- **Follow-up 1, for #1820, text:** "`_execute_build`'s failure event can pass the same bound. Its report carries `raw_error`, the whole output of the targeted tests (`cognitive/builder.py:225`, `:2970-3009`; no cut), so a failed run that prints more than 65,536 characters makes the HXI stream drop `build_failure`, and the progress row stays. `event_reaches_stream` in `routers/build.py` can measure it; the report's text would then have to be cut or left out. Reach: the `/api/build/resolve` paths that run a build. Severity P2, not a regression. By reading; not executed. The three `except Exception` paths that send `str(e)` have the same shape with a far less likely size (P3)."
- **Follow-up 2, for #1820, text:** "A native-harness build changes files on disk before its result is announced. When that result does not fit the event stream the Captain reads only that the build failed, not that its changes are still in the checkout. The router could say so when `builder_source` is `native_harness`. Reach: the native harness enabled, a large build. Severity P3; before BF-1124 nothing was shown at all. By reading."

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#2244`, so `scripts/gen_ad_ledger.py` reads neither as an entry head, as for #2238. No roadmap row (as BF-1117). No new AD. On #1820: the entry this item came from is ticked when #2244 is finished, and the two follow-ups are added.

## 13. Acceptance criteria

- [ ] The red-before run gave eight failed and four passed; every Q block applied, each SEARCH matched once.
- [ ] The new file collects the counted nodes and passes; F1 green on the staged tree; `bench.py` exits 0 and its line is in the PR.
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] D8 is stated where it matters: the helper's docstring, `DECISIONS.md`, `PROGRESS.md` and the PR; T4 pins both sides of the boundary.
- [ ] `_stream_frame_bytes` is byte for byte the base's; `git diff` of `_with_turn_diff` changes only docstring lines; of `test_ad1332_s2_turn_net_diff.py` only T37 and T39.
- [ ] No other file under `src/`, `ui/`, `scripts/` or `tests/` changed in C1.
- [ ] F2 green; `DECISIONS.md` after C2 is the base with one entry inserted.
- [ ] F3 green; C3 adds two entries and changes one test pin, nothing else.
- [ ] The one full canonical broad gate is green on the reviewed tree.
- [ ] The follow-ups of section 11 are on #1820 before #2244 is finished.
- [ ] All added text ASCII; the text rules of the header hold.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** Single responsibility: the helper answers one question about one event and no longer reads the runtime. Demeter: one `rt.intent_bus` chain fewer. DRY: the existing measure and the existing failure text; the tests reuse the hub helpers of the AD-1133 and BF-997 files. Exceptions: a visible degradation, logged and announced. Configuration: none added. Tests: both bounds, both routes, the at-bound controls of the string and the frame and the no-result path; typed; order-independent; no shared mutable state. The tests call `_run_build` and `_run_design`, as BF-1117's do.

**Counts for the build script:** 13 `Q-` headings in document order (Q-1 to Q-11, Q-K1, Q-K2): 12 SEARCH/REPLACE blocks and 1 new file (Q-11). Blocks per file: `routers/build.py` 4, `routers/design.py` 2, `test_ad1332_s2_turn_net_diff.py` 4, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 4; C2 4; C3 2 (no block). Placeholders: the date in C2 (2). New test functions 4, new nodes 12; test functions changed 2 (one case each). Mutants 13, no-op controls 2. Against v1: no block added or removed; Q-2 (REPLACE), Q-11, Q-K1 (REPLACE) and Q-K2 (REPLACE) have new text, no SEARCH changed. Scripts outside the repository: 1 (`bench.py`).

## 14. Verified Against Codebase (2026-12-23; `63ab5a56a`, this worktree)

```
src/probos/routers/build.py:357-378,381-418      the constant; the measure; _with_turn_diff (gate :393, clause of Q-1 :385)
build.py:421-438                                 event_reaches_stream; the early return :428-429
build.py:498-512,537-556,558-564                 the joined errors; the generated event; the exception path (not measured)
src/probos/routers/design.py:127-141,164-191     the joined errors; measured (:177) before pending_designs is written (:186)
design.py:48-51                                  an id that is not pending answers "not found or already processed"
src/probos/routers/chat.py:67,95-97              /build and /design in chat run the same two functions
src/probos/ws_event_stream.py:32,34-40,140-153   the frame, node, depth, container and string bounds
ws_event_stream.py:416-445,464-542               ingress: a refused event is logged and dropped; the first pass
ws_event_stream.py:240-279,605-636               _finalize_frame and _publish_delta: the second pass; the position is set here (v2)
src/probos/runtime.py:1983,1985                  the timestamp is set when the event is emitted (v2)
src/probos/api.py:173-184; runtime.py:1780-1834  the hub listens through register_live_event_listener, over NATS when connected
src/probos/runtime.py:1972-2017                  _emit_event: Night Orders, the durable router, then NATS or in-memory
src/probos/mesh/nats_bus.py:914                  js_publish sends json.dumps of the event
src/probos/mesh/intent.py:1020-1029              forwards_to_peers: whether a federation handler is set
src/probos/cognitive/copilot_adapter.py:835-850  content and base, each the whole text
src/probos/cognitive/builder.py:2664-2715,2720-2782   a build's result: dict, list, str, int and None only
src/probos/cognitive/architect.py:594-621        a design's result: dict, list, str and int only
src/probos/watch_rotation.py:218-251             the build_failure trigger
src/probos/event_persistence.py:59,176-177,230   DESIGN_GENERATED is durable; the build events and DESIGN_FAILURE are not
ui/src/store/useStore.ts:3863-3917,4158-4207     the progress row and what each event does to it
tests/test_ad1332_s2_turn_net_diff.py:1101-1154,1188-1213   T37, T39
tests/test_ad1332_s2_turn_net_diff.py:1551-1556  reads the source of _with_turn_diff: logger calls take constants only (unchanged)
tests/test_bf1117_federation_ingress_masks_peer_results.py:255-300   F11: federation wired, the four events
tests/test_bf997_ws_snapshot_and_work_state_resync.py:73-84   _serve, _stop
tests/test_ad1133_live_crew_session_refresh.py:172-228,398-460   _Runtime, _FakeWebSocket, _wait_until
tests/test_architect_api.py:255-317              a design's result of plain JSON types on a real runtime: fits, stays pending
tests/test_ad1195_durable_producers.py:45,190; tests/test_ad1270_night_orders_triggers.py:52   the two emit scans
tests/test_bf1030_flake_record.py:343            52 entries, 63 pairs (C3)
scripts/gate_flake_record.py:422-429             --check, --write, manifests as arguments (C3)
PROGRESS.md:1-2; DECISIONS.md:11-12              the two tracker anchors, one occurrence each
.github/agents/orchestrator.agent.md:176,181     Broad-gate currency; Selected gate status: not in effect
```

## 15. Absence Verified (2026-12-23)

```
A1  CLAIM: event_reaches_stream has four callers, all in the two routers
    RUN:   rg "event_reaches_stream|RESULT_DOES_NOT_FIT|forwards_to_peers|_with_turn_diff" over src, tests, ui/src, scripts
    FOUND: event_reaches_stream: build.py:421 (definition), :509, :549; design.py:108 (import), :138, :177. No test calls it
           RESULT_DOES_NOT_FIT: build.py, design.py, test_bf1117 :296. forwards_to_peers: mesh/intent.py:1021, build.py:393, :428,
           test_ad1332_s2_turn_net_diff.py. Nothing in ui/src or scripts
    HOLDS: yes
A2  CLAIM: only T37 no-room and T39 event-refused pin the drop on a ship without federation
    RUN:   the same search, and rg "_run_build\(|_run_design|build/submit|design/submit" over tests
    FOUND: test_ad1332_s2_turn_net_diff.py: T8 (:585, small results, unchanged), T37 (:1124), T39 (:1207), T68 (:2585, federation
           wired, unchanged); :320, :1414, :2408, :2526, :2609 call _with_turn_diff alone, unchanged. test_bf1117: every bus has a federation
           handler (_two_nodes), so no case there describes a ship without one. test_ad1123_bounded_federation_relay.py: two frozen hashes
           of bridge.py methods, neither router. test_architect_api.py, test_builder_api.py: small results. test_architect_agent.py:588:
           source text. test_bf896: its own _run_build over the dispatcher
    HOLDS: yes. The eight single-ship comparisons of BF-1117 were its reviewer's probe (#1820, comment of 12:49Z), not a committed test
A3  CLAIM: nothing but the HXI stream reads a build_generated or design_generated event's data
    RUN:   rg "build_generated|design_generated|BUILD_GENERATED|DESIGN_GENERATED" over src and ui/src; rg -A3 "add_event_listener(_fn)?\(|add_listener\("
           over src/probos
    FOUND: src: the enum members, the two dataclasses in events.py, the persistence table, turn_diff.py comments, the two routers. ui: useStore.ts
           :3875, :4170 and its test. Every add_event_listener call in src passes event_types, none of them a build or design event; the hub
           listens to all. The durable router keeps design_generated; no reader names it
    HOLDS: yes for this repository. A plugin that listens on a running ship is outside the search
A4  CLAIM: the new names collide with nothing
    RUN:   grep -rln "BF-1124|bf1124|bf-1124" over src, tests, prompts, docs, scripts, config, PROGRESS.md, DECISIONS.md
    FOUND: none
    HOLDS: yes
A5  CLAIM: no UI file names this item's functions or text
    RUN:   A1's search over ui/src
    FOUND: none
    HOLDS: on main. The HXI lane's unmerged branches were not read
A6  CLAIM: no production result is refused by the router's measure for its value types and yet taken by the stream over NATS (whose JSON turns
           a tuple into a list). Size at the frame bound is another matter: D8, A7
    RUN:   read builder.py act and _parse_file_blocks, copilot_adapter.py:835-867, architect.py act
    FOUND: exact dict, list, str, int and None values
    HOLDS: as far as read; assemble_chunks and the native harness's own block building were read in part only, and a listed property for the
           reviewer (8b)
A7  CLAIM (v2): the router's estimate differs from the frame the stream publishes only in the timestamp and the stream position, and is never the
           smaller one
    RUN:   read build.py:361-378 beside ws_event_stream.py:250-279 (_finalize_frame), :473-479 and :530-535 (_prepare_ingress), :605-636
           (_publish_delta); rg "_finalize_frame\(|_publish_delta\(|\._sequence|_prepare_ingress" over src/probos; rg '"timestamp": ' over
           runtime.py
    FOUND: the same detacher, key order and compact JSON; the generation is 32 characters in both. The stream refuses a negative or non-finite
           timestamp, so the longest one is 23 characters, as sys.float_info.max is. The position is the hub's own count, one more per frame.
           Ingress measures the frame without its position. runtime.py:1983 and :1985 set the timestamp from the clock when the event is
           emitted, after the measure
    HOLDS: yes, up to stream position 2**63 - 1
A8  CLAIM (v2): no test reads the helper's docstring or its log line, so Q-2's new text breaks none
    RUN:   A1's search, and rg "the event stream would drop|would drop the" over src, tests, ui/src
    FOUND: the log line itself (build.py:436) and unrelated comments
    HOLDS: yes
```

**Not verified:**
- F1, F2, F3 and `bench.py` on the v2 text (only the 20 nodes of section 6 were run), and the broad gate.
- A live ship: no NATS broker, browser or running hub with a real client. The tests use the real hub with a test socket and the in-memory path.
- The unmerged branches of the HXI lane (A5), and plugins that listen on a running ship (A3).
- How often a real result lands in D8's band. The width is known; the rate is not.

## 16. Prior Art and Blind Spots

- **Internal.** BF-1117 (#2238): the measure, the failure text and the order in `_run_design`; adopted whole. AD-1332 slice 2 (#1535): `_stream_frame_bytes` and the two cases changed here. BF-997 (#1414): a dropped work-item frame asks for a resync; not usable here, because the HXI has nowhere to read a build result again.
- **External.** None sought: a bug in ProbOS's own event plumbing, with no outside analogue that would change the choice.
- **Blind spots, each decided.** (1) An unseen design could be approved by its id: D3, M10. (2) The failure pages under Night Orders: D6, intended. (3) The NATS route changes types: A6. (4) `_execute_build`'s report and the `str(e)` paths have the same shape: follow-up 1, not widened here. (5) A native build's files stay on disk: follow-up 2. (6) A slow client's queue, or a full ingress queue, can still lose an event that fits; the stream then asks for a resync (`ws_event_stream.py:450-456`), which cannot bring a build result back: considered, deferred, a different cause with no size involved. (7) The measure assumes the largest stream position and the longest timestamp (#1820, R4-3), so it refuses a few results the stream would carry: v1 noted it as unchanged without saying that the default ship now pays for it; review round 1 did (R1), and D8 decides it.
