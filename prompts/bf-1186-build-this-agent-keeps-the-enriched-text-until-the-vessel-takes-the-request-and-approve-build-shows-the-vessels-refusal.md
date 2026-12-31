# BF-1186 -- Build This Agent keeps the enriched text until the vessel takes the request, and Approve Build shows the vessel's refusal

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (five findings to repair and two to record) and round 2, the review of the delta (two text findings: the chat shows 30 messages and keeps 50, and the Limits' claims about the lines that a pending request and a card that has left the page add). The Architect wrote the code and test hunks of round 1 (the role of the event's line, the draft count and the row's id, E-4, E-5, X-1, the teardown) and the places that they make stale.
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the code review (one P3 finding: the E cases left timers of the chat pending). The Architect (`claude-architect`, Claude Code, Opus 5.6) wrote the hook of the E cases and the places that it makes stale. Only TB-3 and the text about it changed.

**Status:** revision 1c, after the review of the code
**Issue:** #2034 (F418 and F421). It stays open.
**Depends on:** BF-1150 (merged). BF-1185 also changes `IntentSurface.tsx`, in another region; the two apply in either order.
**Tests:** 17 new runs in 1 existing file. No existing case changes and none is retired. The shared teardown gains a wait after a failed case, and the E cases get a teardown of their own that waits 200 ms.
**Tree of every anchor:** `HEAD:ui` = `e7d4c0628dd3e39023d793d59c0674a09efe54e6` (read at `498d4333846242e1acd6e31ed6f91db82e87ba20`). The orchestrator re-anchored on the merged tree `bd997892df5f0cc21c2659dd952ceb0ff0b79aaf` on 2026-12-31: its `ui` tree is the same, and of the vessel files that this prompt cites only `src/probos/runtime.py` moved (one line later from its line 132 on, so its cite in section 1 is `:2017-2033`).

## 0. Scope

Two buttons of the main chat. Build This Agent no longer throws the enriched text away before the vessel answers. Approve Build reads the vessel's answer, which it drops today. UI only.

**Short names:** **CR** `ui/src/store/chatCardRequests.ts`; **IS** `ui/src/components/IntentSurface.tsx`; **BW** `ui/src/components/bridge/bridgeWrites.ts`; **ST** `ui/src/store/useStore.ts`; **BU** `src/probos/routers/build.py`; **CH** `src/probos/routers/chat.py`; **TB** `ui/src/__tests__/IntentSurface.cardAnswers.bf1150.test.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| CR-1 to CR-4, IS-1 to IS-8, TB-1 to TB-4 | 17 | 14 fail, 3 pass; the 28 runs of BF-1150 pass | 28 | 627 files, 7,714 passed |

The row F421 says "Execute build". The button reads "Approve Build" (IS:1422); "Executing build: ..." is the line that the chat adds (IS:953).

## 1. Problem

| Premise | Evidence |
|---|---|
| Build This Agent starts the request and in the same press clears the form, the enriched text and the typed guidance | IS:1297-1306 |
| The button is drawn only while there is an enriched text, so it leaves with the press and its focus is lost | IS:1281 |
| `sendFromCard` returns nothing, so its caller cannot know the outcome | CR:91-111 |
| The self-mod route answers a 200 in both cases: `status: 'error'` with words under `response` when self-modification is off, else `status: 'started'` after it scheduled the design | CH:1461-1469 |
| Approve Build adds its line, sends the request and does not read the response; only a rejected `fetch` adds a line | IS:952-969 |
| The build route runs nothing. It emits a `build_failure` event, catches a failure of that emit, and answers 200 with `status: 'error'` and its reason under `message` | BU:105-133 |
| The chat shows the event's `message`, which is `Build not executed: ` and the same reason | BU:125; ST:3988-3992 |
| The event does not always reach the page: the stream can be down, and the vessel drops an event when its queue is full or the frame does not fit | `src/probos/ws_event_stream.py:416-462, 671-690` |
| The answer and the event travel apart. The event goes through NATS or the in-process listeners and then through the stream's own tasks, so either can arrive first | `src/probos/runtime.py:2017-2033`; `src/probos/ws_event_stream.py:544-591, 758-775` |

**What the Captain sees today.** When Build This Agent meets a refusal, an error or a request that ended without an answer, the line says so, but his enriched text and his guidance are gone. After Approve Build without the event, "Executing build: ..." stands alone and is not true.

## 2. Solution

**Rule 1.** `sendFromCard` returns `true` when the vessel took the request, and `false` for every other outcome, also when the card was locked and nothing was sent.

**Rule 2.** Build This Agent clears the enriched text, the guidance and the form only on `true`. For this card that means a 2xx answer whose `status` is `started`. After a refusal, an HTTP error, a request that ended without an answer or an answer that cannot be read, everything stays, BF-1150's line says why, and the button can be pressed again. A request that never ends gives no answer: the text stays, the card stays locked and no line about the answer comes (Limits).

**Rule 3.** It clears them only if he pressed neither Edit nor Cancel after the press. If he did, nothing is touched, also when a new enriched text reads the same as the one that was sent.

**Rule 4.** The focus. While the request runs, the button stays, dimmed and `aria-disabled`, and keeps the focus. When the vessel took the request, Build This Agent, Edit and Cancel leave the page. If one of them has the focus, it goes to the card's Design Agent button, which opens the form again. A focus elsewhere is not moved. The thread is not scrolled for it.

**Rule 5.** Approve Build goes through `sendFromCard`, with the same body and the same line before it. A refusal reads `Build "<title>": <the vessel's words>`. An error, a request that ended without an answer or an answer that cannot be read gets BW's and CR's wording, which ends with `It is not known whether the build ran.` except where BW leaves that sentence out: for a crew-scope refusal and for an error that names a reason (BW:85-95).

**Rule 6.** One line for one refusal. If a system line that begins with `Build not executed: ` came into the chat after the press, it stands for the answer. A message of his or of an agent does not. If none is there when the answer arrives, the page looks once more after 1,000 ms and then adds its own line.

**Rule 7.** Approve Build sends one request at a time. It is dimmed and `aria-disabled` from the press until the answer has been handled, which includes the look for the event's line (up to 1,000 ms after the answer when none is there yet): a press before then sends nothing, also when the event's line is already on the page. After a refusal, an error, a request that ended without an answer or an answer that cannot be read it can be pressed again; after an answer that means "taken" it stays locked.

| Answer to Approve Build | Event's line | The chat shows |
|---|---|---|
| refusal | before the answer, or within 1 s after it | the event's line only, as today |
| refusal | none | `Build "<title>": /api/build/approve no longer runs a build ...` |
| HTTP error without a named reason, a request that ended without an answer, not readable | none | that, and that it is not known whether the build ran |
| crew-scope refusal, HTTP error that names a reason | none | BW's text for it, without that sentence |
| any of these | there | the event's line only |

### Limits

- A design that was taken can still fail later. The text is gone by then, as today.
- There is no time limit. A request that never ends keeps the text and keeps the card locked, adds no line about its answer and allows no second press, as BF-1150 has it; the line before the request and the lines of the vessel's own events do not depend on it. The text lives in the page, so a reload loses it. The chat shows its last 30 messages (IS:1103) and keeps its last 50 (ST:3357), so while a request runs its card can leave the page: its text and buttons are then not drawn, and when the card has also left the 50 its lock is dropped at the next change of any lock. What the answer adds then follows the usual rules: a line for a refusal, an error, a request that ended without an answer or an answer that cannot be read (for Approve Build, unless the vessel's event has told it), and none for an answer that means "taken". What this change says about the text, the retry, the lock and the focus holds for a card that is still shown.
- An event's line that comes more than 1 s after the answer stands beside the answer's line.
- Without an event's line, the answer's line comes 1 s after the answer.
- The event's line names no build, as today. If two proposals are approved within the same second, the event's line of one can stand for both.
- Both requests of this change have their old bodies. Approve Build now goes through `sendWrite`, so it carries the page's crew-scope token when the address has one, as the other cards do.
- Edit and Cancel, and the buttons of the guidance form, still drop the focus when they leave (section 9, row 2).

### Rejected

- **Reading the lock instead of a return value.** An agent's card opens after every answer, so the lock does not tell a refusal from a design that was taken.
- **Disabling Edit and Cancel while the request runs.** A request that never ends would keep him from his own text.
- **Clearing always on `started`.** It would erase a text that he made while the request ran.
- **Comparing the text with the one that was sent.** Two enrichments of the same guidance can give the same text: without a language model the vessel answers the guidance itself (CH:1478-1479), and so does the page when the request fails (IS:1243).
- **The focus to the command line.** A held Enter would then send a draft that stands there.
- **Showing the answer at once and accepting two lines.** The answer can come first in ordinary use, so the same reason could appear twice.
- **Dropping the event's line in `useStore.ts`.** It needs a record of requests that both modules share, and it would lose the reason when the answer does not arrive.
- **Adding the line only when the stream is known to be down.** A dropped event with the stream up would stay silent.

## 3. The change

### `ui/src/store/chatCardRequests.ts`

**CR-1.** The header and the imports.

```
<<<<<<< SEARCH
/* BF-1150 (#2034 F316): what three cards of the main chat send: a proposed agent, a proposed design and a failed build.
 * Their routes answer a refusal with a 200 whose body says `status: 'error'`, so the body is read. A 2xx answer without the
 * status that means "taken" is shown in the vessel's words when it has some; `answerText` has the text for any other. */
import { create } from 'zustand';
import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';
import type { ArchitectProposalView, BuildFailureReport, SelfModProposal } from './types';
=======
/* BF-1150 (#2034 F316): what the cards of the main chat send: a proposed agent, a proposed design, a failed build and,
 * since BF-1186 (F421), a proposed build. Their routes answer a refusal with a 200 whose body says `status: 'error'`, so
 * the body is read. A 2xx answer without the status that means "taken" is shown in the vessel's words when it has some;
 * `answerText` has the text for any other. */
import { create } from 'zustand';
import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';
import type { ArchitectProposalView, BuildFailureReport, BuildProposal, SelfModProposal } from './types';
>>>>>>> REPLACE
```

