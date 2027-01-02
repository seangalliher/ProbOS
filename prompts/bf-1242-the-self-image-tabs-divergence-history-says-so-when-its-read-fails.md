# BF-1242 -- The Self-image tab's divergence history says so when its read fails

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02

**Status:** revision 1, after round 1 of the contract review
**Issue:** #2034. It stays open.
**Closed by this change, after the merge:** F528
**Depends on:** BF-1220 (merged: the tab's key)
**Tests:** 7 new runs in 1 existing file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `21ec0d5fdffefac19ee182c1543bfb98f29a49bf` (read at `29a1b1e68ce40b9c951309448da14ca2a87ed500`). Blobs: SI `590d229620ec3a2df5994beb65f542eb84eceb0d`, TN `d3e57c6cc818e19ece952e92d0b896144624543f`. The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

One section of one tab. UI only.

**Short names:** **SI** `ui/src/components/profile/SelfImageTab.tsx`; **TN** `ui/src/components/profile/__tests__/AgentProfilePanel.selfImage.bf1220.test.tsx`; **AP** `ui/src/components/profile/AgentProfilePanel.tsx` (read only).

In this prompt's sentences, `loading...` stands for the text in SI, which ends with the one character U+2026. The code blocks hold that character.

**Other changes.** `git diff --stat 911f5fbed HEAD -- ui` lists five files for batch 18, and neither SI nor TN is one. `SelfImageTab|selfImage` is on 0 lines of the contracts of BF-1221, BF-1240 and BF-1241. Every change edits the trackers.

| Blocks | New runs | TN on the base's code | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| SI-1 to SI-3, TN-1 to TN-3 | 7 | 6 fail, 7 pass | 1 to 8 | 634 files, 8,021 passed, 1 skipped (predicted) |

## 1. Problem

The section reads the divergence history when it mounts and then every 5 s (SI:71, 334-335). A 503 hides it (SI:315-318, 343). Every other failure goes to a `catch` that does nothing (SI:328-331). So `loading...` stays when nothing was read yet, and after an earlier success the last history stays without a word.

The comment there says that the telemetry error line covers it. That line reports only the telemetry read and the socket's error frames (SI:110, 167).

**What can fail, by reading:**

- After the feature gates pass, an unknown crew member receives 404 (`src/probos/routers/agents.py:2625-2636`). An error that the route does not handle would be a 500.
- The request is lost, for example because the vessel was stopped. The telemetry line normally appears then too.
- An OK answer that is not JSON does not come from this route.

**Reach.** Ordinary, by reading, not measured in a browser. The shipped configuration has avatars, telemetry and divergence detection on (`config/system.yaml:1565, 1616, 1625`), so none of the route's gates answers 503. AP:897 is the tab's one production mount, and `ui/src/App.tsx:140` the panel's, so this is the full HXI and not Compact or Mobile.

## 2. Solution

The `catch` keeps the cause of the failure. The section, while it is shown, draws it as a line in the tab's own style, for example `history read failed: Error: HTTP 404`, with the test id `divergence-error`. Without a history the line takes the place of `loading...`. With one it stands above it.

In each row the tab stays on the same crew member, no older read is still out, and he does nothing.

| Case | Base | After |
|---|---|---|
| 1. Nothing was read yet, and a read fails | `loading...` stays | the line in its place |
| 2. The history is on screen, and a read fails | the history, without a word | the line above the same history |
| 3. After row 1 or 2, a read brings a valid history | that history | the same: the line goes |
| 4. After row 1 or 2, a read answers 503 | the section is hidden | the same |
| 5. A 503 has hidden the section, and a read fails | it stays hidden | the same |
| 6. The telemetry error line is shown, and a history read fails | the telemetry line, and the section as in the base's row 1 or 2 | the telemetry line, and the section as in row 1 or 2 |

Rows 1, 2 and 6 are the change.

**The one new state is `readError`:** the last failure to arrive, as text, or `null`.

- **Set** by a failure. A second failure replaces the text.
- **Cleared** when an answer replaces the payload (SI:323-324). A 503 does not clear it, and does not need to: the section is hidden until an answer replaces the payload, and that clears it.
- **Never carried over.** AP mounts the tab only while it is the chosen one, and with the crew member as its key (AP:896-897). So leaving the tab, or another crew member, ends the component, and the next one starts at `null`. A failure that arrives after that is dropped by the effect's `cancelled` flag.

**A read that answers late.** When a read takes longer than 5 s, a newer one can answer first, as on the base.

- If the newer read brought a valid history and the older one then fails, the line stands over that history until an answer replaces the payload, or until a 503 hides the section. The line is still true: a read failed.
- If the newer read failed and the older one then brings a valid history, the line goes and that history shows.

### Limits

- A read that never gets an answer shows nothing new.
- The line does not say how old the history under it is.
- The tab does not scroll (F529), so the line can be cut off with the rest of the section.

### Rejected

- **A boolean.** It costs as many lines and drops the cause.
- **A counter that ignores late reads.** It could discard a valid answer, to avoid a line that the next good read clears.
- **Showing the section again when a read fails after a 503.** The vessel said that the feature is off.
- **Crew-scope wording for a 401.** The route has no such check today (F265), and F288 owns that wording.
- **An alert role.** The tab's telemetry line has none, and a repeated failure would be announced again whenever its text changes.

## 3. The change

Each SEARCH occurs once in its file.

**SI-1.**

```
<<<<<<< SEARCH
  const [disabled, setDisabled] = useState<boolean>(false);
=======
  const [disabled, setDisabled] = useState<boolean>(false);
  // BF-1242 (#2034 F528): the last failure of a read, until an answer replaces the payload.
  const [readError, setReadError] = useState<string | null>(null);
>>>>>>> REPLACE
```

**SI-2.**

```
<<<<<<< SEARCH
            setDisabled(false);
          }
        })
        .catch(() => {
          // Tier-2: silent degrade. Don't surface fetch errors here --
          // the main telemetry error banner already covers connectivity.
        });
=======
            setDisabled(false);
            setReadError(null);
          }
        })
        .catch((e) => {
          // Tier-2: keep the payload and record the read failure.
          if (!cancelled) setReadError(String(e));
        });
>>>>>>> REPLACE
```

**SI-3.** The two branches that drew the same `loading...` become one.

```
<<<<<<< SEARCH
  if (disabled) return null;
  if (!payload) {
    return (
      <PanelHeader title="Divergence history">
        <span data-testid="divergence-loading" style={{ color: DIM }}>
          loading…
        </span>
      </PanelHeader>
    );
  }

  const { history, aggregate } = payload;
  // Defense in depth -- treat malformed payloads (missing aggregate / history)
  // as not-yet-loaded rather than crashing the parent panel.
  if (!aggregate || !Array.isArray(history)) {
    return (
      <PanelHeader title="Divergence history">
        <span data-testid="divergence-loading" style={{ color: DIM }}>
          loading…
        </span>
      </PanelHeader>
    );
  }
  const pct = Math.round(aggregate.percentage * 100);

  return (
    <PanelHeader title="Divergence history">
      <div data-testid="divergence-aggregate" style={{ marginBottom: 6 }}>
=======
  if (disabled) return null;
  const failure = readError === null ? null : (
    <div data-testid="divergence-error" style={{ color: AMBER, marginBottom: 4 }}>
      history read failed: {readError}
    </div>
  );
  // Defense in depth -- treat malformed payloads (missing aggregate / history)
  // as not-yet-loaded rather than crashing the parent panel.
  if (!payload?.aggregate || !Array.isArray(payload.history)) {
    return (
      <PanelHeader title="Divergence history">
        {failure ?? (
          <span data-testid="divergence-loading" style={{ color: DIM }}>
            loading…
          </span>
        )}
      </PanelHeader>
    );
  }

  const { history, aggregate } = payload;
  const pct = Math.round(aggregate.percentage * 100);

  return (
    <PanelHeader title="Divergence history">
      {failure}
      <div data-testid="divergence-aggregate" style={{ marginBottom: 6 }}>
>>>>>>> REPLACE
```

## 4. Tests

The new cases go into TN. It mounts the real panel with its key, lists every telemetry read, history read and socket, holds each of those reads until the case answers it, and settles what is left in its `afterEach`.

TN answers the panel's own reads without listing them. So the new cases also count every `fetch` call.

Each SEARCH occurs once in TN.

**TN-1.**

```
<<<<<<< SEARCH
 * - fake timers: the tab's polls (2 s and 5 s) run only when a case moves the clock.
 */
=======
 * - fake timers: the tab's polls (2 s and 5 s) run only when a case moves the clock.
 * BF-1242 (#2034 F528) adds the H cases: a read of the divergence history that fails. They wrap the `fetch` double in a
 * counter, because it does not list the panel's own reads.
 */
>>>>>>> REPLACE
```

**TN-2.**

```
<<<<<<< SEARCH
/** What the tab shows of its loading line, its error line, its trust signal and its divergence history. */
const shown = (): string[] => [
  'self-image-loading', 'self-image-error', 'signal-trust-delta', 'divergence-loading', 'divergence-history-entry',
].flatMap(
=======
/** What the tab shows of its loading line, its error line, its trust signal and its divergence history, in this order. */
const shown = (): string[] => [
  'self-image-loading', 'self-image-error', 'signal-trust-delta',
  'divergence-loading', 'divergence-error', 'divergence-history-entry',
].flatMap(
>>>>>>> REPLACE
```

**TN-3.**

```
<<<<<<< SEARCH
    expect(calls).toEqual([stream('kirk'), history('kirk')]);
  });
});
=======
    expect(calls).toEqual([stream('kirk'), history('kirk')]);
  });
});

describe('a read of the divergence history that fails (BF-1242)', () => {
  const lineOf = (cause: string): string => `history read failed: ${cause}`;
  /** How often `fetch` was called, for any address. */
  const asked = (): number => vi.mocked(fetch).mock.calls.length;
  /** `asked()` before the first read of the history. */
  let before: number;

  beforeEach(() => {
    before = 0;
    vi.stubGlobal('fetch', vi.fn(fetch));
  });

  /** So far the tab opened kirk's socket and read his history `reads` times; since `before` nothing else was requested. */
  function expectReads(reads: number): void {
    expect(calls).toEqual([stream('kirk'), ...Array<string>(reads).fill(history('kirk'))]);
    expect(asked()).toBe(before + reads);
  }

  /** Opens the tab with kirk's values on screen and the first read of his history out. */
  async function openHistory(): Promise<void> {
    await open('socket');
    before = asked();
    await connect('kirk');
    expect(shown(), 'premise: his history is being read').toEqual([SIGNAL.kirk, HISTORY_LOADING]);
    expectReads(1);
  }

  /** Moves the clock to the next read of the history, which is number `reads`. */
  async function poll(reads: number): Promise<void> {
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expectReads(reads);
  }

  it.each<{ label: string; fail: () => Promise<void>; cause: string }>([
    { label: 'unknown', fail: () => answer(history('kirk'), { detail: 'Agent kirk not found' }, 404), cause: 'Error: HTTP 404' },
    { label: 'lost', fail: () => drop(history('kirk')), cause: 'TypeError: Failed to fetch' },
    {
      label: 'not-json',
      fail: async () => {
        const page = { ok: true, status: 200, json: async () => { throw new SyntaxError('Unexpected token'); } };
        for (const read of held) if (read.url === history('kirk')) read.resolve(page as unknown as Response);
        await flush();
      },
      cause: 'SyntaxError: Unexpected token',
    },
  ])('H-1 [$label] the first read fails: the line replaces the loading line until a read succeeds', async ({ fail, cause }) => {
    await openHistory();
    await fail();
    expect(shown()).toEqual([SIGNAL.kirk, lineOf(cause)]);

    await poll(2);
    expect(shown()).toEqual([SIGNAL.kirk, lineOf(cause)]);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(2);
  });

  it('H-2 a later read fails: the last history stays under the line, and a second failure replaces the cause', async () => {
    await openHistory();
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), 'premise: his history is on screen').toEqual([SIGNAL.kirk, entryOf('kirk')]);

    await poll(2);
    await drop(history('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, lineOf('TypeError: Failed to fetch'), entryOf('kirk')]);
    expect(screen.getByTestId('divergence-error').nextElementSibling).toBe(screen.getByTestId('divergence-aggregate'));

    await poll(3);
    await answer(history('kirk'), null, 500);
    expect(shown()).toEqual([SIGNAL.kirk, lineOf('Error: HTTP 500'), entryOf('kirk')]);

    await poll(4);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(4);
  });

  it('H-3 a section that a 503 has hidden stays hidden when a read fails', async () => {
    await openHistory();
    await answer(history('kirk'), { detail: 'divergence_detection_disabled' }, 503);
    expect(shown()).toEqual([SIGNAL.kirk]);

    await poll(2);
    await drop(history('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk]);

    await poll(3);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(3);
  });

  it('H-4 a 503 hides the line too, and it does not come back with the history', async () => {
    await openHistory();
    await answer(history('kirk'), null, 500);
    expect(shown()).toEqual([SIGNAL.kirk, lineOf('Error: HTTP 500')]);

    await poll(2);
    await answer(history('kirk'), { detail: 'divergence_detection_disabled' }, 503);
    expect(shown()).toEqual([SIGNAL.kirk]);

    await poll(3);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(3);
  });

  it('H-5 the line stands beside the telemetry error, and neither stays for the next crew member', async () => {
    await open('http');
    await answer(telemetry('kirk'), null, 500);
    expect(shown(), "premise: kirk's telemetry error is on screen").toEqual([FAILED, HISTORY_LOADING]);
    before = asked();
    await answer(history('kirk'), null, 500);
    expect(shown()).toEqual([FAILED, lineOf('Error: HTTP 500')]);
    expect(asked(), 'a failure asks for nothing').toBe(before);

    await show('spock');
    expect(shown()).toEqual([LOADING]);
    await answer(telemetry('spock'), snapshotOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);
    expect(calls).toEqual([telemetry('kirk'), history('kirk'), telemetry('spock'), history('spock')]);
  });
});
>>>>>>> REPLACE
```

| Case | Rows of section 2 | On the base: the first failing assertion |
|---|---|---|
| H-1, three runs | 1, 3 | the first `shown()` after the failure: it receives the signal and `loading...` |
| H-2 | 2, 3 | the `shown()` after the first failure: it receives the signal and the entry, without the line |
| H-3 | 5 | none: it passes, and guards the hidden section |
| H-4 | 1, 4 | the `shown()` after the 500: it receives the signal and `loading...` |
| H-5 | 1, 6 | the `shown()` after the history's 500: it receives the telemetry error and `loading...` |

**Existing tests.** `divergence` (any case) is on a line of 6 test files. Five of them mount the tab; `voiceModulation.test.ts` does not.

| File | What it says about the history's read |
|---|---|
| TN | six cases. None has a history read fail for the crew member on screen. TN-2 lets them see the new line too, and their lists stay as they are |
| `SelfImageTab.divergenceHistory` | an OK read draws the history, or the empty text; a 503 hides the section |
| `SelfImageTab.test`, `SelfImageTab.diffFrame`, `avatarTelemetry.crewScope.f265` | every history read is answered with a 503, so the section stays out of the way |

**No browser row.** A line of text is added in a section. No focus call, no request and no timing changes, and jsdom shows what the repair changes. Over the `.ts` files of `ui/e2e`, `self_image|Self-image|avatar-telemetry` is on 3 lines of 3 files, all about the fleet stream, so no spec has to be run.

## 5. Enumeration

**The class:** a failure in SI that the tab does not show. `catch` is on 5 lines of SI. Line 109 sets the telemetry line, and 328 is repaired here. The other three are not reads: a malformed frame that is ignored (188), a socket that cannot be made, which starts the HTTP reads (219), and the closing of a socket (238).

## 6. Mutation table

8 rows, all in SI. Each `old` occurs once in the final file. Killers are by reading. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SI | `setReadError(String(e))` | `setReadError(null)` | H-1 [unknown], H-1 [lost], H-1 [not-json], H-2, H-4, H-5 |
| 2 | SI | `setReadError(null);` | (none) | H-1 [unknown], H-1 [lost], H-1 [not-json], H-2, H-4 |
| 3 | SI | `if (r.status === 503) {` | `if (r.status === 599) {` | H-3, H-4 |
| 4 | SI | `if (disabled) return null;` | `if (disabled && readError === null) return null;` | H-3, H-4 |
| 5 | SI | `if (!cancelled) setReadError(String(e));` | `if (!cancelled) { setPayload(null); setReadError(String(e)); }` | H-2 |
| 6 | SI | `{failure ?? (` | `{(` | H-1 [unknown], H-1 [lost], H-1 [not-json], H-4, H-5 |
| 7 | SI | `{failure}` | (none) | H-2 |
| 8 | SI | `if (!r.ok) return Promise` | `if (r.status === 404) return Promise` | H-2, H-4, H-5 |

- **Row 1** is the old silence, and **row 2** keeps the line after a good read. **Row 3** shows the line for a 503, and **row 4** shows it in a hidden section.
- **Row 5** drops the history when a read fails. **Row 6** leaves `loading...` in place of the line, and **row 7** leaves the line out above a history. **Row 8** rejects no status but a 404.
- **No row for the `cancelled` test in the `catch`.** In production the effect ends only with its component (AP:896-897), so no case can see the difference. It is the form of the section's other two writers (SI:316, 323).
- **Bounded.** Every row runs TN only. No row changes a dependency list or a timer, so none can loop.

The campaign runs once, on the reviewed tree. Its baseline is TN (13 runs). Record the base tree and the sha256 of SI and TN.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SI, TN or AP since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records both sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of both runs and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TN |
| B (5) | `SelfImageTab.test`, `SelfImageTab.diffFrame`, `SelfImageTab.divergenceHistory`, `avatarTelemetry.crewScope.f265`, `singleEntry.guard.ad1308` (it reads the sources) |

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. TN adds none, by reading. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TN-1 to TN-3 on the base; Run A | 13 run, 6 fail and 7 pass, each fail at the assertion of section 4, no hang |
| M2 | SI-1 to SI-3; Runs A and B | A 13 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 11's counts; 8 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- When the tab reads and how often, and that it goes on after a refusal (F288).
- The telemetry error line, the socket and its fallback.
- What a 503 and an OK answer do to the section, and `loading...` for a payload without a history or an aggregate while no read has failed.
- The vessel.

## 9. Follow-ups (not here)

**Closed by this change, after the merge: F528**

**No new row.** Searched in `dump-2034-b18a.txt`: `stale|last history|divergence` is on 46 lines.

**Already rows, unchanged, with their recorded class and owner:** F288 (P3, vessels with a crew-scope token whose page address has no token or a wrong one; by reading; size: no) and F529 (P4, ordinary reach: the tab's content is taller than the room; pre-existing; by reading, not measured; size: small). F288's owner note asks the next change to this tab to stop the poll. This change does not do it: it changes only what a failed read shows.

**Sentences to add to two rows,** because their text says that this failure is silent:

- **F288:** "Since BF-1242 a refused read of the divergence history shows `history read failed: Error: HTTP <status>`, unless a 503 has hidden the section. The poll goes on as before."
- **F265 (the main lane's half, open):** "The note for the main lane says that a refused history read is silent. Since BF-1242 a 401 to that read shows `history read failed: Error: HTTP 401`, unless a 503 has hidden the section."

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Each row of the table in section 2 holds, on the base and after, and so do the two late orders under it.
2. `readError` cannot reach another crew member or a later opening of the tab (AP:896-897).
3. Joining the two `loading...` branches changes nothing while no read has failed, for a `null` payload and for one without `aggregate` or `history`, and it compiles under `strict`.
4. The six red runs fail on the base at the named assertion, and H-3 passes there. No run leaves a read held.
5. Each `old` of section 6 occurs once in the final SI.
6. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking, PR text and checks

- **Number:** BF-1242, of the lane's range BF-1240 to BF-1249, claimed on #2173 (`8301655589`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text hold no other character, apart from the em dashes of the two `## Era V` anchor lines below. Write `loading...` with three dots.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1242 -- The Self-image tab's divergence history says so when its read fails (<date>, #2034)
- **The rule.** A failed read of the divergence history shows a line with its cause. The last history stays under it, and a later good read clears it. A 503 still hides the section, and a hidden section says nothing. This closes F528 on #2034.
- **How.** One state, the text of the last failure. The tab is keyed by the crew member, so a failure is not shown for the next one.
- **Rejected.** A counter that ignores late reads, because it could discard a valid answer.
- **What it does not cover.** The tab reads as often as before, also after a refusal (F288). A read that never gets an answer shows nothing new. The tab does not scroll (F529), so the line can be cut off with its section.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1242 (<date>), #2034 -- The Self-image tab's divergence history says so when its read fails.**`
  - It keeps the last bullet of the DECISIONS entry whole.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. The roadmap gets no row.
- **Pull request:** one with its batch, one gate. Title, if it goes alone: `HXI: The Self-image tab's divergence history says so when its read fails`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- **Commit messages:**
  1. `BF-1242: The Self-image tab's divergence history says so when its read fails (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1242 (#2034)`
- **The body says:**
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the Self-image tab could not read a crew member's divergence history, it said nothing: it went on loading, or showed the last history as if it were current.
  - Now it says `history read failed`, with the cause, and keeps the last history under that line. The next good read clears it. The section still disappears when the vessel says that the feature is off.
  - What it does not do: the tab reads as often as before, and a read that never gets an answer shows nothing new.
  - Tested in jsdom, not in a browser.
- **`npx tsc -b`** on the batch tree: this slot stays empty until it is measured.
- **The whole UI suite** with this change alone on the read tree, predicted: **634** files, **8,021** passed, 1 skipped (the measured base: 634 files, 8,014 passed, 1 skipped). On the batch tree, add 7 passed and no file to its own base, which the orchestrator measures again.

**No live check is asked of the Captain.** It would need a read that fails.

## 12. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 8 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 11, and the broad gate is green on the pushed tree.
4. No file changes but SI, TN, this prompt and the trackers of section 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Prior Art and Blind Spots

**Internal.** Adopted: the form of the tab's telemetry error line (SI:264-268), and BF-1220's key by crew member. **External.** None searched: one line of text in one section.

**Blind spots that the row does not name:** a read that answers after a newer one; two rows on #2034 whose text says that this failure is silent (section 9).

## 14. Engineering notes

One state and no new prop, import, exported name or request. A failure that was swallowed is now recorded, and the payload is kept.

## 15. Verified Against Codebase (2027-01-02, tree `29a1b1e68`)

| Claim | Line |
|---|---|
| SI and AP | referenced in sections 1, 2, 5 and 6; the implementation blocks are in section 3 |
| the vessel's 503s, then its 404; the successful answer contains `history` and `aggregate` | `src/probos/routers/agents.py:592-600, 2625-2636, 2660-2669` |
| the history route has no crew-scope check, and the telemetry route has one | `src/probos/routers/agents.py:2610-2615, 2022-2027` |
| TN's doubles, held reads and teardown | TN:92-129, 169-207 |
| `strict` is on, and the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| the tab has one production mount, and the history section too | `SelfImageTab` and `PanelDivergenceHistory` over `ui/src`, tests apart | the tab: AP:13, 897, its own file, and comments in `useStore.ts` and `test/setup.ts`; the section: SI:286, 291 |
| the panel has one production mount | `AgentProfilePanel` over `App.tsx`, `CompactApp.tsx`, `MobileShell.tsx`, `main.tsx` in `ui/src` | 2 lines, both `App.tsx` (19, 140) |
| the new text and test id are not there yet | `history read failed`, `divergence-error` over `ui/src` and `ui/e2e` | 0 |
| the number is not used for other work | `BF-1242` over `prompts`, `ui/src`, `docs/development`, `DECISIONS.md` and `PROGRESS.md`; `git log --all --grep=BF-1242` | 0; 0 |
| the anchors of the two trackers | `^## Era V ` in `DECISIONS.md`; the first line of `PROGRESS.md` | line 11 only; `# ProbOS Progress` |

Not run for this prompt: any test, build, type check, block checker or browser.
