# BF-1098 -- the Lessons tab refuses an action answer about another lesson and shows a deletion outcome it does not know as the vessel gave it; two hearing-store cases discriminate; UH-F4 decided (#1990 UH-F20, UH-F21, UH-F3, UH-F16, UH-F4)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Status:** ready to build on `origin/main` after BF-1097's merge (#2218). The blocks are written against the six files' blobs listed in §15, at tree `019b17c081d25a267c790e4a0302c0a6a96c5901` (BF-1097 merged with `origin/main` `6acc42523`). If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code. #1990's rows UH-F18 to UH-F21 are filed first (the orchestrator, after BF-1097's merge); if #1990 numbers them otherwise, rename the row ids and the case ids F20-L1 and F21-R1 mechanically.
**Estimated tests:** §4.
**Save as:** `prompts/bf-1098-lessons-answer-identity-and-store-cases.md`

## 0. Scope

**In scope (UI only):**
- the identity check on a lesson action's answer (UH-F20);
- the deletion outcome's text lookup (UH-F21);
- two hearing-store cases (UH-F3, UH-F16; test only);
- the UH-F4 decision (§2.4; tracking only).

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`;
- `useHearingStore.ts`, `hearingLink.ts`, `speechMicGuard.ts`, `useLessonsStore.ts`, `LessonLive.tsx`, `LessonStart.tsx`, `docs/architecture/hearing.md`;
- the other rows of #1990 and §9's deferrals.

## 1. Problem (anchors in tree `019b17c08`)

1. **UH-F20.** `lessonAction` (`lessonsApi.ts:394-397`) accepts any body that passes `isLessonSnapshot` (`:372`). `LessonLive`'s `act` (`LessonLive.tsx:96-100`) then gives it to `applySnapshot`, which replaces the shown lesson with it (`useLessonsStore.ts:174`), even when the snapshot names another lesson.
2. **UH-F21.** The deletion results read `OUTCOME_TEXT[outcome] ?? outcome` (`LessonRecordings.tsx:281`) from a plain object (`:118-123`). `isDeleteAnswer` accepts any string outcome (`lessonsApi.ts:318-320`). An outcome named like an `Object.prototype` member shows that member's text instead of the outcome.
3. **UH-F3.** The case `an_event_for_an_agent_the_read_does_not_list_survives_that_read` (`useHearingStore.test.ts:469-480`) asserts only the state after the re-read, so the retention of an entry the read did not list (`useHearingStore.ts:158-166`) is not asserted.
4. **UH-F16.** The no-profile notice's rule (`useHearingStore.ts:133`) is exercised with `problem` `profile_missing` and `null` only (`useHearingStore.test.ts:772-774`). The validator accepts any string (`hearingApi.ts:98`).
5. **UH-F4.** #1990 asks whether a failed hearing read stops an armed speech path.

## 2. Solution (where another section restates a rule, this section governs)

1. **The identity rule (UH-F20).** An action's answer is understood only when it passes `isLessonSnapshot` and its `lesson_id` equals the id `lessonAction` was given (before encoding). Otherwise `postRoute` returns `{kind:'error', status}` with the response's status (`lessonsApi.ts:362-365`). `LessonLive` shows "The vessel's answer was not understood." (`LessonLive.tsx:40`, `:102`) and does not call `applySnapshot` (F20-L1).
2. **The own-entry rule (UH-F21).** A deletion outcome's text comes from `OUTCOME_TEXT`'s own entries only (`Object.prototype.hasOwnProperty.call`, the idiom of `LessonLive.tsx:28`); any other outcome is shown as the vessel gave it (F21-R1).
3. **The two store cases.** F3-S1 holds the re-read and asserts the entry the event wrote between the two reads. F16-S1 asserts that a read saying muted with a `problem` other than `profile_missing` clears the no-profile notice.
4. **UH-F4: a failed read is no news.** An armed speech path stays armed until a read the store accepts refuses it, as `hearingLink.ts:28-33` and `docs/architecture/hearing.md:148` state, and as `recheck_ignores_a_failed_load` (`speechMicGuard.test.ts:428`) pins. Where the AD-1378 prompt's section 6e reads otherwise, this entry governs.

**Rejected:**
- The identity check in `applySnapshot`: the start path's answer has no requested lesson id.
- The identity check in `LessonLive`'s `act`: `lessonAction` would still report `ok`.
- `Object.hasOwn`: `ui/tsconfig.json:5` sets `lib` to ES2020.
- A `Map` for `OUTCOME_TEXT`: a larger change for one lookup.
- Stopping an armed speech path on a failed read: a momentary failure would stop the Captain's speech with no read showing a changed input.

## 3. The change

### 3.1 `ui/src/components/profile/lessons/lessonsApi.ts`

**LA-E1** (`:372-373`)

SEARCH:
```ts
const acceptSnapshot = (body: unknown): LessonSnapshot | null => (isLessonSnapshot(body) ? body : null);
const q = (value: string): string => encodeURIComponent(value);
```
REPLACE:
```ts
/** BF-1098 (#1990 UH-F20): an action's answer is understood only when it is a snapshot of the lesson acted on. */
const acceptSnapshotOf = (lessonId: string) => (body: unknown): LessonSnapshot | null =>
  (isLessonSnapshot(body) && body.lesson_id === lessonId ? body : null);
