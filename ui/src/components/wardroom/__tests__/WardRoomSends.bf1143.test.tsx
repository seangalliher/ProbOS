/** BF-1143 (#2034 F279, F277): a Ward Room write the vessel did not take keeps his words and says so, a crew answer the thread
 *  did not take is shown, and each thread has its own draft. The real panel, its parts and the real store; the network is the
 *  only double. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { useStore } from '../../../store/useStore';
import { WardRoomPanel } from '../WardRoomPanel';
import {
  A, AGENT, ANSWER, B, CHAT, NEW_THREAD, POST, READ, SHIP, WardRoomNetwork, composer, enter, flush, openThread, postOf, replyBox,
  resetWardRoom, seedWardRoom, send, threadOf, typeInto, type Answer, type Plan,
} from './wardRoomNetwork';

const TEXT = 'Status of the reactor drill?';
const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';
const REFUSED = 'The server refused this request (400). Nothing was sent.';
const UNAVAILABLE = 'The vessel answered with an error (status 503): Ward Room not available';
const NO_FILES = 'Your message was posted to the thread without its files. They are still attached here.';
const LOCKED: Plan = { status: 400, body: { detail: 'Thread is locked' } };
const DOWN: Plan = { status: 503, body: { detail: 'Ward Room not available' } };
const TAKEN: Plan = { status: 200, body: {} };

/** The line about an answered DM whose copies the thread did not take. */
const kept = (said: string, answer: string): string =>
  `Your message was answered, but this thread may not have kept the exchange. You said: "${said}" The answer: "${answer}"`;

const THREAD_LINE = 'wardroom-dm-policy-denial';
const REPLY_LINE = 'wardroom-reply-refusal';
const FORM_LINE = 'wardroom-new-thread-line';

let net: WardRoomNetwork;

const line = (testId: string): string | null => screen.queryByTestId(testId)?.textContent ?? null;
const files = (): number => screen.queryAllByText('drill.png').length;
const authors = (threadId: string): unknown[] => net.of(POST(threadId)).map((post) => post.body?.author_id);

/** Picks files in the DM composer. */
async function stage(...picked: File[]): Promise<void> {
  const picker = document.querySelector<HTMLInputElement>('input[type="file"]');
  if (picker === null) throw new Error('the picker is not on screen');
  Object.defineProperty(picker, 'files', { value: picked, configurable: true });
  fireEvent.change(picker);
  await flush();
}

const drill = (): File => new File(['x'], 'drill.png', { type: 'image/png' });

async function showThreePanes(): Promise<void> {
  seedWardRoom('channels', 'maximized');
  render(<WardRoomPanel />);
  await openThread(A);
}

async function showDm(): Promise<void> {
  seedWardRoom('dm-detail', 'maximized');
  render(<WardRoomPanel />);
  await openThread(A);
}

beforeEach(() => { net = new WardRoomNetwork(); });
afterEach(() => { cleanup(); resetWardRoom(); expect(net.unexpected).toEqual([]); });

