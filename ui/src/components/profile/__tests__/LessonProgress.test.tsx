/**
 * AD-1378 (#1935) S2-H: progress. This crew's table, the server's direction words (one neutral colour) and caveat
 * (verbatim), and earlier crews' lessons listed apart, labelled, and never in this crew's table.
 */
import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { clone } from '../../../__tests__/helpers/ad1378Routes';
import { lessonFixtures as lf } from '../../../__tests__/helpers/ad1378LessonFixtures';
import { EARLIER_CREWS_HEADING, LessonProgress, type PhraseSeries } from '../lessons/LessonProgress';
import { useRecordingPlayer } from '../lessons/LessonRecordings';
import type { ProgressSeries, RecordingGroup } from '../lessons/lessonsApi';

const KEY = 'ode-to-joy-bars-1-4';
const LABEL = 'Ode to Joy, bars 1-4';

const entry = (series: unknown): PhraseSeries => ({ phraseKey: KEY, label: LABEL, series: series as ProgressSeries });
const currentEntries = (): PhraseSeries[] => [entry(clone(lf.lessonsProgressCurrent))];
const allEntries = (): PhraseSeries[] => (clone(lf.lessonsProgressAll.series) as unknown[]).map(entry);
const earlierGroups = (): RecordingGroup[] => (clone(lf.lessonsRecordings.lessons) as unknown as RecordingGroup[]).filter((g) => g.crew !== 'current');

type ProgressProps = Omit<Parameters<typeof LessonProgress>[0], 'player'>;

/** The player a tab hands down: the lists inside the progress take it as a prop and bring none of their own. */
function WithPlayer(props: ProgressProps) {
  const player = useRecordingPlayer('counselor-0', props.onChanged);
  return <LessonProgress {...props} player={player} />;
}

function renderProgress(props: Partial<ProgressProps> = {}) {
  return render(
    <WithPlayer
      current={currentEntries()}
      all={allEntries()}
      earlierGroups={earlierGroups()}
      onChanged={vi.fn()}
      {...props}
    />,
  );
}

const currentTable = () => screen.getByTestId(`progress-current-${KEY}`);
const rowCells = (id: string) => within(screen.getByTestId(`progress-row-${id}`)).getAllByRole('cell').map((cell) => cell.textContent);

afterEach(cleanup);

describe('this crew\'s table', () => {
  it('table_from_current_series', () => {
    renderProgress();
    expect(screen.getByRole('heading', { name: LABEL, level: 4 })).toBeInTheDocument();
    const table = within(currentTable()).getByRole('table');
    expect(within(table).getAllByRole('columnheader').map((header) => header.textContent)).toEqual([
      'Date', 'First-attempt note errors', 'First-attempt median onset (ms)', 'Retention note errors', 'Rounds', 'Clean retries',
    ]);
    // A null value is a dash; a figure is printed as given.
    expect(rowCells('lesson-0001')).toEqual(['2026-12-01', '5', '61', '—', '2', '0']);
    expect(rowCells('lesson-0003')[1]).toBe('3');
    expect(rowCells('lesson-0003').slice(2)).toEqual(['48', '4', '3', '1']);
    expect(within(table).getAllByRole('row')).toHaveLength(3);
  });

  it('caveat_rendered_from_server', () => {
    renderProgress();
    expect(within(currentTable()).getByTestId('progress-caveat')).toHaveTextContent(/^FIXTURE caveat: rows as measured\.$/);
    const earlier = within(screen.getByTestId('earlier-crews'));
    expect(earlier.getByText('FIXTURE caveat: earlier crew, rows as measured.')).toBeInTheDocument();
    expect(earlier.getByText('FIXTURE caveat: not attributed, rows as measured.')).toBeInTheDocument();
  });

  it('direction_words_same_colour', () => {
    const { container } = renderProgress();
    const table = within(currentTable());
    const words = ['note_errors', 'median_abs_onset_ms', 'retention_note_errors'].map((key) => table.getByTestId(`direction-${key}`));
    expect(words.map((word) => word.textContent)).toEqual(['fell', 'fell', 'insufficient']);
    expect(new Set(words.map((word) => word.style.color)).size).toBe(1);
    expect(words[0].style.color).not.toBe('');
    // Labelled as the vessel's measures are, and never marked: no icon, no image.
    expect(currentTable()).toHaveTextContent('Note errors: fell');
    expect(currentTable()).toHaveTextContent('Median onset error: fell');
    expect(currentTable()).toHaveTextContent('Retention note errors: insufficient');
    expect(container.querySelector('svg, img, [role="img"]')).toBeNull();
  });

  it.each(['fell', 'rose', 'unchanged', 'insufficient'])('the word "%s" is shown as given and in the same colour as every other', (word) => {
    const series = clone(lf.lessonsProgressCurrent);
    series.direction = { note_errors: word, median_abs_onset_ms: 'fell', retention_note_errors: 'rose' };
    renderProgress({ current: [entry(series)], all: [], earlierGroups: [] });
    const shown = screen.getByTestId('direction-note_errors');
    expect(shown).toHaveTextContent(new RegExp(`^${word}$`));
    expect(shown.style.color).toBe(screen.getByTestId('direction-median_abs_onset_ms').style.color);
    expect(shown.style.color).toBe(screen.getByTestId('direction-retention_note_errors').style.color);
  });

  it('stasis_mark_shown', () => {
    renderProgress();
    expect(screen.getByTestId('stasis-lesson-0003')).toHaveTextContent(/^After a stasis: figures not adjusted$/);
    expect(screen.queryByTestId('stasis-lesson-0001')).toBeNull();
  });

  it('says_so_when_there_is_nothing_to_show_and_shows_no_earlier_section', () => {
    renderProgress({ current: [], all: [], earlierGroups: [] });
    expect(screen.getByText('No progress to show yet.')).toBeInTheDocument();
    expect(screen.queryByText(EARLIER_CREWS_HEADING)).toBeNull();
  });

  it('a_missing_figure_is_a_dash_and_a_missing_direction_is_a_dash', () => {
    const series = clone(lf.lessonsProgressCurrent) as unknown as ProgressSeries;
    series.rows[0].first_attempt = null;
    series.rows[0].rounds_completed = null;
    series.direction = {};
    renderProgress({ current: [entry(series)], all: [], earlierGroups: [] });
    expect(rowCells('lesson-0001')).toEqual(['2026-12-01', '—', '—', '—', '—', '0']);
    expect(screen.getByTestId('direction-note_errors')).toHaveTextContent(/^—$/);
  });
});