const q = (value: string): string => encodeURIComponent(value);
```

**LA-E2** (`:394-397`)

SEARCH:
```ts
/** POST /api/lessons/{lesson_id}/(next-round|skip-retention|end), no body; answers the new snapshot. */
export function lessonAction(lessonId: string, action: LessonAction): Promise<PostResult<LessonSnapshot>> {
  return postRoute(`/api/lessons/${q(lessonId)}/${action}`, undefined, acceptSnapshot);
}
```
REPLACE:
```ts
/** POST /api/lessons/{lesson_id}/(next-round|skip-retention|end), no body; answers the new snapshot. An answer whose
 *  snapshot names another lesson is not understood. */
export function lessonAction(lessonId: string, action: LessonAction): Promise<PostResult<LessonSnapshot>> {
  return postRoute(`/api/lessons/${q(lessonId)}/${action}`, undefined, acceptSnapshotOf(lessonId));
}
```

### 3.2 `ui/src/components/profile/lessons/LessonRecordings.tsx`

**LR-E1** (`:118-123`)

SEARCH:
```ts
const OUTCOME_TEXT: Record<string, string> = {
  removed: 'removed',
  already_removed: 'already removed',
  pending_unlink: 'removed; the file is deleted at the next check',
  not_found: 'not found',
};
```
REPLACE:
```ts
const OUTCOME_TEXT: Record<string, string> = {
  removed: 'removed',
  already_removed: 'already removed',
  pending_unlink: 'removed; the file is deleted at the next check',
  not_found: 'not found',
};

/** The text for one deletion outcome; an outcome this build does not know is shown as the vessel gave it.
 *  BF-1098 (#1990 UH-F21): only OUTCOME_TEXT's own entries count, so an outcome named like an Object.prototype member is unknown too. */
function deleteOutcomeText(outcome: string): string {
  return Object.prototype.hasOwnProperty.call(OUTCOME_TEXT, outcome) ? OUTCOME_TEXT[outcome] : outcome;
}
```

**LR-E2** (`:279-282`)

SEARCH:
```ts
    };
    setFailure(null);
    setOutcomes(Object.entries(result.value.results).map(([id, outcome]) => `${labelOf(id)}: ${OUTCOME_TEXT[outcome] ?? outcome}`));
    setSelected(new Set());
```
REPLACE:
```ts
    };
    setFailure(null);
    setOutcomes(Object.entries(result.value.results).map(([id, outcome]) => `${labelOf(id)}: ${deleteOutcomeText(outcome)}`));
    setSelected(new Set());
```

## 4. Tests

**TL** = `ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx` (a BF-1097 file, final at the base); **TR** = `ui/src/components/profile/__tests__/LessonRecordings.test.tsx`; **TS** = `ui/src/store/__tests__/useHearingStore.test.ts` (a BF-1097 file, final at the base).

**TL-E1** (TL `:27-30`)

SEARCH:
```ts
import { ProfileLessonsTab } from '../ProfileLessonsTab';
import { localDate } from '../lessons/lessonFormat';

vi.mock('../ProfileChatTab', () => ({ ProfileChatTab: () => <div data-testid="profile-chat-tab" /> }));
```
REPLACE:
```ts
import { ProfileLessonsTab } from '../ProfileLessonsTab';
import { localDate } from '../lessons/lessonFormat';
import { isLessonSnapshot } from '../lessons/lessonsApi';

vi.mock('../ProfileChatTab', () => ({ ProfileChatTab: () => <div data-testid="profile-chat-tab" /> }));
```

**TL-E2** (TL `:787-795`)

SEARCH:
```ts
  ])('action_refusal_text: %s', async (_name, status, body, text) => {
    const user = await openTab({
      routes: { [STATUS]: { body: lf.lessonsStatusOpen }, 'POST /api/lessons/lesson-0004/next-round': { status, body } },
    });
    await user.click(await screen.findByRole('button', { name: 'Next round' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(text);
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
  });
```
REPLACE:
```ts
  ])('action_refusal_text: %s', async (_name, status, body, text) => {
    const user = await openTab({
      routes: { [STATUS]: { body: lf.lessonsStatusOpen }, 'POST /api/lessons/lesson-0004/next-round': { status, body } },
    });
    await user.click(await screen.findByRole('button', { name: 'Next round' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(text);
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
  });

  it('F20-L1 an action answer about another lesson is not understood and the shown lesson stays as it was', async () => {
    // F20-L1: the answer is a well-formed snapshot of lesson-0099; the Captain acted on lesson-0004.
    const answer = { ...clone(lf.lessonsStatusOpen.lesson), lesson_id: 'lesson-0099', state: 'awaiting_phrase', round: 2 };
    expect(isLessonSnapshot(answer)).toBe(true);
    const user = await openTab({
      routes: { [STATUS]: { body: lf.lessonsStatusOpen }, 'POST /api/lessons/lesson-0004/next-round': { body: answer } },
    });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe("The vessel's answer was not understood.");
    expect(routes!.callsTo('POST /api/lessons/lesson-0004/next-round')).toHaveLength(1);
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^1$/);
  });
```

**TR-E1** (TR `:357-366`)

SEARCH:
```ts
  it('after_a_deletion_the_focus_goes_to_the_results', async () => {
    routes = installRoutes({ [DELETE]: { body: lf.lessonsDelete200 } });
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));
    const results = await screen.findByTestId('delete-results');
    await waitFor(() => expect(results).toHaveFocus());
  });
```
REPLACE:
```ts
  it('after_a_deletion_the_focus_goes_to_the_results', async () => {
    routes = installRoutes({ [DELETE]: { body: lf.lessonsDelete200 } });
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));
    const results = await screen.findByTestId('delete-results');
    await waitFor(() => expect(results).toHaveFocus());
  });

  it.each(['constructor', 'toString', '__proto__', 'hasOwnProperty'])('F21-R1 an outcome named like an Object.prototype member is shown as the vessel gave it: %s', async (outcome) => {
    // F21-R1: every plain object inherits a member of this name; the vessel's answer gives it as the outcome.
    expect(outcome in {}).toBe(true);
    routes = installRoutes({ [DELETE]: { body: { results: { 'rec-0003-a': outcome } } } });
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));
    const results = await screen.findByTestId('delete-results');
    expect(within(results).getAllByRole('listitem').map((item) => item.textContent)).toEqual([`The Captain's violin, round 1: ${outcome}`]);
  });
