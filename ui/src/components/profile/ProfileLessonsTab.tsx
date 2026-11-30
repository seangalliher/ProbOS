/* AD-1378 (#1935) S2-H: the Lessons tab of a crew member's profile.
 *
 * Top to bottom: the paused banner (while the open lesson's agent is muted), the start check, the open
 * lesson or the start form, the recordings, the progress. The lesson status lives in `useLessonsStore`
 * (the panel loads it); the Captain's records (the lessons list, the recordings, the progress tables) are
 * read here, on mount and again whenever the stream restarts or repairs, a recording is removed, or the
 * open lesson opens or closes. Nothing here changes anyone's hearing: the mute state is the server's, and
 * the only control over it is the Captain's own Mute button. */
import { useCallback, useEffect, useMemo, useState } from 'react';

import { useHearingStore } from '../../store/useHearingStore';
import { useLessonsStore } from '../../store/useLessonsStore';
import { useStore } from '../../store/useStore';
import { LessonLive, LessonPausedBanner } from './lessons/LessonLive';
import { LessonProgress, type PhraseSeries } from './lessons/LessonProgress';
import { LessonRecordings, useRecordingPlayer } from './lessons/LessonRecordings';
import { LessonStart, type LessonStartCheck } from './lessons/LessonStart';
import {
  fetchLessons,
  fetchProgress,
  fetchRecordings,
  type LessonSummary,
  type ProgressTimeline,
  type ReadResult,
  type RecordingGroup,
} from './lessons/lessonsApi';
import { ALERT_BORDER, GREEN, alertStyle, noteStyle } from './lessons/lessonStyle';

const RECENT_LABELS_MAX = 8;

interface Phrase {
  key: string;
  label: string;
}

/** Distinct phrases of the lessons that pass `include`, newest first (the label is the newest lesson's). */
function phrasesOf(lessons: LessonSummary[], include: (lesson: LessonSummary) => boolean): Phrase[] {
  const seen = new Set<string>();
  const phrases: Phrase[] = [];
  const newestFirst = lessons.filter(include).sort((a, b) => b.started_at.localeCompare(a.started_at));
  for (const lesson of newestFirst) {
    if (seen.has(lesson.phrase_key)) continue;
    seen.add(lesson.phrase_key);
    phrases.push({ key: lesson.phrase_key, label: lesson.phrase_label });
  }
  return phrases;
}

/** Recent labels (decision 3): distinct labels of this crew's lessons only, newest first, at most 8. */
function recentLabelsOf(lessons: LessonSummary[]): string[] {
  const labels = new Set<string>();
  const newestFirst = lessons.filter((lesson) => lesson.crew === 'current').sort((a, b) => b.started_at.localeCompare(a.started_at));
  for (const lesson of newestFirst) {
    if (lesson.phrase_label !== '') labels.add(lesson.phrase_label);
  }
  return [...labels].slice(0, RECENT_LABELS_MAX);
}

interface TabData {
  lessons: LessonSummary[] | null;
  groups: RecordingGroup[] | null;
  current: PhraseSeries[];
  all: PhraseSeries[];
  /** A read failed: what is shown is the last it answered. */
  problem: boolean;
  /** The vessel's timeline when these were read: data of another timeline is never kept as this one's. */
  timelineId: string | null;
}

function emptyFor(timelineId: string | null): TabData {
  return { lessons: null, groups: null, current: [], all: [], problem: false, timelineId };
}

async function progressFor(agentId: string, phrases: Phrase[], timeline: ProgressTimeline, signal: AbortSignal) {
  return Promise.all(phrases.map(async (phrase) => ({ phrase, result: await fetchProgress(agentId, phrase.key, timeline, signal) })));
}

async function readAll(agentId: string, signal: AbortSignal) {
  const [lessons, groups] = await Promise.all([fetchLessons(agentId, signal), fetchRecordings(agentId, signal)]);
  if (lessons.kind !== 'ready') return { lessons, groups, current: null, all: null };
  const [current, all] = await Promise.all([
    progressFor(agentId, phrasesOf(lessons.value, (lesson) => lesson.crew === 'current'), 'current', signal),
    progressFor(agentId, phrasesOf(lessons.value, (lesson) => lesson.crew !== 'current'), 'all', signal),
  ]);
  return { lessons, groups, current, all };
}

type Read = Awaited<ReturnType<typeof readAll>>;
type ProgressRead = NonNullable<Read['current']>;

function entriesOf(reads: ProgressRead): PhraseSeries[] | null {
  const entries: PhraseSeries[] = [];
  for (const { phrase, result } of reads) {
    if (result.kind === 'error') return null;
    if (result.kind === 'ready') {
      for (const series of result.value) entries.push({ phraseKey: phrase.key, label: phrase.label, series });
    }
  }
  return entries;
}

/** What the reads add up to. A part whose read failed keeps what it had, and the tab says so; what it had is
 *  kept only when it was read under the same timeline. */
function merge(earlier: TabData, read: Read, timelineId: string | null): TabData {
  const previous = earlier.timelineId === timelineId ? earlier : emptyFor(timelineId);
  const keep = <T,>(result: ReadResult<T[]>, before: T[] | null): T[] | null => (
    result.kind === 'ready' ? result.value : result.kind === 'unavailable' ? [] : before
  );
  const cleared = read.lessons.kind === 'unavailable';
  const current = cleared ? [] : read.current === null ? null : entriesOf(read.current);
  const all = cleared ? [] : read.all === null ? null : entriesOf(read.all);
  return {
    lessons: keep(read.lessons, previous.lessons),
    groups: keep(read.groups, previous.groups),
    current: current ?? previous.current,
    all: all ?? previous.all,
    problem: read.lessons.kind === 'error' || read.groups.kind === 'error' || (read.lessons.kind === 'ready' && (current === null || all === null)),
    timelineId,
  };
}