describe('earlier crews\' lessons (D21)', () => {
  it('earlier_crews_listed_separately_and_labelled', () => {
    renderProgress();
    const section = screen.getByTestId('earlier-crews');
    expect(within(section).getByRole('heading', { name: "Earlier crews' lessons (records, not her memories)" })).toBeInTheDocument();
    // Each crew apart, labelled with the callsign of the recordings' group, or as not attributed.
    const earlier = within(screen.getByTestId('earlier-earlier:tl-earlier-0000'));
    expect(earlier.getByRole('heading', { name: 'Odo of an earlier crew', level: 4 })).toBeInTheDocument();
    expect(earlier.getByTestId(`progress-earlier-earlier:tl-earlier-0000-${KEY}`)).toBeInTheDocument();
    const unattributed = within(screen.getByTestId('earlier-not_attributed'));
    expect(unattributed.getByRole('heading', { name: 'not attributed', level: 4 })).toBeInTheDocument();
    // Their own direction words and recordings (playable and deletable alike), under them.
    expect(earlier.getByTestId('recording-rec-0000e-a')).toBeInTheDocument();
    expect(within(earlier.getByTestId('recording-rec-0000e-a')).getByRole('button', { name: "Play The Captain's violin, round 1" })).toBeInTheDocument();
    expect(earlier.getByRole('checkbox', { name: "Select Odo, playing a synthesizer voice, round 1, attempt" })).toBeInTheDocument();
    expect(unattributed.getByTestId('recording-rec-0000n-a')).toBeInTheDocument();
    expect(earlier.getAllByRole('button', { name: /^Delete selected \(0\)$/ })).toHaveLength(1);
    // This crew's own series is not among them.
    expect(within(section).queryByText(/Ezri of an earlier crew/)).toBeNull();
    expect(within(section).queryByTestId(`progress-current-${KEY}`)).toBeNull();
    expect(section.querySelectorAll('table')).toHaveLength(2);
  });

  it('earlier_crews_never_in_current_table', () => {
    // Even an earlier crew's series that was answered as if it were this crew's is kept out of the table.
    const misrouted = clone(lf.lessonsProgressAll.series[1]) as unknown as ProgressSeries;
    renderProgress({ current: [...currentEntries(), { phraseKey: 'old-etude', label: 'Old Etude', series: misrouted }] });
    const rows = within(currentTable()).getAllByRole('row').slice(1);
    expect(rows.map((row) => row.getAttribute('data-testid'))).toEqual(['progress-row-lesson-0001', 'progress-row-lesson-0003']);
    expect(within(currentTable()).queryByTestId('progress-row-lesson-0000e')).toBeNull();
    expect(within(currentTable()).queryByTestId('progress-row-lesson-0000n')).toBeNull();
    expect(screen.queryByTestId('progress-current-old-etude')).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Old Etude' })).toBeNull();
    // And the rows of the earlier crews are in the earlier section only.
    const section = within(screen.getByTestId('earlier-crews'));
    expect(section.getByTestId('progress-row-lesson-0000e')).toBeInTheDocument();
    expect(section.getByTestId('progress-row-lesson-0000n')).toBeInTheDocument();
    expect(section.queryByTestId('progress-row-lesson-0001')).toBeNull();
  });

  it('a_crew_with_recordings_and_no_series_is_still_listed', () => {
    renderProgress({ all: [] });
    const earlier = within(screen.getByTestId('earlier-earlier:tl-earlier-0000'));
    expect(earlier.getByRole('heading', { name: 'Odo of an earlier crew' })).toBeInTheDocument();
    expect(earlier.queryByRole('table')).toBeNull();
    expect(earlier.getByTestId('recording-rec-0000e-a')).toBeInTheDocument();
  });

  it('a_crew_with_no_callsign_in_the_records_is_labelled_without_one', () => {
    const groups = earlierGroups().map((group) => ({ ...group, callsign: '' }));
    renderProgress({ earlierGroups: groups });
    expect(screen.getByRole('heading', { name: 'an earlier crew', level: 4 })).toBeInTheDocument();
    expect(screen.queryByText(/of an earlier crew/)).toBeNull();
  });
});