**CR-2.** One optional field, and the wait.

```
<<<<<<< SEARCH
  /** What may have happened when the answer does not say. */
  uncertain: string;
}
=======
  /** What may have happened when the answer does not say. */
  uncertain: string;
  /** BF-1186: how the chat line of the vessel's event about a refusal begins, when it sends one beside the answer. */
  eventLine?: string;
}

/** BF-1186: how long the answer waits for that line. The answer and the event can arrive in either order. */
const EVENT_WAIT_MS = 1000;
>>>>>>> REPLACE
```

**CR-3.** The fourth card, and the look for the event's line.

```
<<<<<<< SEARCH
/** The text for an answer, or `null` when the vessel took the request: its events report the work. */
function answerText(
=======
/** BF-1186 (#2034 F421): Approve Build. The vessel refuses it and gives the reason twice, in the answer and in a
 *  `build_failure` event (`src/probos/routers/build.py:105-133`). `started` is what the route answered while it ran builds. */
export const buildApproval = (proposal: BuildProposal): CardRequest => ({
  url: '/api/build/approve',
  body: {
    build_id: proposal.build_id,
    file_changes: proposal.file_changes,
    title: proposal.title,
    description: proposal.description,
    ad_number: proposal.ad_number,
  },
  subject: `Build "${proposal.title}"`,
  request: 'the request',
  before: `Executing build: ${proposal.title}...`,
  taken: 'started', again: false, words: 'message',
  uncertain: 'It is not known whether the build ran.',
  eventLine: 'Build not executed: ',
});

/** BF-1186: whether a system line that begins with `begin` came into the chat after the messages in `earlier`. The line
 *  of an event is one; what the Captain types and what an agent replies are not. */
async function eventTold(begin: string, earlier: ReadonlySet<string>): Promise<boolean> {
  const there = () => useStore.getState().chatHistory.some(
    (message) => message.role === 'system' && !earlier.has(message.id) && message.text.startsWith(begin),
  );
  if (!there()) await new Promise((resolve) => setTimeout(resolve, EVENT_WAIT_MS));
  return there();
}

/** The text for an answer, or `null` when the vessel took the request: its events report the work. */
function answerText(
>>>>>>> REPLACE
```

**CR-4.** `sendFromCard`.

```
<<<<<<< SEARCH
/** Sends one card's request, unless the card is locked, and adds the chat's lines about it. The body is written before the
 *  lock, so a body that JSON cannot hold leaves the card open; `sendWrite` never rejects. */
export async function sendFromCard(cardId: string, card: CardRequest): Promise<void> {
  if (useLockedCards.getState()[cardId]) return;
  const say = (text: string) => useStore.getState().addChatMessage('system', text);
  let body: string;
  try {
    body = JSON.stringify(card.body);
  } catch {
    say(`${card.subject}: The HXI could not send ${card.request}.`);
    return;
  }
=======
/** Sends one card's request, unless the card is locked, and adds the chat's lines about it. The body is written before the
 *  lock, so a body that JSON cannot hold leaves the card open; `sendWrite` never rejects. BF-1186: returns whether the
 *  vessel took the request, and adds no line of its own when the vessel's event has told the refusal. */
export async function sendFromCard(cardId: string, card: CardRequest): Promise<boolean> {
  if (useLockedCards.getState()[cardId]) return false;
  const earlier = new Set(useStore.getState().chatHistory.map((message) => message.id));
  const say = (text: string) => useStore.getState().addChatMessage('system', text);
  let body: string;
  try {
    body = JSON.stringify(card.body);
  } catch {
    say(`${card.subject}: The HXI could not send ${card.request}.`);
    return false;
  }
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const text = answerText(answer, card);
  setLock(cardId, text === null && !card.again);
  if (text !== null) say(`${card.subject}: ${text}`);
}
=======
  const text = answerText(answer, card);
  const told = text !== null && card.eventLine !== undefined && await eventTold(card.eventLine, earlier);
  setLock(cardId, text === null && !card.again);
  if (text !== null && !told) say(`${card.subject}: ${text}`);
  return text === null;
}
>>>>>>> REPLACE
```

### `ui/src/components/IntentSurface.tsx`

**IS-1.** Line 8: the type that only `approveBuild` used.

```
<<<<<<< SEARCH
import type { SelfModProposal, BuildProposal, BuildFailureReport, Agent, ChatAttachment } from '../store/types';
=======
import type { SelfModProposal, BuildFailureReport, Agent, ChatAttachment } from '../store/types';
>>>>>>> REPLACE
```

**IS-2.** Line 43.

```
<<<<<<< SEARCH
import { agentDesign, buildResolution, designApproval, sendFromCard, useLockedCards } from '../store/chatCardRequests';
=======
import { agentDesign, buildApproval, buildResolution, designApproval, sendFromCard, useLockedCards } from '../store/chatCardRequests';
>>>>>>> REPLACE
```

**IS-3.** Lines 951 to 969: `approveBuild` goes, and the handler of Build This Agent takes its place.

```
<<<<<<< SEARCH
  /* ── approve build proposal ── */
  const approveBuild = useCallback(async (proposal: BuildProposal) => {
    addChatMessage('system', `Executing build: ${proposal.title}...`);
    try {
      await fetch('/api/build/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          build_id: proposal.build_id,
          file_changes: proposal.file_changes,
          title: proposal.title,
          description: proposal.description,
          ad_number: proposal.ad_number,
        }),
      });
    } catch {
      addChatMessage('system', '(Build approval request failed)');
    }
  }, [addChatMessage]);
=======
  /* ── Build This Agent (BF-1186, #2034 F418): the enriched text and the guidance stay until the vessel takes the request ── */
  const awayCount = useRef<Record<string, number>>({}); // how often each card's enriched text was put away
  function putSpecAway(id: string) {
    awayCount.current[id] = (awayCount.current[id] ?? 0) + 1;
    setEnrichedSpec(prev => ({ ...prev, [id]: null }));
  }
  async function buildEnriched(id: string, proposal: SelfModProposal) {
    const before = awayCount.current[id];
    const sent = enrichedSpec[id]!;
    const taken = await sendFromCard(id, agentDesign({ ...proposal, intent_description: sent }));
    if (!taken) return;
    if (awayCount.current[id] !== before) return; // Edit or Cancel meanwhile: a text there now is a newer one, even if equal
    // The buttons beside the text leave with it, so their focus goes to the button that opens the form again.
    const buttons = document.getElementById(`enriched-buttons-${id}`);
    if (buttons?.contains(document.activeElement)) document.getElementById(`design-agent-${id}`)?.focus({ preventScroll: true });
    setVibeMode(prev => ({ ...prev, [id]: false }));
    putSpecAway(id);
    setVibeInput(prev => ({ ...prev, [id]: '' }));
  }
>>>>>>> REPLACE
```

**IS-4.** The Design Agent button gets an id.

```
<<<<<<< SEARCH
                          <button
                            onClick={() => setVibeMode(prev => ({ ...prev, [msg.id]: true }))}
=======
                          <button
                            id={`design-agent-${msg.id}`}
                            onClick={() => setVibeMode(prev => ({ ...prev, [msg.id]: true }))}
>>>>>>> REPLACE
```

**IS-5.** Build This Agent and the row of its three buttons, lines 1295 to 1306. The row gets an id. The check of the lock goes, because `sendFromCard` returns `false` for a locked card.

```
<<<<<<< SEARCH
                            <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
                              <button
                                onClick={() => {
                                  if (useLockedCards.getState()[msg.id]) return; // BF-1150: nothing is sent, so the spec stays
                                  void sendFromCard(msg.id, agentDesign({
                                    ...msg.selfModProposal!,
                                    intent_description: enrichedSpec[msg.id]!,
                                  }));
                                  setVibeMode(prev => ({ ...prev, [msg.id]: false }));
                                  setEnrichedSpec(prev => ({ ...prev, [msg.id]: null }));
                                  setVibeInput(prev => ({ ...prev, [msg.id]: '' }));
                                }}
=======
                            <div id={`enriched-buttons-${msg.id}`} style={{ marginTop: 8, display: 'flex', gap: 8 }}>
                              <button
                                onClick={() => void buildEnriched(msg.id, msg.selfModProposal!)}
>>>>>>> REPLACE
```

**IS-6.** Approve Build, line 1410.

```
<<<<<<< SEARCH
                            onClick={() => approveBuild(msg.buildProposal!)}
                            style={{
=======
                            onClick={() => void sendFromCard(msg.id, buildApproval(msg.buildProposal!))}
                            aria-disabled={lockedCards[msg.id] || undefined}
                            style={{
                              opacity: lockedCards[msg.id] ? 0.5 : 1,
>>>>>>> REPLACE
```

**IS-7.** Edit, line 1323.

```
<<<<<<< SEARCH
                                onClick={() => setEnrichedSpec(prev => ({ ...prev, [msg.id]: null }))}
=======
                                onClick={() => putSpecAway(msg.id)}
>>>>>>> REPLACE
```

**IS-8.** Cancel beside the enriched text, lines 1335 to 1337.

```
<<<<<<< SEARCH
                                onClick={() => {
                                  setVibeMode(prev => ({ ...prev, [msg.id]: false }));
                                  setEnrichedSpec(prev => ({ ...prev, [msg.id]: null }));
=======
                                onClick={() => {
                                  setVibeMode(prev => ({ ...prev, [msg.id]: false }));
                                  putSpecAway(msg.id);
>>>>>>> REPLACE
```

