/** BF-1184 (#2034): in the Clinical view, what is typed, saved and read about one crew member stays with that one. The panel is real
 * and its `fetchImpl` is doubled: each answer is a new object with the fields the vessel sends (src/probos/routers/counselor.py),
 * made when the request is made. A request that is not listed fails the case. BF-1190 (the second describe): one save at a time for
 * each crew member. BF-1197 (the third describe): the roster is read once, also through the page's own `fetch`. BF-1206 (the last
 * describe): a roster that could not be read says so, with Retry. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

import ClinicalPanel from './ClinicalPanel';

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }
interface Note {
  id: string; target_agent_id: string; author_agent_id: string; body: string; disclosure_level: number; created_at: number;
}
type Route = (body: string) => Answer | Promise<Answer>;

const INPUT = 'clinical-note-input';
const SAVE = 'clinical-note-submit';
const ERROR = 'clinical-note-error';
const LOADING = 'clinical-loading';
const X_READ = 'GET /api/counselor/clinical/x';
const Y_READ = 'GET /api/counselor/clinical/y';
const X_SAVE = 'POST /api/counselor/notes/x';
const Y_SAVE = 'POST /api/counselor/notes/y';
const OLD_X = 'An old note about X.';
const OLD_Y = 'An old note about Y.';

let routes = new Map<string, Route>();
let stored: Record<string, Note[]> = {};
let writes: { at: string; sent: unknown }[] = [];
let unexpected: string[] = [];
let releases: (() => void)[] = [];

const answer = (body: unknown, status = 200): Answer => ({ ok: status < 400, status, json: () => Promise.resolve(body) });
const note = (id: string, member: string, body: string): Note => ({
  id, target_agent_id: member, author_agent_id: 'captain', body, disclosure_level: 3, created_at: 1_700_000_000,
});

const network = (async (input: RequestInfo | URL, init?: RequestInit): Promise<Answer> => {
  const at = `${init?.method ?? 'GET'} ${String(input)}`;
  const route = routes.get(at);
  if (route === undefined) {
    unexpected.push(at);
    return answer({ detail: 'Not Found' }, 404);
  }
  const sent = JSON.parse(String(init?.body ?? '{}')) as { body?: string };
  if (init?.method !== undefined) writes.push({ at, sent });
  return route(sent.body ?? '');
}) as unknown as typeof fetch;

/** The next request at `at` is carried out at once, and its answer arrives when the returned function is called. */
function hold(at: string): () => Promise<void> {
  const route = routes.get(at) as Route;
  let give = (): void => {};
  const held = new Promise<void>((resolve) => { give = resolve; });
  releases.push(() => give());
  routes.set(at, async (body) => {
    routes.set(at, route);
    const made = await route(body);
    await held;
    return made;
  });
  return () => act(async () => { give(); });
}

const open = (): Promise<void> => act(async () => { render(<ClinicalPanel fetchImpl={network} />); });
const press = (testId: string): Promise<void> => act(async () => { fireEvent.click(screen.getByTestId(testId)); });
const select = (member: 'x' | 'y'): Promise<void> => press(`clinical-agent-row-${member}`);
const type = (value: string): void => { fireEvent.change(screen.getByTestId(INPUT), { target: { value } }); };
const box = (): string => (screen.getByTestId(INPUT) as HTMLTextAreaElement).value;
const listed = (): (string | null | undefined)[] => (
  Array.from(screen.getByTestId('clinical-notes-list').children, (row) => row.firstElementChild?.textContent)
);
const duties = (): string | null => screen.getByTestId('clinical-stream-duty').textContent;

beforeEach(() => {
  writes = [];
  unexpected = [];
  releases = [];
  stored = { x: [note('x-old', 'x', OLD_X)], y: [note('y-old', 'y', OLD_Y)] };
  routes = new Map<string, Route>();
  routes.set('GET /api/crew/roster', () => answer({
    crew: ['x', 'y'].map((id) => ({ agent_id: id, agent_type: id, callsign: id, department: 'science' })), count: 2,
  }));
  for (const [member, executions] of [['x', 3], ['y', 7]] as const) {
    routes.set(`GET /api/counselor/clinical/${member}`, () => answer({
      agent_id: member,
      streams: {
        trust: { events: [], raw: null },
        zones: [],
        self_similarity: [],
        hebbian_drift: { drift_trend: null, assessments: [] },
        duty: { execution_count: executions, last_executed: 0, success_rate: null },
      },
    }));
    routes.set(`GET /api/counselor/notes/${member}`, () => answer({ notes: [...stored[member]] }));
    routes.set(`POST /api/counselor/notes/${member}`, (body) => {
      const added = note(`${member}-new-${stored[member].length}`, member, body);
      stored[member].unshift(added);
      return answer({ id: added.id });
    });
  }
});