```

**TS-E1** (TS `:469-480`; F3-S1 rewrites this case in place)

SEARCH:
```ts
  it('an_event_for_an_agent_the_read_does_not_list_survives_that_read', async () => {
    const held = deferred<RouteSpec>();
    routes = installRoutes({ [STATE]: () => held.promise });
    const loading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(1));
    applyHearingEvent('hearing_mute_changed', { ...clone(fixtures.eventHearingMuteChanged), agent_id: 'science-1' });
    routes.route(STATE, { body: fixtures.hearingState });
    held.resolve({ body: fixtures.hearingState });
    await loading;
    expect(store().agents['science-1']).toBeUndefined();
    expect(agent().callsign).toBe('Ezri');
  });
```
REPLACE:
```ts
  it('F3-S1 an_event_for_an_agent_the_read_does_not_list_survives_that_read', async () => {
    // F3-S1: the read lists counselor-0 only; the event names science-1 after that read was issued.
    expect(fixtures.hearingState.agents.map((entry) => entry.agent_id)).toEqual([ID]);
    const held = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({ [STATE]: () => { calls += 1; return calls === 1 ? held.promise : reread.promise; } });
    const loading = store().load();
    await vi.waitFor(() => expect(calls).toBe(1));
    applyHearingEvent('hearing_mute_changed', { ...clone(fixtures.eventHearingMuteChanged), agent_id: 'science-1' });
    held.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(calls).toBe(2));
    expect(store().agents['science-1']?.muted).toBe(true);
    expect(agent().callsign).toBe('Ezri');
    reread.resolve({ body: fixtures.hearingState });
    await loading;
    expect(store().agents['science-1']).toBeUndefined();
    expect(agent().callsign).toBe('Ezri');
  });
```

**TS-E2** (TS `:782-789`)

SEARCH:
```ts
  ])('a_notice_the_new_state_disproves_is_cleared (%s)', async (_name, text, entry, cleared) => {
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], entry);
    routes!.route(STATE, { body: state });
    useHearingStore.setState({ notice: { [ID]: text } });
    await store().load();
    expect(store().notice[ID] ?? null).toBe(cleared ? null : text);
  });
```
REPLACE:
```ts
  ])('a_notice_the_new_state_disproves_is_cleared (%s)', async (_name, text, entry, cleared) => {
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], entry);
    routes!.route(STATE, { body: state });
    useHearingStore.setState({ notice: { [ID]: text } });
    await store().load();
    expect(store().notice[ID] ?? null).toBe(cleared ? null : text);
  });

  it('F16-S1 a read that is still muted with another problem than a missing profile clears the no-profile notice', async () => {
    // F16-S1: the read says muted, with a problem string the store does not name.
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], { muted: true, problem: 'device_unplugged' });
    routes!.route(STATE, { body: state });
    useHearingStore.setState({ notice: { [ID]: UNMUTE_NO_PROFILE } });
    await store().load();
    expect(agent().muted).toBe(true);
    expect(agent().problem).toBe('device_unplugged');
    expect(store().notice[ID] ?? null).toBeNull();
  });
