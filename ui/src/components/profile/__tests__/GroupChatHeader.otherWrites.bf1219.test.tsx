/** BF-1219 (#2034 F517, F518): the chat header says when the vessel did not confirm a rename, an add, a remove or the
 * "Meeting ended" line. The header, the stores and the thread requests are real, and so is the clock. There is one double:
 * `fetch` (`ad1378Routes`), which answers with the bodies of the vessel's `to_dict`, records every request and, in
 * `uninstallRoutes`, fails a case that asked for an unlisted one. An answer that a case holds back is given in its `finally`.
 * `GroupChatHeader.meetingWrites.bf1212.test.tsx` covers the call button's own note.
 * BF-1240 (#2034 F526) changes N-7 and adds the T cases: what the title editor sends. They use the same double and hold no answer. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RecordedCall, type RouteHandler, type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import type { Agent } from '../../../store/types';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { GroupChatHeader } from '../GroupChatHeader';

const T = 'bf1219-room';
const PATCH = `PATCH /api/threads/${T}`;
const ADD = `POST /api/threads/${T}/participants`;
const REMOVE = `DELETE /api/threads/${T}/participants/a1`;
const POST = `POST /api/threads/${T}/messages`;
/** Markup in the name: the note must show it as text. */
const NAME = 'Night <b>watch</b>';
const LINE_NOTE = 'The vessel did not confirm the "Meeting ended" line.';
const END_NOTE = 'The vessel did not confirm the end of the call. Press End call to try again.';
const LIVE = { meeting_active: true, meeting_started_after: 4 };

/** The requests, as `ledger()` gives them. */
const END = [PATCH, { meeting_active: false }];
const START = [PATCH, { meeting_active: true }];
const LINE = [POST, {
  author_id: 'system', role: 'system', body: 'Meeting ended — 2 participants: Vex, Bones.',
  metadata: { meeting_end: true, participant_count: 2 },
}];

type Write = 'rename' | 'add' | 'remove';
type Failure = '503' | 'no answer';
interface Shown { title: string | null; crew: Array<string | null> }
interface WriteCase {
  key: string;
  request: unknown;
  note: string;
  press: () => void;
  /** What the vessel makes of the thread. */
  done: (thread: AD791aChatThreadView) => AD791aChatThreadView;
  after: Shown;
}

const BEFORE: Shown = { title: 'Vex, Bones', crew: ['Participant Vex', 'Participant Bones'] };

