# BF-1193 -- a listener that throws does not keep the others from hearing of the speech mic label choice

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator, 2026-12-31: after round 1 of the contract review (two P4 text findings, none in the blocks: the sentences that said that no path of the page reaches the failure and that the warning cannot flood the console were stronger than the reading that backs them, and the enumeration of section 5 counted a loop that only reads an option of each subscriber among the loops that call listeners) the orchestrator repaired those sentences; after round 2 (one P4 text finding: the new sentence on how many warnings a press leaves said that they come no faster than the presses, which does not hold when several listeners fail) the orchestrator repaired that sentence. The blocks, the tests and the mutation rows are as the Architect wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (F349). It stays open.
**Depends on:** AD-1435 (the module and its test file; merged). It shares no production or test file with BF-1190, BF-1191, BF-1192, BF-1194 or BF-1195. All of them also add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 2 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `10c045679675a34894b19ac6559e9741ec91dc69` (read at `5fa024acae6bbabbbb28048057e362db60621e2b`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The loop that tells the page's readers that the switch "Show speech mic status" was changed. UI only.

**Short names:** **SM** `ui/src/components/perception/speechMicLabel.ts`; **TA** `ui/src/components/perception/__tests__/HearingStatus.micLabel.ad1435.test.tsx`; **HS** `ui/src/components/perception/HearingStatus.tsx`; **BE** `ui/src/components/bridge/BridgeEnvironment.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| SM-1, TA-1 to TA-3 | 2 | 2 fail | 1 to 7 | 628 files, 7,750 passed |

## 1. Problem

`setShowSpeechMicLabel` writes the value and the stored choice (SM:23-30) and then calls its listeners without a guard (SM:31). If a listener throws, the later ones do not hear of the choice, and the error leaves through the setter to the switch that called it (BE:265).

**Reach: injected-only.** The only listeners are React's `useSyncExternalStore` subscriptions in HS:180 and BE:49, and no supported path was found in which one throws. AD-1435 recorded the guard as owed when a listener of another kind is added. This change adds it now.

## 2. Solution

**Rule.** Each listener is called in its own `try`. One that throws leaves a warning, and the others are still told.

- **A warning, not silence.** The principles allow a swallow only when it is rare and justified (`docs/development/engineering-principles.md:20-21`). The two other `catch` blocks of SM warn. `ui/src/audio/speechPlaying.ts:60-66` is the same loop with a warning. `speechMicDevice.ts:88-94` is silent. Each press of the switch runs this loop once and leaves one warning for each listener that fails; there is no limit by page.
- **The prefix stays `[hearing] AD-1435`,** so one search finds every warning of this module.
- **A listener that throws keeps its subscription.** It is asked again at the next choice.
- **The choice is made before the loop,** so a listener that throws leaves neither the value nor the stored choice half-written.

**What the Captain sees:** nothing new.

### Limits

- The listener that throws may have missed the change. Only a warning says so.
- A browser that refuses storage still keeps the choice only until the page is reloaded, with its own warning, as before.

### Rejected

- **The silent `catch` of `speechMicDevice.ts`.** A reader that shows an old state would leave no trace.
- **One warning per page,** as `speechRecognitionArbiter.ts` does. It needs a flag and a test reset, for a loop that runs once per press.
- **A shared helper for all such loops.** The other loops differ in their arguments, stop conditions and words, and the row names this one.

## 3. The change

Each SEARCH occurs once in its file.

### `ui/src/components/perception/speechMicLabel.ts`

**SM-1.**

```
<<<<<<< SEARCH
  for (const listener of [...listeners]) listener();
=======
  for (const listener of [...listeners]) {
    try {
      listener();
    } catch (err) {
      // BF-1193 (#2034 F349), Tier-2: the choice is made already, and the other listeners must still hear of it
      console.warn('[hearing] AD-1435: a listener of the speech mic label choice failed; it may have missed this change, and the other listeners are still told.', err);
    }
  }
>>>>>>> REPLACE
```

## 4. Tests

All blocks are in TA, because its reset covers the module's value and the storage: `setShowSpeechMicLabel(true)`, then `localStorage.clear()` (TA:25-32), before and after each case. The new cases mount nothing. Existing cases of the file mount `HearingStatus`.

**TA-1.**

```
<<<<<<< SEARCH
/** AD-1435 (#2260): the switch hides the two normal speech-mic lines and nothing else. */
=======
/** AD-1435 (#2260): the switch hides the two normal speech-mic lines and nothing else.
 *  BF-1193 (the last describe): a listener that throws does not keep the others from hearing of the choice. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
import { getShowSpeechMicLabel, setShowSpeechMicLabel, SHOW_SPEECH_MIC_LABEL_KEY } from '../speechMicLabel';
=======
import {
  getShowSpeechMicLabel, setShowSpeechMicLabel, SHOW_SPEECH_MIC_LABEL_KEY, subscribeShowSpeechMicLabel,
} from '../speechMicLabel';
>>>>>>> REPLACE
```

**TA-3.**

```
<<<<<<< SEARCH
    expect(screen.getByTestId(`hearing-notice-${ID}`).textContent).toBe('Still muted: the unmute was not saved.');
    expect(line()).toBeNull();
  });
});
=======
    expect(screen.getByTestId(`hearing-notice-${ID}`).textContent).toBe('Still muted: the unmute was not saved.');
    expect(line()).toBeNull();
  });
});

describe('BF-1193: a listener of the choice that throws', () => {
  const failure = new Error('a failing listener');
  const stops: Array<() => void> = [];
  const listen = (listener: () => void): (() => void) => {
    const stop = subscribeShowSpeechMicLabel(listener);
    stops.push(stop);
    return stop;
  };
  const choice = (): [boolean, string | null] => [getShowSpeechMicLabel(), localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY)];

  // Runs before the file's own afterEach, whose reset calls the listeners that are left.
  afterEach(() => { for (const stop of stops.splice(0)) stop(); });

  it('N-1 a later listener still hears of the choice', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const failing = vi.fn(() => { throw failure; });
    const heard: Array<[boolean, string | null]> = [];
    listen(failing);
    listen(() => { heard.push(choice()); });
    expect(choice(), 'premise: shown, and nothing is stored').toEqual([true, null]);

    expect(() => setShowSpeechMicLabel(false)).not.toThrow();
    expect(failing, 'premise: the failing listener ran').toHaveBeenCalledTimes(1);
    expect(heard, 'told once, after the choice was made').toEqual([[false, '0']]);
    expect(choice()).toEqual([false, '0']);
    expect(warn.mock.calls).toEqual([[expect.stringContaining('the other listeners are still told'), failure]]);
  });

  it('N-2 it is asked again until it is removed, and a listener added meanwhile hears the next choice', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    let runs = 0;
    const added = vi.fn();
    const stop = listen(() => {
      runs += 1;
      if (runs === 1) listen(added);
      throw failure;
    });

    expect(() => setShowSpeechMicLabel(false)).not.toThrow();
    expect([runs, added.mock.calls.length], 'the added listener was not there when the choice was made').toEqual([1, 0]);
    setShowSpeechMicLabel(true);
    expect([runs, added.mock.calls.length]).toEqual([2, 1]);

    stop();
    setShowSpeechMicLabel(false);
    expect([runs, added.mock.calls.length], 'the failing listener was removed').toEqual([2, 2]);
    expect(choice()).toEqual([false, '0']);
    expect(warn).toHaveBeenCalledTimes(2);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| N-1, N-2 | `not.toThrow()`: the listener's error leaves the setter |

- **Timers of the code under test.** SM starts none (section 15). Neither new case waits for anything.
- **The subscriptions end after a failed assertion too.** The hook of the new describe removes them. Vitest runs a describe's `afterEach` before the file's, so the file's reset, which calls the setter, finds no failing listener.
- **The console spy** is put back by the file's `vi.restoreAllMocks()`, as in L3.
- **The loop over a copy** is what the base does already. N-2 guards it (mutation row 5).

**No browser row.** No supported path of the page was found in which a listener throws (by reading; not measured in a browser), and nothing here depends on layout, focus or the network. The working path, from the real switch to the real corner line, has its unit cases (B1 and B2 of `BridgeEnvironment.micLabel.ad1435.test.tsx`), and they run in Run B.

## 5. Enumeration

**The class:** a production loop that tells listeners without a guard. In a shell with `rg`:

```
rg -n 'isteners\b.*\.forEach|for \(const .* of .*(isteners|ubscribers|eaders|akers)\b' ui/src -g '!**/__tests__/**' -g '!**/*.test.*'
```

It gives 37 lines in 20 files. Six lines are bookkeeping of registrations and call no listener (`transformersStt.ts:251, 252, 316, 321, 854, 857`). One, `voiceActivity.ts:126`, reads the `speechEndHangoverMs` of each subscriber, inside a `try`, and calls no listener. The other 30 are loops that call listeners:

- **Guarded: 21.** `conversationController.ts:376, 888, 919`; `speechMicDevice.ts:88`; `speechPlaying.ts:60`; `speechRecognitionArbiter.ts:191`; `transformersStt.ts:337`; `transformersSttStatus.ts:81`; `useLipSyncCapture.ts:128`; `voice.ts:107`; `voiceActivity.ts:149, 227, 248, 273, 592, 831`; `wakeWord.ts:95, 646`; `whisperStt.ts:74, 112`; `presentationState.ts:125`.
- **Not guarded: 9.** SM:31 (this change) and the eight of section 9.

Two calls that the search does not match: `transformersStt.ts:333` is guarded by `_safely`, and `crewWrites.ts:45` calls functions typed to return a promise.

## 6. Mutation table

7 rows. Each `old` occurs once in the final file. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SM | `for (const listener of [...listeners]) {` | `for (const listener of [...listeners]) listener(); for (const listener of [] as Array<() => void>) {` | N-1, N-2 |
| 2 | SM | `still told.', err);` | `still told.', err); throw err;` | N-1, N-2 |
| 3 | SM | `still told.', err);` | `still told.', err); break;` | N-1 |
| 4 | SM | `console.warn('[hearing] AD-1435: a listener of the speech mic label choice failed; it may have missed this change, and the other listeners are still told.', err);` | (none) | N-1 |
| 5 | SM | `[...listeners]` | `listeners` | N-2 |
| 6 | SM | `still told.', err);` | `still told.', err); listeners.delete(listener);` | N-2 |
| 7 | SM | `listeners.delete(listener);` | (none) | N-2 |

- **Row 1** is the base's loop: the guarded loop after it has nothing to call. **Row 2** warns and throws again. **Row 3** stops at the first failure.
- **Row 5** loops over the live set, so a listener that is added meanwhile is told at once. **Row 6** drops a listener that failed. **Row 7** is an unsubscribe that removes nothing.

The campaign runs once, on the reviewed tree. Its baseline is TA (10 runs), and every row runs TA. Record the base tree and the sha256 of SM and TA.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SM or TA since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of SM and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run B, and the whole suite's base after batch 9.

| Run | Files |
|---|---|
| A (1) | TA |
| B (10) | `BridgeEnvironment.micLabel.ad1435`, `BridgeEnvironment.mic.bf1022`, `BridgeEnvironmentFeed.ad1202`, `ui/src/__tests__/BridgeEnvironment.test.tsx`, `HearingStatus.test.tsx`, `HearingStatus.placement.bf1133`, `HearingStatus.edges.ad1308s3c`, `HearingStatus.inset.ad1308s2b`, `CompactApp.hearing`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. The new cases mount nothing, so no file is expected to rise, TA included. A rise goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-3 on the base; Run A | 10 run, 2 fail and 8 pass, each fail at the assertion of section 4 |
| M2 | SM-1; Runs A and B | A 10 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 7 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- What the switch hides, the default, the storage key and its two warnings.
- The order: the value, the stored choice, then the listeners.
- HS, BE, `speechMicDevice.ts` and the eight other loops.
- The vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F349 on #2034.

**New row for #2034,** after a duplicate search of the issue's body and comments (`unguarded`, `listener`, the file names below). It is pre-existing and by reading.

1. **Eight more loops call listeners without a guard** (P4, injected-only; size: small). A row for the record: no supported path was found in which a listener throws.
   - Only React subscriptions listen: `ui/src/audio/callSpeaker.ts:53`, `ui/src/components/bridge/bridgeWrites.ts:166`, `ui/src/components/ui/indicatorInset.ts:40`, `ui/src/hooks/useConsultedTrace.ts:132` (it loops over the live set) and `ui/src/store/workItemReconciliation.ts:479`. In `callSpeaker.ts:78` and `:86-87` a throw would also skip the request that puts the tab back in line for the call.
   - One kind of listener: `ui/src/components/chats/createdThreads.ts:10` (a state setter of `ChatsPanel.tsx:245`) and `ui/src/store/callLiveChannel.ts:66` (`applyCallLiveNotice`).
   - The callbacks only resolve a promise: `ui/src/audio/voice.ts:493`. No guard is needed there.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Every listener that was subscribed when the choice was made is called once, also after one before it threw.
2. The setter does not throw because of a listener, and each failure leaves one warning that carries the error.
3. The value and the storage are written before the first listener runs, as on the base.
4. A listener that threw stays subscribed until it is removed.
5. Both new cases fail on the base at the assertion of section 4 and leave no subscription, also when they fail.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1193, claimed on #2173 (`8253697093`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1193 -- a listener that throws does not keep the others from hearing of the speech mic label choice (<date>, #2034 F349)
- **The rule.** `setShowSpeechMicLabel` calls each listener in its own `try`. One that throws leaves a warning with its error and stays subscribed, and the others are still told. AD-1435 had recorded this guard, not built it.
- **A warning, not silence.** The loop runs once per press of the switch, and a reader that shows an old state should leave a trace. The value and the stored choice are written before the loop, as before.
- **Reach.** Injected-only: the only listeners are React's two subscriptions, and no supported path was found in which one throws.
- **What it does not cover.** The listener that throws may have missed the change; only the warning says so. A browser that refuses storage still keeps the choice only until the page is reloaded. Eight other loops of the page stay without a guard.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1193 (<date>), #2034 -- a listener that throws does not keep the others from hearing of the speech mic label choice.**`
  - It keeps the last two bullets of the DECISIONS entry whole. Remaining: the row of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: every reader hears of the speech mic label choice, also when one fails`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1193: a listener that throws does not stop the speech mic label choice (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1193 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - The switch "Show speech mic status" tells the parts of the page that show it. If one of them failed, the later ones did not hear of the choice.
  - Now each is told on its own, and a failure leaves a warning in the browser's console.
  - No part of the page is known to fail there, so nothing looks different. The part that fails may still show the old state.
  - No request changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,750** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,748 passed, add 2 passed and no file to it.

**The Captain:** no live check. No supported path of the page was found in which a listener throws (by reading; not measured in a browser).

## 13. Acceptance criteria

1. N-1 and N-2 behave as section 4 says, on the base and on the candidate.
2. All 7 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the guarded loop of `speechMicDevice.ts` (BF-1022) with the warning of `speechPlaying.ts` (BF-1148).

**External.** None searched: this is one guard that the page already uses.

**Blind spots that the row does not name**

- On the base the error also leaves the setter, into the switch's press.
- A listener can subscribe or be removed while the others are told (N-2 shows the first).

## 15. Verified Against Codebase (2026-12-31, tree `5fa024aca`)

| Claim | Line |
|---|---|
| the value, the storage, the loop; the subscription | SM:22-32; SM:35-38 |
| the two readers and the switch | HS:29, 180; BE:18, 49, 265 |
| the switch passes the setter a boolean | `ui/src/components/ui/Toggle.tsx:18-19` |
| the silent and the warning loop | `ui/src/audio/speechMicDevice.ts:86-95`; `ui/src/audio/speechPlaying.ts:60-66` |
| the three tiers; what a log message says; the warning level | `docs/development/engineering-principles.md:16-22, 70, 77` |
| AD-1435 recorded the guard, not built | `DECISIONS.md:732` |
| the reset of TA, and its order in `afterEach` | TA:25-32, 60-67 |
| `afterReload` loads a second copy of the module; the cases keep the first | TA:50-53 |
| React's subscription catches a value read that throws; the re-render it schedules is outside that `try` | `react-dom` 19.2.4, `cjs/react-dom-client.development.js:8243-8263` |
| a describe's `afterEach` runs before the file's | `@vitest/runner`, `dist/chunk-artifact.js:2608-2638` |
| `strict`; ES2020; the tests are type-checked | `ui/tsconfig.json:3, 14, 21` |

### Absence Verified

- **No other importer, caller or subscriber.** `speechMicLabel`, `SpeechMicLabel`, the key's constant and its text over `ui` without `dist`: SM, HS, BE and TA only. The one production call of the setter is BE:265.
- **SM starts no timer and waits for nothing.** `setTimeout`, `setInterval`, `requestAnimationFrame`, `queueMicrotask`, `Promise` and `await` over SM: 0.
- **No test pins SM by name as text.** `?raw` imports and `import.meta.glob` over the test folders of `ui/src`: only the glob of `singleEntry.guard.ad1308.test.ts:9` reaches it. It looks for three navigation names, and this change adds none.
- **No browser spec reads the choice.** `Show speech mic status`, `speech-mic` and the key over `ui/e2e`: one hit, the switch's name in a list (`ad1202-bridge-stations.spec.ts:404`).
- **The number is free.** `BF-1193`, `bf1193` and `bf-1193` over this tree: 0. `git log --all --grep=BF-1193`: 0.
- **The tracker anchors occur once.** `^## Era V` followed by a space in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The React and Vitest lines were read in the main checkout's installed packages, because this tree has none. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f207` on the branch `fix/bf-1193-a-listener-that-throws-does-not-keep-the-others-from-hearing-of-the-speech-mic-label-choice-20261231`, cut from `origin/main` `d18492278a50` (the merge of the main lane's pull request #2357, merged on 2026-12-31 at 15:51:46Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`), and merged, with the other items of batch 10 (BF-1193, BF-1194 and BF-1195), into the batch branch `fix/bf-1193-bf-1194-bf-1195-the-hxi-batch-10-20261231`, cut from `origin/main` `4c1af4ebbda4d418c475a8ada103c2c70ff9e4a9` (the merge of batch 9's pull request #2360, merged 2026-12-31 at 19:30:49Z; its `ui` tree is `144746219251bb40846f191eca704db3da3194d1`) by three merge commits (`a89c83bce` for BF-1193, `141749baf` for BF-1194 and `b281345ed` for BF-1195; the batch's `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, which differs from `144746219251` only by the 8 `ui/` paths of the three items; no merge conflict arose), and then the gated head `e5c511c4e8b916926fbbc06e7ca55d382f36ea54` of the main lane's pull request #2361 (the must-know list, a reply's named source and ages in the review prompt: 37 paths, none of them under `ui/`; opened 2026-12-31 at 21:06:49Z and still open when this merge was made) by a fourth merge commit, `901af5a70` (made at 21:07Z, after the documents were committed), so that this branch's own broad gate runs on a head that already holds that move; the two trackers (`PROGRESS.md` and `DECISIONS.md`) and the ledger pair conflicted at the top, where both lanes add their entries, and were merged with the main lane's entries first (a script proved that each tracker is exactly the union of the two sides, and the ledger pair was regenerated by `scripts/gen_ad_ledger.py`, which reads current); no other path conflicted, and the batch's `ui` tree stays `ccd6c480ce87`. One change for #2034 (F349): **BF-1193**: a listener that throws does not keep the others from hearing of the speech mic label choice. UI and documents only; no new AD number. The number BF-1193 was claimed on #2173 (`8253697093`, which names the range BF-1190 to BF-1195), and the main lane confirmed the range (`8254208895` at 12:39Z and `8256798610` at 14:32Z); the orchestrator enumerated the BF numbers on 2026-12-31 at 16:30Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b10-bf1193.txt` in the lane's files): BF-1193 stood in no git subject and in no prompt file (the highest in each is BF-1192), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927), and no note of #2173 names it except through that range; the notes of #2173 name BF-1187 to BF-1189 and BF-1196 and higher as the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1193-a-listener-that-throws-does-not-keep-the-others-from-hearing-of-the-speech-mic-label-choice.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice by the orchestrator: revision 1 after contract review round 1 (two P4 text findings, all verified and adopted: the sentences that said that no path of the page reaches the failure and that the warning cannot flood the console were stronger than the reading that backs them, and the enumeration of section 5 counted a loop that only reads an option of each subscriber among the loops that call listeners) and revision 2 after round 2, a review of the delta (one P4 text finding, adopted: the new sentence on how many warnings a press leaves said that they come no faster than the presses, which does not hold when several listeners fail). The contract was committed before the code, as `6cd6f9eed` (revision 2) at 16:30:58Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1193: a listener of the speech mic label choice that throws does not keep the others from hearing of it.** `setShowSpeechMicLabel` (`speechMicLabel.ts`, SM) wrote the value and the stored choice and then called its listeners in a bare loop over a copy of the set (SM:31 on the base): a listener that threw kept the later ones from hearing of the choice, and the error left through the setter to the switch that called it (`BridgeEnvironment.tsx:265`). Now each listener is called in its own `try`: one that throws leaves a `console.warn` with the prefix `[hearing] AD-1435` (so one search finds every warning of this module) and its error, the others are still told, the one that threw keeps its subscription and is asked again at the next choice, and the value and the stored choice are still written before the loop. The change warns and does not stay silent: the principles allow a swallow only when it is rare and justified, and the module's two other `catch` blocks warn. Reach: injected-only: the only listeners are React's two `useSyncExternalStore` subscriptions (`HearingStatus.tsx` and `BridgeEnvironment.tsx`), and no supported path was found in which one throws. Limits, as the contract states them: the listener that throws may have missed the change, and only the warning says so; a browser that refuses storage still keeps the choice only until the page is reloaded, with its own warning, as before; each press of the switch runs the loop once and leaves one warning for each listener that fails, with no limit by page; eight other loops of the page call listeners without a guard (a row of its own); and only jsdom was measured, no browser.
- **The files.** Production (1): `ui/src/components/perception/speechMicLabel.ts` (38 to 45 lines, +8 and -1; SM-1). Tests: 1 existing file changed, `ui/src/components/perception/__tests__/HearingStatus.micLabel.ad1435.test.tsx` (TA, 154 to 208 lines, +56 and -2; TA-1 to TA-3): 2 new runs (N-1 and N-2) in a new describe at the end of the file, 10 runs in the file; no existing case changes and none is retired. Two paths in all, 64 insertions and 3 deletions (the commit `ca4ccb7cd` at 19:20:11Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 to TA-3, then SM-1, checked by hash (16 tool calls, 4 of them edits). The orchestrator compared the hashes itself, on the work tree and again on the commit: `speechMicLabel.ts` `8BC0FE2F2E8A4371A0ACA55C55888E60430826FDEBD0E79A839CBB141F195949` (the base's is `B8909A5B242EE76F01F356570BFD06F0DCE4F5B1A0C97C432467DC6BECD4DB33`) and TA `FD004EBF893B1CDC5EFF9E5580C0D3367C73E2EC83382B3FB01E5314BB14DD84` (the base's is `B7A83A68DB063C62762D68423E2B6BEB50A15C885A23AF00A1978E4F76E0E790`). The block checker read revision 2 CLEAN (1 production block, 3 test blocks, 1 tracker block, 0 new files, 5 SEARCH/REPLACE pairs, 7 mutation rows).
- **Not changed,** as the contract's section 8 lists: what the switch hides, its default, the storage key and its two warnings; the order of the value, the stored choice and then the listeners; `HearingStatus.tsx`, `BridgeEnvironment.tsx`, `speechMicDevice.ts` and the eight other loops; and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (10 runs, 2 of them new); **B** = ten neighbouring files that render the module's subscribers or read the module (`BridgeEnvironment.micLabel.ad1435` 2 runs, `BridgeEnvironment.mic.bf1022` 6, `BridgeEnvironmentFeed.ad1202` 9, `BridgeEnvironment` 6, `HearingStatus` 74, `HearingStatus.placement.bf1133` 2, `HearingStatus.edges.ad1308s3c` 4, `HearingStatus.inset.ad1308s2b` 4, `CompactApp.hearing` 8 and `singleEntry.guard.ad1308` 4), run in one group. **The base** is the tree of `6bd4c238e` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree `10c045679675` equals that of `origin/main` `d18492278a50`; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1193` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b10` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (19:11:01Z) | exit 0 (29.3 s, peak 1,438 MB) |
| The red table (TA over the base's code, 19:11:44Z) | **A: 10 run, 2 failed and 8 passed**, exit 1 (5.0 s, peak 332 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names (`expected [Function] to not throw an error but 'Error: a failing listener' was thrown`: N-1 and N-2 at the setter's `not.toThrow()`); the 8 runs that pass on the base are the file's 8 earlier runs |
| Green on the candidate (19:12:03Z) | **A 10 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (4.0 s, peak 351 MB) |
| B on the base (19:12:23Z) | **119 passed** (10 files; 38.6 s, peak 476 MB), 7 `stderr |` headers, 7 `not wrapped in act` lines in 2 files (5 in `BridgeEnvironment` and 2 in `BridgeEnvironmentFeed.ad1202`) |
| B on the candidate (19:13:12Z) | **119 passed** (10 files; 37.2 s, peak 456 MB), each file's passed, failed and skipped counts equal to the base's, the same 7 headers and the same 7 act lines in the same 2 files |

### Campaign of record

The mutation campaign is the 7 rows of the contract's section 6 over a baseline of 10 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f207`, at the contract's commit `6cd6f9eed` with the candidate's two files staged, which the commit `ca4ccb7cd` holds exactly; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of `speechMicLabel.ts` that the cases its cell names are to kill. **It ran once, as 8 runs (the baseline and 7 rows) from 19:14:14Z to 19:15:21Z (the campaign's start and exit stamps in the chain's log): the baseline passed 10 of 10, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 344 to 356 MB, 3.8 to 4.0 s each).** The record is `campaign-bf1193.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base's loop with a guarded loop after it that has nothing to call, and rows 2 to 4 (a warning that throws again, a loop that stops at the first failure, and no warning) fail both new runs: row 2 at the setter's `not.toThrow()` in both, row 3 at the later listener's call in N-1 and at the call counts in N-2, and row 4 at the warning's contents in N-1 and at the warning's count in N-2; rows 5 to 7 fail only N-2: a loop over the live set tells a listener that is added meanwhile at once, a listener that failed is dropped, and an unsubscribe that removes nothing.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 10 runs | none (baseline) | none | 10 passed (10) | none |
| 1 | `ui/src/components/perception/speechMicLabel.ts` | N-1, N-2 | 2 failed, 8 passed (10) | **N-1**, **N-2** |
| 2 | `ui/src/components/perception/speechMicLabel.ts` | N-1, N-2 | 2 failed, 8 passed (10) | **N-1**, **N-2** |
| 3 | `ui/src/components/perception/speechMicLabel.ts` | N-1 | 2 failed, 8 passed (10) | **N-1**, N-2 |
| 4 | `ui/src/components/perception/speechMicLabel.ts` | N-1 | 2 failed, 8 passed (10) | **N-1**, N-2 |
| 5 | `ui/src/components/perception/speechMicLabel.ts` | N-2 | 1 failed, 9 passed (10) | **N-2** |
| 6 | `ui/src/components/perception/speechMicLabel.ts` | N-2 | 1 failed, 9 passed (10) | **N-2** |
| 7 | `ui/src/components/perception/speechMicLabel.ts` | N-2 | 1 failed, 9 passed (10) | **N-2** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1193-bf-1194-bf-1195-the-hxi-batch-10-20261231` at `b281345ed3ed4eda9014f5a7c02d69a23d9fd48f` (its `ui` subtree `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`; against `origin/main` `4c1af4ebbda4` (the merge of batch 9's pull request #2360), whose `ui` subtree is `144746219251bb40846f191eca704db3da3194d1`, eight `ui/` paths differ). The merge of the main lane's gated head into the batch branch (the fourth merge commit `901af5a70`, made after this run) holds no `ui/` path, so the batch's `ui` subtree is still `ccd6c480ce87`; that does not make this run a measurement of the merged tree: four test files of the suite (`BridgeFaults.test.tsx`, `ownedStepsApi.test.ts`, `ApprovalWave.test.tsx` and `IntentSurface.bf812.test.tsx`) start a Python process with the work tree's `src` on `PYTHONPATH`, and the merge brought in changes under `src/` (18 paths); the pull request's CI runs the whole UI suite on the merge ref. `npx tsc -b` there: exit 0 (29.4 s, peak 1,328 MB; the ledger `tsc-guarded.csv`, 19:51:08Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together with the type check (the host had 32 logical processors and no gate of either lane; the main lane's single-process Python test streams, which it had announced on the coordination issue, ran beside it), after the start note on the coordination issue (`8263949719`) and each after a read of that issue (shards at 19:50:36Z, 19:50:36Z and 19:50:36Z; the commit charges read at their starts: 60.7%, 60.7% and 60.6%): **628 files, 7,785 passed and 1 skipped** (shard 1: 210 files and 2,455 passed, 517.6 s, peak 1,399 MB; shard 2: 209 files and 2,802 passed, 550.3 s, peak 1,265 MB; shard 3: 209 files and 2,528 passed and 1 skipped, 500.7 s, peak 1,447 MB). The base is that `ui` subtree `144746219251`, on which the whole-suite run of the previous batch measured **628 files, 7,748 passed and 1 skipped**; this batch adds 37 runs and no file (BF-1193 2 runs, BF-1194 8 runs and BF-1195 27 runs, each in an existing file), and 628 files and 7,748 + 37 passed are the measured 628 and 7,785. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row, because no supported path of the page was found in which a listener throws, and nothing here depends on layout, focus or the network (the working path, from the real switch to the real corner line, has its unit cases in Run B). The change was tested in jsdom only.

### Review

- **Contract:** round 1 NOT READY (two P4 text findings, `Size findings` 0; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 text finding, `Size findings` 0; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 10,463 bytes), run on the staged diff (index tree `ba096e598d0fe837f753609b3fcb5594cc845d10`; no test, build, browser or server was started by it; 355 s): **READY with no finding, `Size findings` 0.** It derived the first failing assertion of each new run on the base from the base's code (the assertion that the red run then showed), checked the order of Vitest 4.1.12's hooks in the installed runner (`chunk-artifact.js:2608-2638` and `:2966-2978`), the restore of the spies (`@vitest/spy/dist/index.js:467-471`) and React's subscription contract (`@types/react/index.d.ts:1924-1927`), re-ran the enumeration of section 5 (37 lines in 20 files), found that the module is reached only by SM, `HearingStatus.tsx`, `BridgeEnvironment.tsx` and TA, and counted 0 timers in SM.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the one row of the contract's section 9: eight more loops call listeners without a guard (P4, injected-only: only React subscriptions and one kind of listener listen, and no supported path was found in which a listener throws; in `callSpeaker.ts` a throw would also skip the request that puts the tab back in line for the call). Row F349 is repaired by this change. #2034 stays open.
