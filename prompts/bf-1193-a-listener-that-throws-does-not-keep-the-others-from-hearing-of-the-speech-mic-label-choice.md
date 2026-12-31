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