afterEach(async () => {
  await act(async () => { for (const release of releases) release(); });
  cleanup();
  expect(unexpected).toEqual([]);
});

describe('BF-1184: what is entered and read about one crew member stays with that one', () => {
  it('T-1 a note is not under another crew member, and is there when the first is selected again', async () => {
    await open();
    await select('x');
    type('Slept badly.');
    expect(box(), 'premise: the note was typed about X').toBe('Slept badly.');

    await select('y');
    expect(box()).toBe('');
    await press(SAVE);
    expect(writes).toEqual([]);

    type('Fit for duty.');
    await press(SAVE);
    expect(writes).toEqual([{ at: Y_SAVE, sent: { body: 'Fit for duty.' } }]);
    expect([box(), listed()]).toEqual(['', ['Fit for duty.', OLD_Y]]);

    await select('x');
    expect([box(), listed()]).toEqual(['Slept badly.', [OLD_X]]);
    await press(SAVE);
    expect(writes[1]).toEqual({ at: X_SAVE, sent: { body: 'Slept badly.' } });
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it('T-2 a save that is answered under another crew member changes nothing there', async () => {
    const typed = 'Slept badly. ';
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type(typed);
    await press(SAVE);
    expect(writes, 'premise: one save was sent, for X').toEqual([{ at: X_SAVE, sent: { body: 'Slept badly.' } }]);

    await select('y');
    type(typed);
    await give();
    expect(listed()).toEqual([OLD_Y]);
    expect([box(), screen.queryByTestId(ERROR)]).toEqual([typed, null]);

    await select('x');
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
    expect(writes).toHaveLength(1);
  });

  it('T-3 a save that fails under another crew member shows its error and its text at its own', async () => {
    const works = routes.get(X_SAVE) as Route;
    routes.set(X_SAVE, () => answer({ detail: 'clinical_notes_unavailable' }, 503));
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toHaveLength(1);

    await select('y');
    await give();
    expect(screen.queryByTestId(ERROR)).toBeNull();

    await select('x');
    expect([box(), screen.getByTestId(ERROR).textContent]).toEqual(['Slept badly.', 'Failed to save note. Try again.']);
    routes.set(X_SAVE, works);
    await press(SAVE);
    expect(screen.queryByTestId(ERROR)).toBeNull();
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it('T-4 what is typed after the press is kept when the save is answered', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toHaveLength(1);
    type('Slept badly. Ate well.');
    await give();
    expect([box(), listed()]).toEqual(['Slept badly. Ate well.', ['Slept badly.', OLD_X]]);
  });

  it('T-5 a save that is answered after its crew member was selected again lists the note once', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    await select('y');
    await select('x');
    expect(listed(), 'premise: the list that was read again holds the note').toEqual(['Slept badly.', OLD_X]);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
    expect(box()).toBe('');
  });

  it.each([
    { what: 'answered', status: 200 },
    { what: 'failed', status: 500 },
  ])('T-6 [$what] a read that ends after another crew member was read changes nothing there', async ({ status }) => {
    if (status !== 200) routes.set(X_READ, () => answer({ detail: 'Internal Server Error' }, status));
    const give = hold(X_READ);
    await open();
    await select('x');
    expect(screen.queryByTestId(LOADING), 'premise: X is being read').not.toBeNull();
    await select('y');
    expect(duties(), 'premise: Y is shown').toContain('7 executions');

    await give();
    expect(duties()).toContain('7 executions');
    expect(listed()).toEqual([OLD_Y]);
    expect(screen.queryByTestId('clinical-error')).toBeNull();
  });

  it('T-7 a read that ends while another crew member is read does not end the loading mark', async () => {
    const giveX = hold(X_READ);
    const giveY = hold(Y_READ);
    await open();
    await select('x');
    expect(screen.queryByTestId(LOADING), 'premise: X is being read').not.toBeNull();
    await select('y');
    expect(screen.queryByTestId(LOADING), 'premise: Y is being read').not.toBeNull();
    await giveX();
    expect(screen.queryByTestId(LOADING)).not.toBeNull();
    await giveY();
    expect(duties()).toContain('7 executions');
  });

  it('T-8 an older read of the same crew member does not replace what a newer one and a save have shown', async () => {
    const give = hold(X_READ);
    await open();
    await select('x');
    await select('y');
    await select('x');
    expect(duties(), 'premise: the second read of X is shown').toContain('3 executions');
    type('Slept badly.');
    await press(SAVE);
    expect(listed(), 'premise: the saved note is listed').toEqual(['Slept badly.', OLD_X]);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
  });

  it('T-9 a failed read of the crew member who is shown gives the error over an empty record', async () => {
    let failed = 0;
    routes.set(Y_READ, () => {
      failed += 1;
      return answer({ detail: 'Internal Server Error' }, 500);
    });
    await open();
    await select('x');
    expect(duties(), 'premise: X is shown').toContain('3 executions');
    await select('y');
    expect(failed, 'premise: Y was read once, and that read failed').toBe(1);

    expect(screen.queryByTestId('clinical-error')?.textContent).toBe('Could not load clinical streams. Showing an empty record.');
    expect(screen.queryByTestId(LOADING)).toBeNull();
    expect(duties()).toContain('0 executions');
    expect(screen.getByTestId('clinical-notes-empty').textContent).toBe('No notes recorded');
  });
});

describe('BF-1190: Save Note sends one request at a time for each crew member', () => {
  const AMBER = 'rgb(240, 176, 96)';
  const DIM = 'rgb(102, 102, 128)';
  const save = (): HTMLButtonElement => screen.getByTestId<HTMLButtonElement>(SAVE);
  const busy = (): string | null => save().getAttribute('aria-busy');
  const marks = (): unknown[] => [busy(), save().getAttribute('aria-disabled'), save().disabled, save().style.color];

  it('S-1 a second press before the answer sends nothing', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toEqual([{ at: X_SAVE, sent: { body: 'Slept badly.' } }]);
    await press(SAVE);
    expect(writes).toHaveLength(1);
    await give();
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it.each([
    { what: 'refused', failed: (): Answer => answer({ detail: 'clinical_notes_unavailable' }, 503) },
    {
      what: 'broken off',
      failed: (): Answer => ({ ok: true, status: 200, json: () => Promise.reject(new TypeError('network error')) }),
    },
  ])('S-2 [$what] a save that fails keeps the text, and the next press sends it', async ({ failed }) => {
    const works = routes.get(X_SAVE) as Route;
    routes.set(X_SAVE, failed);
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toHaveLength(1);
    expect(busy()).toBe('true');

    await give();
    expect([box(), screen.getByTestId(ERROR).textContent]).toEqual(['Slept badly.', 'Failed to save note. Try again.']);
    expect(busy()).toBeNull();
    routes.set(X_SAVE, works);
    await press(SAVE);
    expect(writes).toHaveLength(2);
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it('S-3 a save for one crew member does not hold the button of another, and still runs when the first is selected again', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent, for X').toHaveLength(1);

    await select('y');
    type('Fit for duty.');
    expect(busy()).toBeNull();
    await press(SAVE);
    expect(writes[1]).toEqual({ at: Y_SAVE, sent: { body: 'Fit for duty.' } });
    expect([box(), listed()]).toEqual(['', ['Fit for duty.', OLD_Y]]);

    await select('x');
    expect([box(), busy()]).toEqual(['Slept badly.', 'true']);
    await press(SAVE);
    expect(writes).toHaveLength(2);
    await give();
    expect([box(), busy(), listed()]).toEqual(['', null, ['Slept badly.', OLD_X]]);
  });

  it('S-4 while a save runs the button is busy, dim and focusable; after it the next note can be saved', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    save().focus();
    expect(marks(), 'premise: the button is ready').toEqual([null, null, false, AMBER]);
    await press(SAVE);
    expect(marks()).toEqual(['true', 'true', false, DIM]);
    expect(document.activeElement).toBe(save());

    await give();
    expect(marks()).toEqual([null, null, true, DIM]);
    type('Ate well.');
    expect(marks()).toEqual([null, null, false, AMBER]);
    await press(SAVE);
    expect(writes).toHaveLength(2);
    expect(listed()).toEqual(['Ate well.', 'Slept badly.', OLD_X]);
  });

  it('S-5 two presses before the page has drawn the first send one request', async () => {
    const give = hold(X_SAVE);
    const drawn: (string | null)[] = [];
    await open();
    await select('x');
    type('Slept badly.');
    await act(async () => {
      save().click();
      drawn.push(busy());
      save().click();
    });
    expect(drawn, 'premise: the first press was not drawn when the second came').toEqual([null]);
    expect(writes).toHaveLength(1);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
  });
});

describe('BF-1197: the roster is read once for each mount', () => {
  const ROSTER = 'GET /api/crew/roster';
  /** The double answers this many reads of the roster and leaves the next one open, so that code that reads without end stops. */
  const ANSWERED = 10;
  /** What was asked through the page's own `fetch`. */
  let asked: string[] = [];

  /** A `fetch` that writes each request to `log` and passes it on to the double. */
  const noting = (log: string[]): typeof fetch => (input: RequestInfo | URL, init?: RequestInit) => {
    log.push(`${init?.method ?? 'GET'} ${String(input)}`);
    return network(input, init);
  };
  const serve = (route: Route): void => {
    let reads = 0;
    routes.set(ROSTER, (body) => {
      reads += 1;
      if (reads <= ANSWERED) return route(body);
      return new Promise<Answer>((resolve) => { releases.push(() => resolve(answer({}, 503))); });
    });
  };
  /** Each awaited `act` ends only when no work of React is left, and waits for at least one more task of the event loop. */
  const turns = async (): Promise<void> => {
    for (let turn = 0; turn < 5; turn += 1) await act(async () => {});
  };

  beforeEach(async () => {
    asked = [];
    const works = routes.get(ROSTER) as Route;
    const crew = async (): Promise<unknown> => ((await (await works('')).json()) as { crew: unknown }).crew;
    expect(await crew(), 'premise: each answer holds a new list').not.toBe(await crew());
    serve(works);
    vi.stubGlobal('fetch', noting(asked));
  });

  // Runs before the file's own afterEach, which then releases a read that was left open: an unmounted panel drops that answer.
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('R-1 a good answer lists the crew, and neither time, a selection nor a typed note reads the roster again', async () => {
    render(<ClinicalPanel />);
    await turns();
    expect(asked[0], 'premise: the page\'s own fetch was used').toBe(ROSTER);
    expect(asked).toEqual([ROSTER]);
    expect(screen.queryByTestId('clinical-agent-row-x')).not.toBeNull();

    await turns();
    expect(asked).toEqual([ROSTER]);

    await select('x');
    type('Slept badly.');
    await turns();
    expect(duties(), 'premise: X was read and is shown').toContain('3 executions');
    expect(asked).toEqual([ROSTER, X_READ, 'GET /api/counselor/notes/x']);
  });

  it.each([
    { what: 'an error (500)', reply: (): Promise<Answer> => Promise.resolve(answer({}, 500)) },
    { what: 'no answer', reply: (): Promise<Answer> => Promise.reject(new TypeError('Failed to fetch')) },
  ])('R-2 [$what] a failed read does not show the empty line and is not repeated', async ({ reply }) => {
    serve(reply);
    render(<ClinicalPanel />);
    await turns();
    expect(asked[0], 'premise: the page\'s own fetch was used').toBe(ROSTER);
    expect(asked).toEqual([ROSTER]);
    // Until BF-1206 this required 'No crew aboard', the false line of F496. What a failed read says is in the last describe.
    expect(screen.queryByTestId('clinical-roster-empty')).toBeNull();

    await turns();
    expect(asked).toEqual([ROSTER]);
  });

  it('R-3 a passed fetchImpl is used in place of the page\'s fetch, and a new one is asked once', async () => {
    const passed: string[] = [];
    const { rerender } = render(<ClinicalPanel fetchImpl={noting(passed)} />);
    await turns();
    expect(passed).toEqual([ROSTER]);

    rerender(<ClinicalPanel fetchImpl={noting(passed)} />);
    await turns();
    expect(passed).toEqual([ROSTER, ROSTER]);
    expect(asked).toEqual([]);
  });
});

describe('BF-1206: a roster that could not be read says so', () => {
  const ROSTER = 'GET /api/crew/roster';
  const FAILED = 'Crew roster: Request failed. Retry the request.';
  const UNAVAILABLE = 'Crew roster: Unavailable. Retry the request.';
  let reads = 0;

  /** The answers to the reads of the roster, in order. A further read fails the case. */
  const serve = (...replies: Route[]): void => {
    routes.set(ROSTER, (body) => {
      const reply = replies[reads];
      reads += 1;
      if (reply !== undefined) return reply(body);
      unexpected.push(`${ROSTER}, read ${reads}`);
      return answer({}, 503);
    });
  };
  const serverError: Route = () => ({ ok: false, status: 500, json: () => Promise.reject(new SyntaxError('not JSON')) });
  const noAnswer: Route = () => Promise.reject(new TypeError('Failed to fetch'));

  const line = (): string | null => screen.queryByRole('status', { name: 'Crew roster status' })?.textContent ?? null;
  const emptyLine = (): string | null => screen.queryByTestId('clinical-roster-empty')?.textContent ?? null;
  const retry = (): HTMLElement | null => screen.queryByRole('button', { name: 'Retry Crew roster' });
  const aboard = (): (string | null)[] => screen.queryAllByTestId(/^clinical-agent-row-/).map((row) => row.textContent);
  const pressRetry = async (): Promise<void> => {
    const button = screen.getByRole('button', { name: 'Retry Crew roster' });
    button.focus();
    expect(document.activeElement, 'premise: Retry has the focus').toBe(button);
    await act(async () => { fireEvent.click(button); });
  };

  beforeEach(() => { reads = 0; });

  it.each<{ what: string; reply: Route; says: string }>([
    { what: 'an error (500)', reply: serverError, says: FAILED },
    { what: 'unavailable (503)', reply: () => answer({ detail: 'Service Unavailable' }, 503), says: UNAVAILABLE },
    { what: 'no answer', reply: noAnswer, says: UNAVAILABLE },
    { what: 'no crew list', reply: () => answer({ count: 0 }), says: FAILED },
    { what: 'a null body', reply: () => answer(null), says: FAILED },
  ])('N-1 [$what] a failed read says so, with Retry, and not that no crew is aboard', async ({ reply, says }) => {
    serve(reply);
    await open();
    expect(reads, 'premise: the roster was read').toBe(1);
    expect(emptyLine()).toBeNull();
    expect(line()).toBe(says);
    expect(retry()).not.toBeNull();
  });

  it('N-2 Retry reads again: a second failure says so again, and an answer lists the crew and selects no one', async () => {
    const works = routes.get(ROSTER) as Route;
    serve(noAnswer, serverError, works);
    await open();
    expect([reads, emptyLine(), line()]).toEqual([1, null, UNAVAILABLE]);

    await pressRetry();
    expect([reads, emptyLine(), line()]).toEqual([2, null, FAILED]);

    const give = hold(ROSTER);
    await pressRetry();
    expect([reads, emptyLine(), line()]).toEqual([3, null, 'Crew roster: Loading.']);
    expect(retry()).toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('clinical-picker'));

    await give();
    expect([reads, line(), aboard()]).toEqual([3, null, ['x', 'y']]);
    expect(screen.queryByTestId('clinical-empty')).not.toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('clinical-picker'));
  });

  it.each([401, 403])('N-3 [%i] a refused roster says so, without Retry, and does not swap the panel', async (status) => {
    serve(() => answer({ detail: 'Forbidden' }, status));
    await open();
    expect(reads, 'premise: the roster was read').toBe(1);
    expect(emptyLine()).toBeNull();
    expect(line()).toBe('Crew roster: Access denied. Request appropriate access.');
    expect(retry()).toBeNull();
    expect(screen.queryByTestId('clinical-unauthorized')).toBeNull();
  });

  it('N-4 a list that the vessel sent empty still says that no crew is aboard', async () => {
    serve(() => answer({ crew: [], count: 0 }));
    await open();
    expect(reads, 'premise: the roster was read').toBe(1);
    expect([emptyLine(), line()]).toEqual(['No crew aboard', null]);
    expect(retry()).toBeNull();
  });
});