function typeName(name: string): void {
  fireEvent.click(screen.getByTestId('group-chat-title'));
  const input = screen.getByTestId('group-chat-title-input');
  fireEvent.change(input, { target: { value: name } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

/** Opens the title editor, which starts with the name on screen, and gives its field. */
function openEditor(): HTMLElement {
  const name = shown().title;
  fireEvent.click(screen.getByTestId('group-chat-title'));
  const input = screen.getByTestId('group-chat-title-input');
  expect(input, 'premise: the editor starts with the name on screen').toHaveValue(name);
  return input;
}

/** Leaves the editor with Enter, or as a click elsewhere does. */
function leave(how: 'Enter' | 'blur'): void {
  const input = screen.getByTestId('group-chat-title-input');
  if (how === 'Enter') fireEvent.keyDown(input, { key: 'Enter' });
  else fireEvent.blur(input);
}

const WRITES: Record<Write, WriteCase> = {
  rename: {
    key: PATCH,
    request: [PATCH, { title: NAME, title_locked: true }],
    note: `The vessel did not confirm the new name "${NAME}".`,
    press: () => { typeName(`  ${NAME} `); },
    done: (thread) => ({ ...thread, title: NAME, metadata: { ...thread.metadata, title_locked: true } }),
    after: { ...BEFORE, title: NAME },
  },
  add: {
    key: ADD,
    request: [ADD, { agent_id: 'a3' }],
    note: 'The vessel did not confirm adding Rix.',
    press: () => {
      fireEvent.click(screen.getByTestId('add-participant-button'));
      fireEvent.click(screen.getByTestId('add-participant-row')); // the only crew member who is not in the chat
    },
    done: (thread) => ({ ...thread, participants: [...thread.participants, 'a3'] }),
    after: { title: 'Vex, Bones, Rix', crew: [...BEFORE.crew, 'Participant Rix'] },
  },
  remove: {
    key: REMOVE,
    request: [REMOVE, undefined],
    note: 'The vessel did not confirm removing Vex.',
    press: () => {
      fireEvent.mouseEnter(screen.getByRole('group', { name: 'Participant Vex' }));
      fireEvent.click(screen.getByTestId('remove-participant-a1'));
    },
    done: (thread) => ({ ...thread, participants: thread.participants.filter((id) => id !== 'a1') }),
    after: { title: 'Bones', crew: ['Participant Bones'] },
  },
};
const ALL: Write[] = ['rename', 'add', 'remove'];

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

/** `ChatThread.to_dict` (`src/probos/threads/__init__.py:180-196`). */
function room(metadata: Record<string, unknown> = {}): AD791aChatThreadView {
  return {
    id: T, title: 'New group chat', participants: ['captain', 'a1', 'a2'], project_id: null, task_id: null,
    pinned: false, archived: false, personality_override: null, workspace_root: null,
    created_at: 1798761600, last_active_at: 1798761600, preprompt: null, model: null, metadata,
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const FAILURES: Record<Failure, RouteHandler> = {
  '503': REFUSED,
  'no answer': () => Promise.reject(new TypeError('Failed to fetch')),
};

let routes: InstalledRoutes;

function stored(): AD791aChatThreadView {
  const thread = useStore.getState().chatThreads.get(T);
  if (!thread) throw new Error('premise: the store holds the chat');
  return thread;
}

/** The vessel's answer to a PATCH it confirms. An End takes both call keys out. */
function patched(call: RecordedCall): RouteSpec {
  const body = call.body as { title?: string; meeting_active?: boolean };
  if (body.title !== undefined) return { body: { ...WRITES.rename.done(stored()), title: body.title } };
  return { body: { ...stored(), metadata: body.meeting_active ? LIVE : {} } };
}
/** `ChatThreadMessage.to_dict` (`:209-218`). */
const appended = (call: RecordedCall): RouteSpec => ({
  body: { id: 'bf1219-line', thread_id: T, created_at: 1798761601, ...(call.body as Record<string, unknown>) },
});

const ledger = (): unknown[] => routes.calls.map((call) => [`${call.method} ${call.path}`, call.body]);

/** What the title and the strip show. */
function shown(): Shown {
  return {
    title: screen.getByTestId('group-chat-title').textContent,
    crew: within(screen.getByTestId('participant-strip')).getAllByRole('group', { name: /^Participant / })
      .map((member) => member.getAttribute('aria-label')),
  };
}

function open(live = false): void {
  useStore.setState({
    agents: new Map([['a1', mkAgent('a1', 'Vex')], ['a2', mkAgent('a2', 'Bones')], ['a3', mkAgent('a3', 'Rix')]]),
    chatThreads: new Map([[T, room(live ? LIVE : {})]]),
  });
  render(<GroupChatHeader threadId={T} />);
  expect(shown(), 'premise: the chat before the press').toEqual(BEFORE);
  expectNoNotes();
}

/** Ten turns of a zero-delay timer, as in the BF-1212 file: room for the double's answer and for a request that it starts. It proves
 * nothing by itself: each case checks the ledger for its request, and N-1 and L-1 see their note after the same wait. */
async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 10; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
  });
}

async function press(write: Write): Promise<void> {
  WRITES[write].press();
  await pass();
}

async function pressCall(): Promise<void> {
  fireEvent.click(screen.getByTestId('meeting-toggle'));
  await pass();
}

/** The next answer of `key` waits until the returned function is called. */
function hold(key: string, answer: RouteSpec): () => Promise<void> {
  let release: () => void = () => {};
  const waiting = new Promise<RouteSpec>((resolve) => { release = () => { resolve(answer); }; });
  routes.route(key, () => waiting);
  return async () => {
    release();
    await pass();
  };
}

/** A later read of the thread reaches the store. */
function storeTakes(thread: AD791aChatThreadView): void {
  act(() => { useStore.getState().setChatThread(thread); });
}

function expectNote(text: string): void {
  const note = screen.getByTestId('group-write-note');
  expect(note.textContent).toBe(text);
  expect(note).toHaveAttribute('role', 'alert');
}

function expectNoNotes(): void {
  expect(screen.queryByTestId('group-write-note'), 'no write note').toBeNull();
  expect(screen.queryByTestId('group-call-note'), 'no call note').toBeNull();
}

function expectButton(live: boolean): void {
  expect(screen.getByTestId('meeting-toggle')).toHaveAttribute('aria-label', live ? 'End call' : 'Start call');
}

beforeEach(() => {
  useStore.setState(useStore.getInitialState(), true);
  routes = installRoutes({
    [PATCH]: patched,
    [ADD]: () => ({ body: WRITES.add.done(stored()) }),
    [REMOVE]: () => ({ body: WRITES.remove.done(stored()) }),
    [POST]: appended,
  });
});

afterEach(() => {
  cleanup();
  useStore.setState(useStore.getInitialState(), true);
  uninstallRoutes(routes);
});

describe('BF-1219: a rename, an add or a remove', () => {
  const FAILED: Array<[Write, Failure]> = ALL.flatMap((write): Array<[Write, Failure]> => [[write, '503'], [write, 'no answer']]);

  it.each(FAILED)('N-1 [%s %s] says what the vessel did not confirm', async (write, failure) => {
    routes.route(WRITES[write].key, FAILURES[failure]);
    open();
    await press(write);
    expect(ledger(), 'premise: one request was sent').toEqual([WRITES[write].request]);

    expectNote(WRITES[write].note);
    expect(screen.getByTestId('group-chat-header').lastElementChild, 'under the controls').toBe(screen.getByTestId('group-write-note'));
    expect(screen.queryByTestId('group-call-note')).toBeNull();
    expect(shown(), 'nothing was changed').toEqual(BEFORE);
    expect(screen.queryByTestId('group-chat-title-input'), 'the editor is closed').toBeNull();
    expect(screen.queryByTestId('add-participant-popover'), 'the picker is closed').toBeNull();
  });

  it.each(ALL)('N-2 [%s] a confirmed change shows no note', async (write) => {
    open();
    await press(write);

    expect(ledger()).toEqual([WRITES[write].request]);
    expect(shown()).toEqual(WRITES[write].after);
    expect(screen.queryByTestId('add-participant-popover')).toBeNull();
    expectNoNotes();
  });

  it.each(ALL)('N-3 [%s] says nothing when the header shows it by the time the answer fails', async (write) => {
    open();
    const give = hold(WRITES[write].key, REFUSED);
    try {
      await press(write);
      expect(ledger(), 'premise: the request is waiting').toEqual([WRITES[write].request]);
      storeTakes(WRITES[write].done(stored()));
      expect(shown(), 'premise: the header shows it').toEqual(WRITES[write].after);
    } finally {
      await give();
    }
    expectNoNotes();
    expect(shown()).toEqual(WRITES[write].after);
    expect(ledger()).toEqual([WRITES[write].request]);
  });

  it.each(ALL)('N-4 [%s] the note goes when the header shows it, and stays away when that is undone', async (write) => {
    routes.route(WRITES[write].key, REFUSED);
    open();
    await press(write);
    expect(ledger(), 'premise: one request was sent').toEqual([WRITES[write].request]);
    expectNote(WRITES[write].note);

    storeTakes(WRITES[write].done(stored()));
    expect(shown(), 'premise: the header shows it').toEqual(WRITES[write].after);
    expectNoNotes();

    storeTakes(room());
    expect(shown(), 'premise: it was undone').toEqual(BEFORE);
    expectNoNotes();
    expect(ledger()).toEqual([WRITES[write].request]);
  });

  it.each(ALL)('N-5 [%s] the note goes at the next try and comes back if that one fails too', async (write) => {
    routes.route(WRITES[write].key, REFUSED);
    open();
    await press(write);
    expect(ledger(), 'premise: one request was sent').toEqual([WRITES[write].request]);
    expectNote(WRITES[write].note);

    const give = hold(WRITES[write].key, REFUSED);
    try {
      await press(write);
      expect(ledger(), 'premise: the second try is waiting').toEqual([WRITES[write].request, WRITES[write].request]);
      expectNoNotes();
    } finally {
      await give();
    }
    expectNote(WRITES[write].note);
  });

  it('N-6 one note at a time: the last failure', async () => {
    routes.route(PATCH, REFUSED);
    routes.route(REMOVE, REFUSED);
    open();
    await press('rename');
    expect(ledger(), 'premise: the rename was sent').toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);

    await press('remove');
    expect(ledger()).toEqual([WRITES.rename.request, WRITES.remove.request]);
    expect(screen.getAllByRole('alert')).toHaveLength(1);
    expectNote(WRITES.remove.note);
  });

  // BF-1240 (#2034 F526): this case used to expect a request here, because the stored title is another one. That request was the
  // defect: it asks the vessel to lock a name that he had not changed.
  it.each(['Enter', 'blur'] as const)('N-7 [%s] a title that was opened and left as it was sends nothing and says nothing', async (how) => {
    open();
    expect(stored().title, 'premise: the stored title is another one').toBe('New group chat');
    openEditor();
    leave(how);
    await pass();

    expect(ledger()).toEqual([]);
    expect(shown()).toEqual(BEFORE);
    expectNoNotes();
  });

  it('N-8 the note of a rename goes when the crew list makes the header show that name', async () => {
    routes.route(PATCH, REFUSED);
    open();
    typeName('Vex, Doc');
    await pass();
    expect(ledger(), 'premise: one request was sent').toEqual([[PATCH, { title: 'Vex, Doc', title_locked: true }]]);
    expectNote('The vessel did not confirm the new name "Vex, Doc".');

    const thread = stored();
    act(() => {
      useStore.setState((state) => ({ agents: new Map(state.agents).set('a2', mkAgent('a2', 'Doc')) })); // a later crew list
    });
    expect(stored(), 'premise: the thread is the same object').toBe(thread);
    expect(shown(), 'premise: the header shows it').toEqual({ title: 'Vex, Doc', crew: ['Participant Vex', 'Participant Doc'] });
    expectNoNotes();
  });
});

describe('BF-1240: the title editor compares with the name that it opened with', () => {
  /** The store takes the chat with a locked title, as after a rename that was stored. */
  function renamed(title: string): void {
    storeTakes({ ...stored(), title, metadata: { title_locked: true } });
    expect(stored(), 'premise: the store holds it').toMatchObject({ title, metadata: { title_locked: true } });
  }

  it('T-1 the stored title, typed while another name shows, is a rename', async () => {
    open();
    expect(stored().title, 'premise: the stored title is another one').toBe('New group chat');
    const input = openEditor();
    fireEvent.change(input, { target: { value: 'New group chat' } });
    expect(input, 'premise: he typed it').toHaveValue('New group chat');
    leave('Enter');
    await pass();

    expect(ledger()).toEqual([[PATCH, { title: 'New group chat', title_locked: true }]]);
    expect(shown()).toEqual({ ...BEFORE, title: 'New group chat' });
    expectNoNotes();
  });

  it.each([
    ['plain', 'Night watch'],
    ['with spaces around it', ' Night watch '],
  ])('T-2 [%s] a locked title that was left as it was sends nothing', async (_label, title) => {
    open();
    renamed(title);
    expect(shown().title, 'premise: the header shows the locked title').toBe(title);
    openEditor();
    leave('Enter');
    await pass();

    expect(ledger()).toEqual([]);
    expect(shown().title).toBe(title);
  });

  it('T-3 a name that was set elsewhere while the editor was open is not undone', async () => {
    open();
    renamed('Night watch');
    const input = openEditor();
    renamed('Day watch');
    expect(input, 'premise: the editor keeps the name that it opened with').toHaveValue('Night watch');
    leave('Enter');
    await pass();

    expect(ledger()).toEqual([]);
    expect(shown().title).toBe('Day watch');
  });

  it('T-4 after a rename that failed, opening the title again and leaving it sends nothing, and the note stays', async () => {
    routes.route(PATCH, REFUSED);
    open();
    await press('rename');
    expect(ledger(), 'premise: the rename was sent').toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);

    openEditor();
    leave('Enter');
    await pass();
    expect(ledger()).toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);
  });

  it('T-5 Escape sends nothing, and the editor then opens with the name on screen', async () => {
    open();
    const input = openEditor();
    fireEvent.change(input, { target: { value: NAME } });
    expect(input, 'premise: he typed a name').toHaveValue(NAME);
    fireEvent.keyDown(input, { key: 'Escape' });
    await pass();

    expect(ledger()).toEqual([]);
    openEditor();
  });
});

