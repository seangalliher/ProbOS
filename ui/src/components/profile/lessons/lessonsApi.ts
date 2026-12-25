/* AD-1378 (#1935) S2-H: the lesson routes and the shapes the HXI checks.
 *
 * Every body is validated by the keys the HXI renders and their types; extra keys are ignored (forward
 * compatible). An answer that fails is "not understood": the caller keeps what it had. Every call goes
 * through crewScopeFetch (the page's crew-scope token as a bearer header). The routes are S2 section 10
 * (routers/lessons.py, prefix /api/lessons). */
import { crewScopeFetch, errorCode, errorMessage, jsonPost, readJson } from '../../../utils/crewScopeFetch';

export type Crew = 'current' | 'earlier' | 'not_attributed';
export type LessonAction = 'next-round' | 'skip-retention' | 'end';
export type ProgressTimeline = 'current' | 'all';
export type RecordingStatus = 'kept' | 'removed' | 'pending_unlink';

/** The start body's label limit (S2 section 10): the Captain's words, 1 to 60 characters after trimming. */
export const PHRASE_LABEL_MAX = 60;
/** One delete call takes at most this many recordings (S2 section 10, `[1-50]`). */
export const RECORDING_DELETE_MAX = 50;

export interface LessonAgent {
  agent_id: string;
  callsign: string;
  slot_id: string;
  hearing: 'on' | 'muted';
}

/** The figures of one measurement; only the two the Captain reads are typed, the rest ride along unread. */
export interface LessonStats {
  note_errors?: number | null;
  median_abs_onset_ms?: number | null;
  [key: string]: unknown;
}

export interface LessonMeasured {
  round: number;
  beat: string;
  stats: LessonStats;
}

/** The `lesson_changed` payload: what an event tells the HXI about a lesson. */
export interface LessonChanged {
  lesson_id: string;
  agent_id: string;
  thread_id: string | null;
  timeline_id: string | null;
  phrase_key: string;
  status: string;
  state: string;
  round: number;
  paused: string | null;
  records_audio: boolean;
  ended_by: string | null;
}

/** The snapshot (S2-A2): the payload plus the fields an event lacks. */
export interface LessonSnapshot extends LessonChanged {
  phrase_label: string;
  started_at: string;
  last_measured: LessonMeasured | null;
}

/** A lesson as the store holds it: an event may arrive before the read that brings the missing fields. */
export type LessonView = LessonChanged & Partial<Pick<LessonSnapshot, 'phrase_label' | 'started_at' | 'last_measured'>>;

export interface LessonStatus {
  enabled: boolean;
  agents: LessonAgent[];
  timeline_id: string | null;
  lesson: LessonSnapshot | null;
}

export interface StartCheck {
  ok: boolean;
  findings: string[];
}

export interface StartAnswer {
  snapshot: LessonSnapshot;
  /** Null when the answer carried no usable `start_check`: the lesson started all the same. */
  startCheck: StartCheck | null;
}

export interface LessonSummary {
  lesson_id: string;
  agent_id: string;
  phrase_key: string;
  phrase_label: string;
  started_at: string;
  ended_at: string | null;
  status: string;
  timeline_id: string | null;
  crew: Crew;
  rounds_completed: number;
}

export interface RecordingEntry {
  recording_id: string;
  label: string;
  kind: string;
  round: number | null;
  beat: string | null;
  seconds: number | null;
  bytes: number | null;
  created_at: string | null;
  status: RecordingStatus;
  removed_by_captain_at: string | null;
  removed_note: string | null;
}

export interface RecordingGroup {
  lesson_id: string;
  phrase_label: string;
  started_at: string;
  timeline_id: string | null;
  crew: Crew;
  callsign: string;
  recordings: RecordingEntry[];
}

export interface ProgressRow {
  lesson_id: string;
  date: string;
  first_attempt: LessonStats | null;
  retention: LessonStats | null;
  rounds_completed: number | null;
  clean_retries: number | null;
  stasis_before: boolean;
}

export interface ProgressSeries {
  timeline_id: string | null;
  crew: Crew;
  phrase_key: string;
  rows: ProgressRow[];
  /** `note_errors`, `median_abs_onset_ms`, `retention_note_errors`: the server's words, shown as given. */
  direction: Record<string, string>;
  caveat: string;
}

export interface DeleteAnswer {
  results: Record<string, string>;
}

export interface RecordingsRemoved {
  recording_ids: string[];
  removed_at: string;
  lesson_ids: string[];
}

