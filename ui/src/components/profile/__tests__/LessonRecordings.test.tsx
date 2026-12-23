/**
 * AD-1378 (#1935) S2-H: the recordings list. Rows show the vessel's own labels; Play goes through a fetched blob
 * and one object URL at a time; nothing is deleted without the confirmation and `confirmed: true`.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useLayoutEffect } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { clone, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { lessonFixtures as lf } from '../../../__tests__/helpers/ad1378LessonFixtures';
import { localDate, todayLocalDate } from '../lessons/lessonFormat';
import { LessonRecordings, useRecordingPlayer } from '../lessons/LessonRecordings';
import type { RecordingGroup } from '../lessons/lessonsApi';

const AGENT = 'counselor-0';
const DELETE = 'POST /api/lessons/recordings/delete';
const audio = (id: string) => `GET /api/lessons/recordings/${id}/audio`;
const wav = () => new Blob(['RIFF....WAVE'], { type: 'audio/wav' });

let routes: InstalledRoutes | undefined;
let created: string[] = [];
const createObjectURL = vi.fn((_blob: Blob) => {
  const url = `blob:fixture-${created.length + 1}`;
  created.push(url);
  return url;
});
const revokeObjectURL = vi.fn((_url: string) => {});

const bothCurrentLessons = (group: RecordingGroup): boolean => group.crew === 'current';

/** By default one lesson (lesson-0003: two kept recordings, three removed), so a name names one row. */
function groups(filter: (group: RecordingGroup) => boolean = (group) => group.lesson_id === 'lesson-0003'): RecordingGroup[] {
  return (clone(lf.lessonsRecordings.lessons) as unknown as RecordingGroup[]).filter(filter);
}

/** The player a tab hands down to its lists: the component takes it as a prop and brings none of its own. */
function Harness({ list, onChanged }: { list: RecordingGroup[]; onChanged: () => void }) {
  const player = useRecordingPlayer(AGENT, onChanged);
  return <LessonRecordings groups={list} onChanged={onChanged} player={player} />;
}

function renderList(list: RecordingGroup[] = groups()) {
  const onChanged = vi.fn();
  const view = render(<Harness list={list} onChanged={onChanged} />);
  return { ...view, onChanged };
}

function manyKept(count: number): RecordingGroup[] {
  const entry = (n: number) => ({
    recording_id: `rec-many-${n}`, label: `The Captain's violin`, kind: 'captain', round: 1, beat: 'phrase',
    seconds: 1, bytes: 1024, created_at: '2026-12-03T18:00:00Z', status: 'kept' as const,
    removed_by_captain_at: null, removed_note: null,
  });
  return [{
    lesson_id: 'lesson-many', phrase_label: 'Many', started_at: '2026-12-03T18:00:00Z', timeline_id: 'tl-current-0001',
    crew: 'current', callsign: 'Ezri', recordings: Array.from({ length: count }, (_, n) => entry(n)),
  }];
}

const deleteSelected = (count: number) => screen.getByRole('button', { name: `Delete selected (${count})` });

beforeEach(() => {
  created = [];
  createObjectURL.mockClear();
  revokeObjectURL.mockClear();
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, writable: true, value: createObjectURL });
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, writable: true, value: revokeObjectURL });
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {});
  vi.spyOn(HTMLMediaElement.prototype, 'load').mockImplementation(() => {});
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(() => Promise.resolve());
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.useRealTimers();
  uninstallRoutes(routes);
  routes = undefined;
  Reflect.deleteProperty(URL, 'createObjectURL');
  Reflect.deleteProperty(URL, 'revokeObjectURL');
  window.history.replaceState({}, '', '/');
});