describe('BF-1219: the "Meeting ended" line', () => {
  it.each(['503', 'no answer'] as const)('L-1 [%s] a line that is not confirmed is said and not posted again', async (failure) => {
    routes.route(POST, FAILURES[failure]);
    open(true);
    await pressCall();
    expect(ledger(), 'one End and one line').toEqual([END, LINE]);
    expectButton(false);

    expectNote(LINE_NOTE);
    expect(screen.queryByTestId('group-call-note'), 'the End itself is confirmed').toBeNull();

    storeTakes({ ...stored(), last_active_at: 1798761700 });
    expectNote(LINE_NOTE);
    expect(ledger()).toEqual([END, LINE]);
  });

  it('L-2 its note goes at the next call press', async () => {
    routes.route(POST, REFUSED);
    open(true);
    await pressCall();
    expect(ledger(), 'premise: one End and one line').toEqual([END, LINE]);
    expectNote(LINE_NOTE);

    const give = hold(PATCH, { body: room(LIVE) });
    try {
      await pressCall();
      expect(ledger(), 'premise: the Start is waiting').toEqual([END, LINE, START]);
      expectNoNotes();
    } finally {
      await give();
    }
    expectButton(true);
    expectNoNotes();
    expect(ledger()).toEqual([END, LINE, START]);
  });

  it('B-1 the two notes stand side by side, and each goes for its own reason', async () => {
    routes.route(PATCH, REFUSED);
    open(true);
    await press('rename');
    expect(ledger(), 'premise: the rename was sent').toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);

    await pressCall();
    expect(ledger(), 'premise: both were sent, and no line').toEqual([WRITES.rename.request, END]);
    expectNote(WRITES.rename.note);
    const callNote = screen.getByTestId('group-call-note');
    expect(callNote.textContent).toBe(END_NOTE);
    expect(callNote.previousElementSibling, 'the call note stays last').toBe(screen.getByTestId('group-write-note'));

    routes.route(PATCH, patched);
    await press('rename');
    expect(shown()).toEqual(WRITES.rename.after);
    expect(screen.queryByTestId('group-write-note')).toBeNull();
    expect(screen.getByTestId('group-call-note').textContent).toBe(END_NOTE);
    expect(ledger()).toEqual([WRITES.rename.request, END, WRITES.rename.request]);
  });
});