```

**Red and green on the base (M1 checks this table):**

| Case | File | Base | Why |
|---|---|---|---|
| F20-L1 | TL | red | `lessonAction` accepts any `isLessonSnapshot` body (`lessonsApi.ts:372`, `:396`), so `act` applies the answer (`LessonLive.tsx:98-99`) and no alert shows |
| F21-R1 ×4 | TR | red | for each name `OUTCOME_TEXT[outcome]` (`LessonRecordings.tsx:281`) is an inherited member, so the line does not end in the raw name |
| F3-S1 | TS | green | the base keeps the entry (`useHearingStore.ts:164`) |
| F16-S1 | TS | green | the base clears the notice (`useHearingStore.ts:133`) |

**Green guards (existing, unchanged):**
- TL: `buttons_usable_while_paused`; `skip_retention_is_offered_only_in_the_retention_check`; `action_refusal_text: %s`.
- TR: `delete_posts_confirmed_true`; `after_a_deletion_the_focus_goes_to_the_results`.
- TS: `a_notice_the_new_state_disproves_is_cleared (%s)`; `load_overtaken_by_event_keeps_event_state_and_rereads`.

**Counts:**
- **New test instances:** 6 = TL 1 (F20-L1) + TR 4 (F21-R1 ×4) + TS 1 (F16-S1). F3-S1 replaces one existing instance.
- **Red on the base:** 5 = TL 1 + TR 4.

## 5. Enumeration (for the reviewer)

- **`lessonAction`:** called at `LessonLive.tsx:96` (§15, Absence row 5); its answer reaches `applySnapshot` at `:99`.
- **`applySnapshot`'s other caller:** `LessonStart.tsx:72` (the start answer, unchanged; §9).
- **`deleteRecordings`:** called at `LessonRecordings.tsx:268` (§15, Absence row 5). The results render at `:360-364`.
- **Action routes in tests:** `Grep "POST /api/lessons/lesson-" ui/src` (tests). The 2xx bodies there are built from `lf.lessonsStatusOpen.lesson` or `lf.lessonsStart200`, whose `lesson_id` is `lesson-0004` (`lessons-status-open.json:13`, `lessons-start-200.json:2`).
- **Test files that reach the changed code:** `Grep "LessonRecordings|lessonsApi|ProfileLessonsTab|useLessonsStore|LessonLive|LessonStart|LessonProgress" ui/src --glob "**/*.test.{ts,tsx}" -l` lists them. They run in M3's whole UI suite and in CI's `ui-tests` job (`.github/workflows/ci.yml:230`, `:274`, `:278`).
- **Readers of the six files as text** (`Grep "import\.meta\.glob|\?raw['\"]|readFileSync" ui/src`; `Grep "lessonsApi|LessonRecordings|useHearingStore\.test|ProfileLessonsTab\.test"` in `scripts/`, `docs/` and `.github/`):
  - `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts:9-11` reads every non-test source through `import.meta.glob` and matches `openAgentProfile|openGroupChatThread|openWardRoom` (`:17-18`). The lines §3 writes hold none of the three.
  - `scripts/wave-close-precheck.ps1:178` reads each `*.test.tsx` under `ui/src` for `vi.mock(...)` blocks. §4 adds no `vi.mock`.
  - `docs/architecture/hearing.md:107` cites `load_overtaken_by_event_keeps_event_state_and_rereads`. §4 renames only the case F3-S1 rewrites; for its old title see §15's Absence row 6.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and the sha256 of each file the table mutates; this is the campaign of record.

**Files:** `api` = `lessonsApi.ts`; `rec` = `LessonRecordings.tsx`; `store` = `useHearingStore.ts` (not edited by this change).

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| L1 | api | `  (isLessonSnapshot(body) && body.lesson_id === lessonId ? body : null);` | `  (isLessonSnapshot(body) ? body : null);` | F20-L1 (TL) |
| R1 | rec | `  return Object.prototype.hasOwnProperty.call(OUTCOME_TEXT, outcome) ? OUTCOME_TEXT[outcome] : outcome;` | `  return OUTCOME_TEXT[outcome] ?? outcome;` | F21-R1 (TR) |
| S1 | store | `      next[agentId] = kept;` | (empty) | F3-S1 (TS) |
| S2 | store | `  if (notice === NOTICE_UNMUTE_NO_PROFILE) return !muted \|\| problem !== 'profile_missing';` | `  if (notice === NOTICE_UNMUTE_NO_PROFILE) return !muted \|\| problem === null;` | F16-S1 (TS) |

- Totals: 4 rows (1 api, 1 rec, 2 store).
- The `\|` in the table is markdown escaping; the text has a bare `|`.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run M1 (3 files):** TL, TR, TS.

**Run A (8 files):**
- `src/components/profile/__tests__/ProfileLessonsTab.test.tsx`
- `src/components/profile/__tests__/LessonRecordings.test.tsx`
- `src/store/__tests__/useHearingStore.test.ts`
- `src/store/__tests__/useLessonsStore.test.ts`
- `src/components/profile/__tests__/LessonProgress.test.tsx`
- `src/components/profile/__tests__/AgentProfilePanel.lessonsNav.ad1308.test.tsx`
- `src/__tests__/ad1378Labels.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

Leave `ConsultedEvidence.test.tsx` and `IntentSurface.bf812.test.tsx` out of both runs. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: apply §4's blocks in the order written (stage `tests`), then §3's (stage `final`), each SEARCH matched once at its step on the working-tree (CRLF) form; check each §6 `old` once in stage `final` | the base tree; the five edited files' sha256 per stage |
| M1 | Builder | TL-E1, TL-E2, TR-E1, TS-E1, TS-E2 | Apply them on the base; run Run M1. §4's table must hold; a departure from it is a hard stop. | each case's result; the three test files' sha256 against stage `tests` |
| M2 | Builder | LA-E1, LA-E2, LR-E1, LR-E2 | Run A: all green | the run's counts and warning lines against the base's; the two production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
- **Re-runs:** if a mutated file's sha256 changes after the campaign, rerun that file's rows. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- `isLessonSnapshot`, `postRoute`, `readStartAnswer`, `startLesson`; `useLessonsStore` and `LessonLive`, including which answers make the tab read the status again (`LessonLive.tsx:103-105`).
- `OUTCOME_TEXT`'s four texts and `isDeleteAnswer`.
- `useHearingStore.ts`, `hearingLink.ts`, the speech guard and `docs/architecture/hearing.md`.
- The server and every file under `src/`.

## 9. Follow-ups

**Settled here:** #1990 UH-F20, UH-F21, UH-F3, UH-F16 (repaired); UH-F4 (decided, §2.4).