describe('the rows', () => {
  it('rows_show_server_labels_verbatim', () => {
    renderList(groups(bothCurrentLessons));
    const captain = screen.getAllByText("The Captain's violin");
    const ezri = screen.getAllByText('Ezri, playing a synthesizer voice');
    expect(captain.length).toBeGreaterThan(0);
    expect(ezri.length).toBeGreaterThan(0);
    const row = screen.getByTestId('recording-rec-0003-a');
    expect(within(row).getByTestId('recording-label-rec-0003-a')).toHaveTextContent(/^The Captain's violin$/);
    expect(row).toHaveTextContent('round 1');
    expect(row).toHaveTextContent('phrase');
    expect(row).toHaveTextContent('12.5 s');
    expect(row).toHaveTextContent('625 KB');
    // The groups are headed by the local date and the lesson's label.
    expect(screen.getByRole('heading', { name: `${localDate('2026-12-03T18:00:00Z')}, Ode to Joy, bars 1-4` })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: `${localDate('2026-12-02T18:00:00Z')}, Scale in D` })).toBeInTheDocument();
    expect(document.body.textContent ?? '').not.toMatch(/playing (the )?violin/i);
  });

  it('removed_row_shows_removed_note', () => {
    renderList();
    expect(screen.getByTestId('recording-status-rec-0003-d')).toHaveTextContent(/^FIXTURE note: removed on request\.$/);
    const date = localDate('2026-12-04T09:30:00Z');
    expect(screen.getByTestId('recording-status-rec-0003-c')).toHaveTextContent(new RegExp(`^removed by the Captain on ${date}$`));
    expect(screen.getByTestId('recording-status-rec-0003-e'))
      .toHaveTextContent(`removed by the Captain on ${localDate('2026-12-04T09:31:00Z')} (the file is deleted at the next check)`);
    for (const id of ['rec-0003-c', 'rec-0003-d', 'rec-0003-e']) {
      const row = screen.getByTestId(`recording-${id}`);
      expect(row).toHaveAttribute('data-status', 'removed');
      expect(within(row).queryByRole('button')).toBeNull();
      expect(within(row).queryByRole('checkbox')).toBeNull();
    }
    expect(within(screen.getByTestId('recording-rec-0003-a')).getByRole('button', { name: "Play The Captain's violin, round 1" })).toBeInTheDocument();
  });

  it('says_so_when_there_are_no_recordings', () => {
    renderList([]);
    expect(screen.getByText('No recordings yet.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Delete selected/ })).toBeNull();
  });
});

describe('Play', () => {
  it('play_fetches_with_bearer_into_object_url', async () => {
    window.history.replaceState({}, '', '/?token=tok-123');
    routes = installRoutes({ [audio('rec-0003-a')]: { blob: wav() } });
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('button', { name: "Play The Captain's violin, round 1" }));
    const player = await waitFor(() => {
      const found = document.querySelector('audio');
      if (found === null) throw new Error('no audio yet');
      return found;
    });
    const calls = routes.callsTo(audio('rec-0003-a'));
    expect(calls).toHaveLength(1);
    expect(calls[0].headers.authorization).toBe('Bearer tok-123');
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    // The object URL is made from the fetched bytes. Node's Response builds its Blob in its own realm, which on Node 22 is not
    // jsdom's `Blob`, so the check is the tag, the type and the content rather than `instanceof Blob`.
    const fetched = createObjectURL.mock.calls[0][0];
    expect(Object.prototype.toString.call(fetched)).toBe('[object Blob]');
    expect(fetched.type).toBe('audio/wav');
    expect(await fetched.text()).toBe('RIFF....WAVE');
    // The element plays the blob URL: the route itself is never its source.
    expect(player.getAttribute('src')).toBe('blob:fixture-1');
    expect(player.getAttribute('src')).not.toContain('/api/lessons');
    expect(player).toHaveAttribute('controls');
    expect(player).toHaveAttribute('aria-label', "Recording: The Captain's violin, round 1");
  });

  it('previous_url_revoked_on_next_play', async () => {
    routes = installRoutes({ [audio('rec-0003-a')]: { blob: wav() }, [audio('rec-0003-b')]: { blob: wav() } });
    const sourceWhenRevoked: Array<string | null> = [];
    revokeObjectURL.mockImplementation(() => { sourceWhenRevoked.push(document.querySelector('audio')?.getAttribute('src') ?? null); });
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('button', { name: "Play The Captain's violin, round 1" }));
    await waitFor(() => expect(document.querySelector('audio')?.getAttribute('src')).toBe('blob:fixture-1'));
    expect(revokeObjectURL).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: "Play Ezri, playing a synthesizer voice, round 1" }));
    await waitFor(() => expect(document.querySelector('audio')?.getAttribute('src')).toBe('blob:fixture-2'));
    expect(revokeObjectURL).toHaveBeenCalledTimes(1);
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:fixture-1');
    // Revoked before the next one existed, and never while it was the element's source.
    expect(revokeObjectURL.mock.invocationCallOrder[0]).toBeLessThan(createObjectURL.mock.invocationCallOrder[1]);
    expect(sourceWhenRevoked).toEqual([null]);
    expect(document.querySelector('audio')).toHaveAttribute('aria-label', 'Recording: Ezri, playing a synthesizer voice, round 1');
  });

  it('url_revoked_on_unmount', async () => {
    routes = installRoutes({ [audio('rec-0003-a')]: { blob: wav() } });
    const user = userEvent.setup();
    const { unmount } = renderList();
    await user.click(screen.getByRole('button', { name: "Play The Captain's violin, round 1" }));
    await waitFor(() => expect(document.querySelector('audio')).not.toBeNull());
    expect(revokeObjectURL).not.toHaveBeenCalled();
    unmount();
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:fixture-1');
  });

  it('play_410_marks_row_removed', async () => {
    routes = installRoutes({ [audio('rec-0002-a')]: { status: 410, body: { detail: 'recording_removed' } } });
    const user = userEvent.setup();
    const { onChanged } = renderList(groups((group) => group.lesson_id === 'lesson-0002'));
    const row = screen.getByTestId('recording-rec-0002-a');
    expect(row).toHaveAttribute('data-status', 'kept');
    await user.click(within(row).getByRole('button', { name: "Play The Captain's violin, round 1" }));
    await waitFor(() => expect(row).toHaveAttribute('data-status', 'removed'));
    expect(within(row).queryByRole('button')).toBeNull();
    expect(within(row).queryByRole('checkbox')).toBeNull();
    expect(onChanged).toHaveBeenCalledTimes(1);
    expect(document.querySelector('audio')).toBeNull();
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it('play_404_says_not_found_and_a_failed_fetch_says_so', async () => {
    routes = installRoutes({
      [audio('rec-0003-a')]: { status: 404, body: { detail: 'Not Found' } },
      [audio('rec-0003-b')]: { status: 500, body: { detail: 'boom' } },
    });
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('button', { name: "Play The Captain's violin, round 1" }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/^Recording not found\.$/);
    await user.click(screen.getByRole('button', { name: "Play Ezri, playing a synthesizer voice, round 1" }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/^Could not fetch the recording\.$/));
    expect(document.querySelector('audio')).toBeNull();
  });

  it('an_answer_that_arrives_after_unmount_creates_no_url', async () => {
    let release!: () => void;
    const held = new Promise<void>((resolve) => { release = resolve; });
    routes = installRoutes({ [audio('rec-0003-a')]: async () => { await held; return { blob: wav() }; } });
    const user = userEvent.setup();
    const { unmount } = renderList();
    await user.click(screen.getByRole('button', { name: "Play The Captain's violin, round 1" }));
    await waitFor(() => expect(routes!.callsTo(audio('rec-0003-a'))).toHaveLength(1));
    unmount();
    release();
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(createObjectURL).not.toHaveBeenCalled();
  });
});

