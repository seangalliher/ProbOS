/* AD-1378 (#1935) S2-H: the recordings of the Lessons tab.
 *
 * Rows show the vessel's own labels ("The Captain's violin", "Ezri, playing a synthesizer voice"), never a
 * label this code composes. Play fetches the file with the bearer header (an <audio src> cannot send one) into
 * an object URL: one at a time, detached from the element and revoked before the next exists, and revoked when
 * the tab goes away. Nothing is deleted without the Captain's confirmation: the dialog, then `confirmed: true`. */
import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from 'react';

import { todayLocalDate, formatSeconds, formatSize, localDate } from './lessonFormat';
import {
  deleteRecordings,
  fetchRecordingAudio,
  RECORDING_DELETE_MAX,
  type DeleteAnswer,
  type PostResult,
  type RecordingEntry,
  type RecordingGroup,
} from './lessonsApi';
import {
  alertStyle,
  buttonStyle,
  dimStyle,
  disabledButtonStyle,
  headingStyle,
  noteStyle,
  rowStyle,
  sectionStyle,
  subheadingStyle,
} from './lessonStyle';

export interface PlayingRecording {
  recordingId: string;
  label: string;
  round: number | null;
  url: string;
  /** Which list's rows started it: that list shows the <audio>. */
  owner: string;
}

export interface RecordingPlayer {
  playing: PlayingRecording | null;
  message: { owner: string; text: string } | null;
  /** Recordings the vessel answered 410 for: shown as removed at once, before the reload says why. */
  removedNow: ReadonlySet<string>;
  audioRef: RefObject<HTMLAudioElement | null>;
  play: (recording: RecordingEntry, owner: string) => Promise<void>;
}

/** The one player of a tab, shared by every list of recordings in it, so only one object URL exists. */
export function useRecordingPlayer(agentId: string, onChanged: () => void): RecordingPlayer {
  const [playing, setPlaying] = useState<PlayingRecording | null>(null);
  const [message, setMessage] = useState<RecordingPlayer['message']>(null);
  const [removedNow, setRemovedNow] = useState<ReadonlySet<string>>(() => new Set());
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const urlRef = useRef<string | null>(null);
  const latest = useRef(0);
  const changed = useRef(onChanged);
  changed.current = onChanged;

  // The URL leaves the element first (a media element keeps playing a resource whose src attribute was
  // removed until it reloads), and only then is it revoked: never while it is the element's source.
  const release = useCallback((): void => {
    const audio = audioRef.current;
    if (audio !== null) {
      audio.pause();
      audio.removeAttribute('src');
      audio.load();
    }
    if (urlRef.current !== null) {
      URL.revokeObjectURL(urlRef.current);
      urlRef.current = null;
    }
  }, []);

  // On unmount and on an agent change: an answer still on its way is dropped, the URL is revoked.
  useEffect(() => () => {
    latest.current += 1;
    release();
    setPlaying(null);
    setMessage(null);
    setRemovedNow(new Set());
  }, [agentId, release]);

  const play = useCallback(async (recording: RecordingEntry, owner: string): Promise<void> => {
    latest.current += 1;
    const token = latest.current;
    setMessage(null);
    const result = await fetchRecordingAudio(recording.recording_id);
    if (token !== latest.current) return;
    if (result.kind === 'audio') {
      release();
      const url = URL.createObjectURL(result.blob);
      urlRef.current = url;
      setPlaying({ recordingId: recording.recording_id, label: recording.label, round: recording.round, url, owner });
    } else if (result.kind === 'removed') {
      setRemovedNow((previous) => new Set(previous).add(recording.recording_id));
      changed.current();
    } else if (result.kind === 'not_found') {
      setMessage({ owner, text: 'Recording not found.' });
    } else {
      setMessage({ owner, text: 'Could not fetch the recording.' });
    }
  }, [release]);

  return { playing, message, removedNow, audioRef, play };
}

const OUTCOME_TEXT: Record<string, string> = {
  removed: 'removed',
  already_removed: 'already removed',
  pending_unlink: 'removed; the file is deleted at the next check',
  not_found: 'not found',
};

/** The text for one deletion outcome; an outcome this build does not know is shown as the vessel gave it.
 *  BF-1098 (#1990 UH-F21): only OUTCOME_TEXT's own entries count, so an outcome named like an Object.prototype member is unknown too. */
function deleteOutcomeText(outcome: string): string {
  return Object.prototype.hasOwnProperty.call(OUTCOME_TEXT, outcome) ? OUTCOME_TEXT[outcome] : outcome;
}

const TOKEN_REQUIRED = 'Deleting recordings is a Captain order: set a crew-scope token first (the same token that stops an agent), then open the HXI with it.';
const TOKEN_UNAVAILABLE = 'The crew-scope token cannot be read on the vessel, so nothing can be deleted.';