Every SEARCH occurs once. The regions are lines 8, 43, 951 to 969, 1174 to 1175, 1295 to 1306, 1323, 1335 to 1337 and 1410 to 1411; BF-1185 changes lines 184 to 190. After IS-8 the file is 6 lines shorter, and today's line 2342 is line 2336.

## 4. Tests

All blocks are in TB. The harness there is used as it is, except for the teardown (TB-4) and a second one for the E cases alone (in TB-3): the component and the store are real, a request that is not in `READS` or `WRITES` fails its case, and the shared teardown settles held replies.

**TB-1.** The header.

```
<<<<<<< SEARCH
 * real. `fetch` is doubled: READS and WRITES list its routes, and a request for anything else fails the case. */
=======
 * real. `fetch` is doubled: READS and WRITES list its routes, and a request for anything else fails the case.
 * BF-1186 (#2034 F418, F421) adds the E cases (the enriched text) and the X cases (Approve Build). */
>>>>>>> REPLACE
```

**TB-2.** The route.

```
<<<<<<< SEARCH
const ENRICH_URL = '/api/selfmod/enrich';
const WRITES = [AGENT_URL, DESIGN_URL, BUILD_URL, ENRICH_URL];
=======
const ENRICH_URL = '/api/selfmod/enrich';
const APPROVE_URL = '/api/build/approve';
const WRITES = [AGENT_URL, DESIGN_URL, BUILD_URL, ENRICH_URL, APPROVE_URL];
>>>>>>> REPLACE
```

**TB-3.** The cases, after the last one.

```
<<<<<<< SEARCH
    expect(lines()).toEqual([...earlier, 'Agent "wipe_disk": The HXI could not send the request.']);
    expect(sent).toEqual([]);
    expect(locked('Build Agent')).toBeNull();
  });
});
=======
    expect(lines()).toEqual([...earlier, 'Agent "wipe_disk": The HXI could not send the request.']);
    expect(sent).toEqual([]);
    expect(locked('Build Agent')).toBeNull();
  });
});

async function pause(ms: number): Promise<void> {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, ms)); });
}

describe('BF-1186: the enriched text stays until the vessel takes the request', () => {
  const BUILD_THIS = '\u2B22 Build This Agent';
  const SPEC = 'Ask first, then wipe.';
  const STARTED = { response: 'Starting agent design...', status: 'started' };
  const guidance = (): HTMLElement => screen.getByPlaceholderText(/DuckDuckGo/);
  const enriched = (text: string): Reply => () => json({
    enriched: text, intent_name: 'wipe_disk', intent_description: 'wipe a disk', parameters: { device: 'which disk' },
    status: 'ok',
  });

  // The command line does not cancel its timers when it unmounts: focus (50 ms), thread scroll (100 ms) and blur (150 ms).
  // They end here after every E case, passed or failed: this hook runs before the shared teardown unmounts the chat.
  afterEach(async () => { await pause(200); });

  /** Opens the card's enriched text. The replies to Enrich Spec and to what follows are planned. */
  async function showSpec(...later: Reply[]): Promise<void> {
    replies = [enriched(SPEC), ...later];
    await mount();
    await pause(60); // the opened chat focuses its input after 50 ms
    showAgent();
    press('Design Agent');
    fireEvent.change(guidance(), { target: { value: 'ask first' } });
    press('Enrich Spec');
    await turns();
  }

  it.each([
    {
      name: 'a refusal', line: 'Agent "wipe_disk": Self-modification is not enabled.',
      reply: () => json({ response: 'Self-modification is not enabled.', status: 'error' }),
    },
    {
      name: 'a server error', reply: () => plain('Internal Server Error', 500),
      line: 'Agent "wipe_disk": The vessel did not confirm the request (500). The design may still have started.',
    },
    {
      name: 'not JSON', reply: () => plain('<html></html>', 200),
      line: 'Agent "wipe_disk": The vessel\'s answer to the request could not be read. The design may still have started.',
    },
    {
      name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
      line: 'Agent "wipe_disk": the request got no answer from the vessel. The design may still have started.',
    },
  ])('E-1 [$name] the text and the guidance stay, and the line says why', async ({ line, reply }) => {
    await showSpec(reply);

    press(BUILD_THIS);
    await turns();

    expect(lastLine()).toBe(line);
    expect(page()).toContain(SPEC);
    expect(locked(BUILD_THIS)).toBeNull();
    press('Edit');
    expect(guidance()).toHaveValue('ask first');
  });

  it('E-2 the text and the focus stay while the request runs, and leave when the vessel took it', async () => {
    const held = hold();
    await showSpec(held.reply);
    act(() => { button(BUILD_THIS).focus(); });

    press(BUILD_THIS);
    await turns();
    expect(page()).toContain(SPEC);
    expect(locked(BUILD_THIS)).toBe('true');
    expect(button(BUILD_THIS)).toHaveFocus();

    held.settle(json(STARTED));
    await turns();
    expect(page()).not.toContain(SPEC);
    expect(screen.queryByPlaceholderText(/DuckDuckGo/)).toBeNull();
    expect(button('Design Agent')).toHaveFocus();
    press('Design Agent');
    expect(guidance()).toHaveValue('');
  });

  it('E-3 a focus elsewhere is not moved when the text leaves', async () => {
    const held = hold();
    await showSpec(held.reply);
    press(BUILD_THIS);
    await turns();
    const line = screen.getByPlaceholderText('Ask ProbOS...');
    act(() => { line.focus(); });

    held.settle(json(STARTED));
    await turns();

    expect(page()).not.toContain(SPEC);
    expect(line).toHaveFocus();
  });

  it.each([
    { name: 'Edit, the same text', away: 'Edit', text: SPEC },
    { name: 'Cancel, another text', away: 'Cancel', text: 'Ask twice, then wipe.' },
  ])('E-4 [$name] a text made while the request runs is not touched', async ({ away, text }) => {
    const held = hold();
    await showSpec(held.reply, enriched(text));
    press(BUILD_THIS);
    await turns();
    press(away);
    press('Design Agent'); // opens the form after Cancel; after Edit it is open already
    fireEvent.change(guidance(), { target: { value: 'ask twice' } });
    press('Enrich Spec');
    await turns();
    act(() => { button('Edit').focus(); });

    held.settle(json(STARTED));
    await turns();

    expect(sent.map((request) => request.url)).toEqual([ENRICH_URL, AGENT_URL, ENRICH_URL]);
    expect(page()).toContain(text);
    expect(button('Edit')).toHaveFocus();
    press('Edit');
    expect(guidance()).toHaveValue('ask twice');
  });

  it('E-5 the text and the focus leave also when the chat was collapsed and opened meanwhile', async () => {
    const held = hold();
    await showSpec(held.reply);
    press(BUILD_THIS);
    await turns();
    fireEvent.keyDown(screen.getByPlaceholderText('Ask ProbOS...'), { key: 'Escape' });
    expect(page()).not.toContain(SPEC);
    openChat();
    await pause(60); // the opened chat focuses its input after 50 ms
    act(() => { button(BUILD_THIS).focus(); });

    held.settle(json(STARTED));
    await turns();

    expect(page()).not.toContain(SPEC);
    expect(button('Design Agent')).toHaveFocus();
  });
});

describe('BF-1186: Approve Build shows the refusal of the vessel once', () => {
  const APPROVE = '\u2B22 Approve Build';
  // The words of APPROVE_REFUSED in src/probos/routers/build.py.
  const REFUSED = '/api/build/approve no longer runs a build (BF-897). Queue the build instead (/api/build/enqueue): '
    + 'it runs in its own worktree, and its branch is kept for delivery.';
  const BEFORE = 'Executing build: Add a cache...';
  const FROM_ANSWER = `Build "Add a cache": ${REFUSED}`;
  const FROM_EVENT = `Build not executed: ${REFUSED}`;
  const CHANGES = [{ path: 'src/cache.py', content: 'CACHE = {}\n', mode: 'create', after_line: null }];
  const refusal = (): Response => json({ status: 'error', build_id: 'b-7', message: REFUSED });

  async function showProposal(): Promise<string[]> {
    await mount();
    frame('build_generated', {
      build_id: 'b-7', title: 'Add a cache', description: 'A small cache', ad_number: 0, file_changes: CHANGES,
      change_count: 1, llm_output: '', builder_source: 'native',
      message: "Generated 1 file(s) for 'Add a cache' \u2014 review and approve to apply.",
    });
    return lines();
  }

  const refusalEvent = (): void => frame('build_failure', {
    build_id: 'b-7', message: FROM_EVENT, error: REFUSED, not_executed: true,
  });

  /** Waits until the answer's wait for the event's line (1,000 ms) is over. Each case ends its waits before it asserts. */
  async function waitOver(): Promise<void> {
    await turns();
    await pause(1200);
  }

  it('X-1 without the event, the answer gives the words of the vessel, also when a user and an agent quote its line', async () => {
    replies = [refusal];
    const earlier = await showProposal();

    press(APPROVE);
    act(() => {
      useStore.getState().addChatMessage('user', FROM_EVENT);
      useStore.getState().addChatMessage('agent', FROM_EVENT);
    });
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, FROM_EVENT, FROM_EVENT, FROM_ANSWER]);
    expect(sent).toEqual([{
      url: APPROVE_URL, token: null,
      body: { build_id: 'b-7', file_changes: CHANGES, title: 'Add a cache', description: 'A small cache', ad_number: 0 },
    }]);
    expect(locked(APPROVE)).toBeNull();
  });

  it.each([
    { name: 'before the answer', first: true },
    { name: 'after the answer', first: false },
  ])('X-2 [$name] the line of the event stands alone', async ({ first }) => {
    const held = hold();
    replies = [held.reply];
    const earlier = await showProposal();

    press(APPROVE);
    await turns();
    if (first) refusalEvent();
    held.settle(refusal());
    await turns();
    if (!first) refusalEvent();
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, FROM_EVENT]);
  });

  it.each([
    {
      name: 'a server error', reply: () => plain('Internal Server Error', 500),
      line: 'Build "Add a cache": The vessel did not confirm the request (500). It is not known whether the build ran.',
    },
    {
      name: 'not JSON', reply: () => plain('<html></html>', 200),
      line: 'Build "Add a cache": The vessel\'s answer to the request could not be read. It is not known whether the build ran.',
    },
    {
      name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
      line: 'Build "Add a cache": the request got no answer from the vessel. It is not known whether the build ran.',
    },
  ])('X-3 [$name] the line says what is not known', async ({ line, reply }) => {
    replies = [reply];
    const earlier = await showProposal();

    press(APPROVE);
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, line]);
  });

  it('X-4 the event of an earlier press does not stand for a later answer', async () => {
    replies = [refusal, refusal];
    const earlier = await showProposal();

    press(APPROVE);
    refusalEvent();
    await waitOver();
    press(APPROVE);
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, FROM_EVENT, BEFORE, FROM_ANSWER]);
  });

  it('X-5 the button sends one request until the answer is handled, the wait for the line of the event included', async () => {
    const held = hold();
    replies = [held.reply, held.reply, held.reply];
    await showProposal();

    press(APPROVE);
    press(APPROVE);
    await turns();
    const running = locked(APPROVE);
    held.settle(refusal());
    await turns();
    press(APPROVE);
    const waiting = locked(APPROVE);
    await waitOver();

    expect(sent).toHaveLength(1);
    expect([running, waiting, locked(APPROVE)]).toEqual(['true', 'true', null]);
  });
});
>>>>>>> REPLACE
```