describe('Delete', () => {
  it('confirmation_text_exact', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 11, 5, 12, 0, 0));
    routes = installRoutes({});
    const user = userEvent.setup();
    renderList();
    expect(deleteSelected(0)).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(screen.getByRole('checkbox', { name: 'Select Ezri, playing a synthesizer voice, round 1, attempt' }));
    await user.click(deleteSelected(2));
    const dialog = screen.getByRole('alertdialog');
    const text = "Delete 2 recording(s)? The audio is deleted. The lesson record keeps the figures and will say 'removed by the Captain on 2026-12-05'.";
    expect(within(dialog).getByText(text)).toBeInTheDocument();
    expect(dialog).toHaveAccessibleName(text);
    expect(within(dialog).getByRole('button', { name: 'Delete' })).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeInTheDocument();
    expect(todayLocalDate()).toBe('2026-12-05');
    // Nothing was sent by asking.
    expect(routes.callsTo(DELETE)).toHaveLength(0);
  });

  it('delete_posts_confirmed_true', async () => {
    routes = installRoutes({ [DELETE]: { body: lf.lessonsDelete200 } });
    const user = userEvent.setup();
    const { onChanged } = renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(screen.getByRole('checkbox', { name: 'Select Ezri, playing a synthesizer voice, round 1, attempt' }));
    await user.click(deleteSelected(2));
    expect(routes.callsTo(DELETE)).toHaveLength(0);
    await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));
    await waitFor(() => expect(routes!.callsTo(DELETE)).toHaveLength(1));
    const body = routes.callsTo(DELETE)[0].body as Record<string, unknown>;
    expect(Object.keys(body).sort()).toEqual(['confirmed', 'recording_ids']);
    expect(body.confirmed).toBe(true);
    expect(body.recording_ids).toEqual(['rec-0003-a', 'rec-0003-b']);
    // Per-id outcomes, the selection cleared, and the records read again.
    const results = await screen.findByTestId('delete-results');
    expect(results).toHaveTextContent("The Captain's violin, round 1: removed");
    expect(results).toHaveTextContent('Ezri, playing a synthesizer voice, round 1: already removed');
    expect(results).toHaveTextContent('The Captain\'s violin, round 1: removed; the file is deleted at the next check');
    expect(results).toHaveTextContent('Ezri, playing a synthesizer voice, round 1: not found');
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(deleteSelected(0)).toBeDisabled();
    expect(onChanged).toHaveBeenCalledTimes(1);
    // The Captain's order was posted with his own token header when the page has one: none here.
    expect(routes.callsTo(DELETE)[0].headers['content-type']).toBe('application/json');
  });

  it('delete_cap_50', async () => {
    routes = installRoutes({});
    renderList(manyKept(51));
    const boxes = screen.getAllByRole('checkbox');
    expect(boxes).toHaveLength(51);
    for (const box of boxes.slice(0, 50)) fireEvent.click(box);
    expect(deleteSelected(50)).toBeEnabled();
    expect(screen.queryByText('Select at most 50 at a time.')).toBeNull();
    fireEvent.click(boxes[50]);
    const button = deleteSelected(51);
    expect(button).toBeDisabled();
    expect(screen.getByText('Select at most 50 at a time.')).toBeInTheDocument();
    expect(button).toHaveAccessibleDescription('Select at most 50 at a time.');
    fireEvent.click(button);
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(routes.callsTo(DELETE)).toHaveLength(0);
  });

  it.each([
    ['delete_403_token_message', 403, 'lesson_delete_requires_crew_scope_token',
      'Deleting recordings is a Captain order: set a crew-scope token first (the same token that stops an agent), then open the HXI with it.'],
    ['403 crew_scope_token_unavailable', 403, 'crew_scope_token_unavailable', 'The crew-scope token cannot be read on the vessel, so nothing can be deleted.'],
    ['401 a refused token', 401, 'invalid_token', "The token in this page's address was refused."],
    ['422 without confirmed', 422, 'confirmation_required', 'The vessel refused the request.'],
    ['an unlisted refusal', 500, 'boom', 'The vessel refused: boom.'],
  ])('%s', async (_name, status, code, text) => {
    routes = installRoutes({ [DELETE]: { status, body: code === 'lesson_delete_requires_crew_scope_token' ? lf.lessonsDelete403 : { detail: code } } });
    const user = userEvent.setup();
    const { onChanged } = renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`));
    // Nothing was deleted: the selection stays, nothing was reloaded, the focus is back on the button.
    expect(screen.queryByTestId('delete-results')).toBeNull();
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(onChanged).not.toHaveBeenCalled();
    expect(deleteSelected(1)).toHaveFocus();
  });

  it('a_vessel_that_cannot_be_reached_is_said_and_deletes_nothing', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))));
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/^Could not reach the vessel\.$/);
    expect(screen.queryByTestId('delete-results')).toBeNull();
  });

  it('focus_moves_to_cancel_and_back', async () => {
    routes = installRoutes({});
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    const dialog = screen.getByRole('alertdialog');
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toHaveFocus();
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(deleteSelected(1)).toHaveFocus();
    expect(routes.callsTo(DELETE)).toHaveLength(0);
  });

  it('escape_cancels', async () => {
    routes = installRoutes({});
    const user = userEvent.setup();
    renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    await user.click(deleteSelected(1));
    expect(screen.getByRole('alertdialog')).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(deleteSelected(1)).toHaveFocus();
    expect(routes.callsTo(DELETE)).toHaveLength(0);
  });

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

  it('the_player_is_a_required_prop_of_every_list', () => {
    // Type-level pin (`tsc`): a list used without the tab's player would allocate a second one nobody uses.
    // @ts-expect-error `player` is required
    const alone = <LessonRecordings groups={[]} onChanged={() => {}} />;
    expect(alone).toBeTruthy();
  });

  it('a_selection_never_holds_a_recording_that_is_no_longer_kept', async () => {
    const user = userEvent.setup();
    const { rerender, onChanged } = renderList();
    await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
    expect(deleteSelected(1)).toBeEnabled();
    const next = groups();
    next[0].recordings[0].status = 'removed';
    rerender(<Harness list={next} onChanged={onChanged} />);
    expect(deleteSelected(0)).toBeDisabled();
  });

  describe('the dialog posts what it names, within the bounds (finding 7)', () => {
    const dialog = () => screen.getByRole('alertdialog');
    const confirmButton = () => within(dialog()).getByRole('button', { name: 'Delete' });
    const selectBoth = async (user: ReturnType<typeof userEvent.setup>) => {
      await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
      await user.click(screen.getByRole('checkbox', { name: 'Select Ezri, playing a synthesizer voice, round 1, attempt' }));
      await user.click(deleteSelected(2));
    };

    it('a_reload_that_removes_the_only_selected_row_closes_the_dialog_and_posts_nothing', async () => {
      routes = installRoutes({ [DELETE]: { body: lf.lessonsDelete200 } });
      const user = userEvent.setup();
      const { rerender, onChanged } = renderList();
      await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
      await user.click(deleteSelected(1));
      expect(dialog()).toBeInTheDocument();
      const next = groups();
      next[0].recordings[0].status = 'removed';
      rerender(<Harness list={next} onChanged={onChanged} />);
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(deleteSelected(0)).toBeDisabled();
      expect(routes.callsTo(DELETE)).toHaveLength(0);
    });

    it('F13-R1 when nothing chosen is left, the closed dialog leaves the focus on a note that says so, until it opens again', async () => {
      // F13-R1: the only selected row stops being kept while the dialog is open; the other row stays kept.
      routes = installRoutes({});
      const user = userEvent.setup();
      const { rerender, onChanged } = renderList();
      await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
      await user.click(deleteSelected(1));
      expect(within(dialog()).getByRole('button', { name: 'Cancel' })).toHaveFocus();
      const next = groups();
      next[0].recordings[0].status = 'removed';
      rerender(<Harness list={next} onChanged={onChanged} />);
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(document.activeElement).not.toBe(document.body);
      const note = screen.getByTestId('delete-nothing-left');
      expect(note).toHaveTextContent(/^Delete confirmation closed: no kept recording was selected\.$/);
      expect(note).toHaveFocus();
      await user.click(screen.getByRole('checkbox', { name: 'Select Ezri, playing a synthesizer voice, round 1, attempt' }));
      await user.click(deleteSelected(1));
      expect(screen.queryByTestId('delete-nothing-left')).toBeNull();
    });

    it('F13-R2 when the last choice is cleared while the dialog is open, the dialog closes, the checkbox keeps the focus and the note says why', async () => {
      // F13-R2: the row checkboxes stay usable while the dialog is open; clearing the only choice leaves the row kept.
      routes = installRoutes({});
      const user = userEvent.setup();
      renderList();
      const box = screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" });
      await user.click(box);
      await user.click(deleteSelected(1));
      expect(within(dialog()).getByRole('button', { name: 'Cancel' })).toHaveFocus();
      await user.click(box);
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(box).not.toBeChecked();
      expect(box).toHaveFocus();
      expect(screen.getByTestId('delete-nothing-left')).toHaveTextContent(/^Delete confirmation closed: no kept recording was selected\.$/);
    });

    it('the_zero_selection_dialog_a_commit_shows_before_it_closes_has_its_Delete_disabled', async () => {
      routes = installRoutes({ [DELETE]: { body: { results: {} } } });
      const user = userEvent.setup();
      const committed: Array<{ text: string; disabled: boolean }> = [];
      // A layout effect runs at the commit, before the dialog's own (passive) closing effect has run.
      function Observed({ list }: { list: RecordingGroup[] }) {
        const player = useRecordingPlayer(AGENT, () => {});
        useLayoutEffect(() => {
          const open = document.querySelector('[role="alertdialog"]');
          if (open === null) return;
          const confirm = within(open as HTMLElement).getByRole('button', { name: 'Delete' }) as HTMLButtonElement;
          committed.push({ text: open.textContent ?? '', disabled: confirm.disabled });
          if ((open.textContent ?? '').includes('Delete 0 recording(s)?')) confirm.click();
        }, [list]);
        return <LessonRecordings groups={list} onChanged={() => {}} player={player} />;
      }
      const view = render(<Observed list={groups()} />);
      await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
      await user.click(deleteSelected(1));
      const next = groups();
      next[0].recordings[0].status = 'removed';
      view.rerender(<Observed list={next} />);
      const zero = committed.find((seen) => seen.text.includes('Delete 0 recording(s)?'));
      expect(zero).toBeDefined();
      expect(zero!.disabled).toBe(true);
      expect(routes.callsTo(DELETE)).toHaveLength(0);
      expect(screen.queryByRole('alertdialog')).toBeNull();
    });

    it('a_row_that_stops_being_kept_while_the_dialog_is_open_drops_out_of_the_text_and_the_post', async () => {
      routes = installRoutes({ [DELETE]: { body: lf.lessonsDelete200 } });
      const user = userEvent.setup();
      const { rerender, onChanged } = renderList();
      await selectBoth(user);
      expect(dialog()).toHaveTextContent('Delete 2 recording(s)?');
      const next = groups();
      next[0].recordings[0].status = 'removed';
      rerender(<Harness list={next} onChanged={onChanged} />);
      expect(dialog()).toHaveTextContent('Delete 1 recording(s)?');
      await user.click(confirmButton());
      await waitFor(() => expect(routes!.callsTo(DELETE)).toHaveLength(1));
      expect(routes.callsTo(DELETE)[0].body).toEqual({ recording_ids: ['rec-0003-b'], confirmed: true });
    });

    it('a_51st_selection_while_the_dialog_is_open_disables_Delete_and_posts_nothing', async () => {
      routes = installRoutes({ [DELETE]: { body: { results: {} } } });
      const user = userEvent.setup();
      renderList(manyKept(51));
      const boxes = screen.getAllByRole('checkbox');
      for (const box of boxes.slice(0, 50)) fireEvent.click(box);
      fireEvent.click(deleteSelected(50));
      expect(confirmButton()).toBeEnabled();
      fireEvent.click(boxes[50]);
      expect(dialog()).toHaveTextContent('Delete 51 recording(s)?');
      expect(confirmButton()).toBeDisabled();
      await user.click(confirmButton());
      expect(routes.callsTo(DELETE)).toHaveLength(0);
      // Back within the bound the dialog posts the 50 it names, exactly.
      fireEvent.click(boxes[50]);
      expect(confirmButton()).toBeEnabled();
      await user.click(confirmButton());
      await waitFor(() => expect(routes!.callsTo(DELETE)).toHaveLength(1));
      expect(routes.callsTo(DELETE)[0].body).toEqual({
        recording_ids: Array.from({ length: 50 }, (_, n) => `rec-many-${n}`),
        confirmed: true,
      });
    });
  });
});
