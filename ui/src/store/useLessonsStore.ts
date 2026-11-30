/* AD-1378 (#1935) S2-H: the lesson status, in a domain store of its own (the useHearingStore shape:
 * useStore delegates one case per event to `applyLessonEvent`, and this module never imports useStore).
 *
 * It holds what GET /api/lessons/status says (whether lessons are enabled, which crew members they
 * cover, the open lesson) and follows the two lesson events. A read that an event overtook is discarded
 * through `liveReadFence` on the key 'lesson' (issue #1375) and the read runs once more. The Captain's
 * records (lessons list, recordings, progress) are read by the tab itself; this store only tells it when
 * to read them again (`recordingsEpoch`, the open lesson's status). */
import { create } from 'zustand';

import {
  fetchLessonStatus,
  isLessonChanged,
  isRecordingsRemoved,
  type LessonAgent,
  type LessonSnapshot,
  type LessonStatus,
  type LessonView,
  type ReadResult,
} from '../components/profile/lessons/lessonsApi';
import { liveReadFence } from './liveReadFence';

export type LessonsStatusKind = 'unknown' | 'ready' | 'unavailable' | 'error';

export const LESSON_FENCE_KEY = 'lesson';

/** A read that has not answered by now counts as an error, so one hung read cannot block every later one. */
export const LESSON_READ_TIMEOUT_MS = 10_000;

interface LessonsData {
  status: LessonsStatusKind;
  /** The last read failed: what is shown is the last state the vessel reported. */
  stale: boolean;
  /** The last read answered 200 with a body that failed validation. */
  notUnderstood: boolean;
  enabled: boolean;
  agents: LessonAgent[];
  timelineId: string | null;
  /** The open lesson, or the one that just closed (kept shown as closed until another opens). */
  lesson: LessonView | null;
  /** Bumped by `lesson_recordings_removed`: the tab reads the recordings again. */
  recordingsEpoch: number;
}

export interface LessonsStoreState extends LessonsData {
  /** One read in flight at a time; a call during a read runs it once more after. Never rejects. */
  load: (signal?: AbortSignal) => Promise<void>;
  /** Stamps a Start or an action as issued now: its answer goes to `applySnapshot` with this stamp. */
  stampAction: () => number;
  /** Takes the snapshot a start or an action answered with, unless an event or a newer answer arrived after
   *  `issuedAt`: that one is newer than the answer, which describes the vessel as it was when it answered. A
   *  refused answer changes nothing and the status is read again. */
  applySnapshot: (snapshot: LessonSnapshot, issuedAt: number) => void;
}

function initialData(): LessonsData {
  return {
    status: 'unknown',
    stale: false,
    notUnderstood: false,
    enabled: false,
    agents: [],
    timelineId: null,
    lesson: null,
    recordingsEpoch: 0,
  };
}

let inflight: Promise<void> | null = null;
let rereadRequested = false;
let storeEpoch = 0;

async function readWithTimeout(external: AbortSignal | undefined): Promise<ReadResult<LessonStatus>> {
  const controller = new AbortController();
  const abort = (): void => controller.abort();
  if (external?.aborted) abort();
  else external?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, LESSON_READ_TIMEOUT_MS);
  try {
    return await fetchLessonStatus(controller.signal);
  } finally {
    clearTimeout(timer);
    external?.removeEventListener('abort', abort);
  }
}

/** A lesson that has closed stays shown as closed until the vessel reports another one. */
function keptLesson(current: LessonView | null, read: LessonSnapshot | null): LessonView | null {
  if (read !== null) return read;
  return current !== null && current.status === 'closed' ? current : null;
}

/** The timeline an accepted lesson puts the cache under: an open lesson that names one is the vessel's word on
 *  the current timeline; a closed one is history and never rewinds it. The next accepted read is the authority. */
function timelineAfter(current: string | null, lesson: { status: string; timeline_id: string | null }): string | null {
  return lesson.status !== 'closed' && lesson.timeline_id !== null ? lesson.timeline_id : current;
}

/** Applies a read, all of it or none of it: a read an event or an answer overtook (the fence refuses it) is no
 *  news about anything the vessel reported since, so it changes nothing and the read runs again. Returns whether
 *  that happened. */
