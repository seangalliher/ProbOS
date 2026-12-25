/* AD-1378 (#1935) S2-H: starting a lesson.
 *
 * The form is mute-aware: while her hearing is muted the Start button is disabled, the tab says so beside the
 * Captain's own Mute control, and nothing here ever unmutes (the lesson service never unmutes it either). The
 * body posted is exactly the three keys the route takes. Every refusal is shown in words, as an alert; the
 * 409 `hearing_muted` sentence is the server's own, verbatim. */
import { useId, useState, type FormEvent } from 'react';

import { useLessonsStore } from '../../../store/useLessonsStore';
import { LessonMuteControl } from './LessonLive';
import { startLesson, type StartCheck, type StartResult } from './lessonsApi';
import { alertStyle, buttonStyle, disabledButtonStyle, dimStyle, inputStyle, rowStyle, sectionStyle, headingStyle } from './lessonStyle';

export const RECENT_LABELS_ID = 'lesson-recent-labels';

export function startFailureText(result: Exclude<StartResult, { kind: 'ok' }>, callsign: string): string {
  if (result.kind === 'invalid_label') return 'A phrase label is 1 to 60 characters.';
  if (result.kind === 'error') return result.status === null ? 'Could not reach the vessel.' : "The vessel's answer was not understood.";
  const { status, code } = result;
  if (status === 409 && code === 'hearing_muted') return result.message ?? code;
  if (status === 409 && code === 'lesson_in_progress') return 'A lesson is already open.';
  if (status === 422 && code === 'thread_not_with_agent') return `That conversation is not with ${callsign}.`;
  if (status === 422 && code === 'not_enabled_for_agent') return `Lessons are not enabled for ${callsign}.`;
  if (status === 422 && code === 'bad_label') return 'The vessel refused the label.';
  if (status === 503 && code === 'lessons_unavailable') return 'Lessons are not available on this vessel.';
  return `The vessel refused: ${code ?? status}.`;
}

/** A start check with the lesson that produced it: it is shown for that lesson only. */
export interface LessonStartCheck {
  lessonId: string;
  check: StartCheck;
}

export interface LessonStartProps {
  agentId: string;
  callsign: string;
  threadId: string | null;
  muted: boolean;
  /** The callsign of the crew member whose lesson is open, when it is not this one. */
  openWith: string | null;
  recentLabels: string[];
  onStartCheck: (found: LessonStartCheck | null) => void;
}

export function LessonStart({ agentId, callsign, threadId, muted, openWith, recentLabels, onStartCheck }: LessonStartProps) {
  const ids = useId();
  const [label, setLabel] = useState('');
  const [retention, setRetention] = useState(true);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const mutedId = `${ids}-muted`;
  const threadReasonId = `${ids}-thread`;
  const openReasonId = `${ids}-open`;
  const noThread = threadId === null;
  const disabled = muted || noThread || openWith !== null || pending;
  const described = [muted ? mutedId : null, noThread ? threadReasonId : null, openWith !== null ? openReasonId : null]
    .filter((id): id is string => id !== null)
    .join(' ');

  const submit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    if (disabled || threadId === null) return;
    setPending(true);
    setMessage(null);
    const issuedAt = useLessonsStore.getState().stampAction();
    const result = await startLesson(agentId, { thread_id: threadId, phrase_label: label, retention_check: retention });
    setPending(false);
    if (result.kind === 'ok') {
      const { snapshot, startCheck } = result.value;
      useLessonsStore.getState().applySnapshot(snapshot, issuedAt);
      onStartCheck(startCheck === null ? null : { lessonId: snapshot.lesson_id, check: startCheck });
      return;
    }
    setMessage(startFailureText(result, callsign));
    // Read the status again when the vessel answered but the answer was not understood (BF-1134, #1990 UH-F25): a lesson
    // may have started. And when it says that a lesson is open already.
    const notUnderstood = result.kind === 'error' && result.status !== null;
    const alreadyOpen = result.kind === 'refused' && result.status === 409 && result.code === 'lesson_in_progress';
    if (notUnderstood || alreadyOpen) void useLessonsStore.getState().load();
  };

  return (
    <section aria-labelledby={`${ids}-heading`} data-testid="lesson-start" style={sectionStyle}>
      <h3 id={`${ids}-heading`} style={headingStyle}>Start a lesson</h3>
      <form onSubmit={(event) => { void submit(event); }}>
        <div style={rowStyle}>
          <label htmlFor={`${ids}-phrase`}>Phrase</label>
          <input
            id={`${ids}-phrase`}
            type="text"
            list={RECENT_LABELS_ID}
            maxLength={60}
            value={label}
            onChange={(event) => setLabel(event.target.value)}
            style={{ ...inputStyle, flex: 1 }}
          />
          <datalist id={RECENT_LABELS_ID}>
            {recentLabels.map((recent) => <option key={recent} value={recent} />)}
          </datalist>
        </div>
        <div style={rowStyle}>
          <input
            id={`${ids}-retention`}
            type="checkbox"
            checked={retention}
            onChange={(event) => setRetention(event.target.checked)}
          />
          <label htmlFor={`${ids}-retention`}>Check retention first</label>
        </div>
        <div style={rowStyle}>
          <button
            type="submit"
            disabled={disabled}
            aria-busy={pending}
            aria-describedby={disabled && described !== '' ? described : undefined}
            style={disabled ? disabledButtonStyle : buttonStyle}
          >
            Start lesson
          </button>
        </div>
      </form>
      {muted && (
        <div style={rowStyle}>
          <span id={mutedId}>{`Hearing is muted for ${callsign}. Unmute it to start a lesson.`}</span>
          <LessonMuteControl agentId={agentId} callsign={callsign} />
        </div>
      )}
      {noThread && <div id={threadReasonId} style={dimStyle}>{`Open a chat with ${callsign} first: the lesson runs in that conversation.`}</div>}
      {openWith !== null && <div id={openReasonId} style={dimStyle}>{`A lesson is open with ${openWith}.`}</div>}
      {message !== null && <div role="alert" style={alertStyle}>{message}</div>}
    </section>
  );
}
