# BF-1097 -- the hearing UI refuses a hearing input with no source and a mute answer about another agent; the Lessons tab reads only its own state names (#1990 UH-F1, UH-F2, UH-F10)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Status:** ready to build on `origin/main` after BF-1095's merge. The blocks are written against the six files' blobs listed in §15, verified at tree `869b804940a3311a1e5ae061706172d5f924eb28` (BF-1095's candidate on `origin/main` `b36f50cce`; BF-1095 edits other files). If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code. BF-1095 merges first (one wave at a time).
**Estimated tests:** §4.
**Save as:** `prompts/bf-1097-hearing-ui-validation-gaps.md`

## 0. Scope

**In scope (UI only):**
- the hearing-state validator's source rule (UH-F1);
- the identity check on a mute answer (UH-F2);
- the Lessons tab's Next-text lookup (UH-F10).

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`;
- `useHearingStore.ts`, `speechMicGuard.ts`, `hearingLink.ts`, `HearingStatus.tsx`, `HearingMuteButton.tsx`, `lessonsApi.ts`, `useLessonsStore.ts`;
- the other rows of #1990 (UH-F3 to UH-F5, UH-F7 to UH-F9, UH-F12 to UH-F17) and §9's deferrals.

## 1. Problem (anchors in tree `869b80494`)

1. **UH-F1.** `isHearingInput` (`hearingApi.ts:104-110`) accepts an input with neither `device` nor `clip`. The guard then has no device to compare (`speechMicGuard.ts:50`), and a mono track arms (`:32-40`), even one named like the hearing device. The vessel sends exactly one source (`src/probos/routers/hearing.py:96-101`).
2. **UH-F2.** `postMute` (`hearingApi.ts:173`) returns `ok` for any well-formed answer. `applyAnswer` (`useHearingStore.ts:242-264`) then writes that answer's `muted` onto the agent the Captain pressed, even when the answer names another agent.
3. **UH-F10.** `nextText` (`LessonLive.tsx:26-29`) reads `NEXT[state]` from a plain object. A state named like an `Object.prototype` member (`constructor`, `toString`, `__proto__`, `hasOwnProperty`) is not `undefined` there, so the unknown-state path (`:25`) is skipped. The lessons validator accepts any state string (`lessonsApi.ts:199`).

## 2. Solution (where another section restates a rule, this section governs)

1. **The source rule (UH-F1).** A hearing input is understood only when exactly one of `device` or `clip` is present, as a string. `label` and `channel` keep their checks. A state whose input fails is not understood: `fetchHearingState` gives `{kind:'error', status:200}` (`hearingApi.ts:157-158`), and the store applies its failed-read rule (`useHearingStore.ts:191-197`).
   - **On a first read:** status `error`, `stale`, `notUnderstood`, and `input` stays `null`. The hearing block shows "The vessel's answer was not understood." (`HearingStatus.tsx:175`). The speech guard refuses with `unchecked` (`speechMicGuard.ts:33`), and its text is the existing `:61` text (§9) (F1-G1).
   - **After an accepted read:** the status and the last accepted input stay, marked not current. The speech path is not re-checked (`hearingLink.ts:51`); that is UH-F4's open question, unchanged.
2. **The identity rule (UH-F2).** A 200 mute answer is `ok` only when it passes `isMuteAnswer` and its `agent_id` equals the id `postMute` was given (before encoding). Otherwise it is `{kind:'error', status:200}`, which the store already handles: the requested agent's notice reads "The vessel's answer was not understood." (`useHearingStore.ts:231`, `:297`), no agent's state changes, pending clears (`:299`), and the state is read again (`:300`) (F2-A1, F2-S1).
3. **The own-entry rule (UH-F10).** `nextText` uses only `NEXT`'s own entries (`Object.prototype.hasOwnProperty.call`, the idiom of `voiceModulation.ts:125`). A state named like an inherited member gets the unknown-state path: the raw name, and no Next row (F10-L1).
4. **Forward compatibility is kept:** extra keys are ignored (`hearingApi.ts:3-4`), and any state string is accepted (`lessonsApi.ts:199`).

**Rejected:**
- `Object.hasOwn`: `ui/tsconfig.json:5` sets `lib` to ES2020, and `Object.hasOwn` is ES2022.
- A fourth refusal kind in the guard: the store would keep an input it cannot use.
- Mapping a source-less input to `input: null`: the guard would arm on a mono device (`speechMicGuard.ts:34-40`).
- The identity check in `applyAnswer`: `postMute` would still report `ok` for another agent's answer.
- A `Map` or a null-prototype `NEXT`: a larger change for one lookup.

## 3. The change

### 3.1 `ui/src/components/perception/hearingApi.ts`

**API-E1** (`:104-110`)

SEARCH:
```ts
function isHearingInput(value: unknown): value is HearingInput {
  return isRecord(value)
    && isString(value.label)
    && isNumber(value.channel)
    && isOptionalString(value.device)
    && isOptionalString(value.clip);
}
```
REPLACE:
```ts
/** BF-1097 (#1990 UH-F1): one source, `device` or `clip`, as a string; an input with both or with neither is not understood. */
function isHearingInput(value: unknown): value is HearingInput {
  return isRecord(value)
    && isString(value.label)
    && isNumber(value.channel)
    && isOptionalString(value.device)
    && isOptionalString(value.clip)
    && (value.device === undefined) !== (value.clip === undefined);
}
```

**API-E2** (`:164-173`)

SEARCH:
```ts
/** POST /api/hearing/{agent_id}/mute or /unmute, no body. An error with status 200 is an answer that
 *  was not understood; with null, no answer at all. */