**TB-4.** The shared teardown. It is not a case, and after a case that passed it does what it did. The E cases' own teardown (TB-3) runs before it; no other case gets that wait.

```
<<<<<<< SEARCH
afterEach(async () => {
  waiting.forEach((settle) => settle(json({}))); // no effect on a reply that its case settled
  await turns();
=======
afterEach(async ({ task }) => {
  waiting.forEach((settle) => settle(json({}))); // no effect on a reply that its case settled
  await turns();
  // BF-1186: a failed X case can leave a wait for the event's line (1,000 ms). It ends here, before the store is reset.
  if (task.result?.state === 'fail') await pause(1200);
>>>>>>> REPLACE
```

| Case | On the base |
|---|---|
| E-1 (4 runs) | fail after the line was asserted: the text is not on the page |
| E-2 | fails while the request is held: the text is not on the page |
| E-3 | passes (a guard for rule 4) |
| E-4 (2 runs) | fail: there is no Edit or Cancel button to press |
| E-5 | fails after the chat was opened again: there is no Build This Agent button to focus |
| X-1, X-3 (3 runs) | fail: the answer's line is missing; for no answer, the line is `(Build approval request failed)` |
| X-2 (2 runs) | pass (a guard for rule 6) |
| X-4 | fails: the second answer's line is missing |
| X-5 | fails: three requests |
| A-1 to A-13 (28 runs) | pass |

No case waits for something that the base never does, so the red run ends by failures and not by a hang. The X cases use the real wait, because the harness's own `turns` needs real timers. They add about 11 s to the file, and the 9 E runs about 2.4 s (0.6 s in the cases, 1.8 s in their teardown): about 13 s in the green run. After a failed case the shared teardown waits 1.2 s more, about 17 s for the 14 failures, so the red run is about 30 s longer than the file is today. These times are computed, not measured.

## 5. Enumeration

**Callers and setters,** all of `ui/src`; production uses stand only in IS and CR:

| Name | Uses | What each does with the outcome today, and after |
|---|---|---|
| `sendFromCard` | 4 calls: IS:1156 (Build Agent), 1299 (Build This Agent), 1582 (a choice on a failed build), 1723 (Approve & Build) | none can read it. After: 1299 reads it; the other three keep `void`; Approve Build is a fifth call |
| `approveBuild` | 1 call: IS:1410 | drops it. After: the callback is gone |
| `setEnrichedSpec` | 5: IS:1241 and 1243 (Enrich Spec), 1304 (this row), 1323 (Edit), 1337 (Cancel) | only 1304 depended on a request to the vessel's design route. After: 1241 and 1243 stay; the other three go through `putSpecAway`, which holds the third call |
| `setVibeMode` | 4: IS:1175 (Design Agent), 1263 (Cancel of the form), 1303 (this row), 1336 (Cancel) | the same for 1303 |
| `setVibeInput` | 4: IS:1215 (typing), 1264 (Cancel of the form), 1305 (this row), 1338 (Cancel) | the same for 1305 |
| `useLockedCards` in IS | 2: IS:117, 1298 | 1298 goes; 117 stays |
| `putSpecAway` (new) | 3 calls: Edit, Cancel beside the text, and `buildEnriched` after a taken request | each takes the text off the page and counts it |
| `awayCount` (new) | written only in `putSpecAway`, never during a render; read in `buildEnriched` at the press and after the answer | a count that differs means that he pressed Edit or Cancel meanwhile |

**Tests.**

| Test | State it reads | After |
|---|---|---|
| TB:409-434 (A-12) | the enriched text while Build Agent's request runs, then a refused Build This Agent; it asserts the sent body, not the text after the refusal | unchanged, green on both trees |
| TB:218-407 and 436-449 | the other cards | unchanged |
| `IntentSurface.selfModApprove.test.tsx`:52-71 | the body that Build Agent sends | unchanged |
| `useStore.test.ts`:223-235, 701, 718 | proposals in the store | unchanged |

- No other test names `Build This Agent`, `Enrich Spec`, `Approve Build`, `/api/build/approve` or one of the setters, and no test expects the text to leave with the press.
- `singleEntry.guard.ad1308.test.ts` reads every production source as text and looks for three names that no block holds.
- No spec in `ui/e2e` names one of the two routes or a card.
- `ui/src/__tests__/App.keys.bf1172.test.tsx:81` cites IS by line in a comment (`188, 202, 2342`). It asserts nothing. BF-1185 changes that comment. Section 7 says how the last number is settled.

**Timers.** CR's wait is the only one this change adds to the page. It is not cancelled; each X case waits it out, and after a failed case the teardown does. When its message has left the chat by then, the line is still added. The command line has three timers of its own that its unmount does not cancel: the focus (50 ms, IS:387) and the thread scroll (100 ms, IS:202-206) after the chat opens, and the close of its pickers (150 ms, IS:2342 on the base and 2336 on the candidate) after its input loses the focus. The X cases outlast them with their own wait, and the E cases with their teardown. The A cases leave them as today; the callbacks do nothing after the unmount.

## 6. Mutation table

28 rows. Each `old` occurs once in its final file. "(none)" removes it. A case named without a bracket means every run of it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | IS | `if (!taken) return;` | (none) | E-1 |
| 2 | IS | `if (awayCount.current[id] !== before) return;` | (none) | E-4 |
| 3 | IS | `awayCount.current[id] = (awayCount.current[id] ?? 0) + 1;` | (none) | E-4 |
| 4 | IS | `const sent = enrichedSpec[id]!;` | `const sent = enrichedSpec[id]!; setEnrichedSpec(prev => ({ ...prev, [id]: '' }));` | E-1, E-2 |
| 5 | IS | `setVibeMode(prev => ({ ...prev, [id]: false }));` | (none) | E-2 |
| 6 | IS | `putSpecAway(id);` | (none) | E-2, E-3, E-5 |
| 7 | IS | `setVibeInput(prev => ({ ...prev, [id]: '' }));` | (none) | E-2 |
| 8 | IS | `if (buttons?.contains(document.activeElement)) document` | `document` | E-3 |
| 9 | IS | `if (buttons?.contains(document.activeElement))` | `if (!buttons)` | E-2 |
| 10 | IS | `intent_description: sent` | `intent_description: ''` | A-12 |
| 11 | IS | `sendFromCard(msg.id, buildApproval(` | `sendFromCard('', buildApproval(` | X-5 |
| 12 | CR | `return text === null;` | `return true;` | E-1 |
| 13 | CR | `return text === null;` | `return answer.ok;` | E-1 ['a refusal'], E-1 ['not JSON'] |
| 14 | CR | `if (useLockedCards.getState()[cardId]) return false;` | `if (useLockedCards.getState()[cardId]) return true;` | A-12 |
| 15 | CR | `again: false, words: 'message'` | `again: false, words: 'response'` | X-1, X-4 |
| 16 | CR | `file_changes: proposal.file_changes,` | (none) | X-1 |
| 17 | CR | `if (text !== null && !told)` | `if (text !== null && !told && card.eventLine === undefined)` | X-1, X-3, X-4 |
| 18 | CR | `await eventTold(card.eventLine, earlier)` | `false` | X-2 |
| 19 | CR | `await eventTold(card.eventLine, earlier)` | `await (setLock(cardId, false), eventTold(card.eventLine, earlier))` | X-5 |
| 20 | CR | `!earlier.has(message.id) && ` | (none) | X-4 |
| 21 | CR | `message.text.startsWith(begin)` | `true` | X-1, X-3 |
| 22 | CR | `if (!there())` | `if (there())` | X-2 ['after the answer'] |
| 23 | CR | `setTimeout(resolve, EVENT_WAIT_MS)` | `setTimeout(resolve, 0)` | X-2 ['after the answer'] |
| 24 | CR | `eventLine: 'Build not executed: '` | `eventLine: 'Build refused: '` | X-2 |
| 25 | IS | `onClick={() => putSpecAway(msg.id)}` | `onClick={() => setEnrichedSpec(prev => ({ ...prev, [msg.id]: null }))}` | E-4 ['Edit, the same text'] |
| 26 | IS | `putSpecAway(msg.id);` | `setEnrichedSpec(prev => ({ ...prev, [msg.id]: null }));` | E-4 ['Cancel, another text'] |
| 27 | IS | `const taken = await sendFromCard(id, agentDesign({ ...proposal, intent_description: sent }));` | `const row = document.getElementById('enriched-buttons-' + id); const taken = (await sendFromCard(id, agentDesign({ ...proposal, intent_description: sent }))) && row?.isConnected;` | E-5 |
| 28 | CR | `message.role === 'system' && ` | (none) | X-1 |