describe('BF-1143 a channel reply', () => {
  it.each<[string, Plan, string]>([
    ['an error with the vessel\'s words', DOWN, UNAVAILABLE],
    ['an error without words', { status: 500, body: null }, 'The vessel answered with an error (status 500). Your message may not have been handled.'],
    ['no answer', 'reject', NO_ANSWER],
  ])('P-1 a reply that was not taken comes back, with a line that says why, and the thread is read again: %s', async (_label, plan, said) => {
    await showThreePanes();
    net.plan(POST(A), plan);

    await send(TEXT);

    expect(composer()?.value).toBe(TEXT);
    expect(line(THREAD_LINE)).toBe(said);
    expect(screen.getByTestId(THREAD_LINE)).toHaveAttribute('role', 'status');
    expect(screen.getByTestId(THREAD_LINE).style.maxHeight).toBe('96px');
    expect(net.of(READ(A))).toHaveLength(2);
  });

  it('P-2 what he typed since stays, and the line repeats the words that did not go', async () => {
    await showThreePanes();
    net.plan(POST(A), 'hold');
    await send(TEXT);
    expect(composer()?.value).toBe('');
    typeInto(composer(), 'Next words');

    await net.settle(POST(A), 'reject');

    expect(composer()?.value).toBe('Next words');
    expect(line(THREAD_LINE)).toBe(`${NO_ANSWER} You said: "${TEXT}"`);
  });

  it('P-3 of two sends that both fail, the words of neither are lost', async () => {
    await showThreePanes();
    net.plan(POST(A), 'hold', 'hold');
    await send('First');
    await send('Second');

    await net.settle(POST(A), 'reject');
    await net.settle(POST(A), 'reject');

    expect(composer()?.value).toBe('First');
    expect(line(THREAD_LINE)).toBe(`${NO_ANSWER}\n${NO_ANSWER} You said: "Second"`);
  });
});

describe('BF-1143 each thread has its own draft', () => {
  it('P-4 typed words stay with their thread when he opens another one or closes it', async () => {
    await showThreePanes();
    typeInto(composer(), 'Half a thought');
    await openThread(B);
    expect(composer()?.value).toBe('');
    typeInto(composer(), 'For B');

    act(() => { useStore.getState().closeWardRoomThread(); });
    await openThread(A);
    expect(composer()?.value).toBe('Half a thought');
    await openThread(B);
    expect(composer()?.value).toBe('For B');
  });

  it('P-5 a staged file and an upload error stay with the thread they were picked in', async () => {
    await showDm();
    const big = new File(['x'], 'big.png', { type: 'image/png' });
    Object.defineProperty(big, 'size', { value: 10 * 1024 * 1024 + 1 });
    await stage(drill(), big);
    expect(files()).toBe(1);
    expect(screen.queryByText(/^Too large: big\.png/)).not.toBeNull();

    await openThread(B);
    expect(files()).toBe(0);
    expect(screen.queryByText(/^Too large: big\.png/)).toBeNull();

    await openThread(A);
    expect(files()).toBe(1);
    expect(screen.queryByText(/^Too large: big\.png/)).not.toBeNull();
  });

  it('P-6 a failure that comes after he moved on is told on its own thread', async () => {
    await showThreePanes();
    net.plan(POST(A), 'hold');
    await send(TEXT);
    await openThread(B);
    typeInto(composer(), 'For B');

    await net.settle(POST(A), 'reject');

    expect(useStore.getState().wardRoomActiveThread).toBe(B);
    expect(composer()?.value).toBe('For B');
    expect(line(THREAD_LINE)).toBeNull();

    await openThread(A);
    expect(composer()?.value).toBe(TEXT);
    expect(line(THREAD_LINE)).toBe(NO_ANSWER);
  });
});