function applyRead(result: ReadResult<LessonStatus>, issuedAt: number): boolean {
  if (result.kind === 'error') {
    // A failed read is no news: a state the vessel already reported stays, marked as not current.
    const known = useLessonsStore.getState().status;
    useLessonsStore.setState({
      status: known === 'ready' || known === 'unavailable' ? known : 'error',
      stale: true,
      notUnderstood: result.status === 200,
    });
    return false;
  }
  if (!liveReadFence.accepts(LESSON_FENCE_KEY, issuedAt)) return true;
  liveReadFence.markApplied(LESSON_FENCE_KEY, issuedAt);
  if (result.kind === 'unavailable') {
    useLessonsStore.setState({
      status: 'unavailable', stale: false, notUnderstood: false, enabled: false, agents: [], timelineId: null, lesson: null,
    });
    return false;
  }
  const status = result.value;
  useLessonsStore.setState((state) => ({
    status: 'ready',
    stale: false,
    notUnderstood: false,
    enabled: status.enabled,
    agents: status.agents,
    timelineId: status.timeline_id,
    lesson: keptLesson(state.lesson, status.lesson),
  }));
  return false;
}

async function readOnce(external: AbortSignal | undefined, epoch: number): Promise<void> {
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const issuedAt = liveReadFence.begin();
    const result = await readWithTimeout(external);
    if (epoch !== storeEpoch) return;
    if (!applyRead(result, issuedAt)) return;
  }
}

function runLoad(signal?: AbortSignal): Promise<void> {
  if (inflight !== null) {
    rereadRequested = true;
    return inflight;
  }
  const epoch = storeEpoch;
  const run = (async (): Promise<void> => {
    try {
      do {
        rereadRequested = false;
        await readOnce(signal, epoch);
      } while (rereadRequested && epoch === storeEpoch);
    } finally {
      if (epoch === storeEpoch) inflight = null;
    }
  })();
  inflight = run;
  return run;
}

export const useLessonsStore = create<LessonsStoreState>((set) => ({
  ...initialData(),
  load: (signal) => runLoad(signal),
  stampAction: () => liveReadFence.begin(),
  applySnapshot: (snapshot, issuedAt) => {
    if (!liveReadFence.accepts(LESSON_FENCE_KEY, issuedAt)) {
      void runLoad();
      return;
    }
    // The answer is newer than any read already on its way.
    liveReadFence.observe(LESSON_FENCE_KEY);
    set((state) => ({ lesson: snapshot, timelineId: timelineAfter(state.timelineId, snapshot) }));
  },
}));

/** `useStore.handleEvent` delegates `lesson_changed` and `lesson_recordings_removed` here. An invalid
 *  payload is ignored and the read reconciles it (a discontinuity, not a crash). */
export function applyLessonEvent(type: string, data: Record<string, unknown>): void {
  const reload = (): void => { void useLessonsStore.getState().load(); };
  if (type === 'lesson_changed') {
    if (!isLessonChanged(data)) {
      reload();
      return;
    }
    liveReadFence.observe(LESSON_FENCE_KEY);
    const fields = {
      lesson_id: data.lesson_id,
      agent_id: data.agent_id,
      thread_id: data.thread_id,
      timeline_id: data.timeline_id,
      phrase_key: data.phrase_key,
      status: data.status,
      state: data.state,
      round: data.round,
      paused: data.paused,
      records_audio: data.records_audio,
      ended_by: data.ended_by,
    };
    useLessonsStore.setState((state) => ({
      // The same lesson keeps the fields the event lacks; a new lesson id replaces it whole.
      lesson: state.lesson !== null && state.lesson.lesson_id === data.lesson_id ? { ...state.lesson, ...fields } : fields,
      timelineId: timelineAfter(state.timelineId, fields),
    }));
    // The payload has no `phrase_label`, `started_at` or `last_measured`: the read brings them.
    reload();
    return;
  }
  if (type === 'lesson_recordings_removed') {
    if (!isRecordingsRemoved(data)) {
      reload();
      return;
    }
    useLessonsStore.setState((state) => ({ recordingsEpoch: state.recordingsEpoch + 1 }));
  }
}

export function resetLessonsStoreForTests(): void {
  storeEpoch += 1;
  inflight = null;
  rereadRequested = false;
  useLessonsStore.setState(initialData());
}
