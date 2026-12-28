# BF-1150 -- the main chat's approvals show the vessel's refusal

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 1, the repair of contract review round 1. CR writes the request's body before it locks the card, and each call of `setLock` keeps only the locked cards that are still in the chat, so the entry of a card that left goes with the next call (CR-1, A-13). Blank words count as none (A-3). The teardown settles held answers. P-4 puts the focus into the input and checks that the chat collapsed. The texts about an error's wording, a failure without a report and the focus carry their conditions. The new runs went from 26 to 28 and the mutation rows from 27 to 29.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 2, the repair of contract review round 2 (two findings). The header and the first Limit say when the entry of a card that left the chat goes. Property 7 of section 10 speaks only of a press that the lock ignores. No block, case, count or mutation row changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 -- revision 3, after code review round 1 (one finding, declined as a code repair). Section 4 now says that a case that passes can leave a lock too, why no later case reads it, and when a reset would be needed. The three built files, the runs, the counts and the mutation rows are those of revision 2.

**Status:** revision 3, after code review round 1 (one P3, declined: no case can read the state it names)
**Issue:** #2034 (F316). It stays open. The build-resolve half of F-122 on #1523 is repaired with it.
**Depends on:** nothing that is not merged. BF-1148 and BF-1149 share no source or test file with this change and may merge before or after it. All three change `DECISIONS.md` and `PROGRESS.md` and regenerate `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`. The orchestrator merges `origin/main` into the branch before the gate, keeps all entries and regenerates the ledger.
**Tests:** 28 new runs in 1 new file. No existing test is changed or retired.
**Tree of every anchor:** `9ad98d9eb54397b85a44de993900e0c9cf1b9bcf`, `HEAD:ui` = `28823d0ec75bf028728c99068febb0b48360a9b7`. Line numbers are those of this tree; they move in the built file.

## 0. Scope

Three cards of the main chat send a request and drop the vessel's answer. This change reads the answer and shows a refusal in the chat. UI only.

**Short names:** **CR** `ui/src/store/chatCardRequests.ts` (new); **IS** `ui/src/components/IntentSurface.tsx`; **BW** `ui/src/components/bridge/bridgeWrites.ts`; **ST** `ui/src/store/useStore.ts`; **CH** `src/probos/routers/chat.py`; **DE** `src/probos/routers/design.py`; **BU** `src/probos/routers/build.py`.

**Parts.** They are built together. If a review keeps one part from READY after round three, the other may land alone:

| | Without part B (the resolution) | Without part A (the two approvals) |
|---|---|---|
| Left out | IS-7, `buildResolution` in CR, the build row of `CARDS`, A-7, A-8, A-10 | IS-1, IS-4 to IS-6, IS-8, `agentDesign` and `designApproval` in CR, their rows of `CARDS`, A-3, A-8, A-9, A-11, A-12, A-13 |
| Runs | 19 (A-1 2, A-2 4, A-3 3, A-4 2, A-5 2, A-6 2, A-9, A-11, A-12, A-13), 3 pass on the base (A-4 2, A-6 agent) | 8 (A-1 1, A-2 2, A-4 1, A-5 1, A-6 1, A-7, A-10), 1 passes on the base (A-4) |
| Mutation rows left out | 4, 16, 19, 22, 23 (24 stay) | 3, 6, 11, 13, 14, 15, 17, 18, 20, 21, 24, 25, 26, 28, 29 (14 stay) |
| Stays unrepaired | the resolution of a failed build; F-122 stays as it is | both approvals; F316 stays |
| Probe rows left out | P-5 | P-1 to P-4 |

In a reduced variant the texts of sections 11 and 12 name only the part that lands. The orchestrator asks the Architect for the reduced files before a Builder starts.

## 1. Problem

| Premise | Evidence |
|---|---|
| Build Agent and Build This Agent add "Starting agent design...", send `POST /api/selfmod/approve` and drop the answer | IS:945-965, called at IS:1193 and IS:1333 |
| Approve & Build adds "Forwarding ... to Scotty...", sends `POST /api/design/approve` and drops the answer | IS:998-1011, called at IS:1767 |
| A choice on a failed build adds no line, sends `POST /api/build/resolve` and drops the answer; a rejected request goes to the console only | IS:1614-1627 |
| The self-mod route refuses with a 200, `status: 'error'` and its words under `response` | CH:1461-1462 |
| The design route refuses with a 200, `status: 'error'` and its words under `message` | DE:48-49 |
| The resolve route refuses in five places, each a 200 with `status: 'error'` and words under `message` | BU:146 (not found or expired), BU:159 (the checkout ProbOS runs from), BU:165 (the cleanup was incomplete), BU:191 (no files to commit), BU:228 (unknown resolution) |
| When a route takes the request it answers `started`, `forwarded` or `ok` | CH:1466-1469; DE:69; BU:180, 181, 206, 225 |
| None of the three sites has a guard against a second press, and nothing changes a proposal's `status` later, so each press sends another request | IS:1189, 1193, 1614, 1666, 1767; ST:4205 |

So a refusal leaves only "Starting agent design..." or "Forwarding ... to Scotty..." in the chat, which then is not true. For a resolution it leaves nothing at all.

**Reach.**
- Ordinary for a design and for a failed build. Both records live in the vessel's memory. They are gone after a restart, a failure also after 30 minutes (`src/probos/api.py:54-63, 268`), and after a first press that was taken.
- Narrow for an agent: self-modification must be off, and `config/system.yaml:330-331` turns it on.

**Not part of this:** `POST /api/build/approve` (IS:976). The vessel reports its refusal in a `build_failure` event with the reason (BU:121-128), and the chat shows it when that event arrives. When it does not, the refusal is lost, because the page drops the answer too (section 9).

## 2. Solution

A small module, CR, holds what each card sends and turns the answer into a line. The four buttons call it. It uses `sendWrite` and `unconfirmedNote` of BW, as the build queue's Approve and Reject do (`ui/src/store/buildQueueApprove.ts`).

### Rules

1. **The body is read.** Only the route's own status (`started`, `forwarded`, `ok`) in a 2xx answer counts as taken. Then the chat adds no line of its own, because the vessel's events report the work.
2. **A refusal shows the vessel's words** in a new line at the end of the chat, when the answer arrives. The line names its subject:
   - `Agent "wipe_disk": Self-modification is not enabled.`
   - `Design "Cache the index": Design d-1 not found or already processed`
   - `Build "Add a cache": Build not found or expired. Re-run the build.`

   The line that stood there before the request stays above it. A 2xx answer with another status and words is shown in the same way.
3. **Any other answer claims no more than it says.** After the subject comes:

   | Answer | Text |
   |---|---|
   | none (`fetch` rejects) | `the request got no answer from the vessel.` and what may have happened |
   | an HTTP error with a reason | `The vessel did not confirm the request (<status>: <reason>).` |
   | an HTTP error without a reason | `The vessel did not confirm the request (<status>).` and what may have happened |
   | a crew-scope refusal | BW's text for it (`crewScopeRefusal`) |
   | a 2xx without its own status whose words are missing or blank, or not JSON | `The vessel's answer to the request could not be read.` and what may have happened |

   What may have happened: `The design may still have started.`, `The proposal may still have been forwarded.`, `It may still have been carried out.` For a failed build, "the request" is the label of the choice in quotes. The lines `(Self-mod request failed)` and `(Design approval request failed)` and the console message go away.

   When the page cannot write the request's body as JSON, it sends nothing, locks nothing and adds one line: the subject and `The HXI could not send the request.` The line that stands before a request is then not added.
4. **One request per card at a time.** A press while the card's request runs sends nothing and adds no line. The buttons that send are `aria-disabled` and dimmed; those that stay on the page keep the focus. Build This Agent leaves the page when it sends, as it does today (section 9).
5. **What the card does after the answer.** After a refusal, an error or no answer it can be pressed again. After the vessel took a design or a resolution it stays locked: the vessel has removed its record (DE:51; BU:171, 196, 209), and another press could only bring a refusal that misleads while the build runs. After the vessel took an agent's design the card can be pressed again, as today, because a design that fails later may need another try.
6. **The lock belongs to the card,** by the id of its chat message. A retried build that fails again with a report comes back with the same build id on a new card (BU:626-643, ST:3929-3931), and the new card must work. A failure without a report adds a line and no card (BU:644-650, ST:3932-3935).
7. **The token.** The three sites send a plain `fetch` today. Through `sendWrite` they carry the page's crew-scope token when the address has one, as the Bridge's writes do (BF-1118). None of the three routes asks for it today. The bodies do not change.

### The order of events

| Order | Result | Shown by |
|---|---|---|
| the answer comes after he sent other messages | the line stands at the end and names its subject | A-8 |
| two cards are answered in the reverse order | each line names its own card | A-8 |
| he collapsed the chat while the request runs | the line is there when he opens it. IS stays mounted beside every main view (`ui/src/App.tsx:131`) | A-9 |
| a second press while the request runs | nothing is sent | A-5 |
| a press after the vessel took the request | a design or a build: nothing is sent; an agent: a new request | A-6 |
| the vessel's event arrives before the answer | only the event's line | A-4 |
| the retried build fails again with a report and the same id | the new card works, the old one stays locked | A-10 |
| he clears the conversation while the request runs | the line comes alone | by reading, no case |

Browser needed: that a late line lies in view in a long thread, what a real double click sends, and that the dimmed choices stay dimmed after the mouse leaves. Section 12 has the page.

### Limits

- There is no time limit. While its message remains in the chat, an unanswered request keeps its card locked. When the message has left the chat, the next call of `setLock` for any card removes the entry, also when the request was never answered. A reload removes all locks.
- The lock lives in the page. A reload removes the cards and keeps the texts (ST:3311-3314).
- If the event stream is down, a resolution that was taken shows only its dimmed buttons.
- A new line moves the thread to its end, as every new line does (IS:191-195), also when he had scrolled up.
- The lines are drawn as Markdown, like every line of the vessel. A name such as `__init__` loses its underscores.
- After an error or no answer, a second press can start a second agent design, or meet "already processed" for a design that was forwarded. The first line says that it may have happened, unless the error named a reason.
- After the vessel took a design or a resolution, Reject and Skip still act as before.
- Without a title the line reads `Build "": ...`.

### Rejected

| Option | Why not |
|---|---|
| change or remove the line that stood before the request | the vessel's events may already stand under it, and a chat line that changes later is harder to follow |
| add that line only when the vessel took the request | its events can arrive before the answer, so the order would be wrong |
| a status text inside the card | the card can be out of view by then; the chat's end is where he looks |
| `postOutcome`, `postWorkItem` | both take any 2xx as done (`ui/src/components/wardroom/wardRoomRefusal.ts:15`, `ui/src/store/workTabForms.ts:67`) |
| `UnsentLine` | it belongs to the Ward Room's composer; the chat has its own thread |
| a lock by build id or design id | see rule 6 |
| the native `disabled` attribute | the button would lose the focus |
| hide the buttons after the vessel took the request | he could not see what he chose |
| an event from the vessel for each refusal | a vessel change for something the answer already carries |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