function deleteFailureText(result: Exclude<PostResult<DeleteAnswer>, { kind: 'ok' }>): string {
  if (result.kind === 'error') return result.status === null ? 'Could not reach the vessel.' : "The vessel's answer was not understood.";
  if (result.status === 403 && result.code === 'lesson_delete_requires_crew_scope_token') return TOKEN_REQUIRED;
  if (result.status === 403 && result.code === 'crew_scope_token_unavailable') return TOKEN_UNAVAILABLE;
  if (result.status === 401) return "The token in this page's address was refused.";
  if (result.status === 422) return 'The vessel refused the request.';
  return `The vessel refused: ${result.code ?? result.status}.`;
}

function removedText(recording: RecordingEntry, removedNow: boolean): string {
  if (recording.status === 'kept') return removedNow ? 'removed' : '';
  const base = recording.removed_note
    ?? (recording.removed_by_captain_at ? `removed by the Captain on ${localDate(recording.removed_by_captain_at)}` : 'removed');
  return recording.status === 'pending_unlink' ? `${base} (the file is deleted at the next check)` : base;
}

function describe(recording: RecordingEntry): string {
  const parts = [recording.label];
  if (recording.round !== null && recording.round !== undefined) parts.push(`round ${recording.round}`);
  return parts.join(', ');
}

interface RowProps {
  recording: RecordingEntry;
  removedNow: boolean;
  checked: boolean;
  onToggle: (id: string) => void;
  onPlay: (recording: RecordingEntry) => void;
}

function RecordingRow({ recording, removedNow, checked, onToggle, onPlay }: RowProps) {
  const kept = recording.status === 'kept' && !removedNow;
  const id = recording.recording_id;
  const roundText = recording.round === null || recording.round === undefined ? null : `round ${recording.round}`;
  return (
    <li data-testid={`recording-${id}`} data-status={kept ? 'kept' : 'removed'} style={rowStyle}>
      {kept && (
        <input
          type="checkbox"
          checked={checked}
          onChange={() => onToggle(id)}
          aria-label={`Select ${recording.label}, round ${recording.round ?? '—'}, ${recording.beat ?? '—'}`}
        />
      )}
      <span data-testid={`recording-label-${id}`} style={{ fontWeight: 700 }}>{recording.label}</span>
      {roundText !== null && <span>{roundText}</span>}
      {recording.beat !== null && recording.beat !== undefined && <span>{recording.beat}</span>}
      <span>{formatSeconds(recording.seconds)}</span>
      <span>{formatSize(recording.bytes)}</span>
      {kept ? (
        <button
          type="button"
          style={buttonStyle}
          aria-label={`Play ${describe(recording)}`}
          onClick={() => onPlay(recording)}
        >
          Play
        </button>
      ) : (
        <span data-testid={`recording-status-${id}`} style={dimStyle}>{removedText(recording, removedNow)}</span>
      )}
    </li>
  );
}

export interface LessonRecordingsProps {
  groups: RecordingGroup[];
  /** Called when the vessel's records changed (a deletion, a 410): the tab reads them again. */
  onChanged: () => void;
  /** The tab's one player, shared by every list of recordings in it. */
  player: RecordingPlayer;
  /** Names this list to the shared player, which shows the <audio> in the list that started it. */
  owner?: string;
  /** A section heading; null embeds the list under another section's heading. */
  heading?: string | null;
  /** Shown when no lesson has a recording; null shows nothing. */
  emptyText?: string | null;
}