describe('BF-1143 a DM', () => {
  it.each<[string, Plan[], string[]]>([
    ['a locked thread', [LOCKED], ['captain']],
    ['no answer to his copy', ['reject'], ['captain']],
    ['no answer to her copy', [TAKEN, 'reject'], ['captain', AGENT]],
  ])('P-7 an answer the thread did not take is shown, and his message is posted once: %s', async (_label, plans, posted) => {
    await showDm();
    net.plan(POST(A), ...plans);

    await send(TEXT);

    expect(net.of(CHAT)).toHaveLength(1);
    expect(authors(A)).toEqual(posted);
    expect(line(THREAD_LINE)).toBe(kept(TEXT, ANSWER));
    expect(composer()?.value).toBe('');
  });

  it.each<[string, Plan, string]>([
    ['a policy refusal', { status: 403, body: { error: 'intent_denied', reason: 'rbac' } }, 'Policy refused this request (rbac). Nothing was sent.'],
    ['another refusal', { status: 400, body: { detail: 'Busy' } }, REFUSED],
  ])('P-8 a refused DM gives his words and files back and is not posted to the thread: %s', async (_label, plan, said) => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, plan);

    await send(TEXT);

    expect(net.of(POST(A))).toHaveLength(0);
    expect(composer()?.value).toBe(TEXT);
    expect(files()).toBe(1);
    expect(line(THREAD_LINE)).toBe(said);
  });

  it('P-9 a refused DM names its words and files on the line when he has typed since', async () => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, 'hold');
    await send(TEXT);
    typeInto(composer(), 'Next words');

    await net.settle(CHAT, { status: 400, body: { detail: 'Busy' } });

    expect(composer()?.value).toBe('Next words');
    expect(line(THREAD_LINE)).toBe(`${REFUSED} You said: "${TEXT}" (with drill.png)`);
    expect(files()).toBe(0);
  });

  it('P-10 a DM that falls back to a post says that its files did not go, and keeps them', async () => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, { status: 500, body: null });

    await send(TEXT);

    expect(authors(A)).toEqual(['captain']);
    expect(composer()?.value).toBe('');
    expect(line(THREAD_LINE)).toBe(NO_FILES);
    expect(files()).toBe(1);
  });

  it('P-11 a DM that neither the chat nor the thread took comes back with its files', async () => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, 'reject');
    net.plan(POST(A), 'reject');

    await send(TEXT);

    expect(authors(A)).toEqual(['captain']);
    expect(composer()?.value).toBe(TEXT);
    expect(files()).toBe(1);
    expect(line(THREAD_LINE)).toBe(NO_ANSWER);
  });

  it.each<[string, Answer, Plan, string]>([
    ['answered too', { status: 200, body: { response: 'Two.' } }, LOCKED, kept('Second', 'Two.')],
    ['posted without its files', { status: 500, body: null }, TAKEN, NO_FILES],
  ])('P-12 an answer on the line stays when a later message of the same DM ends: %s', async (_label, outcome, copy, said) => {
    await showDm();
    net.plan(CHAT, 'hold', { status: 200, body: { response: ANSWER } }, 'hold');
    net.plan(POST(A), LOCKED, copy);
    await send('First');
    await openThread(B);
    await send('For B'); // the one pending mark moves to B, so Send works again in A
    await openThread(A);
    await stage(drill());
    await send('Second');
    expect(net.of(CHAT)).toHaveLength(3);

    await net.settle(CHAT, { status: 200, body: { response: 'One.' } });
    expect(line(THREAD_LINE)).toBe(kept('First', 'One.'));
    await net.settle(CHAT, outcome);

    expect(line(THREAD_LINE)).toBe(`${kept('First', 'One.')}\n${said}`);
  });

  it('P-13 an answer that is not text is written as "(no response)", and his message is posted once, also when her copy is refused', async () => {
    await showDm();
    net.plan(CHAT, { status: 200, body: { response: { toString: 1 } } }); // it cannot be made into text
    net.plan(POST(A), TAKEN, { status: 422, body: null });

    await send(TEXT);

    expect(authors(A)).toEqual(['captain', AGENT]);
    expect(net.of(POST(A))[1].body?.body).toBe('(no response)');
    expect(line(THREAD_LINE)).toBe(kept(TEXT, '(no response)'));
  });
});

