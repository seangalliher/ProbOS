/* AD-1378 (#1935) S2-H: the open lesson, and the banner that says it is paused.
 *
 * Honest framing (the Captain's rule): the heading says "playing a synthesizer voice", never "the violin";
 * the figures are printed as the vessel gave them, never rounded up or described; "Listening and recording"
 * shows only while the hearing store says her input is open, and "Paused" only while her hearing is muted.
 * The buttons stay usable while paused (D20): they change the lesson's record, not her hearing. */
import { useId, useState } from 'react';

import { HearingMuteButton } from '../../perception/HearingMuteButton';
import { useLessonsStore } from '../../../store/useLessonsStore';
import { figure, localDate } from './lessonFormat';
import { lessonAction, type LessonAction, type LessonMeasured, type LessonView, type PostResult, type LessonSnapshot } from './lessonsApi';
import { alertStyle, buttonStyle, disabledButtonStyle, dimStyle, headingStyle, noteStyle, rowStyle, sectionStyle } from './lessonStyle';

/** What happens next, per state (the pinned map; `c` is the callsign). */
const NEXT: Record<string, (c: string) => string> = {
  retention_check: (c) => `Retention check: ${c} plays the phrase from memory first. You can skip it.`,
  awaiting_phrase: (c) => `Your turn: play the phrase while ${c} listens.`,
  awaiting_attempt: (c) => `${c} plays the phrase back.`,
  awaiting_model: (c) => `Your turn: play the correction while ${c} listens.`,
  awaiting_retry: (c) => `${c} plays the phrase again, with your correction.`,
  closed: () => 'The lesson has ended.',
};

/** The Next text for a state; null for a state this build does not know (the raw name is shown instead).
 *  BF-1097 (#1990 UH-F10): only NEXT's own entries count, so a state named like an Object.prototype member is unknown too. */
export function nextText(state: string, callsign: string): string | null {
  const text = Object.prototype.hasOwnProperty.call(NEXT, state) ? NEXT[state] : undefined;
  return text === undefined ? null : text(callsign);
}

export function lastMeasuredText(measured: LessonMeasured | null): string {
  if (measured === null) return 'Nothing measured yet.';
  const onset = measured.stats.median_abs_onset_ms;
  const onsetText = typeof onset === 'number' && Number.isFinite(onset) ? `${onset} ms` : figure(onset);
  return `Round ${measured.round}, ${measured.beat}: note errors ${figure(measured.stats.note_errors)}, median onset error ${onsetText}`;
}

export function actionFailureText(result: Exclude<PostResult<LessonSnapshot>, { kind: 'ok' }>): string {
  if (result.kind === 'error') return result.status === null ? 'Could not reach the vessel.' : "The vessel's answer was not understood.";
  if (result.code === 'lesson_not_found') return 'That lesson is no longer open.';
  if (result.code === 'not_allowed_now') return 'Not possible at this step.';
  if (result.status === 503 && result.code === 'lessons_unavailable') return 'Lessons are not available on this vessel.';
  return `The vessel refused: ${result.code ?? result.status}.`;
}

/** The Captain's own control for her hearing, wherever the tab says it is muted. It stands on the lessons status's
 *  word when the hearing store does not have her (or has no mute state for her), goes through the hearing store's
 *  POST, and reads the lessons status again once the action settles, so the tab follows the server. */
export function LessonMuteControl({ agentId, callsign }: { agentId: string; callsign: string }) {
  return (
    <HearingMuteButton
      agentId={agentId}
      fallback={{ callsign, muted: true }}
      onSettled={() => { void useLessonsStore.getState().load(); }}
    />
  );
}

/** Above everything while the lesson's agent is muted, beside the Captain's own Unmute control. */
export function LessonPausedBanner({ agentId, callsign }: { agentId: string; callsign: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-atomic="true"
      data-testid="lesson-paused-banner"
      style={{ ...alertStyle, margin: 0, borderLeft: 'none', borderRight: 'none', display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}
    >
      <span>Paused: hearing is muted. Nothing is listened to or recorded until you unmute.</span>
      <LessonMuteControl agentId={agentId} callsign={callsign} />
    </div>
  );
}

export interface LessonLiveProps {
  lesson: LessonView;
  callsign: string;
  /** The hearing store says this crew member's input is open right now. */
  listening: boolean;
}

export function LessonLive({ lesson, callsign, listening }: LessonLiveProps) {
  const headingId = useId();
  const [busy, setBusy] = useState<LessonAction | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const closed = lesson.status === 'closed' || lesson.state === 'closed';
  const next = nextText(lesson.state, callsign);
  const date = localDate(lesson.started_at);
  const heading = `${callsign}, playing a synthesizer voice: lesson${date === '' ? '' : ` ${date}`}${lesson.phrase_label ? `, ${lesson.phrase_label}` : ''}`;

  const act = async (action: LessonAction): Promise<void> => {
    setBusy(action);
    setMessage(null);
    const issuedAt = useLessonsStore.getState().stampAction();
    const result = await lessonAction(lesson.lesson_id, action);
    setBusy(null);
    if (result.kind === 'ok') {
      useLessonsStore.getState().applySnapshot(result.value, issuedAt);
      return;
    }
    setMessage(actionFailureText(result));
    // The status is read again after an answer that was not understood (UH-F23) and after a refusal that says the
    // lesson moved on.
    const notUnderstood = result.kind === 'error' && result.status !== null;
    const movedOn = result.kind === 'refused' && (result.code === 'lesson_not_found' || result.code === 'not_allowed_now');
    if (notUnderstood || movedOn) void useLessonsStore.getState().load();
  };
  const actionButton = (action: LessonAction, text: string) => (
    <button
      type="button"
      disabled={busy !== null}
      aria-busy={busy === action}
      style={busy !== null ? disabledButtonStyle : buttonStyle}
      onClick={() => { void act(action); }}
    >
      {text}
    </button>
  );

  return (
    <section aria-labelledby={headingId} data-testid="lesson-live" style={sectionStyle}>
      <h3 id={headingId} style={{ ...headingStyle, textTransform: 'none', fontSize: 12, color: '#e0dcd4' }}>{heading}</h3>
      <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '2px 10px' }}>
        <dt style={dimStyle}>State</dt>
        <dd style={{ margin: 0 }} data-testid="lesson-state">{lesson.state}</dd>
        <dt style={dimStyle}>Round</dt>
        <dd style={{ margin: 0 }} data-testid="lesson-round">{lesson.round}</dd>
        {next !== null && (
          <>
            <dt style={dimStyle}>Next</dt>
            <dd style={{ margin: 0 }} data-testid="lesson-next">{next}</dd>
          </>
        )}
        {lesson.last_measured !== undefined && (
          <>
            <dt style={dimStyle}>Last measured</dt>
            <dd style={{ margin: 0 }} data-testid="lesson-last-measured">{lastMeasuredText(lesson.last_measured)}</dd>
          </>
        )}
      </dl>
      {listening && !closed && (
        <div role="status" aria-live="polite" aria-atomic="true" data-testid="lesson-listening" style={noteStyle}>
          {lesson.records_audio ? 'Listening and recording' : 'Listening. This lesson does not record audio.'}
        </div>
      )}
      {!closed && (
        <div style={{ ...rowStyle, marginTop: 6 }}>
          {lesson.state === 'retention_check' && actionButton('skip-retention', 'Skip retention check')}
          {actionButton('next-round', 'Next round')}
          {actionButton('end', 'End lesson')}
        </div>
      )}
      {message !== null && <div role="alert" style={alertStyle}>{message}</div>}
    </section>
  );
}