- Row 4 clears the text before the answer, as the base does. Rows 1, 12 and 13 clear it after a refusal. Row 17 leaves the answer of Approve Build unread, and row 18 brings the double line.
- Rows 2, 3, 25 and 26 clear a text that he made meanwhile: E-4 fails first at `expect(page()).toContain(text)`. Row 27 keeps the text after the chat was collapsed: E-5 fails first at its second `expect(page()).not.toContain(SPEC)`. Row 28 takes a quotation for the event: X-1 fails first at `expect(lines())`, without the answer's line.
- `preventScroll` and the dimming have no row, because jsdom has no layout. The review reads them.

The campaign runs once, on the reviewed tree. Its baseline is TB, 45 runs. Record the base tree and the sha256 of CR and IS.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 25. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in CR, TB, `bridgeWrites.ts`, BU:105-133, CH:1454-1469, ST:3952-3994 or the regions of IS that section 3 names goes to the Architect. BF-1185's hunk in IS is expected. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Settles the comment** in `App.keys.bf1172.test.tsx:81`. BF-1185's block for it should name the timers without line numbers. If BF-1185 lands with line numbers or does not land, the last number should read 2336: record it as a row, and do not edit the file here.
3. **Records** the sha256 of CR, IS and TB as the blocks produce them.
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TB |
| B (6) | in `ui/src/__tests__/`: `IntentSurface.selfModApprove`, `BuildReview.bf978`, `BuildQueueApprove.bf937`, `safeMarkdown.surfaces.bf1140`, `useStore.test`; and `ui/src/navigation/__tests__/singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit. BF-1150's Build notes measured 33 passed for the five files other than `useStore.test`; measure again.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TB is expected to read 0. BF-1150's notes recorded 216 for `BuildReview.bf978` and 20 for `BuildQueueApprove.bf937`. More than 0 in TB, or a rise elsewhere, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TB-1 to TB-4 on the base; Run A | 45 run, 14 fail, 31 pass, each as section 4 says |
| M2 | CR-1 to CR-4, IS-1 to IS-8; Runs A and B | A 45; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 28 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its routes, their answers and their events.
- The bodies of both requests, and the two lines that stand before them.
- Build Agent, Approve & Build and the choices on a failed build: their lines, their locks and when they come.
- Edit, Cancel, Skip, Reject, Enrich Spec and Open in Workstation.
- How ST turns an event into a line, and every other `build_failure` line.
- BW and its other callers.
- BF-1185's region of IS.

**F419** stays open: an agent's card can still send another request after one was taken. The page cannot tell whether the first design still runs. **F422** stays open: a failure without a report needs a change on the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F418 and F421 on #2034.

**New rows.** Both are pre-existing and by reading. Search the issue before filing.

1. **The chat offers Approve Build although the vessel always refuses it** (P3, ordinary reach; for the main lane, a decision). The vessel's own message says "review and approve to apply" (BU:552), the route refuses every approval (BU:105-133), and its reason names a route that no control of the page calls. Either the page sends the build to the queue, or it does not offer the button until the vessel can run the build.
2. **The other buttons of the design form drop the focus** (P4, keyboard reach; size: small). Edit and Cancel leave the page with their press (IS:1262-1265, 1323, 1335-1339). Enrich Spec becomes natively disabled while it runs and then leaves (IS:1248).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. `sendFromCard` returns `true` exactly when the answer is 2xx and its `status` is the card's `taken`.
2. The enriched text, the guidance and the form are cleared only then, and only if neither Edit nor Cancel was pressed after the press, also when a newer text equals the one sent.
3. A press on a locked card sends nothing and clears nothing.
4. The focus moves only from one of the three buttons that leave, and only to the Design Agent button of the same card.
5. For Build Agent, Approve & Build and the choices on a failed build, nothing is awaited that was not awaited before.
6. For every refusal of `/api/build/approve` and every answer that does not confirm it (an HTTP error, a request that ended without an answer, one that cannot be read), the chat shows a refusal or an uncertainty at least once. It shows it once when the event's line comes before the answer or within the wait. An answer that means "taken" (a 2xx `started`) adds no line and keeps the card locked.
7. Every path of `sendFromCard` that locked the card opens it again, except after an answer that means "taken" on a card with `again: false`.
8. The body of Approve Build equals that of the base, key by key.
9. No statement about the vessel goes beyond the lines that section 1 cites.
10. Each `old` of section 6 occurs once in its final file, and each `new` compiles under `strict`.
11. The comments, the Limits, the pull request's text and the documents say what the code does.
12. No E run ends with a timer of the chat pending, on any path. By reading: the longest such timer is 150 ms, the `afterEach` of the E describe waits 200 ms after a case that passed or failed, and it runs before the shared teardown's `cleanup()`. No case outside that describe gets the wait.

## 11. Tracking

- **Number:** BF-1186, claimed on #2173 (`8244291084`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1186 -- Build This Agent keeps the enriched text until the vessel takes the request, and Approve Build shows the vessel's refusal (<date>, #2034 F418, F421)
- **The enriched text.** It leaves, with the typed guidance, only when the vessel answered `started`, and only if he pressed neither Edit nor Cancel meanwhile. After a refusal, an error, a request that ended without an answer or an answer that cannot be read it stays, and the button can be pressed again; a request that never ends keeps it and keeps the button locked. While a request runs the card can leave the page (the chat shows its last 30 messages and keeps 50), and its text and buttons are not drawn then; what the answer adds follows the usual rules. A design that fails after it started does not bring the text back, and a reload loses it.
- **The focus.** While the request runs the button keeps it. When the text leaves, a focus on one of its three buttons goes to the card's Design Agent button.
- **Approve Build** sends its request as the other cards of the chat do, one at a time, and the page reads the answer. The vessel refuses every such request and gives the reason twice, in the answer and in an event, in either order. So the page waits up to one second for the event's line and adds its own only when none came. An event that is later than that gives a second line. The event's line names no build, so with two approvals in the same second one line can stand for both.
- **Rejected.** Disabling Edit and Cancel while the request runs (a request that never ends would hold his text), and dropping the event's line in the store (the reason would be lost when the answer does not arrive).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1186 (<date>), #2034 -- Build This Agent keeps the enriched text until the vessel takes the request, and Approve Build shows the vessel's refusal.**`
  - It keeps every qualification of the DECISIONS entry (a request that never ends, and the chat's windows of 30 messages shown and 50 kept, among them), and it says that no browser was measured.
  - Remaining: the two rows of section 9, F419 and F422.
  - The orchestrator runs the ledger's status-word search on both headings before the commit. By reading, neither holds one.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the enriched text of an agent waits for the vessel, and Approve Build shows the refusal`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1186: the enriched text stays until the vessel takes the request, and Approve Build shows the refusal (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1186 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - Build This Agent cleared the enriched text and the typed guidance at the press. Now they stay until the vessel has started the design. After a refusal, an error or a request that ended without an answer they are still there, and the button can be pressed again. A request that never ends keeps them and keeps the button locked.
  - If he presses Edit or Cancel while the request runs, the vessel's answer clears nothing, also when a new text reads the same. When the text leaves and one of its buttons has the focus, the focus goes to Design Agent on the same card.
  - What this says about the text, the retry, the lock and the focus holds for a card that is still shown: the chat shows only its last 30 messages.
  - Approve Build shows the vessel's reason also when the vessel's event does not reach the page. When the event's line is there before the answer or within a second after it, the chat adds no second line. An error, a request that ended without an answer or an answer that cannot be read is named as that.
  - While the request of Approve Build runs, another press sends nothing.
  - What it does not change: the vessel still refuses Approve Build, and the request bodies are the same. A design that fails after it started does not bring the text back.
- `npx tsc -b`, and the whole UI suite on the candidate: **627** files, **7,714** passed, 1 skipped on this tree; with BF-1185 also there, 7,719. If the measured base differs from 627 files and 7,697 passed, add 0 files and 17 passed to it. BF-1184 adds its own.

**No browser row.** The defects are the order of state and the reading of an answer in one component, and the unit cases run the real component and the real store. The focus moves by a direct call to a button that is on the page and enabled, before the other one leaves (E-2). That a button with `aria-disabled` keeps the focus in Chromium was measured by BF-1064 and BF-1157, and the dimmed card by BF-1150. The order of the answer and the event is tested both ways.

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. On a build proposal in the chat, press Approve Build. One line gives the vessel's reason, and the button works again. The vessel records a refused build in its log and its events, as it does today.
2. Only if he wants the agent: on an agent proposal, press Design Agent, type guidance, press Enrich Spec, then Build This Agent. The text leaves when the design has started. This starts a real design.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 28 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1150 gave the sender, the lock and the harness, and found both rows. BF-1121 gave the "did not confirm" wording. A search of `docs/research/reference-projects.md` for drafts, deduplication and agent design found no row on this.

**External.** Technical references only, for the focus. The answer format and the pair of answer and event are ProbOS's own, so nothing was searched for them.

- [W3C, WCAG 3 draft, "Focus placed"](https://www.w3.org/WAI/WCAG3/informative/input-operation/keyboard-interface-input/focus-placed/): when a part that holds the focus goes away, the focus returns to the control that opened it or to another meaningful place. Adopted: Design Agent opens the form.
- [Roselli, "Where to Put Focus When Deleting a Thing"](https://adrianroselli.com/2023/08/where-to-put-focus-when-deleting-a-thing.html): a control that is removed without this resets the focus to the page.

**Blind spots that the rows do not name**

- Keeping the text keeps Edit and Cancel usable, so a late `started` could erase a newer text, and the newer one can read the same. Covered (rule 3, E-4).
- The answer can arrive before the event, so a check only at the answer would still give two lines. Covered (X-2 ['after the answer']).
- The vessel can drop the event while the stream is up. Covered by the same wait.
- An event's line from an earlier press must not hide a later refusal. Covered (X-4).
- A message of his or of an agent can begin as the event's line does. Covered (X-1).
- Collapsing the chat draws the card's buttons anew while the text stays the same. Covered (E-5).
- Considered, deferred: keeping the enriched text until the design has succeeded. The page has no link between a design's later events and its card.

## 15. Verified Against Codebase (2026-12-30, tree `498d43338`)

| Claim | Line |
|---|---|
| the button's handler; its row of three buttons; when the block is drawn | IS:1297-1306; 1295-1350; 1281 |
| the form is drawn while the mode is on and there is no enriched text | IS:1208 |
| Design Agent | IS:1174-1190 |
| `approveBuild` and its one call | IS:952-969, 1410 |
| the four states | IS:82-85 |
| the opened chat focuses its input after 50 ms | IS:386-387 |
| the chat shows its last 30 messages and keeps its last 50 | IS:1103; ST:3357 |
| `sendFromCard`, `answerText`, the lock | CR:91-111, 80-87, 29-37 |
| `sendWrite` never rejects; `unconfirmedNote` | BW:21-29, 87-95 |
| the build route: the refusal, the event's keys, the answer | BU:33-37, 121-133 |
| the event of a proposal and its message | BU:543-553 |
| the route answered `started` while it ran builds | `git show 202159703 -- src/probos/routers/build.py` |
| the request's fields | `src/probos/api_models.py:127-134` |
| the self-mod route; the answer of Enrich Spec, and without a language model | CH:1454-1469; 1516-1522; 1478-1479 |
| the store's branches for `build_generated` and for `build_failure` without a report | ST:3952-3969, 3988-3992 |
| `addChatMessage` gives each message its own id and keeps 50 | ST:3342-3366 |
| the proposal types | `ui/src/store/types.ts:129-154` |
| `strict`; tests are type-checked | `ui/tsconfig.json:14, 21` |
| a failed case has its state before the teardown runs | `@vitest/runner` 4.1.12, `dist/chunk-artifact.js:2965-2974` (a package of the lab's `node_modules`, outside the tree) |
| the `afterEach` of a describe runs before that of the file, whatever `sequence.hooks` says | the same file, 2616-2637: the suite's own hooks, then the parent's; the default is `stack` (`vitest/dist/chunks/coverage.DM_a_rWm.js:479`), and `ui/vitest.config.ts` sets none |
| the command line's timers that its unmount does not cancel; Escape takes the focus off the input too | IS:202-206, 387, 2342; 619-621 |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| the callers of section 5 are all | `sendFromCard`, `approveBuild`, `setEnrichedSpec`, `setVibeMode`, `setVibeInput` and `useLockedCards` over `ui`, without `dist` and `node_modules` | IS and CR only |
| no other test names the two controls | `Build This Agent`, `Enrich Spec`, `Enriched Agent Spec`, `selfmod/`, `selfModProposal`, `buildProposal` over `ui/src` and `ui/e2e` | tests: TB, `IntentSurface.selfModApprove`, `useStore.test` |
| no test reads Approve Build or its old lines | `build/approve`, `Build approval request failed`, `Executing build`, `Approve Build` over `ui/src` and `ui/e2e` | IS:953, 955, 967, 1422 only |
| no browser spec and no desktop code names the routes | `build/approve`, `selfmod/approve` and `build_failure` over `ui/e2e` and `desktop` | 0 |
| no control of the page calls the queue's entry | `build/enqueue` and `build/submit` over `ui/src` and `ui/e2e` | 0 |
| one comment cites IS by line | `IntentSurface.tsx:` with a number, over `ui/src`, `ui/e2e`, `src`, `tests` and `desktop` | `App.keys.bf1172.test.tsx:81` |
| the new names are free | `awayCount`, `putSpecAway`, `enriched-buttons-`, `buildApproval`, `buildEnriched`, `eventTold`, `EVENT_WAIT_MS`, `eventLine` and `design-agent-` over `ui/src` and `ui/e2e` | 0 |
| the number is free | `git log --all --grep=BF-1186`; `bf-1186` and `bf1186` over `prompts`, `ui` and `docs` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` followed by a space in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f201` on the branch `fix/bf-1186-build-this-agent-keeps-the-enriched-text-until-the-vessel-takes-the-request-and-approve-build-shows-the-vessels-refusal-20261231`, cut from `bd997892d` (the merge of the HXI batch 7, pull request #2354, merged on 2026-12-31 at 07:15:43Z; its `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, which is also that of `190645ac3`, the base of the other two slices of batch 8 and of the red table and the campaign below), and merged, with the other items of batch 8 (BF-1184, BF-1185 and BF-1186), into the batch branch `fix/bf-1184-bf-1185-bf-1186-the-hxi-batch-8-20261231`, cut from `origin/main` `bd997892df5f0cc21c2659dd952ceb0ff0b79aaf` (the merge of batch 7's pull request #2354, merged 2026-12-31 at 07:15:43Z; its `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`) by three merge commits (`6b7770620` for BF-1184, `165190446` for BF-1185 and `c01611218` for BF-1186; the batch's `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`, which differs from `e7d4c0628dd3` only by the 7 `ui/` paths of the three items; no merge conflict arose, and `IntentSurface.tsx`, which BF-1185 and BF-1186 both change, merged automatically), and then `origin/main` `4b16f7bc7de7b78649f10d2b84d9019646b1eeaf` (the main lane's pull request #2355, merged 2026-12-31 at 11:20:10Z: 20 paths, none of them under `ui/`) by a fourth merge commit, `b97ff8425`, also without a conflict (none of its paths is one of this batch's), which leaves the batch's `ui` tree at `10c045679675`. One change for #2034 (F418 and F421): **BF-1186**: Build This Agent keeps the enriched text until the vessel takes the request, and Approve Build shows the vessel's refusal. UI and documents only; no new AD number. The number BF-1186 was claimed on #2173 (`8244291084`, with BF-1184 and BF-1185), and the main lane confirmed it (`8245166788` and `8245552407`); the orchestrator enumerated the BF numbers on 2026-12-31 at 07:43Z (`enum_bf_numbers.py --floor 1170`; the record is `bf-enum-b8-0743z.txt` in the lane's files): in git subjects and in prompt files the highest was BF-1185 (BF-1184 and BF-1185 stood in this batch's own contract commits; BF-1186 was claimed in the notes of #2173 and its contract was committed later, at 08:05Z), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927); the notes of #2173 name BF-1184 to BF-1186 as claimed and BF-1187 and higher as free (the main lane's notes `8245166788` and `8245552407`), so the counter's own "next free" line, BF-1188, counts BF-1187 as named, not as used. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1186-build-this-agent-keeps-the-enriched-text-until-the-vessel-takes-the-request-and-approve-build-shows-the-vessels-refusal.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised three times by the orchestrator: revision 1 after contract review round 1 (seven findings: a message of his or of an agent could stand for the vessel's event, P3, ordinary reach and a regression; a failed case could leave the 1,000 ms wait running into the next case, P3, injected-only and a regression; a text that Enrich Spec made again after Edit and that read the same was cleared by the late answer, P3, ordinary reach and a regression; the wording of retry and visibility, P3; the lock's end, P4; the taken answer, P4; and the uncertainty sentence, P4; all verified and repaired, the Architect writing the code and test hunks) and revision 1b after round 2, a review of the delta (two text findings, both adopted: the chat shows 30 messages and keeps 50, and the Limits' claims about the lines that a pending request and a card that has left the page add; the orchestrator also re-anchored the contract on the merged tree, where `src/probos/runtime.py` is one line later). It was committed before the code, as `d5d3be7b0` (revision 1b); the code review then led to revision 1c, committed as `258a8281f` (one `afterEach` in the E describe that waits 200 ms for the timers of the chat, which the Architect wrote, and the places of the contract that it makes stale; the code blocks of CR and IS, the counts and the mutation table did not change, and the test file's sha256 did). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1186: Build This Agent keeps its text until the vessel takes the request.** The button started the request and in the same press cleared the form, the enriched text and the typed guidance, so after a refusal, an error or a request that ended without an answer the line said why and his text was gone. Now `sendFromCard` returns whether the vessel took the request (a 2xx answer whose `status` is the card's `taken`: `started` for this card), and the button clears the text, the guidance and the form only then, and only if he pressed neither Edit nor Cancel meanwhile (a count for each card, bumped by Edit, by Cancel and by the clear itself, read at the press and after the answer, so a newer text that reads the same, which the vessel's no-model answer and the page's failure path both give, is not touched). While the request runs the button stays, dimmed and `aria-disabled`, and keeps the focus; when the text leaves, a focus on one of its three buttons goes to the card's Design Agent button, found by a lookup of the row after the answer, so it works after the chat was collapsed and opened again; a focus elsewhere is not moved.
- **BF-1186: Approve Build shows the vessel's refusal.** The button added "Executing build: ..." sent the request and did not read the answer: the vessel never runs a build there; it answers 200 with `status: 'error'` and the reason under `message`, and emits a `build_failure` event whose chat line is `Build not executed: ` and the same reason. Now Approve Build goes through the same sender as the other cards of the chat (the same body, one request at a time, dimmed and `aria-disabled` until the answer has been handled), a refusal reads `Build "<title>": <the vessel's words>` and an error, a request that ended without an answer or an answer that cannot be read gets the bridge's wording (which ends with "It is not known whether the build ran." except for a crew-scope refusal and an error that names a reason). The answer and the event travel apart and either can arrive first, so the page waits up to one second for a system line that begins `Build not executed: ` after the press and adds its own line only when none came; a message of his or of an agent does not stand for it. Limits, as the contract states them: a design that was taken can still fail later (the text is gone by then, as before); a request that never ends keeps the text and the lock and adds no line about its answer; the chat shows its last 30 messages and keeps 50, so a card can leave the page while a request runs; an event's line that comes more than one second after the answer stands beside the answer's line; the event's line names no build, so with two approvals in the same second one line can stand for both; Approve Build now carries the page's crew-scope token when the address has one, as the other cards do; and no browser was measured.
- **The files.** Production (2): `ui/src/store/chatCardRequests.ts` (111 to 150 lines; CR-1 to CR-4) and `ui/src/components/IntentSurface.tsx` (2,614 to 2,608 lines, six shorter; IS-1 to IS-8). Tests: 1 existing file changed, `ui/src/__tests__/IntentSurface.cardAnswers.bf1150.test.tsx` (TB, 450 to 718 lines; TB-1 to TB-4): 17 new runs (the E cases of the enriched text, 9, and the X cases of Approve Build, 8), 45 runs in the file (counted from its cases, as the contract's table has them; the measured runs are below), the shared teardown gains a wait of 1,200 ms after a failed case only, and the E cases get an `afterEach` of their own that waits 200 ms for the timers of the chat; no existing case changes and none is retired. Three paths in all (the commit `292e79602`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TB-1 to TB-4, then CR-1 to CR-4 and IS-1 to IS-8, checked by hash. A second call of the same kind of agent, after the code review, copied the oracle test file of revision 1c over the staged one, checked by hash. The first Builder's report began `BRIEF READ: 12042`: all 17 SEARCH/REPLACE pairs applied on the first call, with no "not found" or "not unique" reply; the hash after the test blocks (CC9D5349...) equalled the oracle's before the production blocks were applied; 40 tool calls, 17 of them edits; no finding. Its readings where its brief was silent: its first window of the prompt also showed section 1, which its brief said not to read, and it took nothing from it; it applied TB-1 and TB-2 as two edit calls in one response, which the hash showed lost nothing; the escapes `\u2B22` and `\u2014` reached the files as literal text, as the hash equality shows; its "before" pattern counts came from `git show HEAD:<path>`. The second call's report began `BRIEF READ: 2153`: the target held revision 1b's hash before the copy and revision 1c's after, and `git status --short` showed the test file as staged and changed again and the other two as staged. Neither ran a test, a type check or a build. Both reports are retained verbatim as `builder-apply-report.md` and `builder-tb-report.md` in `bf1186` of the lane's files, and the handoff records the delegations and the orchestrator's own hash checks. The orchestrator compared the hashes itself, on the work tree and again on the commit: `chatCardRequests.ts` `902FF26D4ADFE1F11A33CB859EEF730704DAD4190DC4E1F93DA719628561725E` (the base's is `A3DEFDA567869B83D94052BD633CECF94F33D46CB9C9F57A83D6CA97CBC189A0`), `IntentSurface.tsx` `0895585B58486BC88E5AD1D40F7DEBC4AE98590E98ADD4F7AB72D436968DD33D` (the base's is `8E3C9E6A5A71AC26484670FD62749797ADB4D03D161CA9C41267B1FDBA3D7DAB`) and TB `6EEDFC85E76E94D775FDDE8844E4E13FCD91A36E1A1015F9D8BF149AED7A4692` (the base's is `6A711592202E768DD6FF686F43CE073D6416322CD59B3543AC6BC2C69447CCF6`; revision 1b's was `CC9D5349D6CB282E48325A3282FB22FEE6C29CB00CA7C9CBFAF713C64D96EC2E`). The block checker read revision 1c CLEAN (12 production blocks, 4 test blocks, 1 tracker block, 0 new files, 18 SEARCH/REPLACE pairs, 28 mutation rows).
- **Not changed,** as the contract's section 8 lists: the vessel, its routes, their answers and their events; the bodies of both requests and the two lines that stand before them; Build Agent, Approve & Build and the choices on a failed build (their lines, their locks and when they come); Edit, Cancel, Skip, Reject, Enrich Spec and Open in Workstation; how the store turns an event into a line and every other `build_failure` line; `bridgeWrites.ts` and its other callers; and BF-1185's region of `IntentSurface.tsx`. F419 stays open (an agent's card can still send another request after one was taken: the page cannot tell whether the first design still runs) and so does F422 (a failure without a report needs a change on the vessel).

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TB (45 runs: the 28 of BF-1150's A cases and the 17 new ones, E 9 and X 8); **B** = six neighbouring files (`IntentSurface.selfModApprove` 2 runs, `BuildReview.bf978` 8, `BuildQueueApprove.bf937` 16, `safeMarkdown.surfaces.bf1140` 3, `useStore.test` 55 and `singleEntry.guard.ad1308` 4). **The base** is the tree of `190645ac3` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch8`, whose `ui` tree is that of BF-1186's own base `bd997892d`; for the red table the candidate's TB, the oracle file of revision 1c, was copied over the base's TB and restored afterwards by `git checkout`, with 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1186` of the lane's files, written by `host_checks_slice.ps1`, which reads the coordination issue and the commit charge before each step). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (09:45:35Z) | exit 0 (25.6 s, peak 1,465 MB) |
| The red table (TB over the base's code, 09:45:40Z) | **A: 45 run, 14 failed and 31 passed**, exit 1 (52.3 s, peak 525 MB), with no hang and no `not wrapped in act` line; the failures are E-1 (all four runs), E-2, E-4 (both runs), E-5, X-1, X-3 (all three runs), X-4 and X-5, and the three runs that pass on the base, as the contract says, are E-3 and X-2 (both runs: the guards) |
| Green on the candidate (09:46:45Z) | **A 45 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (34.7 s, peak 500 MB) |
| B on the base (09:47:35Z) | **88 passed** (6 files; 21.3 s, peak 511 MB), 67 `stderr |` headers, 188 `not wrapped in act` lines in two files (`BuildReview.bf978` 168 and `BuildQueueApprove.bf937` 20) |
| B on the candidate (09:48:08Z) | **88 passed** (6 files; 20.5 s, peak 472 MB), each file's passed, failed and skipped counts equal to the base's (2, 8, 16, 3, 55 and 4), the same 67 headers and the same 188 act lines in the same two files |

Each failure of the red table is at the assertion that the contract's table names (read in the red run's log, `red-bf1186-A-20261231-024545.out.txt` in `capped-b8`; the line numbers are those of TB, 718 lines): the four runs of E-1 at the text on the page (`:510`, the line having been asserted before), E-2 at the same assertion while the request is held (`:523`), both runs of E-4 and E-5 at a button that the base does not draw (Edit, Cancel and Build This Agent: Testing Library's "Unable to find an element with the text"), X-1 and X-4 at the missing line of the answer (`:637` and `:697`), the three runs of X-3 at the lines (`:684`: the answer's line is missing, and for no answer the line is `(Build approval request failed)`) and X-5 at three requests where one is expected (`:715`). The red run took 52.3 s and the green run 34.7 s; the contract's times (about 13 s more in the green run and about 30 s more in the red run than the file took before) were computed, and the file's own time before the change was not measured.

### Campaign of record

The mutation campaign is the 28 rows of the contract's section 6 over a baseline of 45 runs (TB; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change of `IntentSurface.tsx` (rows 1 to 11 and 25 to 27) or of `chatCardRequests.ts` (rows 12 to 24 and 28) that the cases its cell names are to kill. **It ran once, as 29 runs (the baseline and 28 rows) from 10:59:42Z to 11:21:16Z: the baseline passed 45 of 45, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 475 to 561 MB, 35.7 to 45.5 s each).** The record is `campaign-bf1186.json` in the lane's files (the runner's log is `campaign-run.log`; the base is `bd997892d`, whose `ui` tree is that of `190645ac3`; after the campaign `chatCardRequests.ts` hashes `902FF26D4ADFE1F11A33CB859EEF730704DAD4190DC4E1F93DA719628561725E`, `IntentSurface.tsx` `0895585B58486BC88E5AD1D40F7DEBC4AE98590E98ADD4F7AB72D436968DD33D` and TB `6EEDFC85E76E94D775FDDE8844E4E13FCD91A36E1A1015F9D8BF149AED7A4692` again, as the oracle's, and the work tree had no change). Row 4 clears the text before the answer, as the base does, and rows 1, 12 and 13 clear it after a refusal; rows 2, 3, 25 and 26 clear a text that he made meanwhile, and row 27 keeps the text after the chat was collapsed; row 17 leaves the answer of Approve Build unread, row 18 brings back the double line and row 28 takes a quotation for the event. Rows 1, 4, 9, 18, 21, 22, 23 and 24 each fail cases beyond the named killers (A-12 in rows 1 and 4, E-4 and E-5 in row 4, E-5 in row 9, X-4 and X-5 in rows 18 and 21, X-5 in rows 22 and 23, X-4 in row 24), as the contract says other cases may. `preventScroll` and the dimming have no row, because jsdom has no layout; the contract leaves them to the review.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TB 45 runs | none (baseline) | none | 45 passed (45) | none |
| 1 | `ui/src/components/IntentSurface.tsx` | E-1 | 5 failed, 40 passed (45) | A-12, **E-1** |
| 2 | `ui/src/components/IntentSurface.tsx` | E-4 | 2 failed, 43 passed (45) | **E-4** |
| 3 | `ui/src/components/IntentSurface.tsx` | E-4 | 2 failed, 43 passed (45) | **E-4** |
| 4 | `ui/src/components/IntentSurface.tsx` | E-1, E-2 | 9 failed, 36 passed (45) | A-12, **E-1**, **E-2**, E-4, E-5 |
| 5 | `ui/src/components/IntentSurface.tsx` | E-2 | 1 failed, 44 passed (45) | **E-2** |
| 6 | `ui/src/components/IntentSurface.tsx` | E-2, E-3, E-5 | 3 failed, 42 passed (45) | **E-2**, **E-3**, **E-5** |
| 7 | `ui/src/components/IntentSurface.tsx` | E-2 | 1 failed, 44 passed (45) | **E-2** |
| 8 | `ui/src/components/IntentSurface.tsx` | E-3 | 1 failed, 44 passed (45) | **E-3** |
| 9 | `ui/src/components/IntentSurface.tsx` | E-2 | 2 failed, 43 passed (45) | **E-2**, E-5 |
| 10 | `ui/src/components/IntentSurface.tsx` | A-12 | 1 failed, 44 passed (45) | **A-12** |
| 11 | `ui/src/components/IntentSurface.tsx` | X-5 | 1 failed, 44 passed (45) | **X-5** |
| 12 | `ui/src/store/chatCardRequests.ts` | E-1 | 4 failed, 41 passed (45) | **E-1** |
| 13 | `ui/src/store/chatCardRequests.ts` | E-1 [a refusal], E-1 [not JSON] | 2 failed, 43 passed (45) | **E-1** |
| 14 | `ui/src/store/chatCardRequests.ts` | A-12 | 1 failed, 44 passed (45) | **A-12** |
| 15 | `ui/src/store/chatCardRequests.ts` | X-1, X-4 | 2 failed, 43 passed (45) | **X-1**, **X-4** |
| 16 | `ui/src/store/chatCardRequests.ts` | X-1 | 1 failed, 44 passed (45) | **X-1** |
| 17 | `ui/src/store/chatCardRequests.ts` | X-1, X-3, X-4 | 5 failed, 40 passed (45) | **X-1**, **X-3**, **X-4** |
| 18 | `ui/src/store/chatCardRequests.ts` | X-2 | 4 failed, 41 passed (45) | **X-2**, X-4, X-5 |
| 19 | `ui/src/store/chatCardRequests.ts` | X-5 | 1 failed, 44 passed (45) | **X-5** |
| 20 | `ui/src/store/chatCardRequests.ts` | X-4 | 1 failed, 44 passed (45) | **X-4** |
| 21 | `ui/src/store/chatCardRequests.ts` | X-1, X-3 | 6 failed, 39 passed (45) | **X-1**, **X-3**, X-4, X-5 |
| 22 | `ui/src/store/chatCardRequests.ts` | X-2 [after the answer] | 2 failed, 43 passed (45) | **X-2**, X-5 |
| 23 | `ui/src/store/chatCardRequests.ts` | X-2 [after the answer] | 2 failed, 43 passed (45) | **X-2**, X-5 |
| 24 | `ui/src/store/chatCardRequests.ts` | X-2 | 3 failed, 42 passed (45) | **X-2**, X-4 |
| 25 | `ui/src/components/IntentSurface.tsx` | E-4 [Edit, the same text] | 1 failed, 44 passed (45) | **E-4** |
| 26 | `ui/src/components/IntentSurface.tsx` | E-4 [Cancel, another text] | 1 failed, 44 passed (45) | **E-4** |
| 27 | `ui/src/components/IntentSurface.tsx` | E-5 | 1 failed, 44 passed (45) | **E-5** |
| 28 | `ui/src/store/chatCardRequests.ts` | X-1 | 1 failed, 44 passed (45) | **X-1** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1184-bf-1185-bf-1186-the-hxi-batch-8-20261231` at `b97ff84258ba1b9ef4463eee9abdcbf491c36dec` (its `ui` subtree `10c045679675a34894b19ac6559e9741ec91dc69`; against `origin/main` `4b16f7bc7` (the merge of the main lane's pull request #2355, which holds no `ui/` path), whose `ui` subtree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, seven `ui/` paths differ). `npx tsc -b` there: exit 0 (28.8 s, peak 1,567 MB; the ledger `tsc-guarded.csv`, 12:45:04Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together (the three shards and the type check overlapped, where the shards of the earlier batches ran one after the other; the host had 32 logical processors and no gate of either lane), after the start note on the coordination issue (`8254322306`) and each after a read of that issue (shards at 12:44:38Z, 12:44:38Z and 12:44:37Z; the commit charges read at their starts: 63.8%, 63.8% and 63.6%): **628 files, 7,729 passed and 1 skipped** (shard 1: 210 files and 2,423 passed, 515.3 s, peak 1,370 MB; shard 2: 209 files and 2,796 passed, 547.3 s, peak 1,302 MB; shard 3: 209 files and 2,510 passed and 1 skipped, 496.7 s, peak 1,438 MB). The base is that `ui` subtree `e7d4c0628dd3`, on which the whole-suite run of the previous batch measured **627 files, 7,697 passed and 1 skipped**; this batch adds 1 file and 32 runs (BF-1184 10 runs in its new file, BF-1185 5 runs in an existing file and BF-1186 17 runs in an existing file), and 627 + 1 and 7,697 + 32 are the measured 628 and 7,729. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row, because the defects are the order of state and the reading of an answer in one component, the unit cases run the real component and the real store with only the network doubled, the focus moves by a direct call to a button that is on the page and enabled (that a button with `aria-disabled` keeps the focus in Chromium was measured by BF-1064 and BF-1157, and the dimmed card by BF-1150), and the cases cover the order of the answer and the event both ways. The tests are jsdom cases, and nothing was measured in a browser or against the real vessel.

### Review

- **Contract:** round 1 NOT READY (seven findings: P3 ordinary regression, P3 injected-only regression, P3 ordinary regression, P3 ordinary text, P4 ordinary text and two P4 injected-only text; `Size findings` 0; all verified and repaired as revision 1, the two injected-only ones too), round 2 (a delta review by the same reviewer) NOT READY (one P3 ordinary text finding, the window of 30 shown messages, and one P4 ordinary text finding, the Limits' claims about the lines that a pending request and a card that has left the page add; `Size findings` 0; both repaired as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, rounds 1 and 2:** Round 1 was a read-only `Diff Reviewer` on `gpt-6.1-sol`, run on the staged diff (no test, build, browser or server was started by it): **NOT READY, one P3 finding of ordinary reach in the new tests, `Size findings` 0.** Its properties about the production code held by reading: the sender returns `true` only for an OK answer whose `status` is the card's `taken`; the automatic clear follows both the taken-result guard and the per-card count that Edit and the Cancel beside the text bump (also for a replacement text that reads the same); a body that JSON cannot hold returns `false` before anything is locked or sent; the focus goes to the same card's Design Agent button when it was inside the buttons' row, looked up after the answer; the three other callers (`IntentSurface.tsx:1156`, `1576` and `1717`) keep `void` and their factories have no `eventLine`; the event's line or the answer's own line is added, and a taken answer adds none; every answer that is not a taken one unlocks the card, a request that never ends being the documented exception; the five body fields of the Approve Build request equal the base's (an executed comparison); and the vessel citations (`build.py` and the event stream, with the earlier commit that made the route answer `started`) are true. It enumerated that all 28 `old` anchors of the mutation table occur exactly once, and predicted the base outcomes from the assertions (14 runs fail and 3 pass as controls) without running them. **The finding:** a passing E case ends with timers of the opened chat still pending, the thread scroll after the chat opens (100 ms, `IntentSurface.tsx:202-206`) and the close of the pickers after the input loses the focus (150 ms, `:2336`), because the case waits only for the 50 ms focus timer and the shared teardown waits only after a failed case. Nothing observable fails, as those callbacks do nothing after the unmount, but a new case should leave none pending (the lane's `App.keys.bf1172.test.tsx` waits 200 ms for the same three timers). The orchestrator verified it by reading the component and the cases (the X cases are not affected: each waits 1,200 ms) and had the Architect write the repair: one `afterEach` in the E describe that waits 200 ms, with the places of the contract that it makes stale (revision 1c, `258a8281f`). **Round 2**, a delta review by the same reviewer (it counts as a round): **READY, no finding, `Size findings` 0.** It listed the timers that each of the nine E runs can leave and showed that 200 ms outlasts each, read the runner (`@vitest/runner` 4.1.12: `callSuiteHook` runs a suite's own `afterEach` hooks before its parent's, whatever `sequence.hooks` says) and the registrations of `afterEach` in the file (the shared one at line 208 and the E describe's at line 472; the A and X cases get no new wait), compared the staged files with the oracle (the two production files byte-identical to round 1, the test file different by the four added lines), read the ten hunks of the contract against the code, and recomputed the times (computed, not measured). It did not run any test, the block checker or the mutation campaign, and it did not review these documents or the pull request's text. The reports are retained verbatim as `review-code1-report.md` and `review-code2-report.md` in `bf1186` of the lane's files.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the two rows of the contract's section 9: the chat offers Approve Build although the vessel always refuses it (P3, ordinary reach, for the main lane, a decision: the vessel's own message says "review and approve to apply", `build.py:552`, the route refuses every approval, `build.py:105-133`, and its reason names a route that no control of the page calls; either the page sends the build to the queue, or it does not offer the button until the vessel can run the build); and the other buttons of the design form drop the focus (P4, keyboard reach: Edit and Cancel leave the page with their press, `IntentSurface.tsx:1262-1265, 1323, 1335-1339`, and Enrich Spec becomes natively disabled while it runs and then leaves, `:1248`). Rows F418 and F421 are repaired by this change; F419 and F422 stay open. #2034 stays open.