**CR-1.** New file `ui/src/store/chatCardRequests.ts`:

```ts
/* BF-1150 (#2034 F316): what three cards of the main chat send: a proposed agent, a proposed design and a failed build.
 * Their routes answer a refusal with a 200 whose body says `status: 'error'`, so the body is read. A 2xx answer without the
 * status that means "taken" is shown in the vessel's words when it has some; `answerText` has the text for any other. */
import { create } from 'zustand';
import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';
import type { ArchitectProposalView, BuildFailureReport, SelfModProposal } from './types';
import { useStore } from './useStore';

interface CardRequest {
  url: string;
  body: unknown;
  /** What the line about the answer is about, and how it names the request. */
  subject: string;
  request: string;
  /** The line that the chat adds before it sends the request. */
  before: string | null;
  /** The `status` of the answer when the vessel took the request, and whether the card can then send another one. */
  taken: string;
  again: boolean;
  /** The answer's key for the vessel's words. */
  words: 'message' | 'response';
  /** What may have happened when the answer does not say. */
  uncertain: string;
}

/** The cards that send nothing now, by the id of their chat message: a request runs, or the vessel took one that it takes
 *  only once. An opened card has no entry. Not by build id: a retried build that fails again keeps its build id, and it
 *  brings a new card when the failure carries a report. */
export const useLockedCards = create<Record<string, boolean>>(() => ({}));

/** Locks or opens one card. Each call also drops the cards that are no longer in the chat. */
function setLock(cardId: string, locked: boolean): void {
  const inChat = new Set(useStore.getState().chatHistory.map((message) => message.id));
  useLockedCards.setState((cards) => Object.fromEntries(
    Object.entries({ ...cards, [cardId]: locked }).filter(([id, on]) => on && inChat.has(id)),
  ), true);
}

export const agentDesign = (proposal: SelfModProposal): CardRequest => ({
  url: '/api/selfmod/approve',
  body: {
    intent_name: proposal.intent_name,
    intent_description: proposal.intent_description,
    parameters: proposal.parameters || {},
    original_message: proposal.original_message || '',
    // AD-1194 A-2: names the build request the click approves; JSON drops it when absent.
    capability_request_id: proposal.capability_request_id,
  },
  subject: `Agent "${proposal.intent_name}"`,
  request: 'the request',
  before: 'Starting agent design...',
  taken: 'started', again: true,
  words: 'response',
  uncertain: 'The design may still have started.',
});

export const designApproval = (proposal: ArchitectProposalView): CardRequest => ({
  url: '/api/design/approve',
  body: { design_id: proposal.design_id },
  subject: `Design "${proposal.title}"`,
  request: 'the request',
  before: `Forwarding "${proposal.title}" to Scotty...`,
  taken: 'forwarded', again: false,
  words: 'message',
  uncertain: 'The proposal may still have been forwarded.',
});

export const buildResolution = (report: BuildFailureReport, option: { id: string; label: string }): CardRequest => ({
  url: '/api/build/resolve',
  body: { build_id: report.build_id, resolution: option.id },
  subject: `Build "${report.title}"`,
  request: `"${option.label}"`,
  before: null,
  taken: 'ok', again: false,
  words: 'message',
  uncertain: 'It may still have been carried out.',
});

/** The text for an answer, or `null` when the vessel took the request: its events report the work. */
function answerText(answer: Awaited<ReturnType<typeof sendWrite>>, card: CardRequest): string | null {
  if (!answer.ok) return unconfirmedNote(answer, card.request, card.uncertain);
  const body = (answer.body ?? {}) as Record<string, unknown>;
  if (body.status === card.taken) return null;
  const words = body[card.words];
  if (typeof words === 'string' && words.trim() !== '') return words;
  return `The vessel's answer to ${card.request} could not be read. ${card.uncertain}`;
}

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
  setLock(cardId, true);
  if (card.before !== null) say(card.before);
  const answer = await sendWrite(card.url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
  });
  const text = answerText(answer, card);
  setLock(cardId, text === null && !card.again);
  if (text !== null) say(`${card.subject}: ${text}`);
}
```

The blocks IS-1 to IS-8 change `ui/src/components/IntentSurface.tsx`, nine pairs in all.

**IS-1.** `ui/src/components/IntentSurface.tsx`, the type that is no longer used here:

```
<<<<<<< SEARCH
import type { SelfModProposal, BuildProposal, BuildFailureReport, ArchitectProposalView, Agent, ChatAttachment } from '../store/types';
=======
import type { SelfModProposal, BuildProposal, BuildFailureReport, Agent, ChatAttachment } from '../store/types';
>>>>>>> REPLACE
```

**IS-2.** The import:

```
<<<<<<< SEARCH
import { BuildReviewLists } from './chat/BuildReviewLists';
=======
import { BuildReviewLists } from './chat/BuildReviewLists';
import { agentDesign, buildResolution, designApproval, sendFromCard, useLockedCards } from '../store/chatCardRequests';
>>>>>>> REPLACE
```

**IS-3.** The locked cards:

```
<<<<<<< SEARCH
  const addChatMessage = useStore((s) => s.addChatMessage);
=======
  const addChatMessage = useStore((s) => s.addChatMessage);
  const lockedCards = useLockedCards();
>>>>>>> REPLACE
```

**IS-4.** The agent's callback goes:

```
<<<<<<< SEARCH
  /* ── approve self-mod proposal ── */
  const approveSelfMod = useCallback(async (proposal: SelfModProposal) => {
    addChatMessage('system', 'Starting agent design...');

    try {
      await fetch('/api/selfmod/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          intent_name: proposal.intent_name,
          intent_description: proposal.intent_description,
          parameters: proposal.parameters || {},
          original_message: proposal.original_message || '',
          // AD-1194 A-2: names the build request the click approves; JSON drops it when absent.
          capability_request_id: proposal.capability_request_id,
        }),
      });
      // Progress and results come via WebSocket events
    } catch {
      addChatMessage('system', '(Self-mod request failed)');
    }
  }, [addChatMessage]);

  /* ── skip self-mod proposal ── */
=======
  /* ── skip self-mod proposal ── */
>>>>>>> REPLACE
```

**IS-5.** The design's callback goes:

```
<<<<<<< SEARCH
  /* ── approve architect proposal → forward to builder ── */
  const approveDesign = useCallback(async (proposal: ArchitectProposalView) => {
    addChatMessage('system', `Forwarding "${proposal.title}" to Scotty...`);
    try {
      await fetch('/api/design/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          design_id: proposal.design_id,
        }),
      });
    } catch {
      addChatMessage('system', '(Design approval request failed)');
    }
  }, [addChatMessage]);

  /* ── reject architect proposal ── */
=======
  /* ── reject architect proposal ── */