export type ReadResult<T> =
  | { kind: 'ready'; value: T }
  | { kind: 'unavailable' }
  | { kind: 'error'; status: number | null };

export type PostResult<T> =
  | { kind: 'ok'; value: T }
  | { kind: 'refused'; status: number; code: string | null; message: string | null }
  | { kind: 'error'; status: number | null };

export type StartResult = PostResult<StartAnswer> | { kind: 'invalid_label' };

export type AudioResult =
  | { kind: 'audio'; blob: Blob }
  | { kind: 'removed' }
  | { kind: 'not_found' }
  | { kind: 'error' };

export const LESSON_STATUS_URL = '/api/lessons/status';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

const isString = (value: unknown): value is string => typeof value === 'string';
const isBoolean = (value: unknown): value is boolean => typeof value === 'boolean';
const isStringOrNull = (value: unknown): value is string | null => value === null || typeof value === 'string';
const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const isNumberOrNull = (value: unknown): value is number | null => value === null || isNumber(value);
const isStringArray = (value: unknown): value is string[] => Array.isArray(value) && value.every(isString);
const isAbsentOr = (check: (value: unknown) => boolean) => (value: unknown): boolean => value === undefined || check(value);

function isCrew(value: unknown): value is Crew {
  return value === 'current' || value === 'earlier' || value === 'not_attributed';
}

function isStats(value: unknown): value is LessonStats {
  return isRecord(value)
    && isAbsentOr(isNumberOrNull)(value.note_errors)
    && isAbsentOr(isNumberOrNull)(value.median_abs_onset_ms);
}

export function isLessonChanged(value: unknown): value is LessonChanged {
  return isRecord(value)
    && isString(value.lesson_id) && value.lesson_id.length > 0
    && isString(value.agent_id) && value.agent_id.length > 0
    && isStringOrNull(value.thread_id)
    && isStringOrNull(value.timeline_id)
    && isString(value.phrase_key)
    && isString(value.status)
    && isString(value.state)
    && isNumber(value.round)
    && isStringOrNull(value.paused)
    && isBoolean(value.records_audio)
    && isStringOrNull(value.ended_by);
}

function isMeasured(value: unknown): value is LessonMeasured {
  return isRecord(value) && isNumber(value.round) && isString(value.beat) && isStats(value.stats);
}

export function isLessonSnapshot(value: unknown): value is LessonSnapshot {
  if (!isLessonChanged(value)) return false;
  const extra = value as unknown as Record<string, unknown>;
  return isString(extra.phrase_label)
    && isString(extra.started_at)
    && (extra.last_measured === null || isMeasured(extra.last_measured));
}

function isLessonAgent(value: unknown): value is LessonAgent {
  return isRecord(value)
    && isString(value.agent_id) && value.agent_id.length > 0
    && isString(value.callsign)
    && isString(value.slot_id)
    && (value.hearing === 'on' || value.hearing === 'muted');
}

export function isLessonStatus(value: unknown): value is LessonStatus {
  return isRecord(value)
    && isBoolean(value.enabled)
    && Array.isArray(value.agents) && value.agents.every(isLessonAgent)
    && isStringOrNull(value.timeline_id)
    && (value.lesson === null || isLessonSnapshot(value.lesson));
}

function readStartCheck(value: unknown): StartCheck | null {
  return isRecord(value) && isBoolean(value.ok) && isStringArray(value.findings)
    ? { ok: value.ok, findings: value.findings }
    : null;
}

export function readStartAnswer(value: unknown): StartAnswer | null {
  if (!isLessonSnapshot(value)) return null;
  return { snapshot: value, startCheck: readStartCheck((value as unknown as Record<string, unknown>).start_check) };
}

function isLessonSummary(value: unknown): value is LessonSummary {
  return isRecord(value)
    && isString(value.lesson_id) && value.lesson_id.length > 0
    && isString(value.agent_id)
    && isString(value.phrase_key)
    && isString(value.phrase_label)
    && isString(value.started_at)
    && isStringOrNull(value.ended_at)
    && isString(value.status)
    && isStringOrNull(value.timeline_id)
    && isCrew(value.crew)
    && isNumber(value.rounds_completed);
}

export function isLessonList(value: unknown): value is { lessons: LessonSummary[] } {
  return isRecord(value) && Array.isArray(value.lessons) && value.lessons.every(isLessonSummary);
}