export function LessonRecordings({
  groups,
  onChanged,
  player,
  owner = 'recordings',
  heading = 'Recordings',
  emptyText = 'No recordings yet.',
}: LessonRecordingsProps) {
  const headingId = useId();
  const dialogHeadingId = useId();
  const capId = useId();
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set());
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [outcomes, setOutcomes] = useState<string[] | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [nothingLeft, setNothingLeft] = useState(false);
  const deleteButtonRef = useRef<HTMLButtonElement | null>(null);
  const cancelRef = useRef<HTMLButtonElement | null>(null);
  const resultsRef = useRef<HTMLDivElement | null>(null);
  const nothingLeftRef = useRef<HTMLDivElement | null>(null);
  const wasConfirming = useRef(false);

  const shown = useMemo(() => groups.filter((group) => group.recordings.length > 0), [groups]);
  const everyRecording = useMemo(() => groups.flatMap((group) => group.recordings), [groups]);
  // A selection never holds a recording that has stopped being kept.
  const chosen = useMemo(
    () => everyRecording.filter((r) => r.status === 'kept' && !player.removedNow.has(r.recording_id) && selected.has(r.recording_id)),
    [everyRecording, player.removedNow, selected],
  );
  const hasKept = everyRecording.some((r) => r.status === 'kept' && !player.removedNow.has(r.recording_id));
  const tooMany = chosen.length > RECORDING_DELETE_MAX;
  const deletable = chosen.length > 0 && !tooMany;

  useEffect(() => {
    if (confirming) cancelRef.current?.focus();
    else if (wasConfirming.current) {
      const button = deleteButtonRef.current;
      // After a deletion the selection is empty and the button disabled: the results take the focus. When the
      // dialog closed because no kept recording was selected, the note that says so takes it, but only if no element
      // holds the focus (the active element is <body> or null): a surviving control keeps it (UH-F13).
      const focusLost = document.activeElement === null || document.activeElement === document.body;
      (button !== null && !button.disabled ? button : resultsRef.current ?? (focusLost ? nothingLeftRef.current : null))?.focus();
    }
    wasConfirming.current = confirming;
  }, [confirming]);

  // The dialog names what is chosen now: when nothing chosen is left there is nothing to confirm, and the list says so.
  useEffect(() => {
    if (confirming && chosen.length === 0) {
      setConfirming(false);
      setNothingLeft(true);
    }
  }, [confirming, chosen.length]);

  const toggle = useCallback((id: string): void => {
    setSelected((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const confirmDelete = async (): Promise<void> => {
    // The set the dialog names at this click, and never an empty one or one over the route's bound.
    if (!deletable) return;
    const ids = chosen.map((r) => r.recording_id);
    setBusy(true);
    const result = await deleteRecordings(ids);
    setBusy(false);
    setConfirming(false);
    if (result.kind !== 'ok') {
      setOutcomes(null);
      setFailure(deleteFailureText(result));
      return;
    }
    const labelOf = (id: string): string => {
      const found = everyRecording.find((r) => r.recording_id === id);
      return found === undefined ? id : describe(found);
    };
    setFailure(null);
    setOutcomes(Object.entries(result.value.results).map(([id, outcome]) => `${labelOf(id)}: ${deleteOutcomeText(outcome)}`));
    setSelected(new Set());
    onChanged();
  };

  const onDialogKey = (event: KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.stopPropagation();
    setConfirming(false);
  };

  const dialogText = `Delete ${chosen.length} recording(s)? The audio is deleted. The lesson record keeps the figures and will say 'removed by the Captain on ${todayLocalDate()}'.`;
  const showAudio = player.playing !== null && player.playing.owner === owner;
  const playMessage = player.message !== null && player.message.owner === owner ? player.message.text : null;
  const body: ReactNode = shown.length === 0
    ? (emptyText === null ? null : <p style={dimStyle}>{emptyText}</p>)
    : shown.map((group) => (
      <div key={group.lesson_id} data-testid={`recording-group-${group.lesson_id}`}>
        <h4 style={subheadingStyle}>{localDate(group.started_at)}, {group.phrase_label}</h4>
        <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {group.recordings.map((recording) => (
            <RecordingRow
              key={recording.recording_id}
              recording={recording}
              removedNow={player.removedNow.has(recording.recording_id)}
              checked={selected.has(recording.recording_id)}
              onToggle={toggle}
              onPlay={(entry) => { void player.play(entry, owner); }}
            />
          ))}
        </ul>
      </div>
    ));

  return (
    <section
      aria-labelledby={heading === null ? undefined : headingId}
      data-testid={`lesson-recordings-${owner}`}
      style={heading === null ? undefined : sectionStyle}
    >
      {heading !== null && <h3 id={headingId} style={headingStyle}>{heading}</h3>}
      {body}
      {showAudio && player.playing !== null && (
        <audio
          ref={player.audioRef}
          controls
          autoPlay
          src={player.playing.url}
          aria-label={`Recording: ${player.playing.label}, round ${player.playing.round ?? '—'}`}
          style={{ width: '100%', marginTop: 6 }}
        />
      )}
      {playMessage !== null && <div role="alert" style={alertStyle}>{playMessage}</div>}
      {hasKept && (
        <div style={{ ...rowStyle, marginTop: 6 }}>
          <button
            ref={deleteButtonRef}
            type="button"
            style={!deletable ? disabledButtonStyle : buttonStyle}
            disabled={!deletable}
            aria-describedby={tooMany ? capId : undefined}
            onClick={() => { setFailure(null); setOutcomes(null); setNothingLeft(false); setConfirming(true); }}
          >
            {`Delete selected (${chosen.length})`}
          </button>
          {tooMany && <span id={capId} style={dimStyle}>Select at most {RECORDING_DELETE_MAX} at a time.</span>}
        </div>
      )}
      {confirming && (
        <div role="alertdialog" aria-labelledby={dialogHeadingId} onKeyDown={onDialogKey} style={{ ...alertStyle, marginTop: 6 }}>
          <p id={dialogHeadingId} style={{ margin: '0 0 6px' }}>{dialogText}</p>
          <div style={rowStyle}>
            <button ref={cancelRef} type="button" style={buttonStyle} onClick={() => setConfirming(false)}>Cancel</button>
            <button type="button" style={busy || !deletable ? disabledButtonStyle : buttonStyle} disabled={busy || !deletable} onClick={() => { void confirmDelete(); }}>Delete</button>
          </div>
        </div>
      )}
      {failure !== null && <div role="alert" style={alertStyle}>{failure}</div>}
      {nothingLeft && (
        <div ref={nothingLeftRef} role="status" tabIndex={-1} data-testid="delete-nothing-left" style={noteStyle}>
          Delete confirmation closed: no kept recording was selected.
        </div>
      )}
      {outcomes !== null && (
        <div ref={resultsRef} role="status" tabIndex={-1} data-testid="delete-results" style={noteStyle}>
          <ul style={{ margin: 0, paddingLeft: 16 }}>
            {outcomes.map((line) => <li key={line}>{line}</li>)}
          </ul>
        </div>
      )}
    </section>
  );
}