export async function postMute(agentId: string, muted: boolean): Promise<MuteResult> {
  try {
    const response = await crewScopeFetch(
      `/api/hearing/${encodeURIComponent(agentId)}/${muted ? 'mute' : 'unmute'}`,
      { method: 'POST' },
    );
    const body = await readJson(response);
    if (response.ok) return isMuteAnswer(body) ? { kind: 'ok', answer: body } : { kind: 'error', status: response.status };
```
REPLACE:
```ts
/** POST /api/hearing/{agent_id}/mute or /unmute, no body. An error with status 200 is an answer that
 *  was not understood; with null, no answer at all. BF-1097 (#1990 UH-F2): an answer whose `agent_id` is not
 *  the requested id is not understood either. */
export async function postMute(agentId: string, muted: boolean): Promise<MuteResult> {
  try {
    const response = await crewScopeFetch(
      `/api/hearing/${encodeURIComponent(agentId)}/${muted ? 'mute' : 'unmute'}`,
      { method: 'POST' },
    );
    const body = await readJson(response);
    if (response.ok) return isMuteAnswer(body) && body.agent_id === agentId ? { kind: 'ok', answer: body } : { kind: 'error', status: response.status };
```

### 3.2 `ui/src/components/profile/lessons/LessonLive.tsx`

**LL-E1** (`:25-29`)

SEARCH:
```ts
/** The Next text for a state; null for a state this build does not know (the raw name is shown instead). */
export function nextText(state: string, callsign: string): string | null {
  const text = NEXT[state];
  return text === undefined ? null : text(callsign);
}
```
REPLACE:
```ts
/** The Next text for a state; null for a state this build does not know (the raw name is shown instead).
 *  BF-1097 (#1990 UH-F10): only NEXT's own entries count, so a state named like an Object.prototype member is unknown too. */
export function nextText(state: string, callsign: string): string | null {
  const text = Object.prototype.hasOwnProperty.call(NEXT, state) ? NEXT[state] : undefined;
  return text === undefined ? null : text(callsign);
}
```

## 4. Tests

**TA** = `ui/src/components/perception/__tests__/hearingApi.test.ts`; **TG** = `ui/src/audio/__tests__/speechMicGuard.test.ts`; **TS** = `ui/src/store/__tests__/useHearingStore.test.ts`; **TL** = `ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx`.

**TA-E1** (TA `:99-103`)

SEARCH:
```ts
  it('input may hold a clip instead of a device, and input_problem is optional', () => {
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: 'open-a.wav', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: null, input_problem: 'profile not found' })).toBe(true);
    expect(isHearingState({ agents: [], input: null, input_problem: 7 })).toBe(false);
  });
```
REPLACE:
```ts
  it('input may hold a clip instead of a device, and input_problem is optional', () => {
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: 'open-a.wav', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: null, input_problem: 'profile not found' })).toBe(true);
    expect(isHearingState({ agents: [], input: null, input_problem: 7 })).toBe(false);
  });

  it('F1-V1 an input that names neither a device nor a clip is not understood', () => {
    // F1-V1: the same label and channel are understood with a device; only the source is missing.
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', device: 'Line 3+4', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', channel: 1 } })).toBe(false);
  });

  it('F1-V2 an input that names both a device and a clip is not understood', () => {
    // F1-V2: the clip alone is understood.
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: 'open-a.wav', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: { label: 'open A', device: 'Line 3+4', clip: 'open-a.wav', channel: 1 } })).toBe(false);
  });

  it('F1-V3 a source that is not a string is not understood', () => {
    // F1-V3: each input names exactly one source, of the wrong type; the same input with a string device is understood.
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', device: 'Line 3+4', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', device: 7, channel: 1 } })).toBe(false);
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: null, channel: 1 } })).toBe(false);
  });
```

**TA-E2** (TA `:173-176`)

SEARCH:
```ts
  it('a 200 that is not a mute answer is an error with status 200, not an ok', async () => {
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': { body: { ok: true } } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'error', status: 200 });
  });
```
REPLACE:
```ts
  it('a 200 that is not a mute answer is an error with status 200, not an ok', async () => {
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': { body: { ok: true } } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'error', status: 200 });
  });

  it('F2-A1 a 200 mute answer about another agent is an error with status 200, not an ok', async () => {
    // F2-A1: the answer is well-formed and names science-1; the request named counselor-0.
    const answer = { ...fixtures.hearingMute200, agent_id: 'science-1' };
    expect(isMuteAnswer(answer)).toBe(true);
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': { body: answer } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'error', status: 200 });
  });
```

**TG-E1** (TG `:117-124`)

SEARCH:
```ts
  it('clip_input_compares_channels_only', async () => {
    const state = clone(fixtures.hearingState);
    state.input = { label: 'open A', clip: 'open-a.wav', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf('open A', 1))).resolves.toBe(true);
    await expect(speechMicGuard.check(streamOf('open A', 2))).resolves.toBe(false);
    expect(speech()?.refusal?.kind).toBe('multichannel');
  });
```
REPLACE:
```ts
  it('clip_input_compares_channels_only', async () => {
    const state = clone(fixtures.hearingState);
    state.input = { label: 'open A', clip: 'open-a.wav', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf('open A', 1))).resolves.toBe(true);
    await expect(speechMicGuard.check(streamOf('open A', 2))).resolves.toBe(false);
    expect(speech()?.refusal?.kind).toBe('multichannel');
  });

  it('F1-G1 a first read whose input names no source is not understood, and the guard refuses as unchecked', async () => {
    // F1-G1: no read has answered yet; the track is mono and named DEVICE.
    expect(useHearingStore.getState().status).toBe('unknown');
    const state = clone(fixtures.hearingState);
    state.input = { label: 'Line 3+4', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(useHearingStore.getState()).toMatchObject({ status: 'error', notUnderstood: true, input: null });
    expect(speech()).toEqual({ label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'unchecked', label: DEVICE } });
  });
```

**TS-E1** (TS `:628-634`)

SEARCH:
```ts
  it('a_200_that_is_not_a_mute_answer_is_not_understood_and_reloads', async () => {
    routes!.route(MUTE, { body: { ok: true } });
    await store().mute(ID);
    expect(store().notice[ID]).toBe("The vessel's answer was not understood.");
    expect(agent().muted).toBe(false);
    expect(routes!.callsTo(STATE)).toHaveLength(2);
  });