function isRecordingEntry(value: unknown): value is RecordingEntry {
  return isRecord(value)
    && isString(value.recording_id) && value.recording_id.length > 0
    && isString(value.label)
    && isString(value.kind)
    && isAbsentOr(isNumberOrNull)(value.round)
    && isAbsentOr(isStringOrNull)(value.beat)
    && isAbsentOr(isNumberOrNull)(value.seconds)
    && isAbsentOr(isNumberOrNull)(value.bytes)
    && (value.status === 'kept' || value.status === 'removed' || value.status === 'pending_unlink')
    && isAbsentOr(isStringOrNull)(value.removed_by_captain_at)
    && isAbsentOr(isStringOrNull)(value.removed_note);
}

function isRecordingGroup(value: unknown): value is RecordingGroup {
  return isRecord(value)
    && isString(value.lesson_id) && value.lesson_id.length > 0
    && isString(value.phrase_label)
    && isString(value.started_at)
    && isStringOrNull(value.timeline_id)
    && isCrew(value.crew)
    && isString(value.callsign)
    && Array.isArray(value.recordings) && value.recordings.every(isRecordingEntry);
}

export function isRecordingList(value: unknown): value is { lessons: RecordingGroup[] } {
  return isRecord(value) && Array.isArray(value.lessons) && value.lessons.every(isRecordingGroup);
}

function isProgressRow(value: unknown): value is ProgressRow {
  return isRecord(value)
    && isString(value.lesson_id)
    && isString(value.date)
    && (value.first_attempt === null || isStats(value.first_attempt))
    && (value.retention === null || isStats(value.retention))
    && isAbsentOr(isNumberOrNull)(value.rounds_completed)
    && isAbsentOr(isNumberOrNull)(value.clean_retries)
    && isBoolean(value.stasis_before);
}

export function isProgressSeries(value: unknown): value is ProgressSeries {
  return isRecord(value)
    && isStringOrNull(value.timeline_id)
    && isCrew(value.crew)
    && isString(value.phrase_key)
    && Array.isArray(value.rows) && value.rows.every(isProgressRow)
    && isRecord(value.direction) && Object.values(value.direction).every(isString)
    && isString(value.caveat);
}

export function isProgressAll(value: unknown): value is { phrase_key: string; series: ProgressSeries[] } {
  return isRecord(value) && isString(value.phrase_key)
    && Array.isArray(value.series) && value.series.every(isProgressSeries);
}

export function isDeleteAnswer(value: unknown): value is DeleteAnswer {
  return isRecord(value) && isRecord(value.results) && Object.values(value.results).every(isString);
}

export function isRecordingsRemoved(value: unknown): value is RecordingsRemoved {
  return isRecord(value)
    && isStringArray(value.recording_ids)
    && isString(value.removed_at)
    && isStringArray(value.lesson_ids);
}

/** The label the start route takes: trimmed, 1 to 60 characters; null when it is neither. */
export function normalizePhraseLabel(raw: string): string | null {
  const label = raw.trim();
  return label.length >= 1 && label.length <= PHRASE_LABEL_MAX ? label : null;
}

/** GET a route and accept its body with `accept` (null refuses it). 404 (no S2 on this vessel) and a 503
 *  `lessons_unavailable` (lessons are off) are `unavailable`; a network failure, another status or a body
 *  that fails `accept` is an `error`. */
async function readRoute<T>(url: string, accept: (body: unknown) => T | null, signal?: AbortSignal): Promise<ReadResult<T>> {
  try {
    const response = await crewScopeFetch(url, { method: 'GET', signal });
    if (response.status === 404) return { kind: 'unavailable' };
    const body = await readJson(response);
    if (response.status === 503) {
      return errorCode(body) === 'lessons_unavailable' ? { kind: 'unavailable' } : { kind: 'error', status: 503 };
    }
    if (response.status === 200) {
      const value = accept(body);
      if (value !== null) return { kind: 'ready', value };
    }
    return { kind: 'error', status: response.status };
  } catch {
    return { kind: 'error', status: null };
  }
}

/** POST (JSON when there is a body). An `error` with status 200 is an answer that was not understood; with
 *  null, no answer at all. */
async function postRoute<T>(url: string, body: unknown, accept: (body: unknown) => T | null): Promise<PostResult<T>> {
  try {
    const response = body === undefined ? await crewScopeFetch(url, { method: 'POST' }) : await jsonPost(url, body);
    const parsed = await readJson(response);
    if (response.ok) {
      const value = accept(parsed);
      return value === null ? { kind: 'error', status: response.status } : { kind: 'ok', value };
    }
    return { kind: 'refused', status: response.status, code: errorCode(parsed), message: errorMessage(parsed) };
  } catch {
    return { kind: 'error', status: null };
  }
}

