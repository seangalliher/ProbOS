/* AD-1378 (#1935) S2-H: progress, as the vessel's records hold it.
 *
 * This crew's lessons are a table per phrase. The direction words ("fell", "rose", "unchanged",
 * "insufficient") are the server's, printed as given and ALL IN ONE NEUTRAL COLOUR: no colour, icon or word
 * here praises a direction. The caveat is the server's own sentence, verbatim. Earlier crews' lessons (D21)
 * are records, not her memories: they are listed apart, each crew labelled and each with its own table, and
 * they never enter this crew's table. */
import { useId, useMemo } from 'react';

import { figure, localDate } from './lessonFormat';
import { LessonRecordings, type RecordingPlayer } from './LessonRecordings';
import type { Crew, ProgressSeries, RecordingGroup } from './lessonsApi';
import { cellStyle, dimStyle, headingStyle, sectionStyle, subheadingStyle, tableStyle, TEXT } from './lessonStyle';

export interface PhraseSeries {
  phraseKey: string;
  label: string;
  series: ProgressSeries;
}

export const EARLIER_CREWS_HEADING = "Earlier crews' lessons (records, not her memories)";
const STASIS_MARK = 'After a stasis: figures not adjusted';

const DIRECTIONS = [
  ['note_errors', 'Note errors'],
  ['median_abs_onset_ms', 'Median onset error'],
  ['retention_note_errors', 'Retention note errors'],
] as const;

function SeriesView({ series, testId }: { series: ProgressSeries; testId: string }) {
  return (
    <div data-testid={testId}>
      <table style={tableStyle}>
        <thead>
          <tr>
            <th style={cellStyle}>Date</th>
            <th style={cellStyle}>First-attempt note errors</th>
            <th style={cellStyle}>First-attempt median onset (ms)</th>
            <th style={cellStyle}>Retention note errors</th>
            <th style={cellStyle}>Rounds</th>
            <th style={cellStyle}>Clean retries</th>
          </tr>
        </thead>
        <tbody>
          {series.rows.map((row) => (
            <tr key={row.lesson_id} data-testid={`progress-row-${row.lesson_id}`}>
              <td style={cellStyle}>
                {localDate(row.date)}
                {row.stasis_before && <div data-testid={`stasis-${row.lesson_id}`} style={dimStyle}>{STASIS_MARK}</div>}
              </td>
              <td style={cellStyle}>{figure(row.first_attempt?.note_errors)}</td>
              <td style={cellStyle}>{figure(row.first_attempt?.median_abs_onset_ms)}</td>
              <td style={cellStyle}>{figure(row.retention?.note_errors)}</td>
              <td style={cellStyle}>{figure(row.rounds_completed)}</td>
              <td style={cellStyle}>{figure(row.clean_retries)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul style={{ listStyle: 'none', margin: '6px 0 0', padding: 0 }}>
        {DIRECTIONS.map(([key, label]) => (
          <li key={key}>
            {label}: <span data-testid={`direction-${key}`} style={{ color: TEXT }}>{series.direction[key] ?? '—'}</span>
          </li>
        ))}
      </ul>
      <p data-testid="progress-caveat" style={{ margin: '6px 0 0', color: TEXT }}>{series.caveat}</p>
    </div>
  );
}

interface Bucket {
  key: string;
  crew: Crew;
  series: PhraseSeries[];
  groups: RecordingGroup[];
}

function bucketKey(crew: Crew, timelineId: string | null): string {
  return crew === 'not_attributed' ? 'not_attributed' : `${crew}:${timelineId ?? ''}`;
}

/** One bucket per earlier crew (per timeline), and one for what is not attributed: its series, then its recordings. */
function earlierBuckets(all: PhraseSeries[], groups: RecordingGroup[]): Bucket[] {
  const buckets = new Map<string, Bucket>();
  const bucketFor = (crew: Crew, timelineId: string | null): Bucket => {
    const key = bucketKey(crew, timelineId);
    let bucket = buckets.get(key);
    if (bucket === undefined) {
      bucket = { key, crew, series: [], groups: [] };
      buckets.set(key, bucket);
    }
    return bucket;
  };
  for (const entry of all) {
    if (entry.series.crew !== 'current') bucketFor(entry.series.crew, entry.series.timeline_id).series.push(entry);
  }
  for (const group of groups) {
    if (group.crew !== 'current') bucketFor(group.crew, group.timeline_id).groups.push(group);
  }
  return [...buckets.values()];
}

export function crewLabel(bucket: Pick<Bucket, 'crew' | 'groups'>): string {
  if (bucket.crew === 'not_attributed') return 'not attributed';
  const callsign = bucket.groups.map((group) => group.callsign).find((name) => name !== '');
  return callsign === undefined ? 'an earlier crew' : `${callsign} of an earlier crew`;
}

export interface LessonProgressProps {
  /** Per phrase, the answer to timeline=current: this crew's series. */
  current: PhraseSeries[];
  /** Per phrase, every series of timeline=all; only the ones that are not this crew's are shown, apart. */
  all: PhraseSeries[];
  /** Recording groups of crews other than this one: shown under their crew. */
  earlierGroups: RecordingGroup[];
  onChanged: () => void;
  /** The tab's one player, shared with its other lists of recordings. */
  player: RecordingPlayer;
}

export function LessonProgress({ current, all, earlierGroups, onChanged, player }: LessonProgressProps) {
  const headingId = useId();
  const earlierId = useId();
  const tables = current.filter((entry) => entry.series.crew === 'current');
  const buckets = useMemo(() => earlierBuckets(all, earlierGroups), [all, earlierGroups]);
  return (
    <section aria-labelledby={headingId} data-testid="lesson-progress" style={sectionStyle}>
      <h3 id={headingId} style={headingStyle}>Progress</h3>
      {tables.length === 0 && <p style={dimStyle}>No progress to show yet.</p>}
      {tables.map((entry) => (
        <div key={entry.phraseKey}>
          <h4 style={subheadingStyle}>{entry.label}</h4>
          <SeriesView series={entry.series} testId={`progress-current-${entry.phraseKey}`} />
        </div>
      ))}
      {buckets.length > 0 && (
        <section aria-labelledby={earlierId} data-testid="earlier-crews">
          <h3 id={earlierId} style={{ ...headingStyle, marginTop: 14 }}>{EARLIER_CREWS_HEADING}</h3>
          {buckets.map((bucket) => (
            <div key={bucket.key} data-testid={`earlier-${bucket.key}`}>
              <h4 style={subheadingStyle}>{crewLabel(bucket)}</h4>
              {bucket.series.map((entry) => (
                <div key={`${entry.phraseKey}:${entry.series.timeline_id ?? ''}`}>
                  <h5 style={{ ...subheadingStyle, fontWeight: 400 }}>{entry.label}</h5>
                  <SeriesView series={entry.series} testId={`progress-earlier-${bucket.key}-${entry.phraseKey}`} />
                </div>
              ))}
              <LessonRecordings
                groups={bucket.groups}
                onChanged={onChanged}
                player={player}
                owner={`earlier:${bucket.key}`}
                heading={null}
                emptyText={null}
              />
            </div>
          ))}
        </section>
      )}
    </section>
  );
}
