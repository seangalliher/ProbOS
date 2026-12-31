/* BF-1150 (#2034 F316): what the cards of the main chat send: a proposed agent, a proposed design, a failed build and,
 * since BF-1186 (F421), a proposed build. Their routes answer a refusal with a 200 whose body says `status: 'error'`, so
 * the body is read. A 2xx answer without the status that means "taken" is shown in the vessel's words when it has some;
 * `answerText` has the text for any other. */
import { create } from 'zustand';
import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';
import type { ArchitectProposalView, BuildFailureReport, BuildProposal, SelfModProposal } from './types';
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
  /** BF-1186: how the chat line of the vessel's event about a refusal begins, when it sends one beside the answer. */
  eventLine?: string;
}

/** BF-1186: how long the answer waits for that line. The answer and the event can arrive in either order. */
const EVENT_WAIT_MS = 1000;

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
function answerText(answer: Awaited<ReturnType<typeof sendWrite>>, card: CardRequest): string | null {
  if (!answer.ok) return unconfirmedNote(answer, card.request, card.uncertain);
  const body = (answer.body ?? {}) as Record<string, unknown>;
  if (body.status === card.taken) return null;
  const words = body[card.words];
  if (typeof words === 'string' && words.trim() !== '') return words;
  return `The vessel's answer to ${card.request} could not be read. ${card.uncertain}`;
}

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
  setLock(cardId, true);
  if (card.before !== null) say(card.before);
  const answer = await sendWrite(card.url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
  });
  const text = answerText(answer, card);
  const told = text !== null && card.eventLine !== undefined && await eventTold(card.eventLine, earlier);
  setLock(cardId, text === null && !card.again);
  if (text !== null && !told) say(`${card.subject}: ${text}`);
  return text === null;
}