describe('BF-1143 a reply to a post', () => {
  async function openReply(): Promise<void> {
    await showThreePanes();
    fireEvent.click(screen.getByText('Reply'));
  }

  it.each<[string, Plan, string]>([
    ['an error', DOWN, UNAVAILABLE],
    ['no answer', 'reject', NO_ANSWER],
  ])('N-1 a reply that was not taken stays in its box, with a line that says why: %s', async (_label, plan, said) => {
    await openReply();
    net.plan(POST(A), plan);

    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();

    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(said);
  });

  it('N-2 two presses post one reply', async () => {
    await openReply();
    net.plan(POST(A), 'hold');

    typeInto(replyBox(), TEXT);
    enter(replyBox());
    enter(replyBox());
    await flush();

    expect(net.of(POST(A))).toHaveLength(1);
  });

  it('N-3 a reply that fails after he moved on waits in its box', async () => {
    await openReply();
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();
    await openThread(B);

    await net.settle(POST(A), 'reject');
    await openThread(A);

    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);
  });

  it('N-4 a half-typed reply is there when he comes back to the thread', async () => {
    await openReply();
    typeInto(replyBox(), 'Half a reply');

    await openThread(B);
    expect(replyBox()).toBeNull();
    await openThread(A);

    expect(replyBox()?.value).toBe('Half a reply');
  });

  it('N-5 an accepted reply leaves the box open when he has typed since', async () => {
    await openReply();
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();
    typeInto(replyBox(), 'More');

    await net.settle(POST(A));

    expect(replyBox()?.value).toBe('More');
  });

  it('N-6 a reply that fails after he came back opens its box again', async () => {
    await openReply();
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();
    await openThread(B);
    await openThread(A);
    expect(replyBox()).toBeNull();

    await net.settle(POST(A), 'reject');

    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);
  });

  /** The thread as the vessel sends it when newer posts have taken the place of the one he answers. */
  const LATER: Plan = { status: 200, body: { thread: threadOf(A), posts: [postOf(A, 'wr-a-later', 'Later words')] } };

  it('N-7 a reply that was not taken keeps its box and its line when its post is no longer shown, and still goes to that post', async () => {
    await openReply();
    net.plan(POST(A), 'reject');
    net.plan(READ(A), LATER, LATER, LATER);
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();

    expect(screen.queryByText(`Words of ${A}`)).toBeNull();
    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);

    await openThread(B);
    expect(replyBox()).toBeNull();
    await openThread(A);
    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);

    enter(replyBox());
    await flush();
    expect(net.of(POST(A)).map((post) => post.body?.parent_id)).toEqual([`${A}-post`, `${A}-post`]);
    expect(replyBox()).toBeNull();
    expect(line(REPLY_LINE)).toBeNull();
  });

  it('N-8 a half-typed reply is there when he comes back and its post is no longer shown', async () => {
    await openReply();
    typeInto(replyBox(), 'Half a reply');
    await openThread(B);
    net.plan(READ(A), LATER);

    await openThread(A);

    expect(screen.queryByText(`Words of ${A}`)).toBeNull();
    expect(replyBox()?.value).toBe('Half a reply');
    expect(line(REPLY_LINE)).toBeNull();
  });

  it('N-9 a reply to a post under another one has one box and one line', async () => {
    const nested: Plan = {
      status: 200, body: { thread: threadOf(A), posts: [{ ...postOf(A, 'wr-a-first', 'First words'), children: [postOf(A)] }] },
    };
    net.plan(READ(A), nested, nested);
    net.plan(POST(A), 'reject');
    await showThreePanes();
    fireEvent.click(screen.getAllByText('Reply')[1]);
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();

    expect(net.of(POST(A))[0].body?.parent_id).toBe(`${A}-post`);
    expect(document.querySelectorAll('input[placeholder="Reply..."]')).toHaveLength(1);
    expect(screen.getAllByTestId(REPLY_LINE)).toHaveLength(1);
  });
});