```
REPLACE:
```ts
  it('a_200_that_is_not_a_mute_answer_is_not_understood_and_reloads', async () => {
    routes!.route(MUTE, { body: { ok: true } });
    await store().mute(ID);
    expect(store().notice[ID]).toBe("The vessel's answer was not understood.");
    expect(agent().muted).toBe(false);
    expect(routes!.callsTo(STATE)).toHaveLength(2);
  });

  it('F2-S1 an answer about another agent changes no one, shows the not-understood notice and reloads', async () => {
    // F2-S1: counselor-0 is shown unmuted; the answer says muted, about science-1.
    expect(agent().muted).toBe(false);
    expect(fixtures.hearingMute200.muted).toBe(true);
    const reload = deferred<RouteSpec>();
    routes!.route(MUTE, { body: { ...fixtures.hearingMute200, agent_id: 'science-1' } });
    routes!.route(STATE, () => reload.promise);
    const done = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(agent().muted).toBe(false);
    expect(agent().hearing).toBe('on');
    expect(store().agents['science-1']).toBeUndefined();
    expect(store().notice[ID]).toBe("The vessel's answer was not understood.");
    expect(store().pending[ID]).toBe(false);
    reload.resolve({ body: fixtures.hearingState });
    await done;
  });
```

**TL-E1** (TL `:643-647`)

SEARCH:
```ts
  it('an_unknown_state_shows_the_raw_name_and_no_next', async () => {
    await openTab({ routes: { [STATUS]: { body: statusWith({ state: 'awaiting_something_new' }) } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_something_new$/);
    expect(screen.queryByTestId('lesson-next')).toBeNull();
  });
```
REPLACE:
```ts
  it('an_unknown_state_shows_the_raw_name_and_no_next', async () => {
    await openTab({ routes: { [STATUS]: { body: statusWith({ state: 'awaiting_something_new' }) } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_something_new$/);
    expect(screen.queryByTestId('lesson-next')).toBeNull();
  });

  it.each(['constructor', 'toString', '__proto__', 'hasOwnProperty'])('F10-L1 a state named like an inherited property (%s) shows the raw name and no next', async (state) => {
    // F10-L1: a plain object answers this name through its prototype.
    expect(({} as Record<string, unknown>)[state]).not.toBeUndefined();
    await openTab({ routes: { [STATUS]: { body: statusWith({ state }) } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(new RegExp(`^${state}$`));
    expect(screen.queryByTestId('lesson-next')).toBeNull();
  });
```

**Red and green on the base (M1 checks this table):**

| Case | File | Base | Why |
|---|---|---|---|
| F1-V1 | TA | red | at `hearingApi.ts:108-109` both `isOptionalString(undefined)` calls are true, so the second assertion gets `true` |
| F1-V2 | TA | red | the same lines accept two strings |
| F1-V3 | TA | green | guard: `isOptionalString` already refuses `7` and `null` |
| F2-A1 | TA | red | `hearingApi.ts:173` returns `ok` for any `isMuteAnswer` body |
| F1-G1 | TG | red | the read is accepted with `inputDevice` null (`speechMicGuard.ts:50`), so a mono track reaches `:40`; `check` resolves true |
| F2-S1 | TS | red | `applyAnswer` writes `muted: true` onto counselor-0 (`useHearingStore.ts:247-262`) before the held re-read |
| F10-L1 ×4 | TL | red | for each name `NEXT[name]` is not `undefined` (`LessonLive.tsx:27-28`), so `nextText` skips its null path |

**Green guards (existing, unchanged):**
- TA: `the %s fixture is a hearing state`; `input may hold a clip instead of a device, and input_problem is optional`; `posts the mute and unmute routes with no body, and a bearer`; `encodes the agent id`.
- TG: `clip_input_compares_channels_only`; `refuses_label_equal_to_input_device`.
- TS: `mute_200_applies_answer_then_reloads`; `the_agent_id_is_encoded_in_the_route`; `a_200_that_is_not_a_mute_answer_is_not_understood_and_reloads`.
- TL: `live_panel_next_text_per_state: %s`; `an_unknown_state_shows_the_raw_name_and_no_next`.

**Counts:**
- **New test instances:** 10 = TA 4 (F1-V1, F1-V2, F1-V3, F2-A1) + TG 1 (F1-G1) + TS 1 (F2-S1) + TL 4 (F10-L1 ×4).
- **Red on the base:** 9 = TA 3 (F1-V1, F1-V2, F2-A1) + TG 1 + TS 1 + TL 4. The one green instance is F1-V3.

## 5. Enumeration (for the reviewer)

- **Callers of the validator:** `Grep "fetchHearingState\(|isHearingState\(|isHearingInput\(" ui/src` (non-test) gives `hearingApi.ts:115` (`isHearingInput`, inside `isHearingState`), `:157` (`isHearingState`, inside `fetchHearingState`) and `useHearingStore.ts:122` (`fetchHearingState`).
- **Readers of the state it gates:** `speechMicGuard.ts:88-90`, `hearingLink.ts:33-36` and `:51`, `HearingStatus.tsx:156-177` and `:201` (`Grep "notUnderstood|\.input\b|hearingInputDevice\("`, non-test).
- **`postMute`:** `Grep "postMute\("` (non-test) gives only `useHearingStore.ts:292`.
  - Its store actions are read only by `HearingMuteButton.tsx:35-36`.
  - That button is rendered at `HearingStatus.tsx:146` with `agent.agent_id`, the runtime id of `hearing.py:66`, and at `LessonLive.tsx:51` with the lessons tab's `agentId`. The tab shows only for an id in the lessons status (`AgentProfilePanel.tsx:457`), which is `agent.id` (`lessons.py:227`).
- **`nextText`:** `Grep "nextText|lesson-next|NEXT\["` gives the only caller, `LessonLive.tsx:87`, and the render at `:126-131`.
- **Test files that reach the changed code:** `Grep "useHearingStore|speechMicGuard|hearingApi|ProfileLessonsTab|LessonLive|AgentProfilePanel'" ui/src --glob "**/*.test.{ts,tsx}" -l` lists 40 files. §7's Run A holds 12 of them; the rest run in M3's whole UI suite and in CI's `ui-tests` job (`.github/workflows/ci.yml:270-278`: `npm run test`, then `npm run build`).
- **Readers of the six files as text** (`Grep "import\.meta\.glob|\?raw|readFileSync" ui/src`; `Grep "hearingApi|LessonLive|speechMicGuard\.test|useHearingStore\.test|ProfileLessonsTab\.test"` outside `ui/`; the scripts that walk `ui/src`):
  - `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts:9-12` reads `hearingApi.ts` and `LessonLive.tsx` (each non-test `.ts`/`.tsx` under `/src`) through `import.meta.glob`, blanks comments (`:21-25`) and matches `openAgentProfile|openGroupChatThread|openWardRoom` (`:17-18`). The lines §3 writes hold none of the three names.
  - `scripts/wave-close-precheck.ps1:178-199` reads each `*.test.tsx` under `ui/src`, `ProfileLessonsTab.test.tsx` among them, for `vi.mock(...)` blocks of the modules at `:170-176`. TL-E1 adds no `vi.mock`. Its filter skips the three `.test.ts` files.
  - `scripts/run_test_gate.py:897-911` refuses mutation backup files (`.mutbak`, `.mut_bak`, `.mut.bak`, `:70`) under `ui/src`; the campaign restores each file in place.
  - `docs/architecture/hearing.md:107`, `:130` and `:132` cite case titles of `useHearingStore.test.ts` and `speechMicGuard.test.ts`; §4 renames no case. Its rule for a failed first read (`:144`, refused as `unchecked`) covers a source-less input after §2.1.
  - The other `?raw` and `readFileSync` readers name other files; outside `ui/`, the Grep finds `prompts/*.md` and `docs/architecture/hearing.md`.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and each production file's sha256; this is the campaign of record.

**Files:** `api` = `hearingApi.ts`; `live` = `LessonLive.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| A1 | api | `    && (value.device === undefined) !== (value.clip === undefined);` | (empty) | F1-V1 (TA) |
| A2 | api | `    && (value.device === undefined) !== (value.clip === undefined);` | `    && (value.device !== undefined \|\| value.clip !== undefined);` | F1-V2 (TA) |
| A3 | api | `    && (value.device === undefined) !== (value.clip === undefined);` | (empty) | F1-G1 (TG) |
| A4 | api | `    if (response.ok) return isMuteAnswer(body) && body.agent_id === agentId ? { kind: 'ok', answer: body } : { kind: 'error', status: response.status };` | `    if (response.ok) return isMuteAnswer(body) ? { kind: 'ok', answer: body } : { kind: 'error', status: response.status };` | F2-A1 (TA) |
| A5 | api | (A4's `old`) | (A4's `new`) | F2-S1 (TS) |
| L1 | live | `  const text = Object.prototype.hasOwnProperty.call(NEXT, state) ? NEXT[state] : undefined;` | `  const text = NEXT[state];` | F10-L1 (TL) |

- Totals: 6 rows (5 api, 1 live).
- A3 and A5 repeat a mutant against the seam-crossing case in another file.
- The `\|` in the table is markdown escaping; the text has a bare `|`.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run M1 (4 files):** TA, TG, TS, TL.

**Run A (12 files):**
- `src/components/perception/__tests__/hearingApi.test.ts`
- `src/audio/__tests__/speechMicGuard.test.ts`
- `src/store/__tests__/useHearingStore.test.ts`
- `src/components/profile/__tests__/ProfileLessonsTab.test.tsx`
- `src/components/perception/__tests__/HearingStatus.test.tsx`
- `src/components/perception/__tests__/HearingStatus.edges.ad1308s3c.test.tsx`
- `src/components/perception/__tests__/HearingStatus.inset.ad1308s2b.test.tsx`
- `src/__tests__/CompactApp.hearing.test.tsx`
- `src/audio/__tests__/voiceActivity.ownership.test.tsx`
- `src/audio/__tests__/voiceActivity.startup.test.ts`
- `src/audio/__tests__/voiceActivity.guard.test.ts`
- `src/components/profile/__tests__/AgentProfilePanel.lessonsNav.ad1308.test.tsx`

Leave `ConsultedEvidence.test.tsx` and `IntentSurface.bf812.test.tsx` out of both runs. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: apply §4's blocks in the order written (stage `tests`), then §3's (stage `final`), each SEARCH matched once at its step on the working-tree (CRLF) form; check each §6 `old` once in stage `final` | the base tree; the six files' sha256 per stage |
| M1 | Builder | TA-E1, TA-E2, TG-E1, TS-E1, TL-E1 | Apply them on the base; run Run M1. §4's table must hold; a departure from it is a hard stop. | each case's result; the four test files' sha256 against stage `tests` |
| M2 | Builder | API-E1, API-E2, LL-E1 | Run A: all green | the run's counts and warning lines against the base's; the two production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
- **Re-runs:** if a production file's sha256 changes after the campaign, rerun that file's rows. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- The `HearingInput` type (`device` and `clip` stay optional); `isMuteAnswer` (shape only); the lessons validator and `NEXT`'s texts.
- The store's failed-read rule, the guard's verdict and texts, and the hearing link's re-check rule (UH-F4 stays open).
- The server's shapes and every file under `src/`.
- A future caller that passes a certificate UUID or DID to `mute` would get "not understood", because the vessel answers with the resolved runtime id (`hearing.py:53-60`, `:116`). Today's callers pass the runtime id (§5).

## 9. Follow-ups

**Settled here:** #1990 UH-F1, UH-F2, UH-F10.

**Considered, deferred (the orchestrator records them on #1990 as new rows after a duplicate search; §11 step 8; the PR lists them):**
- The `unchecked` text says "the vessel did not answer" (`speechMicGuard.ts:61`) for every failed first read, including a 200 whose body is not understood. In that case the hearing block says "The vessel's answer was not understood." (`HearingStatus.tsx:175`). The text is pinned by `speechMicGuard.test.ts:357` and `:372`; F1-G1 asserts the refusal's kind, not its text.
- `device: ""` passes the server (`hearing.py:99`) and the validator, and the guard treats it as no device (`speechMicGuard.ts:50`), so only the channel rule applies. Whether the hearing worker opens a device for `""` is not read here.
- A lesson action's answer is applied whole (`useLessonsStore.ts:174`), without comparing its `lesson_id` with the lesson acted on (`LessonLive.tsx:95`; `lessonsApi.ts:395-396`). This is UH-F2's shape on the lessons routes.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1097 (#1990 UH-F1, UH-F2, UH-F10), UI only.
> - The hearing-state validator accepts an input only with exactly one string source.
> - `postMute` accepts a 200 answer only when its `agent_id` is the requested id.
> - The Lessons tab's Next text uses only its own map entries.
>
> Contract: `prompts/bf-1097-hearing-ui-validation-gaps.md`, section 2.
>
> **Verify these properties:**
> 1. An input with neither source, with both sources, or with a non-string source makes the hearing state not understood. A device-only or a clip-only input is understood as before. Extra keys are still ignored (F1-V1 to F1-V3, existing validator cases).
> 2. On a first read such a state leaves the store `error` and `notUnderstood`, with no input, and the speech guard refuses as `unchecked` (F1-G1). No store, guard or link code changed.
> 3. A well-formed mute answer for another agent is `{kind:'error', status:200}`. The store then changes no agent, shows "The vessel's answer was not understood." for the requested agent, clears pending and re-reads (F2-A1, F2-S1). An answer for the requested id, URL-encoded or not, is still `ok` (existing cases).
> 4. An inherited name as the lesson state shows the raw name and no Next row; every known state keeps its text (F10-L1, existing cases). The lookup type-checks under the ES2020 lib (`ui/tsconfig.json:5`).
> 5. Each new case asserts its premise first, and its title starts with its case id.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:** `grep -c -F "### BF-1097 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, M2's counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1097 (<date>), #1990 -- the hearing UI refuses a hearing input that names no source and a mute answer about another agent; the Lessons tab reads only its own state names.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees:** nothing on the ordinary path (§12);
   - "UH-F1, UH-F2 and UH-F10 of #1990 repaired";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1097 -- the hearing UI refuses a hearing input with no source and a mute answer about another agent; the Lessons tab reads only its own state names (<date>, #1990 UH-F1, UH-F2, UH-F10)
   - **The rules.** A hearing input is understood only with exactly one of `device` or `clip`, as a string; otherwise the whole hearing state is not understood and the existing failed-read rule applies (on a first read the speech guard refuses as unchecked). A 200 mute answer is accepted only when its `agent_id` is the requested id; otherwise it is "not understood". The Lessons tab's Next text uses only its own map entries.
   - **Why.** #1990: each gap let a value the vessel does not send arm speech capture with no hearing device to compare, write another agent's mute state onto the requested agent's row, or throw in the lesson panel's render or show a wrong Next text.
   - **Not covered.** The unchecked text's wording; `device: ""`; a lesson action's answer for another lesson (recorded on #1990).
   - **Rejected.** `Object.hasOwn` (the UI's lib is ES2020); a new guard refusal; mapping a bad input to none; checking identity in the store.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. None applies to wire-shape validation, and none was examined (judged 2026-12-20).
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1097 -- " DECISIONS.md` prints 1.
8. **#1990, after the merge (the orchestrator owns GitHub; #1990 stays open).**
   - In the body's table, change the Status cell of UH-F1, UH-F2 and UH-F10 from `open` to `**repaired: BF-1097, #<n>** (merged <date>)`.
   - Append §9's deferrals as new rows, numbered after the table's highest row id, after a duplicate search, under its filing policy.

## 12. PR text rules and the live check

**Title:** `HXI hearing: refuse a source-less hearing input, another agent's mute answer and inherited lesson state names` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: each refusal is placed at the validator or the lookup (section 2), and the own-entry lookup uses the ES2020 call form.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: §9's deferrals, as recorded on #1990.
- `Refs #1990`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #1990`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**The live check: none: nothing a person can observe.** Each repaired path needs a value the vessel does not send:
- the hearing route sends exactly one source (`hearing.py:96-101`);
- a mute answer carries the runtime id the vessel resolved (`hearing.py:116`), and both HXI callers pass that id (§5);
- the lesson states are `LESSON_STATES` (`lesson_state.py:16-23`).

The ordinary paths are pinned by §4's green guards. Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the 2 production files, the 4 §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1097 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [MDN, `Object.hasOwn()`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/hasOwn): look up own properties only; `Object.prototype.hasOwnProperty.call(obj, prop)` is the named workaround. **Adapted:** the call form, because the UI's lib is ES2020. The repo already uses it (`voiceModulation.ts:125`, `crewSearch.ts:27`, `crewTruth.ts:35`).
- External search beyond that one page was skipped: this is ProbOS-specific wire validation. `docs/research/reference-projects.md` (judged 2026-12-20): no row applies.
- Internal: AD-1378 S1-H's validators and the rule "an answer that fails is not understood" (`hearingApi.ts:1-5`); the hostile-wire-boundary standing order (exact types and canonical values).
- Blind spots settled: a two-source input (F1-V2); a non-string source (F1-V3); an encoded id (existing cases); a seam-crossing case per row (F1-G1, F2-S1, F10-L1). Deferred: §9.

## 15. Verified Against Codebase (2026-12-20 at tree `5cbdf4453`; re-verified 2026-12-21 at tree `869b804940a3311a1e5ae061706172d5f924eb28`)

```
git diff 5cbdf4453 869b80494 --stat -- <the six files of §3 and §4>   (nothing)
git diff e23e501ef 869b80494 --name-only -- ui   (IntentSurface.audioRender.test.tsx, speechRecognitionArbiter.test.ts, speechRecognitionArbiter.ts, IntentSurface.tsx)
git ls-tree 869b80494 <the six files>
  45372f7bc46ce20d97591d2619ea23ef9e86aad8 ui/src/audio/__tests__/speechMicGuard.test.ts
  5ba8575073de08017de5f870fe03766cb8b75847 ui/src/components/perception/__tests__/hearingApi.test.ts
  530dd7b334b153546b41833132ac05bd8035b363 ui/src/components/perception/hearingApi.ts
  3f9f8ff8d7ee84c0937b7dfd49c0c7649a797dcb ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
  16c3d81c70aca2607629d900099a608c8c512c97 ui/src/components/profile/lessons/LessonLive.tsx
  f1855d755238192557f38ddd4af861ef61bd4ebb ui/src/store/__tests__/useHearingStore.test.ts
hearingApi.ts (Read): 1-5 the validation rule; 8-15 HearingInput; 83-87 helpers; 104-110 isHearingInput; 112-117 isHearingState; 119-126 isMuteAnswer; 149-162 fetchHearingState (157-158); 164-178 postMute (173)
useHearingStore.ts (Read): 48 NOTICE_NOT_UNDERSTOOD; 122 the read; 132-137 disprovedBy; 180-199 applyRead (191-197 the failed-read rule); 230-238 noticeFor (231); 242-264 applyAnswer; 288-301 changeMute (292, 297, 299, 300)
speechMicGuard.ts (Read): 28-41 verdict (33 unchecked); 49-51 hearingInputDevice; 53-62 texts (61); 68-91 hearingForGuard; 96-108 check
hearingLink.ts (Read): 31-41 recheckSpeechMic; 51 the re-check trigger
HearingStatus.tsx (Read): 146 HearingMuteButton agentId; 156-177 problem text (175)
LessonLive.tsx (Read): 16-23 NEXT; 25-29 nextText; 49-57 LessonMuteControl; 87 caller; 95-98 the action answer; 122-131 State and Next rows
lessonsApi.ts (Grep): 199 isString(value.state); 395-396 lessonAction
useLessonsStore.ts (Grep): 167-175 applySnapshot (174)
AgentProfilePanel.tsx (Grep): 457 the lessons tab's agents
ui/tsconfig.json (Read): 3 target ES2020; 5 lib ES2020
src/probos/routers/hearing.py (Read): 46-60 slot and runtime id; 63-77 _entry (66); 96-101 the input's two shapes; 115-121 the mute answer (116)
src/probos/routers/lessons.py (Grep): 227 "agent_id": agent.id
src/probos/skills/violin/lesson_state.py (Read): 16-23 LESSON_STATES
hearingApi.test.ts (Read): 7-21 imports; 99-103; 146-160; 173-176; 183-186
speechMicGuard.test.ts (Read): 7-25 imports; 32-43 STATE, DEVICE, streamOf, speech; 117-124
useHearingStore.test.ts (Read): 5-34 imports, ID, MUTE, STATE, store, agent; 36-40 deferred; 484-491 beforeEach; 509-522; 533-537; 628-634
ProfileLessonsTab.test.tsx (Grep and Read): 40 ID; 43 STATUS; 95-97 statusWith; 134 openTab; 628-647
fixtures/ad1378 (Grep): hearing-mute-200.json:2-3 agent_id counselor-0, muted true; hearing-state*.json:17-21 device
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   (2026-12-21)
  CEILING: AD-1433; NEXT: AD-1434 (unused: this is a BF)
gh issue view 2214; git log --all --format=%s; prompts/bf-*.md; roadmap Bug Tracker   (2026-12-21)
  the draft's earlier BF number is the title of #2214 (main lane); this contract's number was enumerated again at save
```

### Absence Verified (2026-12-20, tree `5cbdf4453`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | None of the new names exists yet | `Grep "BF-1097\|UH-F1\b\|UH-F2\b\|UH-F10\|F1-V1\|F2-S1\|F10-L1" ui --count` | 0 occurrences | yes |
| 2 | No `?raw` import or line citation names the changed files | `Grep "(hearingApi\|LessonLive\|useHearingStore)(\.tsx?)?\?raw\|hearingApi\.ts:\d\|LessonLive\.tsx:\d" ui/src` | nothing | yes |
| 3 | No test mocks `hearingApi` or `LessonLive` | `Grep "vi\.mock\([^)]*(hearingApi\|LessonLive)" ui/src` | nothing | yes |
| 4 | No existing test answers a mute POST with another agent's id | `Grep "/api/hearing/[^'\`\"]*/(mute\|unmute)\|hearingMute200\|hearingUnmute200" ui/src` | counselor-0 routes with fixture id counselor-0; `useHearingStore.test.ts:534` and `hearingApi.test.ts:184` carry matching ids | yes |
| 6 | `Object.hasOwn` is not used in the UI | `Grep "Object\.hasOwn\(" ui/src` | nothing | yes |
| 7 | `postMute`'s only production caller is the store | `Grep "postMute\(\|isMuteAnswer" ui/src` (non-test) | `useHearingStore.ts:292` | yes |
| 8 | `nextText`'s only caller is `LessonLive` | `Grep "nextText\|lesson-next\|NEXT\[" ui/src` | `LessonLive.tsx:87` (production); tests only read `lesson-next` | yes |
| 9 | BF-1095 changes none of this wave's files | `git diff e23e501ef 869b80494 --name-only -- ui` (2026-12-21) | four other files (§15) | yes |
| 10 | No text reader of the six files matches a line this change writes | §5's Greps for `import.meta.glob`, `?raw`, `readFileSync` and the file names; the two scripts that walk `ui/src`; `ci.yml:270-278` (2026-12-21) | §5's text-reader bullet | yes |

## Self-audit (2026-12-21)

- §1's three problems and §2's fixes re-read at tree `869b80494`; the six files' blobs there match tree `5cbdf4453`, where the blocks were drafted (§15).
- BF-1095's review lessons applied: §2's heading is now a precedence rule; §4's heading lost its claim about where counts appear; §7's claim sentence and the earlier self-audit's lines are deleted; API-E1's comment dropped its sentence about what the vessel sends; F1-G1's comment names `DEVICE`; F2-S1 asserts its fixture's `muted` before it acts; §5 lists the readers of the six files as text; §7 gives the oracle step.
- The deferrals are listed in §9, named in the DECISIONS "Not covered" line, filed as #1990 rows in §11 step 8, and listed in the PR body (§12).
- The live check is "none" with three reasons, each tied to a server line (§12).

## Build notes

Written at M3 on 2026-12-21 from the tree at `1f7ca98a2` (branch `fix/bf-1097-hearing-ui-validation-gaps-20261221`), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's; the figures below are measurements, each labelled with its command and tree. The contract was drafted on 2026-12-20 as BF-1096, finalized on 2026-12-21 (the Architect's 14 pairs, applied before it was saved) and renumbered to BF-1097 when it was saved, because BF-1096 went to #2214 first (the enumeration of 2026-12-21, 11:59 to 12:00Z). It was repaired once after that, by review round 1 (the commit `6025fe477`), by deleting text.

### What was built

- `62c8068fb` BF-1097: the build prompt (the hearing UI refuses a hearing input with no source and a mute answer about another agent; the Lessons tab reads only its own state names)
- `080a5a968` BF-1097, M1: the four test files (red first on the base)
- `2bc42799b` BF-1097, M2: the hearing state needs one source, a mute answer must name the requested agent, and the Lessons tab's Next text reads its own entries (candidate c1, reviewed in round 1)
- `6025fe477` BF-1097: the contract takes review round 1's repairs (R1, R3 to R6: sentences the text made about itself, deleted) (candidate c2, reviewed in round 2 as a delta)
- `1f7ca98a2` Merge origin/main into the branch (the main lane's #2217, BF-1093: one router file under `src/`, four test files, its prompt and its trackers; nothing under `ui/`)

The base of this change is `92772475c` (the merge of #2216 into `origin/main`). `git diff --numstat 92772475c 6025fe477 -- ui` (73 insertions, 5 deletions; the `ui` tree is `cad50456b3297c1e51a40a620e4206e8e96f35a0` at c1, at c2 and after the merge of `origin/main`):

```
11	0	ui/src/audio/__tests__/speechMicGuard.test.ts
27	0	ui/src/components/perception/__tests__/hearingApi.test.ts
6	3	ui/src/components/perception/hearingApi.ts
8	0	ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
3	2	ui/src/components/profile/lessons/LessonLive.tsx
18	0	ui/src/store/__tests__/useHearingStore.test.ts
```

The six files are the contract's 8 blocks (API-E1 and API-E2 in `hearingApi.ts`; LL-E1 in `LessonLive.tsx`; TA-E1, TA-E2, TG-E1, TS-E1 and TL-E1 in the four test files). The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied the blocks to the base's files in memory (each SEARCH once at its step; each `old` line of section 6 once) and emitted the expected files, for the contract as saved and again for the contract after round 1's repair; the two emitted sets have identical sha256 lists. The sha256 of each file (working-tree line endings), which the files in the tree equal after each commit, with the git blob id at c1:

| File | Base (`92772475c`) | After M1 (stage `tests`) | After M2 (stage `final`; blob at c1) |
|---|---|---|---|
| `speechMicGuard.test.ts` | `CD5323E18646DFE99296655E6D5A586195803F39A45DDF4D5B940A711AEE62F1` | `8531754493731A7591163689DC25D28159DC4F7F669348BE5A2A2158D24B5899` | unchanged (`3686e56354df`) |
| `hearingApi.test.ts` | `43692705B68A6D202B4A4768D874351C46A195FA82C383D1D9C9E36276E80AC4` | `DF89AD148481F82A9D1277D9C4600FC507096C40753FB0A5213B898432B17EF5` | unchanged (`b5f0fbefd4db`) |
| `ProfileLessonsTab.test.tsx` | `5AF09E76E8A4548FA4E35951DAE49979EABC653B3767AF87A8DC44073FB23C9D` | `B15114336BDD769E2F8FD9E4E96D2EFEF7540A562DBDB78108C7DF2786ECC0E8` | unchanged (`ee1a8a09757b`) |
| `useHearingStore.test.ts` | `3BAB37D2EF38FAFABA3367262F9ECC24C036FC500F237679708A7F8DF734CD67` | `E7553A05FBB3613A5218C5B7D6203EBAEB97839EC3D08280FD023897A5E9DDBD` | unchanged (`0d1dc2c8a176`) |
| `hearingApi.ts` | `6F89669C0D90079E29F0DDACCC9A3215F02F92C15D1CAD3DC2C1FD8C4E7C8DFB` | unchanged | `C394D01E99E971FA4A7654EBEE60FBD40827E6CFD8B584755A04EB827CC16841` (`25624f883e51`) |
| `LessonLive.tsx` | `6092AC5E14B62BD4696724268937502D0DD8B77B322BE9BA702B0B0C1B5856A3` | unchanged | `2BB2D5C60A087633FB5DB89409E6A58DE82FF38D3B7EB26A602F666840D26A1B` (`555a4cc63e48`) |

### Red first (M1) and the focused set (M2)

The Builder's guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`, labels `m1-bf1097-baseA`, `m1-bf1097-red` and `m2-bf1097-runA`):

| Run | Tree | Test Files | Tests |
|---|---|---|---|
| Run A (12 files) | base | 12 passed (12) | 376 passed (376) |
| Run M1 (the four test files) | base's production files, M1's tests | 4 failed (4) | 9 failed, 260 passed (269) |
| Run A (12 files) | c1 | 12 passed (12) | 386 passed (386) |

M1's 9 failures are F1-V1, F1-V2, F2-A1, F1-G1, F2-S1 and the four F10-L1 instances (`toString`, `constructor`, `__proto__`, `hasOwnProperty`); F1-V3 (a non-string source) is green on the base, as section 4 says (10 new instances, 9 red on the base). Of the four F10-L1 instances, `__proto__` and `hasOwnProperty` end in a render exception (`TypeError`) on the base, and the other two fail their assertion. The stderr of Run A is the same 76 lines (3,112 bytes, 3 `stderr |` headers) on the base and at c1. The 376 and 386 differ by the 10 new instances.

### Campaign of record

The orchestrator's runner `run_bf1096_rows.py` (not in the repository; the label prefix `b1096-` in its logs is a leftover), run on c1's tree (the production files equal stage `final`; c2 differs from c1 in the contract only), 12:14:53 to 12:16:56Z on 2026-12-21: each row one guarded run (one worker) of the case file section 6 names, the production file restored and hashed after each run. The baseline passes first; each row is killed by the case it names:

| Run | Production file | Test file run | Failed of total | Failed cases |
|---|---|---|---|---|
| BASE (the four test files, unedited code) | none | the four test files | 0 of 269 | none |
| A1 | `hearingApi.ts` | `hearingApi.test.ts` | 2 of 60 | F1-V1 (named killer) and F1-V2 |
| A2 | `hearingApi.ts` | `hearingApi.test.ts` | 1 of 60 | F1-V2 |
| A3 | `hearingApi.ts` | `speechMicGuard.test.ts` | 1 of 45 | F1-G1 |
| A4 | `hearingApi.ts` | `hearingApi.test.ts` | 1 of 60 | F2-A1 |
| A5 | `hearingApi.ts` | `useHearingStore.test.ts` | 1 of 76 | F2-S1 |
| L1 | `LessonLive.tsx` | `ProfileLessonsTab.test.tsx` | 4 of 88 | F10-L1 (the four instances) |

0 restore failures in the 7 runs; every run ended as expected (the runner's `expect_ok`).

### Type check and the whole UI suite

- `npx tsc -b` through `tsc_guarded.ps1` (milestone `bf1097-c1`) on c1: exit 0, 20.5 s, peak 1,341 MB (12:17:30Z).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards) on c1, 12:18 to 12:36Z: shard 1 281 files, 3491 passed (vitest 574.8 s, exit 0 in 576.1 s with a peak tree memory of 1,388 MB); shard 2 280 files, 3255 passed and 1 skipped (vitest 515.7 s, exit 0 in 517.0 s, peak 1,496 MB); total 561 files, 6746 passed and 1 skipped; the operator's live archive was unchanged after each shard. The `ui` tree it ran on equals the head's (`cad50456b3297c1e51a40a620e4206e8e96f35a0`): the commits after c1 change the contract and the documents, and merge `origin/main` (no path under `ui/`).

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading, with the Architect's disposition after round 1.

- **Round 1** (c1 = `2bc42799b`, the whole candidate including this contract's text): `NOT READY`, `Size findings: 0`. The reviewer traced UH-F1, UH-F2 and UH-F10 through their consumers and found no defect in the code. Findings, each verified by the orchestrator at its source:
  - **R1** (P2, ordinary, contract): "Verify first" asked that the BF enumeration still give BF-1097 as free, which no candidate commit can satisfy because its own commits and prompt use the number. Repaired by deleting the clause.
  - **R3** (P3, contract): three sentences said M1 records each instance's "first failing assertion"; two F10-L1 instances end in a render exception. Repaired by deleting the claim in each of the three places.
  - **R4** (P3, contract): Absence row 5 said no existing test feeds an input with neither source; `hearingApi.test.ts:89-90` feeds `{ label: 3, channel: 1 }` and `{ label: 'x', channel: '1' }`, which fail earlier checks. Repaired by deleting the row (the other rows keep their numbers).
  - **R5** (P3, contract): the DECISIONS text said a mismatched mute answer is "not understood" and nothing changes; the store writes the requested agent's notice, clears pending and re-reads (`useHearingStore.ts:292-300`). Repaired by deleting "and nothing changes".
  - **R6** (P3, contract): two sentences said the documents commit's message ends with `Refs #1990`; section 12 says the prose does, before the trailers. Repaired by deleting the claim in each of the two places.
  - **R2** (P3, injected-only, test): recorded, below.
  - **O1** (P3, injected-only, existing code outside this change): recorded on #1990.
  The repair is `6025fe477` (c2): seven pairs, each a deletion, no word added, no fenced block and no section 6 row changed, so the oracle, M1, M2, the campaign, `tsc` and the whole-suite run on c1 stand.
- **Round 2** (the delta `2bc42799b`..`6025fe477`, the contract only): `READY`, `Size findings: 0`, no finding. The reviewer confirmed that the delta is the contract file alone (5 insertions, 8 deletions; the `ui` tree is unchanged); that it adds no word (no added line under a word diff of alphanumeric runs; the five added lines under git's default tokenization are old words with changed punctuation); that R1, R3, R4, R5 and R6 are each resolved; that each sentence a deletion leaves parses and is true against the code it names (`hearingApi.ts:121-127` and `:169-179`, `useHearingStore.ts:288-300`); that no fenced block and no section 6 row changed (34 fence lines at both ends, and the two saved oracle files are identical); and that the Architect's mechanical checks hold. It did not rerun the oracle or any test.

### Departures

None in code or tests: the six files equal the oracle's stages (the table above). The contract's text lost, by round 1's seven pairs, five clauses, one table row (Absence row 5) and two self-audit bullets; the numbers of the Absence table's other rows are unchanged.

### Findings recorded

- **R2** (P3, injected-only, not repaired). F2-S1 (`useHearingStore.test.ts`) resolves its held re-read and awaits `done` after its assertions, with no `finally`. When one of those assertions fails, the held read stays pending until the store's read timer aborts it (`useHearingStore.ts:115-125`); the store reset does not cancel it (`:367-372`). `finally` has 0 matches in `useHearingStore.test.ts` at c1, so the case follows the file's pattern (17 cases of the base file hold a `deferred()`, and none uses `finally`). Recorded under the convergence rule: reached only when the case already fails, and not a regression.
- **O1** (P3, injected-only, existing code). `LessonRecordings.tsx:281` reads `OUTCOME_TEXT[outcome] ?? outcome` from a plain object (`:118`) and `lessonsApi.ts:318-320` accepts any string outcome, so an outcome named like an `Object.prototype` member shows that inherited member's text: the shape of UH-F10 in a file outside this change. To be filed on #1990 as a new row after the merge, with section 9's three deferrals (the `unchecked` text's wording for a 200 that is not understood; `device: ""`; a lesson action's answer for another lesson).