export interface ProfileLessonsTabProps {
  agentId: string;
  /** The profile chat's thread: the lesson runs in that conversation. */
  threadId: string | null;
  callsign: string;
}

export function ProfileLessonsTab({ agentId, threadId, callsign }: ProfileLessonsTabProps) {
  const connected = useStore((s) => s.connected);
  const liveGeneration = useStore((s) => s.liveGeneration);
  const liveRepairEpoch = useStore((s) => s.liveRepairEpoch);
  const lesson = useLessonsStore((s) => s.lesson);
  const agents = useLessonsStore((s) => s.agents);
  const recordingsEpoch = useLessonsStore((s) => s.recordingsEpoch);
  const timelineId = useLessonsStore((s) => s.timelineId);
  const stale = useLessonsStore((s) => s.stale);
  const notUnderstood = useLessonsStore((s) => s.notUnderstood);
  const hearing = useHearingStore((s) => (s.status === 'ready' ? s.agents[agentId] : undefined));
  const [stored, setData] = useState<TabData>(() => emptyFor(timelineId));
  const [startCheck, setStartCheck] = useState<LessonStartCheck | null>(null);
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((value) => value + 1), []);
  const player = useRecordingPlayer(agentId, reload);
  // What was read under another timeline is dropped the moment the timeline changes, not when a read returns.
  const data = useMemo(() => (stored.timelineId === timelineId ? stored : emptyFor(timelineId)), [stored, timelineId]);

  const listed = agents.find((agent) => agent.agent_id === agentId);
  const name = callsign || listed?.callsign || agentId;
  const own = lesson !== null && lesson.agent_id === agentId ? lesson : null;
  const ownOpen = own !== null && own.status !== 'closed' && own.state !== 'closed';
  const openWith = lesson !== null && lesson.agent_id !== agentId && lesson.status !== 'closed'
    ? (agents.find((agent) => agent.agent_id === lesson.agent_id)?.callsign || lesson.agent_id)
    : null;
  // The prompt's 7c chain, each link deciding on its own: the hearing store when it has her and something has
  // reported her mute state (it follows hearing_mute_changed live, so it wins); else the status's entry for her
  // (an entry that says `on` beats a lesson's `paused`); else, only while her lesson is open, that lesson's `paused`.
  const muted = hearing !== undefined && hearing.muteKnown
    ? hearing.muted
    : listed !== undefined
      ? listed.hearing === 'muted'
      : own !== null && ownOpen && own.paused === 'hearing_muted';
  const listening = useHearingStore((s) => s.agents[agentId]?.listening === true);
  const lessonStatus = lesson?.status;

  useEffect(() => {
    const controller = new AbortController();
    void readAll(agentId, controller.signal).then((read) => {
      if (!controller.signal.aborted) setData((previous) => merge(previous, read, timelineId));
    });
    return () => controller.abort();
  }, [agentId, connected, liveGeneration, liveRepairEpoch, recordingsEpoch, lessonStatus, timelineId, tick]);

  useEffect(() => {
    if (!ownOpen) setStartCheck(null);
  }, [ownOpen]);

  const recentLabels = useMemo(() => recentLabelsOf(data.lessons ?? []), [data.lessons]);
  const groups = data.groups ?? [];
  const currentGroups = useMemo(() => groups.filter((group) => group.crew === 'current'), [groups]);
  const earlierGroups = useMemo(() => groups.filter((group) => group.crew !== 'current'), [groups]);
  // This crew's table holds this crew's series of this timeline only.
  const currentSeries = useMemo(
    () => data.current.filter((entry) => entry.series.crew === 'current'
      && (timelineId === null || entry.series.timeline_id === null || entry.series.timeline_id === timelineId)),
    [data.current, timelineId],
  );
  const check = ownOpen && own !== null && startCheck !== null && startCheck.lessonId === own.lesson_id ? startCheck.check : null;

  return (
    <div data-testid="lessons-tab" style={{ height: '100%', overflowY: 'auto' }}>
      {own !== null && ownOpen && muted && <LessonPausedBanner agentId={agentId} callsign={name} />}
      {(notUnderstood || stale || data.problem) && (
        <div role="status" aria-live="polite" data-testid="lessons-problem" style={noteStyle}>
          {notUnderstood ? "The vessel's answer was not understood." : 'Could not read the latest lesson state from the vessel. What is shown is the last it reported.'}
        </div>
      )}
      {check !== null && (
        check.ok && check.findings.length === 0 ? (
          <div role="status" data-testid="start-check" data-ok="true" style={{ ...noteStyle, borderColor: GREEN }}>
            Start check: no findings.
          </div>
        ) : (
          <div role="status" data-testid="start-check" data-ok="false" style={{ ...alertStyle, borderColor: ALERT_BORDER }}>
            <div>Start check:</div>
            <ul style={{ margin: 0, paddingLeft: 16 }}>
              {check.findings.map((finding) => <li key={finding}>{finding}</li>)}
            </ul>
          </div>
        )
      )}
      {own !== null && <LessonLive lesson={own} callsign={name} listening={listening} />}
      {!ownOpen && (
        <LessonStart
          agentId={agentId}
          callsign={name}
          threadId={threadId}
          muted={muted}
          openWith={openWith}
          recentLabels={recentLabels}
          onStartCheck={setStartCheck}
        />
      )}
      <LessonRecordings groups={currentGroups} onChanged={reload} player={player} />
      <LessonProgress
        current={currentSeries}
        all={data.all}
        earlierGroups={earlierGroups}
        onChanged={reload}
        player={player}
      />
    </div>
  );
}