describe('BF-1143 a new thread', () => {
  const titleField = (): HTMLInputElement | null => document.querySelector('input[placeholder="Thread title"]');
  const bodyField = (): HTMLTextAreaElement | null => document.querySelector('textarea[placeholder="Body (optional)"]');

  function showList(mode: 'docked' | 'maximized'): void {
    seedWardRoom('channels', mode);
    render(<WardRoomPanel />);
    fireEvent.click(screen.getByText('New Thread...'));
  }

  function fill(): void {
    typeInto(titleField(), 'Drill');
    typeInto(bodyField(), 'At noon');
  }

  async function press(): Promise<void> {
    fireEvent.click(screen.getByRole('button', { name: 'Post' }));
    await flush();
  }

  async function openChannel(name: string): Promise<void> {
    fireEvent.click(within(screen.getByTestId('wardroom-pane-channels')).getByText(name));
    await flush();
  }

  it.each<[string, Plan, string]>([
    ['a refusal', { status: 400, body: { detail: 'Channel is archived' } }, REFUSED],
    ['an error', DOWN, UNAVAILABLE],
    ['no answer', 'reject', NO_ANSWER],
  ])('T-1 a thread that was not taken stays in its form, with a line that says why: %s', async (_label, plan, said) => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), plan);
    fill();

    await press();

    expect(titleField()?.value).toBe('Drill');
    expect(bodyField()?.value).toBe('At noon');
    expect(line(FORM_LINE)).toBe(said);
  });

  it('T-2 a thread that was taken carries the page token, closes its form and reads the list again', async () => {
    window.history.replaceState({}, '', '/?token=tok-bf1143');
    showList('maximized');
    fill();

    await press();

    const [posted] = net.of(NEW_THREAD(SHIP));
    expect(posted.body).toEqual({ author_id: 'captain', title: 'Drill', body: 'At noon', author_callsign: 'Captain' });
    expect(posted.headers.get('Authorization')).toBe('Bearer tok-bf1143');
    expect(net.of(`GET /api/wardroom/channels/${SHIP}/threads`)).toHaveLength(1);
    expect(titleField()).toBeNull();
    expect(line(FORM_LINE)).toBeNull();
  });

  it('T-3 two presses post one thread, and a title typed since is kept when it fails', async () => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), 'hold');
    fill();
    await press();
    await press();
    expect(net.of(NEW_THREAD(SHIP))).toHaveLength(1);
    typeInto(titleField(), 'Next');

    await net.settle(NEW_THREAD(SHIP), 'reject');

    expect(titleField()?.value).toBe('Next');
    expect(line(FORM_LINE)).toBe(`${NO_ANSWER} You said: "Drill\nAt noon"`);
  });

  it('T-4 a half-typed thread stays with its channel', async () => {
    showList('maximized');
    fill();

    await openChannel('lab');
    expect(titleField()?.value).toBe('');
    await openChannel('ship');

    expect(titleField()?.value).toBe('Drill');
    expect(bodyField()?.value).toBe('At noon');
  });

  it('T-5 a thread that fails after he changed channel comes back to its own channel', async () => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), 'hold');
    fill();
    await press();
    await openChannel('lab');

    await net.settle(NEW_THREAD(SHIP), 'reject');
    expect(titleField()?.value).toBe('');
    expect(line(FORM_LINE)).toBeNull();

    await openChannel('ship');
    expect(titleField()?.value).toBe('Drill');
    expect(line(FORM_LINE)).toBe(NO_ANSWER);
  });

  it('T-6 a half-typed thread is there after he read a thread in the narrow layout', async () => {
    showList('docked');
    fill();

    await openThread(A);
    expect(titleField()).toBeNull();
    act(() => { useStore.getState().closeWardRoomThread(); });
    await flush();

    expect(titleField()?.value).toBe('Drill');
    expect(bodyField()?.value).toBe('At noon');
  });

  it('T-7 an accepted thread leaves the form open when he has typed the next one', async () => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), 'hold');
    fill();
    await press();
    typeInto(titleField(), 'Next');

    await net.settle(NEW_THREAD(SHIP));

    expect(titleField()?.value).toBe('Next');
  });

  it('T-8 of two channels that both hold a half-typed thread, each opens its form when he comes to it, also after Cancel', async () => {
    showList('maximized');
    fill();
    await openChannel('lab');
    typeInto(titleField(), 'Sweep');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(titleField()).toBeNull();

    await openChannel('ship');
    expect(titleField()?.value).toBe('Drill');
    await openChannel('lab');
    expect(titleField()?.value).toBe('Sweep');
  });
});
