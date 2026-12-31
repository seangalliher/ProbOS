# BF-1194 -- a reply that is not text is not stored as the agent's words

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator and `claude-architect`, 2026-12-31: after round 1 of the contract review (one P3 and five P4 findings of ordinary reach: the new cases reuse a double that accepts any request that it does not list; the three steps of section 1 and the table of section 2 described a vessel note, an object that cannot be turned into text, a chat without a thread and a call tile more broadly than the code does; the census of timers named the wrong focus targets; rows 11 and 12 were called relocations of the check; and the filing's row misstated what the command line stores and when react-markdown throws) the orchestrator repaired the text of those places, and the Architect rewrote the new describe's request plan, the comment of PC-1 and the census of timers; the orchestrator then made property 5 of section 10 and the table of section 15 say what the plan checks, and read the lines of three premises of that check (the order in which Vitest runs a cleanup, what the file's `afterEach` leaves of the double, and the requests that the tab makes). After round 2 of the review (three P4 text findings: the sentence on a second request of the same kind did not hold for T-2, whose plan lists two chat sends; the table of section 2, the pull request's history sentence and the blind-spot line still described a vessel note, a chat with no thread and a non-text answer more broadly than the code does; and the table of section 15 kept the old statement about react-markdown) the orchestrator repaired the text of those places; no block changed. The other blocks, the other cases and the mutation rows are as the Architect first wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (F375). It stays open.
**Depends on:** BF-1137 (the line above the composer; merged). It shares no production or test file with BF-1190, BF-1191, BF-1192, BF-1193 or BF-1195. All of them also add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 8 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `10c045679675a34894b19ac6559e9741ec91dc69` (read at `5fa024acae6bbabbbb28048057e362db60621e2b`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The profile chat's 1:1 send, when the vessel gives an OK answer whose `response` is there and is not text. UI only.

**Short names:** **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **PT** `ui/src/components/profile/profileTranscript.ts`; **ST** `ui/src/store/useStore.ts`; **TA** `ui/src/components/profile/__tests__/ProfileChatTab.openMicSend.bf1135.test.tsx`; **the line** is "The vessel answered, but this page failed to handle the reply." (`ANSWER_NOT_HANDLED`, PC:459).

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| PC-1, TA-1, TA-2 | 8 | 6 fail, 2 pass | 1 to 12 | 628 files, 7,756 passed |

## 1. Problem

The send takes `data.response || '(no response)'` as the reply without looking at its type (PC:2476). It then writes the value to the agent's buffer (PC:2478) and to the thread on screen (PC:2483). Neither store action checks the text (ST:2438-2447, 2619-2624). With a number, `true`, an object or an array (the four values of the tests; an object that cannot be turned into text, such as one whose `toString` is not a function, throws earlier, at `String(reply)` in `isNoReplyLine` (PC:2477, `callStatus.ts:99-101`), before either store write, and then only the line shows):

1. The speech claim throws first (PC:2504, PT:295). The send's `catch` takes that and shows the line. The rows are stored by then.
2. **In a chat with a thread,** drawing the row throws at `text.split` (PC:287), outside that `catch`. `ui/src` has no error boundary, so by reading the whole page goes blank until it is reloaded.
3. **In a chat that had no thread,** the row is not drawn if the answer names a thread, because the tab then moves to it (an answer that names none leaves the buffer on screen, and the row is drawn as in step 2). The next message posts the row as `history` (PC:2076-2080). The vessel types that as text (`src/probos/api_models.py:183`), so by reading it refuses the message.

A vessel note (`system: true`) takes a shorter path (PC:2470-2475): it stores one `system` row in the buffer and returns, before the thread append and the speech claim, so step 1 does not apply to it, and its row is not posted as history (`historyTurns` leaves out `system` rows, PC:453-455). Where the buffer is the transcript on screen (a chat with no thread), drawing its row throws as in step 2.

**Reach: injected-only.** Every return of the vessel's route gives text (section 15).

## 2. Solution

**Rule.** If `response` is there and is not text, the answer is no reply. Nothing of it is stored, drawn, spoken or posted as history, and the line says that the answer could not be handled.

- **One check, before both store writes** and before the split between a vessel note and a reply, so it covers both.
- **After the thread is taken from the answer** (PC:2403-2466). His message is in that thread, so the next one still goes there.
- **The line is the one that shows today.** No new words.
- **An answer without text stays as it is.** An empty, missing or `null` `response` gives `(no response)`, and so do `0` and `false`; a vessel note keeps its own placeholder, `(personality command)`, in those cases.

**What the Captain sees** (by reading; no browser was measured)

| The answer's `response` | Today | Now |
|---|---|---|
| text | the reply | the same |
| empty, `null` or missing | `(no response)` (a vessel note: `(personality command)`) | the same |
| a reply that is not text, in a chat with a thread | the page goes blank | his message stays, and the line shows above the composer |
| a reply that is not text, in a chat that had no thread, when the answer names a thread | the line; the next message is refused | the line; the next message is sent |
| a reply that is not text, in a live 1:1 call | as in a chat with a thread | the same line, and, for a turn that is still current and whose voice reply has not started, the tile says "No reply came" |

A vessel note (`system: true`) whose `response` is not text takes the same check. Today its row is stored in the agent's buffer: in a chat with a thread nothing shows, and where the buffer is the transcript on screen (a chat with no thread) drawing it throws, as in section 1 (PC:2470-2475). Now nothing of it is stored and the line shows (T-3).

### Limits

- The line does not say what the vessel sent.
- If the vessel stored a reply as text in the thread, the transcript shows that row when the thread is read, beside the line. The vessel's store takes only text (`src/probos/routers/agents.py:4050-4060`).
- The other places that take a `response` from the vessel are not changed (sections 5 and 9).

### Rejected

- **`(no response)` for a value that is not text,** as the Ward Room does (`WardRoomThreadDetail.tsx:188`). It says in the crew member's name that they had nothing to say. F391 records that as a defect there.
- **`String(value)`.** An object would become `[object Object]` in the agent's name.
- **A check in the store actions.** They would drop the row silently, and the send would go on to its speech claim.
- **A check where the row is drawn.** The value would stay stored and still be posted as history.
- **An error boundary.** It is larger than this row, and the value would still be stored.

## 3. The change

The SEARCH occurs once in its file.

### `ui/src/components/profile/ProfileChatTab.tsx`

**PC-1.**

```
<<<<<<< SEARCH
      // AD-809: the /personality slash command returns {system: true,
      // response: "Personality set to ..."}. Render as a system note
=======
      // BF-1194 (#2034 F375): a `response` that is there and is not text is no reply. Nothing of it is stored: drawing such
      // a row throws, and the next message would post an agent's row as history (a `system` row is left out).
      if (data?.response && typeof data.response !== 'string') {
        showSendLine(ANSWER_NOT_HANDLED);
        return;
      }
      // AD-809: the /personality slash command returns {system: true,
      // response: "Personality set to ..."}. Render as a system note
>>>>>>> REPLACE
```

The `return` is inside the send's `try`, so its `finally` ends the send and the call's turn (PC:2535-2538). A body that is `null` passes the check and throws at `data.response` below, as before; the `catch` shows the same line.

## 4. Tests

Both blocks are in TA. It mounts the real tab on the real store, and its helpers are used as they are.

**TA-1.**

```
<<<<<<< SEARCH
 *  composer's own send path.
=======
 *  composer's own send path. BF-1194 (the last describe): an answer whose `response` is not text is no reply.
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
    expect(noticeText()).toBe(MOVED);
    expect(composer().value).toBe('typed draft');
  });
});
=======
    expect(noticeText()).toBe(MOVED);
    expect(composer().value).toBe('typed draft');
  });
});

describe('BF-1194 an answer whose response is not text is no reply', () => {
  /** The requests this case may make, each once. */
  let planned: string[];
  /** The case's chat answers, each naming `thread`, and its requests: the reads of a tab that opens, the two reads of the
   *  thread it shows, and one send for each answer. */
  const plan = (thread: string, ...answers: JsonValue[]): void => {
    chatAnswers = answers.map((answer) => ok({ ...answer, thread_id: thread }));
    planned = [
      'GET /api/voice/health',
      'GET /api/config',
      `GET /api/agent/${AGENT_ID}/chat/history`,
      `GET /api/agent/${AGENT_ID}/profile`,
      `GET /api/threads/${thread}`,
      `GET /api/threads/${thread}/messages?limit=200`,
      ...answers.map(() => `POST ${CHAT_URL}`),
    ];
  };
  /** Every request that is not a read. */
  const writes = (): string[] => vi.mocked(global.fetch).mock.calls
    .filter(([, init]) => (init?.method ?? 'GET') !== 'GET').map(([input]) => String(input));

  beforeEach(() => {
    planned = [];
    const double = vi.mocked(global.fetch);
    // The file's double answers any request, so one outside the plan is looked for here, in the double's own record. This
    // runs after the file's `afterEach`: the tab is gone by then, and a failure here skips none of that teardown.
    return () => {
      const left = [...planned];
      const outside = double.mock.calls
        .map(([input, init]) => `${init?.method ?? 'GET'} ${String(input)}`)
        .filter((request) => {
          const at = left.indexOf(request);
          if (at !== -1) left.splice(at, 1);
          return at === -1;
        });
      expect(outside, 'requests outside the plan').toEqual([]);
    };
  });

  it.each([
    ['a number', 42],
    ['true', true],
    ['an object', { text: 'Noted.' }],
    ['an array', ['Noted.']],
  ] as Array<[string, unknown]>)('T-1 [%s] nothing of it is stored, drawn or spoken, and the line says so', async (_kind, response) => {
    plan(OPEN, { response });
    await mount(OPEN, { tts: true });
    await expect(send('Report.', false), 'the page still draws after the answer').resolves.toBeUndefined();

    expect(writes(), 'premise: one message was sent, and nothing else').toEqual([CHAT_URL]);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(screen.getByTestId('chat-transcript').textContent).toContain('Report.');
    expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
    expect([composer().value, composer().disabled]).toEqual(['', false]);
    expect(mocks.speakResponse).not.toHaveBeenCalled();
  });

  it('T-2 in a chat that had no thread, the next message goes to the thread the answer named, with his words alone as history', async () => {
    plan('dm-new', { response: 42 }, { response: 'Noted.' });
    await mount(null);
    await send('Report.', false);
    expect(writes(), 'premise: the first message was sent').toEqual([CHAT_URL]);
    expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(draftOf('dm-new')?.error).toBe(NOT_HANDLED);

    await send('Again.', false);
    expect(chatPosts()).toHaveLength(2);
    expect(chatPosts()[1]).toMatchObject({
      message: 'Again.', thread_id: 'dm-new', history: [{ role: 'user', text: 'Report.' }],
    });
    expect(conversation()).toEqual([
      { role: 'user', text: 'Report.' }, { role: 'user', text: 'Again.' }, { role: 'agent', text: 'Noted.' },
    ]);
    expect(draftOf('dm-new')?.error ?? null).toBeNull();
  });

  it('T-3 a vessel note that is not text is not stored either', async () => {
    plan(OPEN, { system: true, response: 42 });
    await mount(OPEN);
    await send('/personality formal', true);
    expect(writes(), 'premise: one message was sent').toEqual([CHAT_URL]);
    expect(conversation()).toEqual([{ role: 'user', text: '/personality formal' }]);
    expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
  });

  it.each([
    ['missing', {}],
    ['null', { response: null }],
  ] as Array<[string, JsonValue]>)('T-4 [%s] an answer without a response is still the agent\'s empty reply, with no line', async (_kind, fields) => {
    plan(OPEN, fields);
    await mount(OPEN);
    await send('Report.', false);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Report.' }, { role: 'agent', text: '(no response)' }]);
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| T-1, 4 runs | `resolves`: the send's `act` rejects with the error of the draw (`text.split is not a function`) |
| T-2 | the conversation after the first answer: it holds a second row with 42 |
| T-3 | the conversation: it holds a `system` row with 42 |
| T-4, 2 runs | none: they pass on the base and guard today's behaviour |

- **No hang.** Every answer is there before its message is sent, and the file's `flush` is bounded.
- **After T-1 fails on the base** React has unmounted the tab. The file's `afterEach` then resets the controller, the stores and the network.
- **Timers of the code under test that the new cases reach** (by reading). All three run on the file's fake timers:
  - PC:438, the 15 s limit of the thread read, in every case. The read's `finally` clears it (PC:446) when the answer comes, which is at once. The unmount aborts a read that is still open.
  - PC:1671, the transcript's scroll frame, in T-2 (second answer) and T-4, where a reply follows his row. The effect's cleanup cancels it at the next row or at the unmount. If it runs first, it only moves the scroll position.
  - `conversationController.ts:837` and `:835`, the open mic's look once a second after a spoken turn, in T-3 alone. The unmount disarms the open mic, which clears it (`:852`), and the file's `afterEach` resets the controller too.
- **Timers and microtasks that they do not reach:**
  - Room only: PC:2339, the timed reveal of replies.
  - Session band only, after a notification or a retry of blocked work: PC:1334, 1335, 1412, 1415.
  - A press of the microphone: PC:552, 1861, 1865, 1870, 3329.
  - Speech that starts or ends: PC:822, 840 and `speechPlaying.ts:56`. No case starts speech, and `voice.ts` is a double.
  - A pause in his speech: PC:625. No case sends one.
  - A change of the speech model's status: PC:708 and `conversationController.ts:583`. The status stays `idle`.
  - A second transcript read while one is open: PC:1152. A draft from a starter chip: PC:1978.
  - A live call: `callStatus.ts:129`. A running tool: `LiveToolProgress.tsx:26`.
  - An arm without `replyActive`, or one that loses the microphone to a press: `conversationController.ts:804, 906`.
- **Requests.** Each case has a plan, and each request in it may be made once:
  - When the tab opens: `GET /api/voice/health`, `GET /api/config`, `GET /api/agent/<id>/chat/history` and `GET /api/agent/<id>/profile`.
  - For the thread it shows: `GET /api/threads/<thread>` and `GET /api/threads/<thread>/messages?limit=200`. T-1, T-3 and T-4 make them when the tab opens, T-2 after the first answer names the thread.
  - One `POST` to the chat route for each answer the case gives.
- **A request outside the plan fails the case:** one that is not listed, one beyond the number that the plan lists (each read once; the chat `POST` once for each answer that the case gives, so twice in T-2 and once in each other run), and one whose failure the page catches: the check reads the double's own record. The tab has no poll or heartbeat, so there is none to allow.
- **The check runs after the case and after the file's `afterEach`.** So it is never the first failure in the table above, and by reading no case makes a request outside its plan on the base. The file's double still answers a request it does not list with `{}`, because the file's other 55 runs share it.
- **Already covered in this file:** a text reply (O-1), an empty text (F-5), a vessel note in text (O-5) and an answer that is not JSON (F-3).

**No browser row.** No supported path of the vessel was found in which `response` is not text (by reading, section 15; not measured in a browser). The rule depends on no layout, focus or real network, and T-1 draws the real tab with the real React.

## 5. Enumeration

**The class:** production code that takes `response` from an answer or event of the vessel. `\.response\b` over `ui/src` without tests gives 12 lines. Four of them (`CrewCollaborationPanel.tsx:700, 701, 722, 731`) read a typed outcome object and are not of the class. The other eight:

| Where | A value that is not text |
|---|---|
| PC:2472, 2476 | this change |
| PC:1513, the call greeting | `reply.startsWith` throws (PC:1516) before the store writes, and the `catch` opens the call quietly |
| `WardRoomThreadDetail.tsx:188` | checked; becomes `(no response)` (F391) |
| `conversationController.ts:717` | made into text by `String(...)`. The one production arm gives `submitTranscript` (PC:2636), so this branch does not run |
| `IntentSurface.tsx:538`; ST:3889, 3898 | stored as it is: section 9 |

**The readers of a stored row's text** that this send reaches: PC:287 (drawn), PT:295 and 306 (the speech claims) and PC:2079 (history). After this change none of them gets a value that is not text from this send. The room's path checks its replies before it stores them (PT:53, 82).

## 6. Mutation table

12 rows, all in PC. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.response && typeof data.response === 'bigint') {` | T-1, T-2, T-3 |
| 2 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.response && typeof data.response !== 'string' && !Array.isArray(data.response)) {` | T-1 [an array] |
| 3 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.response && typeof data.response === 'object') {` | T-1 [a number], T-1 [true] |
| 4 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.response && typeof data.response !== 'string' && typeof data.response !== 'object') {` | T-1 [an object], T-1 [an array] |
| 5 | `if (data?.response && typeof data.response !== 'string') {` | `if (typeof data?.response !== 'string') {` | T-4 [missing], T-4 [null] |
| 6 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.response !== undefined && typeof data.response !== 'string') {` | T-4 [null] |
| 7 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.system !== true && data?.response && typeof data.response !== 'string') {` | T-3 |
| 8 | `if (data?.response && typeof data.response !== 'string') {` | `if (data?.response && typeof data.response !== 'string') data.response = ''; if (data === undefined) {` | T-1, T-2, T-3 |
| 9 | `showSendLine(ANSWER_NOT_HANDLED);` | `void showSendLine;` | T-1, T-2, T-3 |
| 10 | `showSendLine(ANSWER_NOT_HANDLED);` | `showSendLine(NO_ANSWER);` | T-1, T-2, T-3 |
| 11 | `showSendLine(ANSWER_NOT_HANDLED);` | `showSendLine(ANSWER_NOT_HANDLED); useStore.getState().addAgentMessage(requestAgentId, 'agent', data.response);` | T-1, T-2, T-3 |
| 12 | `showSendLine(ANSWER_NOT_HANDLED);` | `showSendLine(ANSWER_NOT_HANDLED); useStore.getState().appendThreadMessage(requestThreadId ?? '', { id: 'm', role: 'agent', text: data.response, timestamp: 0 });` | T-1 |

- **Row 1** never matches a JSON value, so it is the base. **Row 8** treats the value as an empty text.
- **Rows 11 and 12** simulate a leaked buffer write and a leaked thread write, respectively, inside the rejection branch; they do not move the check.

The campaign runs once, on the reviewed tree. Its baseline is TA (63 runs), and every row runs TA. Record the base tree and the sha256 of PC and TA.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in PC, PT, ST or TA since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of PC and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA and Run B, and the whole suite's base after batch 9.

| Run | Files |
|---|---|
| A (1) | TA |
| B (32) | the 26 other files of `rg -l '\bresponse:' ui/src -g 'ProfileChatTab*.test.tsx'` (27 with TA), and the six other tests that read PC as text: `ProfileChatTab.ad1075`, `ProfileChatTab.a2ui`, `ProfileChatTab.voicewave`, `ProfileChatTab.threadTranscript`, `voice.balancedEnd`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. No file is expected to rise. A rise in TA or in a file of Run B goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 63 run, 6 fail and 57 pass, each fail at the assertion of section 4, no hang |
| M2 | PC-1; Runs A and B | A 63 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 12 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- A reply in text, an answer without text, and a vessel note in text.
- An answer that is not OK, a refusal, a policy denial, and an answer that is not JSON (BF-1102, BF-1111, BF-1137), and all their words.
- The thread that the answer names, its title and the call's speaker.
- The room's path, the call greeting, PT, ST, the open mic and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F375 on #2034.

**New row for #2034,** after a duplicate search of the issue's body and comments (`hxi_chat_history`, `chatHistory`, `IntentSurface`, `not text`). It is pre-existing and by reading.

1. **The command line stores a truthy answer that is not text, and drawing it throws** (P2, injected-only; size: small).
   - `ui/src/components/IntentSurface.tsx:538-552` stores `data.response` or `data.reflection` as it is (a result's `output` is joined into text first, `:540-542`), and `:508-512` does the same with the `text` of a crew reply that has no `status` (one that has a status is made into text). ST:3889 and ST:3898 do it with the `message` or `response` of four self-modification events.
   - The row is drawn by `AgentMarkdown` (`IntentSurface.tsx:1141`), and react-markdown 10.1.0 throws on a value that is not text and is not empty (`lib/index.js:286-299`: it takes `options.children || ''` and then checks the type); `0`, `false` and `null` draw as nothing.
   - The history is also kept in the browser (ST:3357-3363) and read back without a check (ST:1823-1824), so a reload brings the row back until a fresh boot of the vessel removes the stored copy (ST:3466-3468).

**Unchanged row:** F391 (the Ward Room's `(no response)`).

**For the main lane (vessel):** nothing that this change needs.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. No `response` that is there and is not text reaches a store write, a draw, a speech call or a later request from this send.
2. The check covers a reply and a vessel note, and comes after the thread is taken from the answer.
3. An empty, missing or `null` `response` behaves as on the base.
4. The send and a call's turn end on the new path.
5. T-1 to T-3 fail on the base at the assertion of section 4, T-4 passes there, no case makes a request outside its plan, and no case leaves a mounted tab or a real timer.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1194, claimed on #2173 (`8253697093`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1194 -- a reply that is not text is not stored as the agent's words (<date>, #2034 F375)
- **The rule.** In the profile's 1:1 chat, an OK answer whose `response` is there and is not text is no reply. Nothing of it is stored, drawn, spoken or posted as history, and the line above the composer says that the vessel answered and this page failed to handle the reply. The same holds for a vessel note.
- **Where.** One check in the send, before both store writes and after the thread is taken from the answer, so the next message still goes to that thread.
- **Not `(no response)`,** which the Ward Room writes in this case: that says in the crew member's name that they had nothing to say. An empty, missing or `null` `response` still gives it here, as before (a vessel note keeps `(personality command)`).
- **Reach.** Injected-only: by reading, every return of the vessel's route gives text.
- **What it does not cover.** The line does not say what the vessel sent. If the vessel stored a reply as text in the thread, the transcript shows that row when the thread is read, beside the line. The command line still stores an answer that is not text.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1194 (<date>), #2034 -- a reply that is not text is not stored as the agent's words.**`
  - It keeps the last two bullets of the DECISIONS entry whole. Remaining: the row of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: an answer that is not text is not shown as the crew member's words`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1194: a reply that is not text is not stored as the agent's words (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1194 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - If the vessel ever answered a message in a crew member's 1:1 chat with something that is not text, the page could store it as the crew member's words, and drawing it could fail.
  - Now nothing of such an answer is stored. The Captain's message stays, and the line above the composer says that the vessel answered and this page failed to handle the reply. The next message goes to the same chat.
  - The vessel is not known to send such an answer, so nothing looks different. An answer without text still shows as `(no response)` (a vessel note: `(personality command)`).
  - No request body changes for an answer in text.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,756** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,748 passed, add 8 passed and no file to it.

**The Captain:** no live check. The vessel does not send such an answer.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the line of BF-1137. Not adopted: the Ward Room's `(no response)` (BF-1143, F391).

**External.** None searched: this is one type check on an answer of our own vessel.

**Blind spots that the row does not name**

- The bad row is also posted as history with the next message (T-2).
- The rejection check also covers vessel notes, which take a shorter path (T-3).
- The first throw is inside the send's `catch`, so today's line shows even though the rows are stored.

## 15. Verified Against Codebase (2026-12-31, tree `5fa024aca`)

| Claim | Line |
|---|---|
| the line's words; its writer; the `catch` and the `finally` | PC:459; 2055-2059; 2533-2538 |
| the thread from the answer; the note; the reply and its two writes; the speech claim | PC:2403-2466; 2470-2475; 2476-2490; 2503-2508 |
| the draw; the row's body | PC:286-287; 2954 |
| the history of the next message, taken from the buffer | PC:453-455, 2075-2083 |
| the greeting | PC:1504-1543 |
| the text readers of a claim | PT:295, 306 |
| the store writes without a text check | ST:2438-2447; 2619-2624 |
| "No reply came" for a turn that ends without a reply | `ui/src/components/profile/callStatus.ts:51, 89, 150-156` |
| the vessel's reply is text | `src/probos/routers/agents.py:3891-3920` (`str(...)`, formatted text or a notice); `src/probos/cognitive/dm/reply_pipeline.py:2823-2824`; `src/probos/dm_reply.py:77, 839` (a subclass of `str`) |
| the route's other answers are text | `agents.py:3013, 3211, 3509, 3520`; `src/probos/cognitive/commands/mode_command.py:145-146` |
| `history` is typed as text | `src/probos/api_models.py:183` |
| React's `act` rejects with an error of a render that nothing caught | `react-dom` `cjs/react-dom-client.development.js:9420-9428`; `react` `cjs/react.development.js:858-864` |
| react-markdown throws on a truthy value that is not text (`0`, `false` and `null` become an empty text) | `react-markdown` `lib/index.js:286-299` |
| `strict`; the tests are type-checked | `ui/tsconfig.json:14, 21` |
| the cleanup that a `beforeEach` returns runs after every `afterEach`, and a throw in it fails the case | `@vitest/runner` 4.1.12 `dist/chunk-artifact.js:2974-2976`, and `callCleanupHooks` at `:2867` (read in the main checkout's installed packages) |
| the double's own record is still there when that cleanup runs | TA:183 (the double is a `vi.fn`), TA:397 (the file's `beforeEach` installs it) and TA:404-409 (the `afterEach`: `cleanup`, the resets, `vi.useRealTimers()` and `vi.unstubAllGlobals()` at `:409`, which restores the global and does not reset the `vi.fn`); `ui/vitest.config.ts:6-16` (no `clearMocks`, `mockReset` or `restoreMocks`); `ui/src/test/setup.ts:34` (its one hook resets stores and queues, not mocks) |
| the reads of the plan, and that none is sent twice | PC:673 (`/api/voice/health`), PC:1741 (`chat/history`) and PC:1992 (`profile`); `LiveToolProgress.tsx:23`, mounted once (PC:2840), with `useSettingsStore.ts:267-270` (`loadSnapshot` skips when `loaded`) and `:192` (`/api/config`); `threadApi.ts:810-814` (`repairThreadMessages`, `messages?limit=200`, called at PC:1088) and `:604` (`getThread`, called at PC:1000-1003 for a progress thread only and at PC:2449 for a thread the tab did not hold); `GroupChatHeader.tsx` has no `useEffect` and no `fetch` |

### Absence Verified

- **No error boundary.** `componentDidCatch`, `getDerivedStateFromError` and `ErrorBoundary` over `ui/src`: 0. One `createRoot(` in production (`main.tsx:34`).
- **No test of the tab answers with a literal `response` that is not text.** `response:` followed by a digit, a bracket, `true`, `false`, `null` or `undefined` over the tests of `ui/src`: 9 lines in 4 files. None is a test of the tab. The one chat answer among them is the Ward Room's P-13 (`WardRoomSends.bf1143.test.tsx:257`).
- **No test that reads PC as text pins this region.** `ProfileChatTab.tsx?raw`: 7 test files. `singleEntry.guard.ad1308.test.ts:9` also globs it. In these 8 files `data.response`, `AD-809`, `showSendLine` and `ANSWER_NOT` give 0.
- **The tab sends no write when it is opened.** `method: 'POST'` and its kin, and `jsonPost(`, in PC: the greeting, the two sends and an upload (PC:1507, 2188, 2385, 2725). None runs on mount.
- **The anchors occur once.** `AD-809: the /personality slash command returns` in PC: `:2467`. The TA-1 line: `:2`. The TA-2 text: `:1010-1013`; the two other lines with `toBe(MOVED)` (`:905`, `:982`) are followed by the end of their case.
- **The number is free.** `BF-1194`, `bf1194` and `bf-1194` over this tree: 0. `git log --all --grep=BF-1194`: 0.
- **The tracker anchors occur once.** `^## Era V` followed by a space in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The package lines were read in the main checkout's installed packages, because this tree has none. The 55 runs of TA, the red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f208` on the branch `fix/bf-1194-a-reply-that-is-not-text-is-not-stored-as-the-agents-words-20261231`, cut from `origin/main` `d18492278a50` (the merge of the main lane's pull request #2357, merged on 2026-12-31 at 15:51:46Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`), and merged, with the other items of batch 10 (BF-1193, BF-1194 and BF-1195), into the batch branch `fix/bf-1193-bf-1194-bf-1195-the-hxi-batch-10-20261231`, cut from `origin/main` `4c1af4ebbda4d418c475a8ada103c2c70ff9e4a9` (the merge of batch 9's pull request #2360, merged 2026-12-31 at 19:30:49Z; its `ui` tree is `144746219251bb40846f191eca704db3da3194d1`) by three merge commits (`a89c83bce` for BF-1193, `141749baf` for BF-1194 and `b281345ed` for BF-1195; the batch's `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, which differs from `144746219251` only by the 8 `ui/` paths of the three items; no merge conflict arose), and then the gated head `e5c511c4e8b916926fbbc06e7ca55d382f36ea54` of the main lane's pull request #2361 (the must-know list, a reply's named source and ages in the review prompt: 37 paths, none of them under `ui/`; opened 2026-12-31 at 21:06:49Z and still open when this merge was made) by a fourth merge commit, `901af5a70` (made at 21:07Z, after the documents were committed), so that this branch's own broad gate runs on a head that already holds that move; the two trackers (`PROGRESS.md` and `DECISIONS.md`) and the ledger pair conflicted at the top, where both lanes add their entries, and were merged with the main lane's entries first (a script proved that each tracker is exactly the union of the two sides, and the ledger pair was regenerated by `scripts/gen_ad_ledger.py`, which reads current); no other path conflicted, and the batch's `ui` tree stays `ccd6c480ce87`. One change for #2034 (F375): **BF-1194**: a reply that is not text is not stored as the agent's words. UI and documents only; no new AD number. The number BF-1194 was claimed on #2173 (`8253697093`, which names the range BF-1190 to BF-1195), and the main lane confirmed the range (`8254208895` at 12:39Z and `8256798610` at 14:32Z); the orchestrator enumerated the BF numbers on 2026-12-31 at 17:53Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b10-bf1194.txt` in the lane's files): BF-1194 stood in no git subject and in no prompt file (the highest in each is BF-1193), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927), and no note of #2173 names it except through that range; the notes of #2173 name BF-1187 to BF-1189 and BF-1196 and higher as the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1194-a-reply-that-is-not-text-is-not-stored-as-the-agents-words.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice by the orchestrator and the Architect: revision 1 after contract review round 1 (one P3 and five P4 findings of ordinary reach, all verified and adopted: the new cases reused a double that accepts any request that it does not list; the three steps of section 1 and the table of section 2 described a vessel note, an object that cannot be turned into text, a chat without a thread and a call tile more broadly than the code does; the census of timers named the wrong focus targets; rows 11 and 12 were called relocations of the check; and the filing's row misstated what the command line stores and when react-markdown throws: the orchestrator repaired the text of those places and the Architect rewrote the new describe's request plan, the comment of PC-1 and the census of timers, and the orchestrator then made property 5 of section 10 and the table of section 15 say what the plan checks, after reading the lines of three premises of that check: the order in which Vitest runs a cleanup, what the file's `afterEach` leaves of the double, and the requests that the tab makes) and revision 2 after round 2, a review of the delta (three P4 text findings, adopted: the sentence on a second request of the same kind did not hold for T-2, whose plan lists two chat sends; the table of section 2, the pull request's history sentence and the blind-spot line still described a vessel note, a chat with no thread and a non-text answer more broadly than the code does; and the table of section 15 kept the old statement about react-markdown). No block changed in revision 2. The contract was committed before the code, as `6965de2c7` (revision 2) at 17:54:10Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1194: a reply that is not text is not stored as the agent's words.** In the profile chat's 1:1 send (`ProfileChatTab.tsx`, PC) the vessel's OK answer was taken as `data.response || '(no response)'` without a look at its type. A `response` that is there and is not text (a number, `true`, an object or an array) was written to the agent's buffer and to the thread on screen; the speech claim threw, and drawing the row threw at `text.split` (PC:287 on the base), outside the send's `catch`, so by reading the page went blank (`ui/src` has no error boundary); in a chat that had no thread the row was not drawn if the answer named a thread, and the next message posted it as `history`, which the vessel types as text (`api_models.py:183`), so by reading it refuses the message. Now one check, after the thread is taken from the answer and before the vessel-note branch, ends such an answer: `if (data?.response && typeof data.response !== 'string') { showSendLine(ANSWER_NOT_HANDLED); return; }`, so nothing of it is stored, drawn, spoken or posted, the send and a call's turn end in the existing `finally`, and the line that shows is the one that already shows ("The vessel answered, but this page failed to handle the reply."). An empty, missing or `null` `response` behaves as before (`(no response)`, and a vessel note keeps `(personality command)`), and a vessel note whose `response` is not text takes the same check. Reach: injected-only: by reading, every return of the vessel's route gives text (the contract's section 15). Limits, as the contract states them: the line does not say what the vessel sent; if the vessel stored a reply as text in the thread, the transcript shows that row when the thread is read, beside the line; the other places that take a `response` from the vessel are not changed (a row of its own); and only jsdom was measured, no browser.
- **The files.** Production (1): `ui/src/components/profile/ProfileChatTab.tsx` (3,856 to 3,862 lines, +6 and -0; PC-1). Tests: 1 existing file changed, `ui/src/components/profile/__tests__/ProfileChatTab.openMicSend.bf1135.test.tsx` (TA, 1,013 to 1,111 lines, +99 and -1; TA-1 and TA-2): 8 new runs (T-1 with four `it.each` cases, T-2, T-3 and T-4 with two) in a new describe at the end of the file, 63 runs in the file; no existing case changes and none is retired. Two paths in all, 105 insertions and 1 deletion (the commit `f07fb179e` at 19:26:11Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 and TA-2, then PC-1, checked by hash (16 tool calls, 3 of them edits). The orchestrator compared the hashes itself, on the work tree and again on the commit: `ProfileChatTab.tsx` `645A0426AE045A1A779D7D7E7B7A5467A24FB1EB9467D907668C336A14A71342` (the base's is `F552AADDC38FE2A627536C82F383E1C3CBCBEB955F6DE0B6026E8756B4A2C45B`) and TA `0AFC88FC0D20A2278F5C42E5D359C0A17CB5B5E2D5854F75CCCEFC0AFD3C22F8` (the base's is `18DCCD7280FE070A035E7B9AEC47FD0803B7D2CFA87D32EDEFC1BBBB9F454746`). The block checker read revision 2 CLEAN (1 production block, 2 test blocks, 1 tracker block, 0 new files, 4 SEARCH/REPLACE pairs, 12 mutation rows).
- **Not changed,** as the contract's section 8 lists: a reply in text, an answer without text, and a vessel note in text; an answer that is not OK, a refusal, a policy denial and an answer that is not JSON, with all their words; the thread that the answer names, its title and the call's speaker; the room's path, the call greeting, `profileTranscript.ts`, `useStore.ts`, the open mic and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (63 runs, 8 of them new); **B** = thirty-two neighbouring files that mount the tab (`ProfileChatTab.bf292` 10 runs, `ProfileChatTab.personality` 2, `ProfileChatTab` 8, `ProfileChatTab.threadId-prop` 4, `ProfileChatTab.threadId` 3, `ProfileChatTabVoice` 10, `ProfileChatTab.ad1062` 12, `ProfileChatTab.ad1291.e2e` 3, `ProfileChatTab.audioControl` 46, `ProfileChatTab.bf1027` 23, `ProfileChatTab.bf1088` 4, `ProfileChatTab.bf664` 18, `ProfileChatTab.bf718` 28, `ProfileChatTab.bf720` 5, `ProfileChatTab.bf918` 11, `ProfileChatTab.callGreeting.bf1023` 8, `ProfileChatTab.callStatus.ad1434` 17, `ProfileChatTab.crewScope.f264` 10, `ProfileChatTab.crewScope.f9` 15, `ProfileChatTab.crewSession` 28, `ProfileChatTab.crewSpeech.bf1148` 15, `ProfileChatTab.groupReplyIdentity` 25, `ProfileChatTab.groupsend` 12, `ProfileChatTab.pressLease.bf1107` 10, `voice.balancedEnd` 10, `ProfileChatTab.a2ui` 14, `ProfileChatTab.ad1075` 7, `ProfileChatTab.pressStop.bf1025s2a` 49, `ProfileChatTab.safeText.ad1202` 5, `ProfileChatTab.threadTranscript` 92, `ProfileChatTab.voicewave` 11 and `singleEntry.guard.ad1308` 4), run in three groups of 12, 12 and 8 files. **The base** is the tree of `6bd4c238e` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree `10c045679675` equals that of `origin/main` `d18492278a50`; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1194` of the lane's files, the last two holding the three groups of B as their sections B-1, B-2 and B-3; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b10` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (19:15:28Z) | exit 0 (22.9 s, peak 1,550 MB) |
| The red table (TA over the base's code, 19:16:01Z) | **A: 63 run, 6 failed and 57 passed**, exit 1 (10.1 s, peak 461 MB), with no hang, each failure at the assertion the contract names: the four runs of T-1 reject with `TypeError: text.split is not a function` where the page should still draw, and T-2 and T-3 find the extra row in the conversation (an agent row and a system row); the 57 runs that pass on the base are the file's 55 earlier runs and the 2 runs of T-4, which the contract says pass there |
| Green on the candidate (19:16:25Z) | **A 63 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (9.3 s, peak 477 MB) |
| B on the base (19:16:50Z, 19:17:33Z and 19:18:21Z) | **519 passed** (32 files in three groups: 143, 184 and 192 runs; 38.9, 43.4 and 24.2 s, peaks 638, 503 and 459 MB), 88 `stderr |` headers, 110 `not wrapped in act` lines in 6 files (59 in `ProfileChatTab.bf292`, 3 in `ProfileChatTabVoice`, 2 in `ProfileChatTab.bf664`, 22 in `ProfileChatTab.bf918`, 1 in `ProfileChatTab.crewScope.f264` and 23 in `ProfileChatTab.crewSession`) |
| B on the candidate (19:18:59Z, 19:19:48Z and 19:20:37Z) | **519 passed** (the same three groups: 39.7, 43.8 and 24.4 s, peaks 629, 510 and 469 MB), each file's passed, failed and skipped counts equal to the base's, the same 88 headers and the same 110 act lines in the same 6 files |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 over a baseline of 63 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f208`, at the contract's commit `6965de2c7` with the candidate's two files staged, which the commit `f07fb179e` holds exactly; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of `ProfileChatTab.tsx` that the cases its cell names are to kill. **It ran once, as 13 runs (the baseline and 12 rows) from 19:21:27Z to 19:25:27Z (the campaign's start and exit stamps in the chain's log): the baseline passed 63 of 63, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1194.json` in the lane's files (the runner's log is `campaign-run.log`; the campaign copy of the contract, `contract-r2-campaign.md`, differs from revision 2 only by the file column that the runner reads). Row 1 is the base's check that never matches a JSON value, and rows 8 to 11 (an empty text, no line, the wrong line, and a leaked buffer write) fail the same six runs, T-1, T-2 and T-3; row 2 spares an array and fails only T-1 [an array]; row 3 takes an object for the only non-text and fails four runs; row 4 spares an object and an array; rows 5 and 6 take the missing and `null` `response` for non-text, which only T-4 sees; row 7 skips a vessel note, which only T-3 sees; and row 12, a leaked thread write, fails five runs.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 63 runs | none (baseline) | none | 63 passed (63) | none |
| 1 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, T-2, T-3 | 6 failed, 57 passed (63) | **T-1**, **T-2**, **T-3** |
| 2 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1 [an array] | 1 failed, 62 passed (63) | **T-1** |
| 3 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1 [a number], T-1 [true] | 4 failed, 59 passed (63) | **T-1**, T-2, T-3 |
| 4 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1 [an object], T-1 [an array] | 2 failed, 61 passed (63) | **T-1** |
| 5 | `ui/src/components/profile/ProfileChatTab.tsx` | T-4 [missing], T-4 [null] | 2 failed, 61 passed (63) | **T-4** |
| 6 | `ui/src/components/profile/ProfileChatTab.tsx` | T-4 [null] | 1 failed, 62 passed (63) | **T-4** |
| 7 | `ui/src/components/profile/ProfileChatTab.tsx` | T-3 | 1 failed, 62 passed (63) | **T-3** |
| 8 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, T-2, T-3 | 6 failed, 57 passed (63) | **T-1**, **T-2**, **T-3** |
| 9 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, T-2, T-3 | 6 failed, 57 passed (63) | **T-1**, **T-2**, **T-3** |
| 10 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, T-2, T-3 | 6 failed, 57 passed (63) | **T-1**, **T-2**, **T-3** |
| 11 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, T-2, T-3 | 6 failed, 57 passed (63) | **T-1**, **T-2**, **T-3** |
| 12 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1 | 5 failed, 58 passed (63) | **T-1**, T-3 |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1193-bf-1194-bf-1195-the-hxi-batch-10-20261231` at `b281345ed3ed4eda9014f5a7c02d69a23d9fd48f` (its `ui` subtree `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`; against `origin/main` `4c1af4ebbda4` (the merge of batch 9's pull request #2360), whose `ui` subtree is `144746219251bb40846f191eca704db3da3194d1`, eight `ui/` paths differ). The merge of the main lane's gated head into the batch branch (the fourth merge commit `901af5a70`, made after this run) holds no `ui/` path, so the batch's `ui` subtree is still `ccd6c480ce87`; that does not make this run a measurement of the merged tree: four test files of the suite (`BridgeFaults.test.tsx`, `ownedStepsApi.test.ts`, `ApprovalWave.test.tsx` and `IntentSurface.bf812.test.tsx`) start a Python process with the work tree's `src` on `PYTHONPATH`, and the merge brought in changes under `src/` (18 paths); the pull request's CI runs the whole UI suite on the merge ref. `npx tsc -b` there: exit 0 (29.4 s, peak 1,328 MB; the ledger `tsc-guarded.csv`, 19:51:08Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together with the type check (the host had 32 logical processors and no gate of either lane; the main lane's single-process Python test streams, which it had announced on the coordination issue, ran beside it), after the start note on the coordination issue (`8263949719`) and each after a read of that issue (shards at 19:50:36Z, 19:50:36Z and 19:50:36Z; the commit charges read at their starts: 60.7%, 60.7% and 60.6%): **628 files, 7,785 passed and 1 skipped** (shard 1: 210 files and 2,455 passed, 517.6 s, peak 1,399 MB; shard 2: 209 files and 2,802 passed, 550.3 s, peak 1,265 MB; shard 3: 209 files and 2,528 passed and 1 skipped, 500.7 s, peak 1,447 MB). The base is that `ui` subtree `144746219251`, on which the whole-suite run of the previous batch measured **628 files, 7,748 passed and 1 skipped**; this batch adds 37 runs and no file (BF-1193 2 runs, BF-1194 8 runs and BF-1195 27 runs, each in an existing file), and 628 files and 7,748 + 37 passed are the measured 628 and 7,785. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row, because no supported path of the vessel was found in which `response` is not text, the rule depends on no layout, focus or real network, and T-1 draws the real tab with the real React. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (one P3 and five P4 findings, all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (three P4 text findings, all verified; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 11,779 bytes), run on the staged diff (index tree `92b4452c2a4f8d0603512896fad2f1f1cede9b4b`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It derived the first failing assertion of each new run on the base from the base's code (TA:1062, :1078 and :1097, the assertions that the red run then showed), confirmed from the installed React source that an uncaught render error rejects an async `act` (`react-dom-client.development.js:9420-9428`, `react.development.js:858-864`) and from Vitest 4.1.12 that a returned `beforeEach` cleanup runs after `afterEach` (`chunk-artifact.js:2974-2976`) and that `unstubAllGlobals()` leaves the double's call record, counted 55 earlier runs and 8 new ones, checked that the plan of each case matches the requests that the tab makes and that T-2's plan allows both chat sends, found each of the 12 mutation anchors once, traced the production mounts (`AgentProfilePanel.tsx:879`, `CompactApp.tsx:260` and `MobileShell.tsx:268`) and the typed and spoken sends to `sendText`, and enumerated Run B's response-bearing files without finding a reason to expect a changed result.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the one row of the contract's section 9: the command line stores a truthy answer that is not text, and drawing it throws (P2, injected-only: `IntentSurface.tsx` stores `data.response` or `data.reflection` as it is, react-markdown throws on a value that is not text and not empty, and the history is also kept in the browser and read back without a check). Row F375 is repaired by this change; row F391 (the Ward Room's `(no response)`) is unchanged. #2034 stays open.
