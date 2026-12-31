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