/** BF-1098 (#1990 UH-F20): an action's answer is understood only when it is a snapshot of the lesson acted on. */
const acceptSnapshotOf = (lessonId: string) => (body: unknown): LessonSnapshot | null =>
  (isLessonSnapshot(body) && body.lesson_id === lessonId ? body : null);
/** BF-1134 (#1990 UH-F22): a start answer is understood only when its snapshot names the agent the lesson was started for. */
const acceptStartFor = (agentId: string) => (body: unknown): StartAnswer | null => {
  const answer = readStartAnswer(body);
  return answer !== null && answer.snapshot.agent_id === agentId ? answer : null;
};
const q = (value: string): string => encodeURIComponent(value);

export function fetchLessonStatus(signal?: AbortSignal): Promise<ReadResult<LessonStatus>> {
  return readRoute(LESSON_STATUS_URL, (body) => (isLessonStatus(body) ? body : null), signal);
}

/** POST /api/lessons/{agent_id}/start. The body is exactly the three keys the route takes
 *  (`extra="forbid"`); the label is checked first and nothing is posted when it is refused. An answer whose snapshot
 *  names another agent is not understood. */
export function startLesson(
  agentId: string,
  body: { thread_id: string; phrase_label: string; retention_check: boolean },
): Promise<StartResult> {
  const label = normalizePhraseLabel(body.phrase_label);
  if (label === null) return Promise.resolve({ kind: 'invalid_label' });
  return postRoute(
    `/api/lessons/${q(agentId)}/start`,
    { thread_id: body.thread_id, phrase_label: label, retention_check: body.retention_check },
    acceptStartFor(agentId),
  );
}

/** POST /api/lessons/{lesson_id}/(next-round|skip-retention|end), no body; answers the new snapshot. An answer whose
 *  snapshot names another lesson is not understood. */
export function lessonAction(lessonId: string, action: LessonAction): Promise<PostResult<LessonSnapshot>> {
  return postRoute(`/api/lessons/${q(lessonId)}/${action}`, undefined, acceptSnapshotOf(lessonId));
}

export function fetchLessons(agentId: string, signal?: AbortSignal): Promise<ReadResult<LessonSummary[]>> {
  return readRoute(
    `/api/lessons?agent_id=${q(agentId)}&limit=100`,
    (body) => (isLessonList(body) ? body.lessons : null),
    signal,
  );
}

export function fetchRecordings(agentId: string, signal?: AbortSignal): Promise<ReadResult<RecordingGroup[]>> {
  return readRoute(
    `/api/lessons/recordings?agent_id=${q(agentId)}`,
    (body) => (isRecordingList(body) ? body.lessons : null),
    signal,
  );
}

/** One series per answer: `current` answers this crew's series, `all` one series per timeline (S2-A7). */
export function fetchProgress(
  agentId: string,
  phraseKey: string,
  timeline: ProgressTimeline,
  signal?: AbortSignal,
): Promise<ReadResult<ProgressSeries[]>> {
  const url = `/api/lessons/progress?agent_id=${q(agentId)}&phrase_key=${q(phraseKey)}&timeline=${timeline}`;
  return readRoute(
    url,
    timeline === 'current'
      ? (body) => (isProgressSeries(body) ? [body] : null)
      : (body) => (isProgressAll(body) ? body.series : null),
    signal,
  );
}

/** GET /api/lessons/recordings/{id}/audio with the bearer header: an `<audio src>` cannot send one. */
export async function fetchRecordingAudio(recordingId: string, signal?: AbortSignal): Promise<AudioResult> {
  try {
    const response = await crewScopeFetch(`/api/lessons/recordings/${q(recordingId)}/audio`, { method: 'GET', signal });
    if (response.status === 410) return { kind: 'removed' };
    if (response.status === 404) return { kind: 'not_found' };
    if (response.status !== 200) return { kind: 'error' };
    return { kind: 'audio', blob: await response.blob() };
  } catch {
    return { kind: 'error' };
  }
}

/** POST /api/lessons/recordings/delete. Only the Captain's confirmation reaches this call, and the body
 *  is exactly the two keys the route takes. */
export function deleteRecordings(ids: string[]): Promise<PostResult<DeleteAnswer>> {
  return postRoute(
    '/api/lessons/recordings/delete',
    { recording_ids: ids, confirmed: true },
    (body) => (isDeleteAnswer(body) ? body : null),
  );
}