**Considered, deferred (the orchestrator records them on #1990 as new rows after a duplicate search; §11 step 8; the PR lists them):**
- A start answer is applied (`LessonStart.tsx:68-72`) without comparing its `agent_id` with the agent started (`lessonsApi.ts:240-243`). Whether the snapshot's `agent_id` is the id the tab passes is not read on the server here.
- After an action answer that was not understood, the tab does not read the status again (`LessonLive.tsx:102-105` re-reads on `lesson_not_found` and `not_allowed_now` only). The shown lesson is the last one reported until an event or a later read.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1098 (#1990 UH-F20, UH-F21, UH-F3, UH-F16; UH-F4 decided), UI only.
> - `lessonAction` accepts a snapshot only when its `lesson_id` is the lesson acted on.
> - A deletion outcome's text comes only from the map's own entries.
> - Two hearing-store cases: one holds the re-read (F3-S1), one adds an unknown `problem` string (F16-S1).
>
> Contract: `prompts/bf-1098-lessons-answer-identity-and-store-cases.md`, section 2.
>
> **Verify these properties:**
> 1. A well-formed action answer naming another lesson gives the alert "The vessel's answer was not understood." and leaves the shown state and round unchanged; an answer for the lesson acted on is applied as before (F20-L1, existing cases).
> 2. An outcome named like an `Object.prototype` member is shown as given; the four known outcomes keep their texts (F21-R1, `delete_posts_confirmed_true`). The lookup type-checks under the ES2020 lib (`ui/tsconfig.json:5`).
> 3. F3-S1 asserts the entry the event wrote between the two reads, and F16-S1 asserts the notice is cleared by an unknown `problem` string; neither changes `useHearingStore.ts`.
> 4. Each new or rewritten case asserts its premise first, and its title starts with its case id.
> 5. The UH-F4 decision in §2.4 matches `hearingLink.ts:28-33` and `docs/architecture/hearing.md:148`.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1098 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, M2's counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1098 (<date>), #1990 -- the Lessons tab refuses an action answer about another lesson and shows an unknown deletion outcome as given; two hearing-store cases discriminate; UH-F4 decided.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees:** nothing on the ordinary path (§12);
   - "UH-F20, UH-F21, UH-F3 and UH-F16 of #1990 repaired; UH-F4 decided";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1098 -- the Lessons tab refuses an action answer about another lesson and shows an unknown deletion outcome as given; a failed hearing read is no news (<date>, #1990 UH-F20, UH-F21, UH-F3, UH-F16, UH-F4)
   - **The rules.** A lesson action's answer is understood only when its snapshot's `lesson_id` is the lesson acted on; otherwise the tab says "The vessel's answer was not understood." and does not apply it. A deletion outcome's text comes only from the tab's own map; any other outcome is shown as the vessel gave it. A failed hearing read is no news: an armed speech path stays armed until a read the store accepts refuses it.
   - **Why.** #1990: an answer for another lesson replaced the shown lesson; an outcome named like an `Object.prototype` member showed that member's text; UH-F4 asked whether a failed read should stop an armed speech path.
   - **Not covered.** A start answer's agent identity; a status read after an action answer that was not understood (recorded on #1990).
   - **Rejected.** The identity check in `applySnapshot` or in `LessonLive`; `Object.hasOwn` (the UI's lib is ES2020); stopping an armed speech path on a failed read.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. None applies to wire-shape validation, and none was examined (judged 2026-12-21).
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1098 -- " DECISIONS.md` prints 1.
8. **#1990, after the merge (the orchestrator owns GitHub; #1990 stays open).**
   - In the body's table, change the Status cell of UH-F3, UH-F16, UH-F20 and UH-F21 to `**repaired: BF-1098, #<n>** (merged <date>)`, and UH-F4's to `**decided: a failed read is no news** (BF-1098, #<n>; DECISIONS)`.
   - Append §9's deferrals as new rows, numbered after the table's highest row id, after a duplicate search, under its filing policy.

## 12. PR text rules and the live check

**Title:** `HXI lessons: refuse an action answer about another lesson, show unknown deletion outcomes as given, and tighten two hearing-store cases` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: the identity check is placed at the API's accept function, the outcome lookup uses own entries in the ES2020 call form, and UH-F4 is decided as "a failed read is no news" (section 2).
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: §9's deferrals, as recorded on #1990.
- `Refs #1990`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #1990`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**The live check: none: nothing a person can observe.** Each repaired path needs a value the vessel does not send:
- the lesson service refuses an id that is not the open lesson's (`src/probos/skills/violin/lesson.py:2736`) and answers the snapshot of the record it moved (`:1221-1228`);
- the vessel's removal outcomes are the four of `RemoveOutcome` (`src/probos/audio/recordings.py:86`), the four keys of `OUTCOME_TEXT`;
- F3-S1 and F16-S1 change tests only.

The ordinary paths are pinned by §4's green guards. Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the 2 production files, the 3 §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1098 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [MDN, `Object.hasOwn()`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/hasOwn): `Object.prototype.hasOwnProperty.call(obj, prop)` is the named workaround. **Adopted:** the call form, as BF-1097 did (`LessonLive.tsx:28`).
- External search was skipped: this is a bug fix in ProbOS-specific wire validation. `docs/research/reference-projects.md` (judged 2026-12-21): no row applies.
- Internal: BF-1097's identity rule for `postMute` and own-entry rule for `nextText`; the rule "an answer that fails is not understood" (`lessonsApi.ts:356-357`).
- Blind spots settled: the inherited name `__proto__` as an outcome (F21-R1); the retention asserted between reads, not after them (F3-S1). Deferred: §9.

## 15. Verified Against Codebase (2026-12-21 at tree `019b17c081d25a267c790e4a0302c0a6a96c5901`)

```
git diff --stat origin/main HEAD -- ui   (BF-1097's six files: speechMicGuard.test.ts, hearingApi.test.ts, hearingApi.ts, ProfileLessonsTab.test.tsx, LessonLive.tsx, useHearingStore.test.ts)
git diff --stat origin/main HEAD -- lessonsApi.ts LessonRecordings.tsx LessonRecordings.test.tsx   (nothing)
git ls-tree HEAD <files>
  ce9bca1d5832f3e2ca150a1a16fffe1e9afb6424 ui/src/components/profile/lessons/lessonsApi.ts
  ffb45154cadb118cfebc63747a7949f778e94ed2 ui/src/components/profile/lessons/LessonRecordings.tsx
  ee1a8a09757b94c30f470e89e9f78d607a86c618 ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
  a8760b311eb97733ed0a76b71300a97882a319dc ui/src/components/profile/__tests__/LessonRecordings.test.tsx
  0d1dc2c8a17667d36267ece0d1559c518d1e0b7c ui/src/store/__tests__/useHearingStore.test.ts
  54271f28126f7b2dfc49e842f760df4268c697b4 ui/src/store/useHearingStore.ts
lessonsApi.ts (Read): 210-216 isLessonSnapshot; 240-243 readStartAnswer; 318-320 isDeleteAnswer; 356-370 postRoute (362-365); 372 acceptSnapshot; 394-397 lessonAction; 447-451 deleteRecordings
LessonRecordings.tsx (Read): 118-123 OUTCOME_TEXT; 144-148 describe; 263-284 confirmDelete (268, 281); 360-364 results
LessonLive.tsx (Read): 28 the own-entry idiom; 39-45 actionFailureText (40); 92-106 act (96, 98-99, 102, 103-105)
useLessonsStore.ts (Read): 167-175 applySnapshot (174)
LessonStart.tsx (Grep): 68 startLesson; 72 applySnapshot
useHearingStore.ts (Read): 132-137 disprovedBy (133); 141-167 applyReady (158-166, 164)
hearingApi.ts (Grep): 98 isStringOrNull(value.problem)
hearingLink.ts (Read): 28-41 recheckSpeechMic
docs/architecture/hearing.md (Read): 144; 148
speechMicGuard.test.ts (Grep): 397 recheck_after_load_stops_voice_activity; 428 recheck_ignores_a_failed_load
ProfileLessonsTab.test.tsx (Read): 6-38 imports and mocks (22 lf, 27-28); 95-146 statusWith, openTab; 738-806; 857; 889-961
LessonRecordings.test.tsx (Read): 5-83 imports, helpers, hooks (17 DELETE, 61 deleteSelected); 252-277; 357-366
useHearingStore.test.ts (Read): 1-67 imports, ID, STATE, deferred, UNMUTE_NO_PROFILE (50); 292-327; 469-480; 483-491; 769-789; 791-810
fixtures/ad1378 (Grep, cat): lessons-status-open.json:13 lesson-0004, :19 awaiting_model, :20 round 1; lessons-start-200.json:2 lesson-0004; lessons-delete-200.json the four outcomes; lessons-recordings.json:12-16 rec-0003-a; hearing-state.json:4 counselor-0 only; event-hearing-mute-changed.json:2-3 muted true
ui/tsconfig.json (grep): 5 lib ES2020; 15 noUnusedLocals false
src/probos/skills/violin/lesson.py (Grep): 1221-1228 _answered; 2735-2747 end, next_round, skip_retention
src/probos/routers/lessons.py (Grep): 355-373 the three action routes
src/probos/audio/recordings.py (Grep): 86 RemoveOutcome
.github/workflows/ci.yml (grep): 230 ui-tests; 274 npm run test; 278 npm run build
scripts/wave-close-precheck.ps1 (grep): 178 the *.test.tsx reader
singleEntry.guard.ad1308.test.ts (grep): 9-11 import.meta.glob; 17-18 the patterns; 23-24 comment blanking
grep -c -F for each SEARCH's first line and each §6 store old   (each 1)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   (2026-12-21)
  CEILING: AD-1433; NEXT: AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-1(09[5-9]|1[0-9][0-9])"; gh issue list --state all (BF-1096..BF-1101 in:title); prompts/bf-109*.md; roadmap   (2026-12-21)
  highest BF-1097 (this tree); BF-1096 is #2214
```

### Absence Verified (2026-12-21, tree `019b17c08`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | None of the new names exists yet | `Grep "BF-1098\|F20-L1\|F21-R1\|F3-S1\|F16-S1\|UH-F20\|UH-F21" ui --count` | 0 occurrences | yes |
| 2 | The two new identifiers are unused | `Grep "deleteOutcomeText\|acceptSnapshotOf" ui/src --count` | 0 occurrences | yes |
| 3 | No `?raw` import or line citation names the changed production files | `Grep "(lessonsApi\|LessonRecordings)(\.tsx?)?\?raw\|lessonsApi\.ts:\d\|LessonRecordings\.tsx:\d" ui/src` | nothing | yes |
| 4 | No test mocks `lessonsApi`, `LessonRecordings` or `useHearingStore` | `Grep "vi\.mock\([^)]*(lessonsApi\|LessonRecordings\|useHearingStore)" ui/src` | nothing | yes |
| 5 | `lessonAction`'s only production caller is `LessonLive` | `Grep "lessonAction\(\|deleteRecordings\(\|isLessonSnapshot\(" ui/src` | `LessonLive.tsx:96`; `LessonRecordings.tsx:268`; the rest inside `lessonsApi.ts` | yes |
| 6 | The title F3-S1 replaces is cited nowhere outside `ui/src` | `git grep -n -F "an_event_for_an_agent_the_read_does_not_list" -- .` (at `9371fb211`) | `ui/src/store/__tests__/useHearingStore.test.ts:469` | yes |

## Build notes

Written at M3 on 2026-12-21 from the tree at `5a667ebf0` (branch `fix/bf-1098-lessons-answer-identity-and-store-cases-20261221`), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's; the figures below are measurements, each labelled with its command and tree. The contract is the Architect's ranking and draft of 2026-12-21 (after BF-1097's merge). Before the build the orchestrator found prose defects in the draft (a count that Run A's files contradict, a line list that read as a Grep's whole result, an Absence row whose cells disagreed, two "gives only" censuses, a sentence that pointed at a search that does not search titles, and a Self-audit section of claims about the text), and the Architect corrected it with seven deletion and pointer pairs, applied before the contract was saved. Review round 1 found one finding, in a test's failure-path cleanup, which the Architect ruled to record and not to repair, so nothing was changed after the build.

### What was built

- `3f93d7d06` BF-1098: the build prompt (the Lessons tab refuses an action answer about another lesson and shows an unknown deletion outcome as given; two hearing-store cases discriminate; UH-F4 decided)
- `bbb3faebc` BF-1098, M1: the three test files (red first on the base)
- `cef8636d1` BF-1098, M2: a lesson action's answer must be the lesson acted on, and a deletion outcome's text comes from the map's own entries (candidate c1, reviewed in round 1)
- `5a667ebf0` Merge origin/main into the branch (the main lane's #2219, BF-1092: four files under `src/`, two test files, its prompt and its trackers; nothing under `ui/`)

The base of this change is `9371fb211` (the merge of #2218 into `origin/main`). `git diff --numstat 9371fb211 cef8636d1 -- ui` (66 insertions, 8 deletions; the `ui` tree is `b82ad7f0c4d8a30bab0a981db6a89412b1a66ce4` at c1 and after the merge of `origin/main`):

```
13	0	ui/src/components/profile/__tests__/LessonRecordings.test.tsx
17	0	ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
7	1	ui/src/components/profile/lessons/LessonRecordings.tsx
6	3	ui/src/components/profile/lessons/lessonsApi.ts
23	4	ui/src/store/__tests__/useHearingStore.test.ts
```

The five files are the contract's 9 blocks (LA-E1 and LA-E2 in `lessonsApi.ts`; LR-E1 and LR-E2 in `LessonRecordings.tsx`; TL-E1 and TL-E2 in `ProfileLessonsTab.test.tsx`; TR-E1 in `LessonRecordings.test.tsx`; TS-E1 and TS-E2 in `useHearingStore.test.ts`). The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied the blocks to the base's files in memory (each SEARCH once at its step; each `old` line of section 6 once, the two rows on `useHearingStore.ts` included: no block edits that file) and emitted the expected files, for the draft and again for the contract as saved after the corrections; the two emitted sets have identical sha256 lists. The sha256 of each file (working-tree line endings), which the files in the tree equal after each commit, with the git blob id at c1:

| File | Base (`9371fb211`) | After M1 (stage `tests`) | After M2 (stage `final`; blob at c1) |
|---|---|---|---|
| `LessonRecordings.test.tsx` | `EECB0670B7C070B4A634AD94AEC7E565A20886397CFBCBC0AD98605973247F96` | `38FF58EB6587DA2514FBE9CAF950ABB7860D1EF2A09ED31F32A1E66EF7C374CF` | unchanged (`bf2b28a93c59`) |
| `ProfileLessonsTab.test.tsx` | `B15114336BDD769E2F8FD9E4E96D2EFEF7540A562DBDB78108C7DF2786ECC0E8` | `8F3E34DB8BB3C1698CC3837C1EB43D858AD1A81171E8FAE0EF2C364D0B2DB3FE` | unchanged (`48056b9f9dc4`) |
| `useHearingStore.test.ts` | `E7553A05FBB3613A5218C5B7D6203EBAEB97839EC3D08280FD023897A5E9DDBD` | `9118808B149AAA738CEBC213CB92DDB4B6703FECDFF6B8E7EBB30FD10CB30BCC` | unchanged (`0bb22975645c`) |
| `lessonsApi.ts` | `AEF6C7498CECD98FF96DB8ABF135B7CADF5FF5D0366C4EA8D81EF2D3D868DD0B` | unchanged | `FAA163F10E1AE63853D90C4ECC73CA602973FFD6BCA8E8EC5BDE41C05C1FEBB9` (`10c4853f43e3`) |
| `LessonRecordings.tsx` | `573CA063990C86A01FE97DCB3AD98BDE0B441416DD89D9B1E3C64B6190A8CB5C` | unchanged | `78D00C081FFCDA5A3FD5ADF05169058002400E69EBDC42B3FD5461CAC3869CAF` (`8652906590b9`) |

`useHearingStore.ts` (sha256 `1F672F974B1FA715AE2F1CBE9670F6853B16AA575165033CAB134C833C7BA6BF`, blob `54271f28126f`) is not edited; the campaign mutates it and restores it.

### Red first (M1) and the focused set (M2)

The Builder's guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`, labels `m1-bf1098-baseA`, `m1-bf1098-red` and `m2-bf1098-runA`):

| Run | Tree | Test Files | Tests |
|---|---|---|---|
| Run A (8 files) | base | 8 passed (8) | 257 passed (257) |
| Run M1 (the three test files) | base's production files, M1's tests | 2 failed, 1 passed (3) | 5 failed, 192 passed (197) |
| Run A (8 files) | c1 | 8 passed (8) | 263 passed (263) |

M1's 5 failures are F20-L1 and the four F21-R1 instances (`constructor`, `toString`, `__proto__`, `hasOwnProperty`). F20-L1 ends in a testing-library exception (the log's first line is `Unable to find role="alert"`: the answer is applied and no alert appears); each F21-R1 instance is an assertion failure whose received text is the inherited member's (`function Object() { [native code] }`, `function toString() { [native code] }`, `[object Object]`, `function hasOwnProperty() { [native code] }`). F3-S1 and F16-S1 are guards that pass on the base, as section 4 says (6 new instances, 5 red on the base; F3-S1 replaces an existing case). Run A's logs hold no warning line on the base or at c1 (the `.err.txt` files are empty). The 257 and 263 differ by the 6 new instances.

### Campaign of record

The orchestrator's generic runner `run_rows_generic.py` (not in the repository; its logs carry the label prefix `b1098-`), run on c1's tree (the production files equal stage `final`), 14:20:11 to 14:22:18Z on 2026-12-21: each row one guarded run (one worker) of the case file section 6 names, the file restored and hashed after each run. The baseline passes first; each row is killed by the case it names:

| Run | File mutated | Test file run | Failed of total | Failed cases |
|---|---|---|---|---|
| BASE (the three test files, unedited code) | none | the three test files | 0 of 197 | none |
| L1 | `lessonsApi.ts` | `ProfileLessonsTab.test.tsx` | 1 of 89 | F20-L1 |
| R1 | `LessonRecordings.tsx` | `LessonRecordings.test.tsx` | 4 of 31 | F21-R1 (the four instances) |
| S1 | `useHearingStore.ts` | `useHearingStore.test.ts` | 1 of 77 | F3-S1 |
| S2 | `useHearingStore.ts` | `useHearingStore.test.ts` | 1 of 77 | F16-S1 |

0 restore failures in the 5 runs (the store file, which this change does not edit, is restored by hash after S1 and S2); every run ended as expected (the runner's `expect_ok`).

### Type check and the whole UI suite

- `npx tsc -b` through `tsc_guarded.ps1` (milestone `bf1098-c1`) on c1: exit 0, 20.2 s, peak 1,351 MB (14:22:59Z).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards) on c1, 14:27 to 14:46Z: shard 1 281 files, 3497 passed (vitest 594.7 s, exit 0 in 596.3 s with a peak tree memory of 1,391 MB); shard 2 280 files, 3255 passed and 1 skipped (vitest 537.9 s, exit 0 in 539.4 s, peak 1,451 MB); total 561 files, 6752 passed and 1 skipped (the previous change's run on its candidate: 6746 and 1; the difference is this change's 6 new instances); the operator's live archive was unchanged after each shard. The `ui` tree it ran on equals the head's (`b82ad7f0c4d8a30bab0a981db6a89412b1a66ce4`): the commits after c1 change the documents, and merge `origin/main` (no path under `ui/`).

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading.

The Architect's disposition after round 1 is below.

- **Round 1** (c1 = `cef8636d1`, the whole candidate including this contract's text): `NOT READY`, `Size findings: 0`. The reviewer found all eleven properties hold: UH-F20 traced through `LessonLive.act` and the three server routes (no legitimate 2xx action answer names another lesson), UH-F21 through `confirmDelete`, the UH-F4 ruling, the text consumers, the nine blocks reproducing the files, and all six Absence rows rerun. One finding, verified by the orchestrator at its source:
  - **R1** (P3, injected-only, test): recorded, below.

  No repair round: c1 is the reviewed candidate, so the oracle, M1, M2, the campaign, `tsc` and the whole-suite run on c1 stand.

### Departures

None in code or tests: the five files equal the oracle's stages (the table above). The contract's text is unchanged since the build.

### Findings recorded

- **R1** (P3, injected-only, not repaired). F3-S1 (`useHearingStore.test.ts:469-487`) holds a second read (`reread`, `:473`) through the assertions at `:481-482`, and only then resolves it and awaits `loading` (`:483-484`), with no `finally`. When one of those assertions fails (the saved S1 campaign run fails at `:481`), the held read stays pending until the store's read timer aborts it (`useHearingStore.ts:42`, `:116-120`). The store reset does not cancel it (`:367-373`); its epoch only fences later state. The case this rewrites had a single hold, resolved before any assertion, so the window is new to this case. It follows the file's pattern, though: `finally` has 0 matches in `useHearingStore.test.ts` at c1, and BF-1097's F2-S1 has the same shape (BF-1097 R2). Recorded under the convergence rule: reached only when the case already fails, and not a regression. One file-level cleanup (the store reset aborts the in-flight read, or `afterEach` releases held deferreds) covers both cases; to be filed on #1990 with section 9's deferrals.
- **UH-F4** is decided in section 2.4 (a failed read is no news); no code or documentation changes, since `hearingLink.ts` and `docs/architecture/hearing.md` already say so.
- **Section 9's deferrals**, to be filed on #1990 as new rows after the merge, after a duplicate search: a start answer is applied without comparing its `agent_id` with the agent started (`LessonStart.tsx:68-72`, `lessonsApi.ts:240-243`); after an action answer that was not understood, the tab does not read the status again (`LessonLive.tsx:102-105`).
