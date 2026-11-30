/* AD-1378 (#1935) HXI tests (UH2): the lesson fixtures, as parsed JSON, beside the UH1 route helper
 * (ad1378Routes.ts: `installRoutes`, `frame`, `installSnapshot`, `clone`, `fixtures` for the hearing ones).
 *
 * They copy the shapes the HXI renders from the S2 contract (prompts/ad-1378-s2-the-lesson-loop.md, revision
 * 2a; the HXI prompt's section 4b is the mirror). The server tests of S2 L5 check their real answers against
 * the same key sets (amendment S2-A10):
 *   lessons-status.json                 S2 section 10 `GET /status` (S2-A1): enabled, agents, timeline_id, lesson, floor, recordings_bytes
 *   lessons-status-open.json            the same with the open lesson's snapshot (S2-A2: the `lesson_changed` payload
 *                                       plus phrase_label, started_at, last_measured)
 *   lessons-start-200.json              section 10 `POST /{agent_id}/start`: the snapshot plus start_check {ok, findings} (S2-A3)
 *   lessons-start-200-amber.json        the same with ok false and a finding
 *   lessons-start-409-muted.json        section 10 409 `hearing_muted` with the D2 sentence as detail.message (S2-A6)
 *   lessons-list.json                   section 10 `GET ?agent_id=` (S2-A5): lessons[] with phrase_key, phrase_label, crew (D21)
 *   lessons-recordings.json             section 10 `GET /recordings` (S2-A4): lessons[] with recordings[] and their status (D9, D17)
 *   lessons-progress-current.json       section 6 / section 10 `GET /progress?timeline=current` (S2-A7): one series
 *   lessons-progress-all.json           the same with timeline=all: {phrase_key, series[]}, each series carrying its crew
 *   lessons-delete-200.json             section 10 `POST /recordings/delete` (S2-A8): results{id: outcome}
 *   lessons-delete-403.json             D9: 403 `lesson_delete_requires_crew_scope_token`
 *   event-lesson-changed.json           section 0 `lesson_changed` payload
 *   event-lesson-recordings-removed.json section 0 `lesson_recordings_removed` payload
 * The recordings' ids, the labels of the recordings and the caveats are fixture values: the caveat is "FIXTURE
 * caveat: rows as measured." so that a UI that hard-codes the contract's sentence fails a test (V15).
 */
import eventLessonChanged from '../fixtures/ad1378/event-lesson-changed.json';
import eventLessonRecordingsRemoved from '../fixtures/ad1378/event-lesson-recordings-removed.json';
import lessonsDelete200 from '../fixtures/ad1378/lessons-delete-200.json';
import lessonsDelete403 from '../fixtures/ad1378/lessons-delete-403.json';
import lessonsList from '../fixtures/ad1378/lessons-list.json';
import lessonsProgressAll from '../fixtures/ad1378/lessons-progress-all.json';
import lessonsProgressCurrent from '../fixtures/ad1378/lessons-progress-current.json';
import lessonsRecordings from '../fixtures/ad1378/lessons-recordings.json';
import lessonsStart200Amber from '../fixtures/ad1378/lessons-start-200-amber.json';
import lessonsStart200 from '../fixtures/ad1378/lessons-start-200.json';
import lessonsStart409Muted from '../fixtures/ad1378/lessons-start-409-muted.json';
import lessonsStatusOpen from '../fixtures/ad1378/lessons-status-open.json';
import lessonsStatus from '../fixtures/ad1378/lessons-status.json';

export const lessonFixtures = {
  lessonsStatus,
  lessonsStatusOpen,
  lessonsStart200,
  lessonsStart200Amber,
  lessonsStart409Muted,
  lessonsList,
  lessonsRecordings,
  lessonsProgressCurrent,
  lessonsProgressAll,
  lessonsDelete200,
  lessonsDelete403,
  eventLessonChanged,
  eventLessonRecordingsRemoved,
} as const;