>>>>>>> REPLACE
```

**IS-6.** Build Agent and Build This Agent, two pairs:

```
<<<<<<< SEARCH
                            onClick={() => approveSelfMod(msg.selfModProposal!)}
                            style={{
=======
                            onClick={() => void sendFromCard(msg.id, agentDesign(msg.selfModProposal!))}
                            aria-disabled={lockedCards[msg.id] || undefined}
                            style={{
                              opacity: lockedCards[msg.id] ? 0.5 : 1,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
                                onClick={() => {
                                  approveSelfMod({
                                    ...msg.selfModProposal!,
                                    intent_description: enrichedSpec[msg.id]!,
                                  });
                                  setVibeMode(prev => ({ ...prev, [msg.id]: false }));
                                  setEnrichedSpec(prev => ({ ...prev, [msg.id]: null }));
                                  setVibeInput(prev => ({ ...prev, [msg.id]: '' }));
                                }}
                                style={{
=======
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
                                aria-disabled={lockedCards[msg.id] || undefined}
                                style={{
                                  opacity: lockedCards[msg.id] ? 0.5 : 1,
>>>>>>> REPLACE
```

**IS-7.** The choices of a failed build. Their row is dimmed, not each button, because the buttons' mouse handlers write their own opacity (IS:1650-1655):

```
<<<<<<< SEARCH
                          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                            {msg.buildFailureReport.resolution_options.map((opt) => (
                              <button
                                key={opt.id}
                                title={opt.description}
                                onClick={async () => {
                                  try {
                                    await fetch('/api/build/resolve', {
                                      method: 'POST',
                                      headers: { 'Content-Type': 'application/json' },
                                      body: JSON.stringify({
                                        build_id: msg.buildFailureReport!.build_id,
                                        resolution: opt.id,
                                      }),
                                    });
                                  } catch (e) {
                                    console.error('Resolution failed:', e);
                                  }
                                }}
                                style={{
=======
                          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', opacity: lockedCards[msg.id] ? 0.5 : 1 }}>
                            {msg.buildFailureReport.resolution_options.map((opt) => (
                              <button
                                key={opt.id}
                                title={opt.description}
                                onClick={() => void sendFromCard(msg.id, buildResolution(msg.buildFailureReport!, opt))}
                                aria-disabled={lockedCards[msg.id] || undefined}
                                style={{
>>>>>>> REPLACE
```

**IS-8.** Approve & Build:

```
<<<<<<< SEARCH
                            onClick={() => approveDesign(msg.architectProposal!)}
                            style={{
=======
                            onClick={() => void sendFromCard(msg.id, designApproval(msg.architectProposal!))}
                            aria-disabled={lockedCards[msg.id] || undefined}
                            style={{
                              opacity: lockedCards[msg.id] ? 0.5 : 1,
>>>>>>> REPLACE
```

IS-6 holds two SEARCH/REPLACE pairs, so the file has nine pairs in all.

## 4. Tests

One new file. It mounts the real `IntentSurface` on the real store and presses the real buttons. Only `fetch` is doubled. The double lists its routes in `READS` and `WRITES`, and each case fails if anything else was requested. The cards of a design and of a failed build come from their events through `handleEvent`.

| Case | What it asserts | On the tree before this change |
|---|---|---|
| A-1 (3) | agent, design, build: a refusal adds the vessel's words as the last line, under the earlier one, and the request is exact | fails: the last line is missing |
| A-2 (6) | each of the three with no answer, and with a 500 in plain text | fails: another line, or none |
| A-3 (3) | a 200 that is not JSON, an `error` without words, and an `error` whose words are blank | fails: the line is missing |
| A-4 (3, guard) | the vessel takes the request and its event comes first: only the event's line | passes |
| A-5 (3) | two presses while the request runs: one request, one line, the button is `aria-disabled` | fails: two requests |
| A-6 (3) | a press after the vessel took the request: a design and a build send nothing, an agent sends again | design and build fail: `aria-disabled` is `null`. The agent passes |
| A-7 | the cleanup refusal is shown, and Abort then works and locks the card | fails: the line is missing |
| A-8 | two cards, a message in between, answers in the reverse order: each line names its card | fails: both lines are missing |
| A-9 | the chat is collapsed while the request runs: the line is there when it opens | fails: the line is missing |
| A-10 | a retried build fails again with a report and the same build id: the old card stays locked, the new one works | fails: `aria-disabled` is `null` on both |
| A-11 | with `?token=` in the address the request carries it | fails: no header |
| A-12 | Build This Agent sends the enriched text; while Build Agent's request runs it sends nothing and the text stays | fails: `aria-disabled` is `null` |
| A-13 | an agent whose parameters JSON cannot hold: one line says that the HXI could not send the request, nothing is sent and the card stays open | fails: other lines |

28 runs. On the base 24 fail and 4 pass (A-4 three times, A-6 for the agent).

**TA-1.** New file `ui/src/__tests__/IntentSurface.cardAnswers.bf1150.test.tsx`:

```tsx
/** BF-1150 (#2034 F316): the main chat shows the vessel's answer to what its cards send. The component and the store are
 * real. `fetch` is doubled: READS and WRITES list its routes, and a request for anything else fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { IntentSurface } from '../components/IntentSurface';
import { useStore } from '../store/useStore';

type Reply = () => Response | Promise<Response>;
interface Sent { url: string; body: unknown; token: string | null }

const GENERATION = 'e'.repeat(32);
const AGENT_URL = '/api/selfmod/approve';
const DESIGN_URL = '/api/design/approve';
const BUILD_URL = '/api/build/resolve';
const ENRICH_URL = '/api/selfmod/enrich';
const WRITES = [AGENT_URL, DESIGN_URL, BUILD_URL, ENRICH_URL];
const READS: Record<string, unknown> = {
  '/api/wardroom/dms': [],
  '/api/capability-requests/actionable': { view: 'actionable', requests: [] },
  '/api/skill-requests?status=pending': { requests: [] },
  '/api/system/extensions': { commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] },
};

const EXPIRED = 'Build not found or expired. Re-run the build.';
const CLEANUP = "Not run: the failed build's cleanup was incomplete, so its checkout is not known to be as the "
  + 'build found it and may hold the git configuration its tests left. Check the checkout against '
  + 'the cleanup notes in the failure report, then abort and start a new build.';
const RETRY = 'Retry targeted tests only';

let sent: Sent[] = [];
let replies: Reply[] = [];
let unexpected: string[] = [];
/** Settles each held reply, so that the teardown can finish one that a failed case left. */
let waiting: Array<(response: Response) => void> = [];
let sequence = 0;

const json = (body: unknown): Response => new Response(JSON.stringify(body), {
  status: 200, headers: { 'Content-Type': 'application/json' },
});
const plain = (text: string, status: number): Response => new Response(text, { status });

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const url = String(input);
  const method = init?.method ?? 'GET';
  if (method === 'GET' && url in READS) return json(READS[url]);
  if (method === 'POST' && WRITES.includes(url)) {
    sent.push({ url, body: JSON.parse(String(init?.body)), token: new Headers(init?.headers).get('Authorization') });
    const reply = replies.shift();
    if (reply) return reply();
  }
  unexpected.push(`${method} ${url}`);
  throw new TypeError(`no reply planned for ${method} ${url}`);
}

/** A reply that waits until the case, or the teardown, settles it. */
function hold(): { reply: Reply; settle: (response: Response) => void } {
  let settle: (response: Response) => void = () => {};
  const answer = new Promise<Response>((resolve) => { settle = resolve; });
  waiting.push(settle);
  return { reply: () => answer, settle: (response) => settle(response) };
}

async function turns(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 5; turn += 1) await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

function frame(type: string, data: Record<string, unknown>): void {
  sequence += 1;
  const stream = { generation: GENERATION, sequence };
  act(() => { useStore.getState().handleEvent({ type, data, timestamp: 1, stream }); });
}

const lines = (): string[] => useStore.getState().chatHistory.map((message) => message.text);
const lastLine = (): string | undefined => lines().slice(-1)[0];
const page = (): string => document.body.textContent ?? '';
const button = (name: string, index = 0): HTMLElement => screen.getAllByText(name)[index];
const locked = (name: string, index = 0): string | null => button(name, index).getAttribute('aria-disabled');
const press = (name: string, index = 0): void => { fireEvent.click(button(name, index)); };
const openChat = (): void => { fireEvent.click(screen.getByText(/Ask ProbOS/)); };

async function mount(): Promise<void> {
  render(<IntentSurface />);
  openChat();
  await turns();
}

function showAgent(parameters: Record<string, string> = { device: 'which disk' }): void {
  act(() => {
    useStore.getState().addChatMessage('system', 'I can build one.', {
      selfModProposal: {
        intent_name: 'wipe_disk', intent_description: 'wipe a disk', parameters,
        original_message: 'please wipe the spare disk', status: 'proposed', capability_request_id: 'req-9',
      },
    });
  });
}

function showDesign(): void {
  frame('design_generated', {
    design_id: 'd-1', title: 'Cache the index', summary: 'A cache', rationale: 'It is slow', roadmap_ref: '',
    priority: 'medium', dependencies: [], risks: [], llm_output: '', message: 'A proposal is ready.',
    build_spec: {
      title: 'Cache the index', description: 'Add a cache', target_files: [], reference_files: [], test_files: [],
      ad_number: 0, constraints: [],
    },
  });
}

function showBuild(): void {
  frame('build_failure', {
    build_id: 'b-1', message: 'Build failed',
    report: {
      build_id: 'b-1', ad_number: 0, title: 'Add a cache', branch_name: '', files_written: [], files_modified: [],
      failure_category: 'test_failure', failure_summary: 'Two tests failed.', raw_error: '', failed_tests: [],
      error_locations: [], fix_attempts: 0, fix_descriptions: [], review_result: '', review_issues: [],
      resolution_options: [
        { id: 'retry_targeted', label: RETRY, description: 'Run only tests related to changed files' },
        { id: 'abort', label: 'Abort', description: 'Dismiss the failed build.' },
      ],
    },
  });
}

interface Card {
  name: string;
  show: () => void;
  control: string;
  url: string;
  body: unknown;
  /** The lines that the chat adds before the request. */
  before: string[];
  refusal: unknown;
  refused: string;
  noAnswer: string;
  unconfirmed: string;
  taken: unknown;
  event: { type: string; data: Record<string, unknown>; line: string };
  again: boolean;
}

const CARDS: Card[] = [
  {
    name: 'agent', show: showAgent, control: 'Build Agent', url: AGENT_URL,
    body: {
      intent_name: 'wipe_disk', intent_description: 'wipe a disk', parameters: { device: 'which disk' },
      original_message: 'please wipe the spare disk', capability_request_id: 'req-9',
    },
    before: ['Starting agent design...'],
    refusal: { response: 'Self-modification is not enabled.', status: 'error' },
    refused: 'Agent "wipe_disk": Self-modification is not enabled.',
    noAnswer: 'Agent "wipe_disk": the request got no answer from the vessel. The design may still have started.',
    unconfirmed: 'Agent "wipe_disk": The vessel did not confirm the request (500). The design may still have started.',
    taken: { response: 'Starting agent design...', status: 'started' },
    event: {
      type: 'self_mod_started', data: { message: "Designing agent for 'wipe_disk'..." },
      line: "Designing agent for 'wipe_disk'...",
    },
    again: true,
  },
  {
    name: 'design', show: showDesign, control: '\u2609 Approve & Build', url: DESIGN_URL,
    body: { design_id: 'd-1' },
    before: ['Forwarding "Cache the index" to Scotty...'],
    refusal: { status: 'error', message: 'Design d-1 not found or already processed' },
    refused: 'Design "Cache the index": Design d-1 not found or already processed',
    noAnswer: 'Design "Cache the index": the request got no answer from the vessel. The proposal may still have been forwarded.',
    unconfirmed: 'Design "Cache the index": The vessel did not confirm the request (500). The proposal may still have been forwarded.',
    taken: { status: 'forwarded', design_id: 'd-1', build_id: 'b-2', message: 'Proposal approved' },
    event: {
      type: 'build_progress', line: 'Preparing build context...',
      data: { build_id: 'b-2', step: 'preparing', step_label: 'Preparing build context...', current: 1, total: 3 },
    },
    again: false,
  },
  {
    name: 'build', show: showBuild, control: RETRY, url: BUILD_URL,
    body: { build_id: 'b-1', resolution: 'retry_targeted' },
    before: [],
    refusal: { status: 'error', message: EXPIRED },
    refused: `Build "Add a cache": ${EXPIRED}`,
    noAnswer: `Build "Add a cache": "${RETRY}" got no answer from the vessel. It may still have been carried out.`,
    unconfirmed: `Build "Add a cache": The vessel did not confirm "${RETRY}" (500). It may still have been carried out.`,
    taken: { status: 'ok', resolution: 'retry_targeted', build_id: 'b-1' },
    event: {
      type: 'build_progress', line: 'Retrying build...',
      data: { build_id: 'b-1', step: 'retrying', step_label: 'Retrying build...', current: 1, total: 3 },
    },
    again: false,
  },
];

beforeEach(() => {
  sent = [];
  replies = [];
  unexpected = [];
  waiting = [];
  sequence = 0;
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useStore.setState({ chatHistory: [], liveGeneration: GENERATION, liveSequence: 0 });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  waiting.forEach((settle) => settle(json({}))); // no effect on a reply that its case settled
  await turns();
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
});

describe('BF-1150: a card of the main chat shows the answer of the vessel', () => {
  it.each(CARDS)('A-1 [$name] a refusal is shown in the words of the vessel', async (card) => {
    replies = [() => json(card.refusal)];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, card.refused]);
    expect(page()).toContain(card.refused);
    expect(sent).toEqual([{ url: card.url, body: card.body, token: null }]);
  });

  it.each(CARDS.flatMap((card) => [
    { name: `${card.name}, no answer`, card, line: card.noAnswer, reply: () => Promise.reject(new TypeError('Failed to fetch')) },
    { name: `${card.name}, 500`, card, line: card.unconfirmed, reply: () => plain('Internal Server Error', 500) },
  ]))('A-2 [$name] the line says what is not known', async ({ card, line, reply }) => {
    replies = [reply];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, line]);
    expect(page()).toContain(line);
  });

  it.each([
    { name: 'not JSON', reply: () => plain('<html></html>', 200) },
    { name: 'an error without words', reply: () => json({ status: 'error' }) },
    { name: 'blank words', reply: () => json({ status: 'error', message: ' ' }) },
  ])('A-3 [$name] an answer that says nothing is named as that', async ({ reply }) => {
    replies = [reply];
    await mount();
    showDesign();

    press('\u2609 Approve & Build');
    await turns();

    expect(lastLine()).toBe('Design "Cache the index": The vessel\'s answer to the request could not be read. '
      + 'The proposal may still have been forwarded.');
  });

  it.each(CARDS)('A-4 [$name] a request that was taken adds no line to that of its event', async (card) => {
    const held = hold();
    replies = [held.reply];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    await turns();
    frame(card.event.type, card.event.data);
    held.settle(json(card.taken));
    await turns();

    expect(sent).toHaveLength(1);
    expect(lines()).toEqual([...earlier, ...card.before, card.event.line]);
  });

  it.each(CARDS)('A-5 [$name] a second press while the request runs sends nothing', async (card) => {
    const held = hold();
    replies = [held.reply];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    press(card.control);
    await turns();

    expect(sent).toHaveLength(1);
    expect(lines()).toEqual([...earlier, ...card.before]);
    expect(locked(card.control)).toBe('true');
    held.settle(json(card.taken));
    await turns();
  });

  it.each(CARDS)('A-6 [$name] a press after the request was taken', async (card) => {
    const taken: Reply = () => json(card.taken);
    replies = card.again ? [taken, taken] : [taken];
    await mount();
    card.show();

    press(card.control);
    await turns();
    expect(locked(card.control)).toBe(card.again ? null : 'true');

    press(card.control);
    await turns();
    expect(sent).toHaveLength(card.again ? 2 : 1);
  });

  it('A-7 after the cleanup refusal, Abort works', async () => {
    replies = [() => json({ status: 'error', message: CLEANUP }), () => json({ status: 'ok', resolution: 'abort' })];
    await mount();
    showBuild();

    press(RETRY);
    await turns();
    expect(lastLine()).toBe(`Build "Add a cache": ${CLEANUP}`);
    expect(locked('Abort')).toBeNull();

    press('Abort');
    await turns();
    expect(sent.map((request) => request.body)).toEqual([
      { build_id: 'b-1', resolution: 'retry_targeted' }, { build_id: 'b-1', resolution: 'abort' },
    ]);
    expect(lastLine()).toBe(`Build "Add a cache": ${CLEANUP}`);
    expect(locked('Abort')).toBe('true');
  });

  it('A-8 two answers in the reverse order each name their card', async () => {
    const design = hold();
    const build = hold();
    replies = [design.reply, build.reply];
    await mount();
    showDesign();
    showBuild();

    press('\u2609 Approve & Build');
    press(RETRY);
    await turns();
    act(() => { useStore.getState().addChatMessage('user', 'Are you there?'); });
    build.settle(json({ status: 'error', message: EXPIRED }));
    await turns();
    design.settle(json({ status: 'error', message: 'Design d-1 not found or already processed' }));
    await turns();

    expect(lines().slice(-3)).toEqual([
      'Are you there?',
      `Build "Add a cache": ${EXPIRED}`,
      'Design "Cache the index": Design d-1 not found or already processed',
    ]);
  });

  it('A-9 the line is there when the chat was collapsed meanwhile', async () => {
    const held = hold();
    replies = [held.reply];
    await mount();
    showDesign();
    press('\u2609 Approve & Build');
    await turns();
    fireEvent.keyDown(screen.getByPlaceholderText('Ask ProbOS...'), { key: 'Escape' });
    expect(page()).not.toContain('Forwarding');

    held.settle(json({ status: 'error', message: 'Design d-1 not found or already processed' }));
    await turns();
    openChat();
    await turns();

    expect(page()).toContain('Forwarding');
    expect(page()).toContain('Design "Cache the index": Design d-1 not found or already processed');
  });

  it('A-10 a retried build that fails again with a report brings a card that works', async () => {
    replies = [
      () => json({ status: 'ok', resolution: 'retry_targeted', build_id: 'b-1' }),
      () => json({ status: 'error', message: EXPIRED }),
    ];
    await mount();
    showBuild();
    press(RETRY);
    await turns();
    showBuild();

    expect([locked(RETRY, 0), locked(RETRY, 1)]).toEqual(['true', null]);
    press(RETRY, 0);
    await turns();
    expect(sent).toHaveLength(1);
    press(RETRY, 1);
    await turns();
    expect(sent).toHaveLength(2);
    expect(lastLine()).toBe(`Build "Add a cache": ${EXPIRED}`);
  });

  it('A-11 the request carries the token of the page', async () => {
    window.history.replaceState(null, '', '/?token=abc');
    replies = [() => json({ status: 'forwarded' })];
    await mount();
    showDesign();

    press('\u2609 Approve & Build');
    await turns();

    expect(sent.map((request) => request.token)).toEqual(['Bearer abc']);
  });

  it('A-12 Build This Agent sends the enriched text and shares the lock of its card', async () => {
    const held = hold();
    const refusal = { response: 'Self-modification is not enabled.', status: 'error' };
    replies = [() => json({ enriched: 'Ask first, then wipe.' }), held.reply, () => json(refusal)];
    await mount();
    showAgent();
    press('Design Agent');
    fireEvent.change(screen.getByPlaceholderText(/DuckDuckGo/), { target: { value: 'ask first' } });
    press('Enrich Spec');
    await turns();

    press('Build Agent');
    await turns();
    expect(locked('\u2B22 Build This Agent')).toBe('true');
    press('\u2B22 Build This Agent');
    await turns();
    expect(sent.map((request) => request.url)).toEqual([ENRICH_URL, AGENT_URL]);
    expect(page()).toContain('Ask first, then wipe.');

    held.settle(json(refusal));
    await turns();
    press('\u2B22 Build This Agent');
    await turns();
    expect(sent).toHaveLength(3);
    expect(sent[2]).toMatchObject({ url: AGENT_URL, body: { intent_description: 'Ask first, then wipe.' } });
  });

  it('A-13 a body that JSON cannot hold is not sent, and the card stays open', async () => {
    const loop: Record<string, unknown> = {};
    loop.self = loop;
    await mount();
    showAgent(loop as Record<string, string>);
    const earlier = lines();

    press('Build Agent');
    await turns();

    expect(lines()).toEqual([...earlier, 'Agent "wipe_disk": The HXI could not send the request.']);
    expect(sent).toEqual([]);
    expect(locked('Build Agent')).toBeNull();
  });
});
```

The hooks settle every held answer and reset `useStore`. They do not reset `useLockedCards`, so M1 needs no CR. A case can leave a lock there, also when it passes: a design or a resolution that was taken stays locked. No later case reads it. IS and `sendFromCard` look a lock up only by the id of a chat message, and these ids carry the time and a random part (ST:3296). The next call of `setLock` drops the entry, because its message is no longer in the chat. A new case that gives a card a fixed id would need a reset of `useLockedCards` after the held answers are settled.

`IntentSurface.selfModApprove.test.tsx` stays as it is. Its double answers `{}`, so the chat now adds one "could not be read" line there. The test asserts only the request's body, which is unchanged.

`READS` is by reading. If the scratch run of section 7 names another background GET, the orchestrator adds it with a body that the page accepts and notes it in the Build notes. That is the one change to this file that needs no Architect.

## 5. Enumeration

Searches over `ui/src`, `ui/e2e`, `desktop` and `tests`:

| Changed or removed | Consumers |
|---|---|
| `approveSelfMod` | IS:1193, IS:1333. None outside IS |
| `approveDesign` | IS:1767. None outside IS |
| `(Self-mod request failed)`, `(Design approval request failed)`, `Resolution failed:` | none in a test or in another source file |
| `/api/selfmod/approve`, `/api/design/approve`, `/api/build/resolve` in the page | IS, and `IntentSurface.selfModApprove.test.tsx:36`. The other hits are vessel tests in `tests/` |
| `ArchitectProposalView` in IS | only the callback that goes. The type stays in `types.ts` |
| `sendWrite`, `unconfirmedNote` | not changed; CR is a new caller. The other callers are in `BridgeCommunications`, `BridgeSystem`, `FullSystem`, `BridgePanel`, `crewWrites`, `SkillLibrary`, `buildQueueApprove`, `communicationsSettings` and BW itself |

- No file mocks BW or `crewScopeFetch`, and no file has a direct, named `?raw` import of IS. `singleEntry.guard.ad1308` reads its source through a `?raw` glob (`:9-12`).
- No spec in `ui/e2e` names one of the three routes or a card, so none needs a new routing rule.
- `singleEntry.guard.ad1308` reads every production source, CR too. It looks only for navigation initialisers, and CR has none.
- **The branches in flight.** BF-1148 changes `speechPlaying.ts`, `voice.ts`, `conversationController.ts`, `ProfileChatTab.tsx`, its tests and `ui/src/test/setup.ts`. BF-1149 changes `workItemMoves.ts`, `useStore.ts`, `WorkBoard.tsx`, `ProfileWorkTab.tsx`, its tests and one e2e spec. Neither touches a file of section 3 or 4. This change reads three things of `useStore.ts`: `addChatMessage` and `chatHistory` in CR, and `handleEvent` in the test. By its contract BF-1149 changes none of them.

## 6. Mutation table

29 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CR | `if (useLockedCards.getState()[cardId]) return;` | (none) | A-5, A-6 [design] |
| 2 | CR | `setLock(cardId, true);` | (none) | A-5 |
| 3 | CR | `text === null && !card.again` | `text === null` | A-6 [agent] |
| 4 | CR | the same as row 3 | `!card.again` | A-7 |
| 5 | CR | the same as row 3 | `false` | A-6 [design], A-6 [build] |
| 6 | CR | `if (card.before !== null) say(card.before);` | (none) | A-1 [agent], A-1 [design] |
| 7 | CR | `card.subject}: ${text}` | `card.request}: ${text}` | A-1 |
| 8 | CR | `if (text !== null) say(` | `if (text === null) say(` | A-1, A-4 |
| 9 | CR | `if (!answer.ok) return` | `if (answer.status === null) return` | A-2 [agent, 500], A-2 [design, 500], A-2 [build, 500] |
| 10 | CR | `if (body.status === card.taken) return null;` | (none) | A-4 |
| 11 | CR | `body.status === card.taken` | `body.status !== 'error'` | A-3 [not JSON] |
| 12 | CR | `if (typeof words === 'string' && words.trim() !== '') return words;` | (none) | A-1 |
| 13 | CR | `const words = body[card.words];` | `const words = body.message;` | A-1 [agent] |
| 14 | CR | `taken: 'started'` | `taken: 'ok'` | A-4 [agent] |
| 15 | CR | `taken: 'forwarded'` | `taken: 'ok'` | A-4 [design] |
| 16 | CR | `taken: 'ok'` | `taken: 'started'` | A-4 [build] |
| 17 | CR | `'started', again: true` | `'started', again: false` | A-6 [agent] |
| 18 | CR | `'forwarded', again: false` | `'forwarded', again: true` | A-6 [design] |
| 19 | CR | `'ok', again: false` | `'ok', again: true` | A-6 [build], A-10 |
| 20 | CR | `intent_description: proposal.intent_description` | `intent_description: ''` | A-1 [agent], A-12 |
| 21 | CR | `capability_request_id: proposal.capability_request_id,` | (none) | A-1 [agent] |
| 22 | CR | `resolution: option.id` | `resolution: option.label` | A-1 [build] |
| 23 | IS | `sendFromCard(msg.id, buildResolution(` | `sendFromCard(msg.buildFailureReport!.build_id, buildResolution(` | A-5 [build], A-10 |
| 24 | IS | `sendFromCard(msg.id, designApproval(` | `sendFromCard('', designApproval(` | A-5 [design] |
| 25 | IS | `if (useLockedCards.getState()[msg.id]) return;` | (none) | A-12 |
| 26 | IS | `intent_description: enrichedSpec[msg.id]!,` | (none) | A-12 |
| 27 | IS | `const lockedCards = useLockedCards();` | `const lockedCards: Record<string, boolean> = {};` | A-5 |
| 28 | CR | ``say(`${card.subject}: The HXI could not send ${card.request}.`);`` | (none) | A-13 |
| 29 | CR | `&& words.trim() !== ''` | (none) | A-3 [blank words] |

- Row 25 leaves the comment behind it in place.
- A-2 pins the sentences about what may have happened, and A-11 pins the way through `sendWrite`; neither has a row.
- The dimming has no row. The page of section 12 looks at it.
- That `setLock` removes opened cards, and cards that left the chat, has no row: nothing on the page shows it. The review reads it.

The campaign runs once, on the reviewed tree. Its baseline is TA-1, 28 runs. Record the base tree and the sha256 of CR and IS.

## 7. Milestones

One Builder delegation, about 15 tool calls; stop and report at 45. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Step 1 below and applying the blocks may come at any time. Everything else before M1, in M1 and in M2 starts a browser, a compiler or tests. None of it starts until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main`, `919f5528d` or later. Run `git diff --stat 9ad98d9eb origin/main --` over IS, BW, ST, CH, DE, BU, `ui/src/utils/crewScopeFetch.ts`, `ui/src/store/types.ts`, `src/probos/api.py` and the files of Run B.
   - Empty: repeat the searches of section 5 and of section 15's Absence Verified on the base. A new hit goes to the Architect. Otherwise build as written.
   - Not empty: also run the block checker. If only `ui/src/store/useStore.ts` changed, by BF-1149, and `addChatMessage`, `chatHistory` and the four events of TA-1 (`design_generated`, `build_failure`, `build_progress`, `self_mod_started`) read as before, build as written. Any other change goes to the Architect with its hunks.
2. **Runs the page of section 12 on the base** (rows P-1 and P-3).
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B.

| Run | Files |
|---|---|
| A (1) | `ui/src/__tests__/IntentSurface.cardAnswers.bf1150` |
| B (5) | in `ui/src/__tests__/`: `IntentSurface.selfModApprove`, `BuildReview.bf978`, `BuildQueueApprove.bf937`, `safeMarkdown.surfaces.bf1140`; and `ui/src/navigation/__tests__/singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** They were read, not measured, for this prompt.

| Run | Base | After M2 |
|---|---|---|
| A | the file is new | 28 |
| B | 33: `selfModApprove` 2, `bf978` 8, `bf937` 16, `bf1140` 3, `singleEntry` 4 | 33 |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. Each file of Run B must equal its measured base count, and the new file is expected to read 0. Where it differs, run that file three times on each tree and report the counts. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 28 run, 24 fail, 4 pass: A-4 three times and A-6 [agent] |
| M2 | CR-1, IS-1 to IS-8; Runs A and B | A 28, B 33, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page's rows on the candidate | exit 0; section 12's counts; 29 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its routes, their answers and their events.
- The bodies of the three requests, and the two lines that stand before them.
- `POST /api/build/approve`, Skip, Reject, Design Agent and Enrich Spec.
- What the events of a design or a build add to the chat.
- BW, `crewScopeFetch` and every other caller of them.
- What the store keeps in `localStorage`.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge:

- F316 on #2034.
- F-122 on #1523: its resolve half. BF-937 settled the queue's Approve and BF-1122 its Reject. The orchestrator checks the row's text before it ticks it.

**New rows for #2034:**

- **Build This Agent throws the enriched text away before the vessel answers** (P3, ordinary reach). It clears the text and the typed guidance at once (IS:1337-1339). After a refusal or no answer he has to write them again. The button is drawn only while there is an enriched text, so it leaves the page with the press, and the focus is lost.
- **An agent card can start several designs** (P3, ordinary reach). After the vessel took a request the card can be pressed again, and each press that the vessel takes starts a design (CH:1461-1464). The page cannot tell whether the first one still runs.
- **Skip and Reject say more than they do** (P3, ordinary reach). "Skipped — no agent created." and "Design proposal rejected by Captain." appear also after the vessel took the approval, and neither tells the vessel anything (IS:968-970, 1014-1016).
- **Execute build can stay silent** (P3, ordinary reach while the event stream is down). The route reports its refusal through an event. When that event does not reach the page, or the vessel could not emit it, the route still answers 200 with `status: 'error'` (BU:121-133), and the page drops the answer (IS:973-990). It does not look at an HTTP error either (injected-only by reading).
- **A failure without a report brings no card** (P3, ordinary reach; a vessel change, for the main lane). The vessel drops its record when it takes a retry, an override or a design (BU:196, 209; DE:51). When a retry or an override then ends in an exception, or the build of a design fails, the event has no report (BU:644-650; BU:508-516, 554-558, 563-568). The chat shows a line and nothing to press, and the card before it stays locked.
- **Enrich Spec hides its failure** (P4, ordinary reach). When the request fails, the typed guidance appears as the "Enriched Agent Spec" (IS:1277-1278).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every answer of the three routes (section 1's table), the chat shows the vessel's words when it refused, and adds nothing when it took the request.
2. The words are read from the right key for each route.
3. A line never says that something did not happen when the answer does not say so.
4. A locked card sends nothing. Every path through `sendFromCard` that locked a card either opens it or leaves it locked because the vessel took a design or a resolution. A body that JSON cannot hold fails before the lock. An opened card has no entry, and the entry of a card that left the chat goes with the next call of `setLock`.
5. `sendWrite` does not reject, so rule 4 holds for a network failure too.
6. The three bodies equal those of the base, key by key.
7. When a press is ignored because the card is locked, Build This Agent does not clear its text.
8. The buttons that do not send (Design Agent, Skip, Reject) behave as before.
9. The comments, section 2's Limits and the texts of sections 11 and 12 say what the code does.

## 11. Tracking

- **Number:** BF-1150, claimed on #2173 (`8131141317`). The Architect searched the commit subjects of all refs, the issue titles and the text files of this tree on 2026-12-27 and found no other use. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1150 -- the main chat's approvals show the vessel's answer (<date>, #2034 F316)
- **The rule.** For Build Agent, Build This Agent, Approve & Build and the choices of a failed build, the page reads the body of the answer. Only the route's own status (`started`, `forwarded`, `ok`) in a 2xx answer counts as taken, because these routes refuse with a 200. Any other answer adds a line at the end of the chat that names the agent, the design or the build. A 2xx answer is shown in the vessel's words when it has some. An HTTP error reads "did not confirm", with its status and, when it names one, its reason; a refusal by the vessel's crew-scope check has its own text. No answer and an answer that cannot be read are called that. The line that stood there before the request stays.
- **One request per card at a time.** After a refusal, an error or no answer the card can be pressed again. After the vessel took a design or a resolution its card stays locked, because the vessel has dropped the record. An agent's card can be pressed again. The lock goes by the chat message, because a retried build keeps its build id. It lives in the page.
- **Rejected.** Changing the earlier line, a text inside the card, and a new event from the vessel for each refusal.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1150 (<date>), #2034 -- the main chat's approvals show the vessel's answer.**`
  - The ledger reads a status word in the first 120 characters of either heading (`scripts/gen_ad_ledger.py:137-150`), so neither may hold one. RUN on both headings, with a date filled in: `grep -i -c -w -E "RETIRED|ABANDONED|WITHDRAWN|SUPERSEDED|DEFERRED|POSTPONED|CLOSED|SHIPPED|STAGED|LANDED|OPEN"`. FOUND: 0.
  - Remaining: the six new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the main chat's approvals show the vessel's refusal`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1150: the main chat's approvals show the vessel's refusal (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1150 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the vessel refuses Build Agent, Build This Agent, Approve & Build or a choice on a failed build in its normal answer (a 200), the chat adds a line with the vessel's words and the name of the agent, the design or the build. When the vessel gives no answer, an HTTP error or an answer that cannot be read, the line says that. It also says what may still have happened, except when the error names a reason. A refusal by the vessel's crew-scope check has its own text.
  - While a card's request runs, another press on it sends nothing. After the vessel took a design or a choice on a failed build, that card stays locked in this page. After a refusal it can be pressed again, and so can an agent's card in any case once the answer is there.
  - When the vessel takes the request, the chat adds no line for the answer. The vessel's events report the work, as before.
- `npx tsc -b`, and the whole UI suite on the candidate. The base is 601 files, 7,363 passed, 1 skipped, on `9ad98d9eb`. This change adds 1 file and 28 runs:

  | Merged before this one | Files | Passed | Skipped |
  |---|---|---|---|
  | neither | **602** | **7,391** | 1 |
  | BF-1148 | 605 | 7,425 | 1 |
  | BF-1149 | 603 | 7,414 | 1 |
  | both | 606 | 7,448 | 1 |

  The figures with BF-1149 rest on its contract, not on a run. If the merged main's `ui/` tree is not `28823d0ec75b` with one or both of these alone, measure the base again first: three shards of one worker each through the guarded wrapper, added up.

**The page.** A lab file outside the repository. It uses the full app from the Vite dev server at 1280 x 800, a real mouse, and the network rules of `bf1146-probe.spec.ts`: every request is listed, and an unlisted one is denied and reported.

- **GETs to answer:** `/api/capability-requests/actionable`, `/api/skill-requests?status=pending`, `/api/system/extensions`, `/api/perception/budget`, `/api/config/avatars-enabled`, `/api/hearing/state`, `/api/config` and `/api/recreation/active`, each with that file's body, and `/api/wardroom/dms` with `[]`. WebSockets are closed.
- **POSTs to answer:** `/api/design/approve` and `/api/build/resolve`, which each row answers, holds or aborts.
- **Cards:** `page.evaluate` imports `/src/store/useStore.ts`, the module that the page itself runs, and calls `addChatMessage` with the card's data. Twenty lines are added first so that the thread scrolls.
- **"In view"** means that the line's box lies inside the thread's box, and that `document.elementFromPoint` at the line's centre gives the line or a child of it.
- **Premises of every row, asserted before its verdict:** the card is drawn, the thread's `scrollHeight` is larger than its `clientHeight`, and the press reached the POST stub.
- **One more premise of P-4:** the thread is gone from the page before the request is answered. Escape collapses the chat only from the input (IS:2382), and after the press the focus can be on the button. With the thread still there, the row would show only a late line in an open chat.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | press Approve & Build; add two lines; abort the request | the line `(Design approval request failed)` is in view | the "got no answer" line is in view |
| P-2 | the same, answered with the refusal | not run | the refusal's line is in view |
| P-3 | a real double click on Approve & Build, the request held | 2 requests | 1 request; the button's computed opacity is 0.5 |
| P-4 | press Approve & Build, the request held; click the input and press Escape; check that the thread is gone; answer with the refusal; open again, wait 300 ms | not run | the line is in view |
| P-5 | press a choice of a failed build, answer `ok`, move the mouse away | not run | the row's computed opacity is 0.5, no new line |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | P-1 on the base: the line is not in view | stop. A late line is not seen, and section 2's rule 2 goes back to the Architect |
| 3 | P-3 on the base: 1 request | stop. The premise about the second press goes back to the Architect |
| 4 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. Leave a failed build's card in the chat for more than 30 minutes and press Abort. Unless the vessel has already dropped or kept that build for another reason, the chat says that the build was not found or expired, with the build's title. The card can be pressed again.
2. Press Approve & Build twice quickly on a new design proposal. When the vessel takes the design, there is one "Forwarding ... to Scotty..." line, and the button stays dimmed. A refusal that arrives between the two presses opens the card again, and the second press then sends a new request.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 29 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page's rows end on "go on" in section 12's result table.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- BF-937 and BF-1122 did the same for the build queue's Approve and Reject: read the body, show the vessel's words, name the build. This change follows their form and reuses their two functions.
- BF-1116 and BF-1121 set the wording for an answer that is missing or is an error.
- `BuildReviewButtons.tsx:12` holds running builds in a small store of its own; the lock here has the same shape.
- BF-1146 gave the "did not confirm" wording to the Work tab. Its sender takes any 2xx as done, so it does not fit these routes.

**External.** Not searched: this is ProbOS's own answer format, and the repository has the pattern.

**Blind spots that the row does not name**

- The resolve route refuses in five ways, and one of them tells the Captain to press another button of the same card. A card that locks after every answer would block that.
- Showing refusals makes a second press visible: after a retry was taken, a second press would say "Build not found or expired. Re-run the build." while the build runs. That is why the lock stays after the vessel took a resolution.
- A retried build keeps its id, so a lock by build id would disable the next card.
- Considered, deferred: a time limit for these requests, and keeping the enriched text until the vessel answers (section 9).

## 15. Verified Against Codebase (2026-12-27, tree `9ad98d9eb`)

| Claim | Line |
|---|---|
| `await fetch('/api/selfmod/approve', {` | IS:949 |
| `await fetch('/api/build/approve', {` | IS:976 |
| `await fetch('/api/design/approve', {` | IS:1001 |
| `const res = await fetch('/api/selfmod/enrich', {` | IS:1265 |
| `await fetch('/api/build/resolve', {` | IS:1616 |
| the thread shows the last 30 lines and moves to its end | IS:1140, IS:191-195 |
| Escape in the input collapses the chat | IS:597-619 |
| the choices' mouse handlers write `opacity` | IS:1650-1655 |
| `sendWrite` returns what came back and never rejects | BW:21-29 |
| `unconfirmedNote(answer, name, uncertain)` | BW:87-95 |
| the page's token becomes the bearer | `ui/src/utils/crewScopeFetch.ts:20-25` |
| `addChatMessage` keeps 50 messages and stores id, role, text and time | ST:3294-3318 |
| the events of TA-1: `self_mod_started`, `build_progress`, `build_failure`, `design_generated` | ST:3840, 3884, 3926, 4191 |
| a frame needs the current generation and a rising sequence | ST:3368-3388 |
| `{"response": "Self-modification is not enabled.", "status": "error"}` | CH:1461-1462 |
| each approval starts a design, unless self-modification is off | CH:1461-1464 |
| the design is taken out before the build starts | DE:51, DE:66 |
| the resolve route deletes the record for `abort`, `commit_override` and each retry | BU:171, 196, 209 |
| it keeps the record after the cleanup refusal and after "No files to commit." | BU:164-165, 190-191 |
| the retried build keeps its id | BU:210 |
| the choices and their labels | `src/probos/cognitive/builder.py:268-294` |

**The row's premises.** They hold, with these corrections: the resolve site is IS:1616, not `:1633`; the enrich call is IS:1265, not `:1282`; the self-mod refusal is CH:1462, not `:1451`; and the resolve route has five refusals, not one.

**The newer main.** `git diff --stat 9ad98d9eb 919f5528d` lists 20 files, none under `ui/` and none of the three routers.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| nothing else in `ui` sends one of the three requests or reads their old lines | `selfmod/approve\|design/approve\|build/resolve\|Self-mod request failed\|Design approval request failed\|Resolution failed` | IS and `IntentSurface.selfModApprove.test.tsx:36` |
| the names of CR are free | `chatCardRequests\|sendFromCard\|useLockedCards\|agentDesign\|designApproval\|buildResolution` over `ui/src`, `ui/e2e`, `prompts` | 0 |
| none of the three routes asks for the crew-scope token | `require_crew_scope` in CH; the imports of DE and BU | 0 in CH; DE and BU import only `get_runtime`, `get_task_tracker`, `get_pending_designs` |
| the row of the choices occurs once, so its SEARCH is unique | `grep -c` for the opening `div` of IS:1609 | 1 |
| the anchor of the DECISIONS block occurs once | `grep -c` for the heading | 1 |

Not run for this prompt: any test, build, type check, block checker or page. The counts of Run B, the background GETs of the mounted component, the red and green tables and the mutation killers are by reading.

## Build notes

Built on 2026-12-28 (clock times below are UTC, written with `Z`), from the branch `fix/bf-1150-the-main-chats-approvals-show-the-vessels-refusal-20261228` in the work tree `D:\ProbOS-worktrees\speech-hxi-f164`, cut from `origin/main` `95e08b7228ef53b8702883933c820a04251f1fb3` (the merge of #2296, 2026-12-28 14:40:59Z; its `ui` tree is `3351c9b2f7406150465176fe3c70406a7df7af71`). One change for #2034 (F316, with the resolve half of F-122 on #1523): **BF-1150**: the main chat's approvals show the vessel's refusal. UI and documents only; no new AD number. The number BF-1150 was claimed on #2173 together with BF-1149 (`8131141317`, 2026-12-27 21:40:59Z). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record. The change is one of three that go to the same gate as a batch (BF-1149, BF-1150 and BF-1151, all slices of #2034): each keeps its own contract, Builder runs, code review, mutation campaign and commits; the batch's merge of `origin/main` and its whole-suite run are described in the paragraph on the suite.

### What was built

- **The contract** `prompts/bf-1150-the-main-chats-approvals-show-the-vessels-refusal.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-27 and revised three times (revision 1 after contract review round 1, revision 2 after round 2, revision 3 after code review round 1); the pull request holds revision 3 (1,207 lines before these notes were appended). Revision 2 was committed first as `f313174b4734f1d40df6697fcd50e20ceb01d806` (2026-12-28 15:34Z); revision 3 followed as `51dd28723194b12f4bdec38fe6a8584ca7978e63` (16:34Z), before the code. Its review is in Review. The DECISIONS entry is the contract's own, with the build's date in its heading and one sentence changed (see Departures); the orchestrator pastes it. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1150: the main chat's approvals show the vessel's refusal.** Three cards of the main chat sent a request and dropped the vessel's answer, so a refusal left the line written before the request standing and no longer true, or nothing at all. Now a new module, `ui/src/store/chatCardRequests.ts` (CR), holds what each card sends (`agentDesign` for `POST /api/selfmod/approve`, `designApproval` for `POST /api/design/approve`, `buildResolution` for `POST /api/build/resolve`) and `sendFromCard`, which sends it through `sendWrite` (the request carries the page's crew-scope token, as the Bridge's writes do), reads the answer and adds the chat's lines. **The rule:** only the route's own status (`started`, `forwarded`, `ok`) in a 2xx answer counts as taken, and the chat then adds no line of its own; a refusal is shown in the vessel's words at the end of the chat under a subject (`Agent "..."`, `Design "..."`, `Build "..."`); an error, no answer, or an answer that cannot be read says only what is known and what may have happened. **One request per card at a time:** `useLockedCards` is keyed by the id of the card's chat message; the sending buttons are `aria-disabled` and dimmed while a request runs, and the choices' row is dimmed, not each button (the buttons' mouse handlers write their own opacity). After a refusal, an error or no answer the card can be pressed again; after the vessel took a design or a resolution it stays locked; an agent's card can be pressed again in any case. There is no time limit: while its message remains in the chat, a request that never settles keeps its card locked, and a reload clears all locks. `IntentSurface.tsx` (IS) calls the module from the four buttons (Build Agent, Build This Agent, Approve & Build and the choices on a failed build); the lines `(Self-mod request failed)` and `(Design approval request failed)` and the console message are gone.
- **The files.** Production (2): `ui/src/store/chatCardRequests.ts` (new, 111 lines) and `ui/src/components/IntentSurface.tsx` (17 insertions and 59 deletions). Tests: 1 new file, `ui/src/__tests__/IntentSurface.cardAnswers.bf1150.test.tsx` (TA-1, 450 lines, 28 runs); no existing test changed or retired. Three paths in all, 578 insertions and 59 deletions. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/` or `ui/dist` changes.
- **Commits** on the branch: the contract at revision 2 `f313174b4` (15:34Z); the contract at revision 3 `51dd28723` (16:34Z); commit 1, the code, `1789b228ad842caf5d999d2b19acec14b49c32cf` (16:34Z; the three `ui/` paths; tree `f38949789a00a0553c762627ef6cdde38eafa429`, `ui` tree `7266bfc7d73a9b84a419ebf04bba26fad38a899a`). The documents are committed later, on the batch's branch.
- **Tests.** **28 new test runs** in 1 new file; none retired. The mutation campaign has 29 rows over a baseline of 28 runs.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, once, for M1 and M2 (started 15:36Z; 244 s; 38 tool calls; its brief had no test run in it, because the host was reserved for the main lane's gate). The orchestrator's own SHA-256 check found all three files equal to the Architect's (3 of 3); they were staged by path, and the staged tree is the tree that both code reviews read.
- Not changed, as the contract's section 8 lists: the vessel, its routes, their answers and their events; the bodies of the three requests and the two lines that stand before them; `POST /api/build/approve`, Skip, Reject, Design Agent and Enrich Spec; what the events of a design or a build add to the chat; `bridgeWrites.ts` and `crewScopeFetch` and every other caller of them; what the store keeps in `localStorage`.

### Red first and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap). Run definitions: **A** = the new file; **B** = 5 existing files: `ui/src/__tests__/IntentSurface.selfModApprove`, `BuildReview.bf978`, `BuildQueueApprove.bf937`, `safeMarkdown.surfaces.bf1140` and `ui/src/navigation/__tests__/singleEntry.guard.ad1308`. **The base** (the `ui` tree `3351c9b2f740`, the same at `origin/main` `7505c63cd` and at `95e08b722`, measured 16:32Z on a clean work tree; the contract's own earlier measure, 2026-12-28 01:49Z on the `ui` tree `28823d0ec75b` of `9ad98d9eb`, gave the same counts): B 33 passed (`selfModApprove` 2, `bf978` 8, `bf937` 16, `bf1140` 3, `singleEntry` 4), with 236 `not wrapped in act` lines (20 in `BuildQueueApprove.bf937` and 216 in `BuildReview.bf978`; 0 in the other three).

| Step | Result |
|---|---|
| The Builder (started 15:36Z; 244 s; no test run) | three files, 3 of 3 hashes equal to the Architect's |
| My check on the staged candidate (16:31Z to 16:32Z; the three files equal the Architect's) | `npx tsc -b` exit 0 (24.1 s, peak 1,452 MB); **A 28** passed (15.6 s); **B 33** passed (19.5 s; equal to the base's 33), act lines 20 + 216 = 236, as on the base |
| M1 on the base once more (a scratch tree of the base, `ui` tree `3351c9b2f740`, with the new file laid over it, 16:33Z) | **28 run, 24 failed, 4 passed**: the four that pass are the guards A-4 [agent], A-4 [design], A-4 [build] and A-6 [agent] |

### Campaign of record

The mutation campaign is the 29 rows of the contract's section 6 over a baseline of 28 runs (the new file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) on the branch's work tree at commit 1, with its `ui/` files hash-checked against the oracle; each row is a one-line `old` to `new` change that the cases its cell names are to kill; a case named without a label means every run of that case, as the contract's section 6 says. Its cases file comes from the verbose log of the orchestrator's own Run A. A dry run, which executed nothing, read the 29 rows, found each `old` text once in its file, found each named case with runs (the labelled ones by their labels) and its title in its test file, and passed the hash checks. **19:05:04Z to 19:16:23Z (11 minutes 19 seconds), 2026-12-28: the baseline passed 28 of 28; every one of the 29 rows failed the cases its cell names, and no named case passed (a case named without a label failed in every one of its runs); there were 0 restore failures.**

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (chunk 1, rows 1 to 29) | none (baseline: the one test file of the campaign) | none | 28 passed (28) | none |
| 1 | `ui/src/store/chatCardRequests.ts` | A-5, A-6 [design] | 6 failed, 22 passed (28) | A-10, **A-5**, **A-6** |
| 2 | `ui/src/store/chatCardRequests.ts` | A-5 | 4 failed, 24 passed (28) | A-12, **A-5** |
| 3 | `ui/src/store/chatCardRequests.ts` | A-6 [agent] | 1 failed, 27 passed (28) | **A-6** |
| 4 | `ui/src/store/chatCardRequests.ts` | A-7 | 1 failed, 27 passed (28) | **A-7** |
| 5 | `ui/src/store/chatCardRequests.ts` | A-6 [design], A-6 [build] | 4 failed, 24 passed (28) | A-10, **A-6**, A-7 |
| 6 | `ui/src/store/chatCardRequests.ts` | A-1 [agent], A-1 [design] | 11 failed, 17 passed (28) | **A-1**, A-2, A-4, A-5, A-9 |
| 7 | `ui/src/store/chatCardRequests.ts` | A-1 | 16 failed, 12 passed (28) | **A-1**, A-10, A-2, A-3, A-7, A-8, A-9 |
| 8 | `ui/src/store/chatCardRequests.ts` | A-1, A-4 | 19 failed, 9 passed (28) | **A-1**, A-10, A-2, A-3, **A-4**, A-7, A-8, A-9 |
| 9 | `ui/src/store/chatCardRequests.ts` | A-2 [agent, 500], A-2 [design, 500], A-2 [build, 500] | 3 failed, 25 passed (28) | **A-2** |
| 10 | `ui/src/store/chatCardRequests.ts` | A-4 | 7 failed, 21 passed (28) | A-10, **A-4**, A-6, A-7 |
| 11 | `ui/src/store/chatCardRequests.ts` | A-3 [not JSON] | 1 failed, 27 passed (28) | **A-3** |
| 12 | `ui/src/store/chatCardRequests.ts` | A-1 | 7 failed, 21 passed (28) | **A-1**, A-10, A-7, A-8, A-9 |
| 13 | `ui/src/store/chatCardRequests.ts` | A-1 [agent] | 1 failed, 27 passed (28) | **A-1** |
| 14 | `ui/src/store/chatCardRequests.ts` | A-4 [agent] | 1 failed, 27 passed (28) | **A-4** |
| 15 | `ui/src/store/chatCardRequests.ts` | A-4 [design] | 2 failed, 26 passed (28) | **A-4**, A-6 |
| 16 | `ui/src/store/chatCardRequests.ts` | A-4 [build] | 4 failed, 24 passed (28) | A-10, **A-4**, A-6, A-7 |
| 17 | `ui/src/store/chatCardRequests.ts` | A-6 [agent] | 1 failed, 27 passed (28) | **A-6** |
| 18 | `ui/src/store/chatCardRequests.ts` | A-6 [design] | 1 failed, 27 passed (28) | **A-6** |
| 19 | `ui/src/store/chatCardRequests.ts` | A-6 [build], A-10 | 3 failed, 25 passed (28) | **A-10**, **A-6**, A-7 |
| 20 | `ui/src/store/chatCardRequests.ts` | A-1 [agent], A-12 | 2 failed, 26 passed (28) | **A-1**, **A-12** |
| 21 | `ui/src/store/chatCardRequests.ts` | A-1 [agent] | 1 failed, 27 passed (28) | **A-1** |
| 22 | `ui/src/store/chatCardRequests.ts` | A-1 [build] | 2 failed, 26 passed (28) | **A-1**, A-7 |
| 23 | `ui/src/components/IntentSurface.tsx` | A-5 [build], A-10 | 4 failed, 24 passed (28) | **A-10**, **A-5**, A-6, A-7 |
| 24 | `ui/src/components/IntentSurface.tsx` | A-5 [design] | 2 failed, 26 passed (28) | **A-5**, A-6 |
| 25 | `ui/src/components/IntentSurface.tsx` | A-12 | 1 failed, 27 passed (28) | **A-12** |
| 26 | `ui/src/components/IntentSurface.tsx` | A-12 | 1 failed, 27 passed (28) | **A-12** |
| 27 | `ui/src/components/IntentSurface.tsx` | A-5 | 8 failed, 20 passed (28) | A-10, A-12, **A-5**, A-6, A-7 |
| 28 | `ui/src/store/chatCardRequests.ts` | A-13 | 1 failed, 27 passed (28) | **A-13** |
| 29 | `ui/src/store/chatCardRequests.ts` | A-3 [blank words] | 1 failed, 27 passed (28) | **A-3** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (through the guarded wrapper): on the staged candidate exit 0 (24.1 s, 16:31Z); on the batch's tree, see the suite paragraph.

**The whole UI suite, on the batch's tree.** The three changes of the batch (BF-1149, BF-1150 and BF-1151) were merged onto `origin/main` `e231cd3c10492f86e1f047bb4ab5d1c525614e24` in the work tree `D:\ProbOS-worktrees\speech-hxi-f166` (merge commits `847cb503f`, `9bc1a0361` and `44b4aa3c4a94db8052c5a4bd486aedd2d8e2f2bd`; one conflict, in `ui/src/store/useStore.ts`, resolved by keeping both neighbouring blocks of module-level declarations; head tree `ff656274b89070c4d8f9203c941a079a0c347bb7`, `ui` tree `55125cd55687b7fbce3356ff1a9f2822918bd9c0`; the thirty files that no two of the changes share equal the Architect's emitted files by SHA-256). `npx tsc -b` there: exit 0 (23.6 s, peak 1,454 MB, 17:04Z). Six shards of one worker each through the orchestrator's runner, 2026-12-28 17:04Z to 17:29Z: **608 files, 7,498 passed and 1 skipped** (shard 1: 102 files and 1,197 tests; shard 2: 102 and 1,166; shard 3: 101 and 1,525; shard 4: 101 and 1,199; shard 5: 101 and 1,255; shard 6: 101 files, 1,156 passed and 1 skipped). The base is the `ui` tree `3351c9b2f740` of `origin/main` before the batch, on which the build notes of BF-1148 measured **604 files, 7,400 passed and 1 skipped**; the batch adds 4 files (1, 1 and 2) and 98 tests (BF-1149 23, that is 30 new runs less 7 retired; BF-1150 28; BF-1151 47), and 604 + 4 and 7,400 + 98 are the measured 608 and 7,498. This change's share: 1 test file and 28 tests. One test failed in the first run of shard 2: `MeetingView.framing.ad1364s1a.test.tsx`, F3 ("before the crown is measured the view fits a member of ordinary height": `expected -Infinity to be greater than 0.03`). No file of the batch has Meeting in its name or path; the file passed 7 of 7 when it was run alone, twice on the batch's tree and once on the base's (`origin/main`'s `ui` tree), and the whole of shard 2 passed (102 files, 1,166 tests, 17:31Z to 17:35Z) when it was run again, so it is counted as an intermittent failure of that file and not as a result of the batch.

**The browser probe.** The contract's section 12 names five page rows (P-1 to P-5), run in Chromium at 1280 x 800 from a lab file outside the repository (`bf1150-probe.spec.ts`, with its own Playwright and Vite configuration on port 5250, built on the harness of the BF-1151 probe: the full app from the Vite dev server, a real mouse, every request listed and an unlisted one denied and reported, the repository's isolation helper (one synthetic `/ws/events` socket that stays open and gets one `state_snapshot` frame per connection, the root socket synthetic and open with one `connected` frame, and every other socket closed with code 1008 and reported), and a label `base` or `cand` that the spec checks against the files of the tree it serves). A fresh `general-purpose` Builder (`claude-sonnet-5.5`) wrote the spec, and a read-only `Diff Reviewer` on `gpt-6.1-sol` reviewed it in four rounds. Round 1 was NOT READY with seven findings (a gesture for P-3 that was not the contract's literal double click; window checks that bounded the start of a read and not its finish; a hygiene verdict that came before the route removal; an event-socket policy that was not recorded; `releaseAll` not recording its answers; premises that asserted before they recorded; and an abort matcher that does not check the network-error reason); a second Builder applied repairs for the first six findings (P-3 became the literal `page.mouse.dblclick`, and the Builder's own gesture stayed as a separate supplementary row, P-3b, that is not in the contract's table). Round 2 was NOT READY with one P2 (a regression of that repair: the new check of late console errors counted the echo of a declared abort, which the earlier verdict allows) and two P3 (a polling predicate that could reject; the abort matcher again), and a third Builder repaired the P2 and the first P3. Round 3 was NOT READY with one P3, injected-only, again a regression of the repair before it: the late console errors were counted as a difference of two totals, so a larger allowance for declared aborts could hide a late unexplained error from the cleanup verdict (the earlier verdict already fails such a row, so no row could pass that failed; the cleanup verdict and its diagnostic fields would have been wrong). At the round-three brake the Architect (a read-only consult) decided to continue with a delta of that one finding, and a fourth Builder selected the late errors by their position in the log instead of subtracting totals. Round 4, the delta, was READY with no finding and `Size findings` 0. The abort matcher's missing check of the network-error reason is recorded and not repaired (injected-only, inherited from the BF-1151 probe). The spec as round 4 reviewed it (1,438 lines, sha256 `94bef02910cea5ad4395cd803c15430009f370ca83e44da026eb03bcfcbbfed6`) is the one of the final run.

**Order of the runs.** The contract's result table says that the base rows run before M1; they ran after commit 1, because the probe's review ran after the build. That does not weaken the base rows: the base is a clean work tree at `7505c63cd`, whose `IntentSurface.tsx` and `useStore.ts` are the same git blobs as at `9ad98d9eb`, the tree of the contract's anchors.

**The first run** (2026-12-28, through the orchestrator's runner: the lab's source made equal to the tree's by file count and SHA-1, a CPU sampler beside it, one worker, every row run; the spec as round 2 reviewed it). **On the base** (a clean work tree at `7505c63cd`, the `ui` tree `3351c9b2f740`; 19:18:53Z, 25 s, a peak of 2,179 MB) 5 of 6 rows passed: P-1 shows `(Design approval request failed)` in view 512 ms after the answer, P-2, P-4 and P-5 are recorded as not run there, as the result table says, and P-3b shows 2 requests; **P-3, the literal double click, showed 1 request, not 2.** **On the batch's tree** (the `ui` tree `55125cd55687b7fbce3356ff1a9f2822918bd9c0`, which holds BF-1150's files as committed; 19:19:49Z, 29 s, a peak of 2,305 MB) all 6 rows passed: P-1 shows the "got no answer" line in view and P-2 the refusal's line, in a thread that scrolls; P-3 shows 1 request and the button at opacity 0.5 (`aria-disabled`); P-3b shows 1 request and opacity 0.5; P-4 shows the refusal's line in view 308 ms after the chat was opened again (the window is 300 to 800 ms; the sample finished at 315 ms), after Escape from the input collapsed the chat while the request ran; P-5 shows the choices' row at opacity 0.5 and no new line after the answer and the mouse moved away. No request was denied, no request escaped and no browser error was raised in any row on either tree.

**The final run** (2026-12-28, 20:26Z to 20:28Z, in a gap that the main lane gave on #2173; the same runner and checks as the first run; the spec as round 4 reviewed it, sha256 `94bef02910cea5ad4395cd803c15430009f370ca83e44da026eb03bcfcbbfed6`). **On the base** (a clean work tree at `7505c63cd`, the `ui` tree `3351c9b2f740`; 20:26:39Z, 27 s, a peak of 2,268 MB) 5 of 6 rows passed, as in the first run: P-1 shows `(Design approval request failed)` in view 512 ms after the answer, P-2, P-4 and P-5 are recorded as not run there, as the result table says, and P-3b shows 2 requests; **P-3, the literal double click, showed 1 request, not 2**, with the button 69 px higher after the first press and the second click reaching no button, which is the case that the Architect's ruling below covers. **On the batch's tree** (the `ui` tree `55125cd55687b7fbce3356ff1a9f2822918bd9c0`; 20:27:26Z, 30 s, a peak of 2,229 MB) all 6 rows passed: P-1 shows the "got no answer" line in view 512 ms after the answer and P-2 the refusal's line 512 ms after it, in a thread that scrolls; P-3 shows 1 request and the button at opacity 0.5 (`aria-disabled`); P-3b shows 1 request and opacity 0.5; P-4 shows the refusal's line in view 314 ms after the chat was opened again (the window is 300 to 800 ms; the sample finished at 321 ms), after Escape from the input collapsed the chat while the request ran; P-5 shows the choices' row at opacity 0.5 and no new line after the answer and the mouse moved away. No request was denied, no request escaped and no browser error was raised in any row on either tree, and no console error was left unexplained: the only console error of either run is the echo of the abort that P-1 declares, and the late-console fields of every row on the batch's tree are 0.

The Architect's ruling on P-3 after the first run (his paragraph for these notes, verbatim; the final run repeated the result):

Page row P-3, run 1 (base `7505c63cd`): the literal double click on Approve & Build sent 1 request, not 2, so line 3 of section 12's result table applied and the premise went to the Architect. The first press adds the "Forwarding ... to Scotty..." line and the thread moves to its end (IS:191-195); the button stood 69 px higher afterwards, and the second click reached no button. The Architect ruled that P-3's base column was wrong and that section 1 stands for a press that reaches the button; this is the one recorded exception to acceptance criterion 4. The page's proof of the lock is the supplementary row P-3b, two real presses that both reached the button: 2 requests on the base, 1 on the candidate with the button at opacity 0.5.

### Review

The contract's review and the code reviews used a read-only `Diff Reviewer` on `gpt-6.1-sol` (passed explicitly for each agent); each round used a fresh agent. Their reports were saved as files with the orchestrator's records.

**The contract** (three rounds). Round 1: **NOT READY**, 13 findings (two P2, eight P3 and three P4; the last P3, injected-only, was the words of a refusal that are empty, and revision 1 adopted it), `Size findings: 0`; its P2 findings: a body that JSON cannot hold left a card locked and rejected an unobserved promise, and row P-4 did not establish that the chat had collapsed. Revision 1 (the Architect's consult, read only) repaired them. Round 2 (a delta): **NOT READY**, two P3, `Size findings: 0`; revision 2. Round 3 (a delta): **READY**, `Size findings: 0`.

**The code** (two rounds). Code review round 1 (666 s, over the staged candidate of three files, equal to the oracle): **NOT READY**, one P3 of ordinary test-lifecycle reach and tagged a regression by the reviewer, `Size findings: 0`; nine of its eleven properties held (the two that did not, 3 and 10, name the same lock reset). The finding: the test file resets `useStore` between its cases but not `useLockedCards`, so a case that leaves a card locked (nine passing runs end that way) leaves an entry that the next case inherits until a call of `setLock` drops it; the reviewer did not claim that any test fails because of it. **The Architect's revision 3** (a read-only consult, 16:23Z to 16:24Z, 73 s) **declined it as a code repair** with evidence that the orchestrator checked by reading: every reader of the lock store looks up one card's id (`IntentSurface.tsx` and `sendFromCard`); the id of a chat message carries the time and a random part (`useStore.ts` `addChatMessage`), so an entry of one case never meets a card of another; `setLock` drops every entry whose id is not in the chat, and the test empties the chat before each case; and the mutants of rows 23 and 24 lock keys that are not chat ids. Rejected designs: an unconditional import and reset (the file would not load on the base, losing the 24 fail and 4 pass of M1), a dynamic `import()` with its rejection caught (Vite may reject the missing path at transform time), `vi.importActual` (hides a later rename), `import.meta.glob` and a comment in the test (changes the reviewed hash for nothing). He corrected one sentence of section 4 (a case that passes can leave a lock too, why no later case reads it, and when a reset would be needed) and changed the header; no block, case, count or mutation row changed. Code review round 2 (385 s, the delta): **READY**, `Size findings: 0`; it verified the five points of the evidence, traced the nine locked endings and their successors, found that no wrong verdict, ordering dependence or retained resource follows from the leftover entry, and did not maintain the finding.

### Departures

None from the contract's blocks, except one sentence of the DECISIONS entry: all three files equal the Architect's emitted files by SHA-256. The one finding of code review round 1 was declined by the Architect, not repaired (above). Two departures from the contract's procedure, both recorded in the browser paragraph: the probe's base rows ran after commit 1, not before M1 as the result table says, and acceptance criterion 4 has one recorded exception, P-3 on the base (the Architect's ruling). The DECISIONS sentence: the contract's DC-1 says "After a refusal, an error or no answer the card can be pressed again."; the contract's own text (its line on the time limit) says that a request that never settles keeps its card locked while its message remains in the chat, so the entry reads "After a refusal, an error or a request that ends without an answer, the card can be pressed again; while its message remains in the chat, a request that never settles has no time limit and keeps its card locked." (found by the documents audit). The rest of the entry is DC-1 as written, with the build's date in its heading.

### Findings recorded

To be filed on #2034 after the merge, one checklist item each (the contract's section 9, all by reading): Build This Agent throws the enriched text away before the vessel answers (P3, ordinary reach); an agent card can start several designs (P3, ordinary reach); Skip and Reject say more than they do (P3, ordinary reach); Execute build can stay silent (P3, ordinary reach while the event stream is down); a failure without a report brings no card (P3, ordinary reach; a vessel change, for the main lane); Enrich Spec hides its failure (P4, ordinary reach). F316 is closed by this change, and the resolve half of F-122 on #1523 with it (the orchestrator checks the row's text before it ticks it). The lock store's leftover entries between the cases of the test file are recorded here, with the Architect's reason for leaving them.
