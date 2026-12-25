import { useState, useRef, useEffect, useCallback, useSyncExternalStore, type Ref, type RefObject } from 'react';
import { useStore, type AD791aChatThreadView } from '../../store/useStore';
import { useSettingsStore } from '../../store/useSettingsStore';
import { isProgressIdentity } from '../../store/liveToolProgress';
import { fenceCallLive } from '../../store/callLiveFence';
import { RESOURCE_TIMEOUT_MS } from '../../utils/resourceState';
import { LiveToolProgress } from './LiveToolProgress';
import {
  speakResponse, stripMarkdownForSpeech, flushSpeechQueue, stopSpeaking, stopSpeakingFor, type VoiceProfile,
} from '../../audio/voice';
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { crewScopeFetch, crewScopeRefusal, jsonPost, readJson } from '../../utils/crewScopeFetch';
import { useMeetingVoice } from '../../audio/useMeetingVoice';
import type { PerAgentReply } from '../../audio/meetingVoice';
import { callSpeaker, mayPlayCallAudio } from '../../audio/callSpeaker';
import { useCallSpeaker } from '../../audio/useCallSpeaker';
import { startListening, isSpeechRecognitionSupported, type ListeningHandle } from '../../audio/speechInput';
import {
  acquire as acquireMicLease,
  release as releaseMicLease,
  PRIORITY_LOCAL_PRESS_TO_TALK,
  type Lease as MicLease,
} from '../../audio/speechRecognitionArbiter'; // BF-1107 (#2034 F254)
import { ArtifactCard, type ArtifactOpenCallback } from '../artifacts/ArtifactCard';
import { parseArtifactStub } from '../artifacts/artifactApi';
import { A2UIChoiceCard } from '../a2ui/A2UIChoiceCard';
import { A2UIMultiSelectCard } from '../a2ui/A2UIMultiSelectCard';
import { A2UIFormCard } from '../a2ui/A2UIFormCard';
import { parseA2UIStub } from '../a2ui/a2uiApi';
// BF-301 (was AD-826) — voice-health response shape (mirror of /api/voice/health).
interface VoiceHealth {
  primary_stt: 'transformers' | 'whisper' | 'browser';
  engine: 'transformers' | 'whisper' | 'browser';
  backend_available: boolean;
  healthy: boolean;
  model?: string; // BF-301: transformers model id when engine === 'transformers'
}
import {
  armConversationMode,
  disarmConversationMode,
  markAgentReplyComplete,
  type ArmOptions,
  type OpenMicCapture,
} from '../../audio/conversationController';
import {
  CONVERSATION_PAUSE_CHOICES_MS,
  getConversationPauseMs,
  setConversationPauseMs,
} from '../../audio/conversationTuning';
import { onSpeechEvent } from '../../audio/voice';
import {
  armTransformersStt as armWhisperStt,
  onTransformersTranscript as onWhisperTranscript,
  onTransformersTranscribing as onWhisperTranscribing,
  onTransformersProgress,
} from '../../audio/transformersStt';
import {
  getTransformersSttStatus, onTransformersSttStatus, type TransformersSttErrorClass, type TransformersSttStatus,
} from '../../audio/transformersSttStatus';
import { requestSpeechModelPreload } from '../../audio/speechModelPreload';
import { MicIndicator } from './MicIndicator';
import { subscribePcm } from '../../audio/voiceActivity';
import { getSpeechMicStatus, speechMicStatusText, subscribeSpeechMicStatus } from '../../audio/speechMicDevice';
import type {
  AgentProfileMessage,
  ChatAttachment,
  CrewSessionArtifactCommand,
  CrewSessionDetailProjection,
  CrewSessionRetryCommand,
  StartWorkResult,
} from '../../store/types';
// AD-938: thread-keyed transcript helpers (extracted for testability — the
// AD-936 ChatMessageRow precedent; keeps the heavy audio deps out of the test).
import {
  selectTranscriptMessages, threadDtoToMessage, buildTranscriptItems,
  groupReplyToMessage,
  admitMessages, claimSpeech, speechScopeKey, speechKeyFor,
  sharedSpeechLedger, markScopeSeen, markScopeLoaded,
  captainReplyToMessage,
} from './profileTranscript';
import { ModulationIndicator } from './ModulationIndicator';
import { GroupChatHeader } from './GroupChatHeader';
// AD-932: discoverable "+ Add people" on a fresh/empty 1:1 (no thread yet).
import { EmptyChatAddPeople } from './EmptyChatAddPeople';
// AD-937: 3-way thread resolver (prop > group override > per-agent 1:1).
import { resolveProfileThreadId } from './profileThreadResolution';
import { MeetingView } from './MeetingView';
import { isNoReplyLine, useCallStatus } from './callStatus';
// AD-1058: Teams-style call control + the get-or-create-1:1-thread helper that
// lets a call start from a fresh chat (no message first), and the shared camera.
import { CallMenu } from './CallMenu';
// BF-1023 (#1956): a call reopened soon after the thread's last exchange opens without a greeting.
import { hasRecentExchange } from './callGreetingRecency';
import { Button } from '../ui/Button';
import { repairThreadMessages, setMeetingActive, getOrCreateAgentThread, getThread } from '../sidebar/threadApi';
import { startCameraStream, stopCameraStream } from '../../hooks/useCameraStream';
// AD-936: per-message avatar + timestamp row (extracted; keeps the heavy
// bubble JSX out of this audio-dep-laden module and independently testable).
import { ChatMessageRow } from './ChatMessageRow';
import { TypingIndicator } from './TypingIndicator';
import { revealRepliesProgressively, type StaggerReply } from '../../chat/staggerReplies';
import { isPinnedToBottom, decideScrollOnUpdate } from '../../chat/scrollAnchor';
import { clampMeetingChatHeight, loadMeetingChatHeight, MEETING_CHAT_HEIGHT_KEY } from '../../chat/meetingChatHeight';
import { resolveFirstResponder } from '../../chat/firstResponder';
import { captureScreenShareFrame } from '../../hooks/useScreenShare';
import { startScreenStream, stopScreenStream } from '../../hooks/useScreenStream';
import { useScreenStore } from '../../store/useScreenStore';
// AD-929: unified workspace "Files" rail (Inputs + Outputs), gated to rooms.
import { WorkspaceFilesRail } from '../workspace/WorkspaceFilesRail';
import { isWorkspaceRoom } from '../workspace/isWorkspaceRoom';
import CrewCollaborationPanel from '../crew/CrewCollaborationPanel';

interface Props {
  agentId: string;
  /** AD-792 (Wave 195): when set, this thread_id is used for chat
   * requests instead of the per-agent default in ``threadIdByAgent``.
   * Precedence: ``props.threadId ?? threadIdByAgent.get(agentId)``.
   * If the server response carries a different ``thread_id`` (route
   * mismatch / reassignment), the response is authoritative and
   * ``setThreadForAgent`` is still called to preserve the AD-791a
   * invariant that the store reflects the latest server-confirmed
   * thread. When unset, behavior is unchanged. */
  threadId?: string;
  onArtifactOpen?: ArtifactOpenCallback;
  /** BF-888 (#1367): the composer row (attach, screen, message input, voice and Send), so that an owner
   * can open floating windows clear of it. */
  composerRef?: Ref<HTMLDivElement>;
  /** AD-1308 S1: the message input, so that the crew room can move focus into it when it opens. */
  composerInputRef?: RefObject<HTMLInputElement | null>;
}

type ScreenMode = 'once' | 'live';
type MicMode = 'ptt' | 'conversation';

const ALLOWED_ATTACHMENT_MIMES = [
  'image/png', 'image/jpeg', 'image/webp', 'image/gif',
  'application/pdf', 'text/plain', 'text/markdown',
  'application/json', 'text/csv',
] as const;
const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024;

function getScreenModeKey(agentId: string): string {
  return `hxi_chat_screen_mode_${agentId}`;
}

function loadScreenMode(agentId: string): ScreenMode {
  return localStorage.getItem(getScreenModeKey(agentId)) === 'live' ? 'live' : 'once';
}

function getMicModeKey(agentId: string): string {
  return `hxi_chat_mic_mode_${agentId}`;
}

function loadMicMode(agentId: string): MicMode {
  return localStorage.getItem(getMicModeKey(agentId)) === 'conversation'
    ? 'conversation'
    : 'ptt';
}

/** BF-1025 S1 (#1959): the Captain's `cognitive.conversation_silence_timeout_ms` (1000..300000, the
 *  config.py bounds); 30000 when the snapshot has not loaded or the value is out of range. Read when the
 *  controller is armed, so a change applies at the next arm. */
function conversationSilenceTimeoutMs(): number {
  const value = useSettingsStore.getState().snapshot?.config?.cognitive?.conversation_silence_timeout_ms;
  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
}

/** BF-1025 S2b-2 (#1959): the Captain's `cognitive.conversation_barge_in_enabled`; on unless the snapshot says false
 *  (the config default is true). Read when the controller is armed, so a change applies at the next arm. */
function conversationBargeInEnabled(): boolean {
  return useSettingsStore.getState().snapshot?.config?.cognitive?.conversation_barge_in_enabled !== false;
}

/** BF-1025 S2b-1 (#1959): a pause in conversation mode shows "Still listening..." once it has run this long, so the
 *  cue does not flicker between words. Below every pause the mic-mode menu offers (conversationTuning.ts). */
const STILL_LISTENING_AFTER_MS = 700;

// BF-1011 (#1898): fractions arrive on a 1% grid and are at most 0.99, so Math.round
// is exact; Math.floor(0.57 * 100) is 56 by float error.
function sttPercent(fraction: number | null): number | null {
  return fraction === null ? null : Math.round(fraction * 100);
}

/** BF-1029 slice 3 (#1964): what each inference error class says, in the failure line's parentheses. */
const STT_ERROR_CLASS_TEXT: Record<TransformersSttErrorClass, string> = {
  'out-of-memory': 'the browser ran out of memory',
  'unsupported-op': 'the browser cannot run one of its operations',
  'native-exception': 'its engine stopped with an internal error',
  'backend-error': 'its engine reported an error',
  unknown: 'the cause was not recognized',
};

/** BF-1011: the visible text for a failed in-browser speech model; also the tooltip's error line. */
function sttFailureText(status: Extract<TransformersSttStatus, { state: 'error' }>): string {
  const model = status.model ?? 'the speech model';
  switch (status.failure) {
    case 'load-failed':
      return `Speech model ${model} failed to load. Press the mic to retry.`;
    case 'worker-failed':
      return `Speech worker for ${model} stopped. Press the mic to retry.`;
    case 'invalid-model':
      return 'Configured speech model id is not valid (cognitive.transformers_model). Press the mic to retry.';
    case 'inference-failed': {
      // BF-1029 S3: a status with no class (none named, or one outside the fixed set) keeps BF-1011's text.
      const cause = status.errorClass === undefined ? '' : ` (${STT_ERROR_CLASS_TEXT[status.errorClass]})`;
      return `Speech model ${model} loaded but could not transcribe${cause}. Press the mic to retry, or configure another model (cognitive.transformers_model).`;
    }
  }
}

// BF-1029 (#1964): how long "ready" is said after this view saw the model load.
const STT_READY_NOTICE_MS = 4000;

/** BF-1029: the visible line for a speech model that has not failed. ``text`` is announced; ``detail`` (percent and
 *  size) is shown but hidden from assistive technology, so the region speaks once per state, not once per percent. */
function sttNotice(status: TransformersSttStatus, readyModel: string | null): { text: string; detail: string | null } | null {
  switch (status.state) {
    case 'resolving':
      return { text: 'Asking the vessel which speech model to load…', detail: null };
    case 'loading':
    case 'ready': {
      if (status.fallback === 'default') {
        return { text: `Using ${status.model} for now: the vessel did not say which speech model is configured. Checking again until it answers.`, detail: null };
      }
      if (status.fallback === 'remembered') {
        return { text: `Using ${status.model}, the last speech model the vessel named: the vessel did not answer. Checking again until it answers.`, detail: null };
      }
      if (status.state === 'ready') return readyModel === status.model ? { text: `Speech model ${status.model} is ready.`, detail: null } : null;
      const pct = sttPercent(status.fraction);
      if (pct === null || status.bytes === undefined) return { text: `Loading speech model ${status.model}…`, detail: null };
      return { text: `Downloading speech model ${status.model}`, detail: `: ${pct}% of ${Math.max(1, Math.round(status.bytes / 1_000_000))} MB` };
    }
    default:
      return null;
  }
}

/** BF-1011: the transformers line of the mic tooltip, from the model the worker confirmed
 *  (never the configured one: the two differ while a model loads or after a failure). */
function transformersTitle(status: TransformersSttStatus): string {
  switch (status.state) {
    case 'loading': {
      const pct = sttPercent(status.fraction);
      return `Voice input (transformers · loading ${status.model}${pct === null ? '' : ` ${pct}%`})`;
    }
    case 'ready':
      return `Voice input (transformers · ${status.model})`;
    case 'error':
      return `Voice input (transformers · ${sttFailureText(status)})`;
    default:
      return 'Voice input (transformers · model not loaded yet)';
  }
}

/** BF-1029 slice 2 (#1964): the vessel's voice health sends a press to the in-browser model (AD-826's local-first
 *  branch). The press's local branch and the call-open preload read this one test, so they cannot disagree. */
function localSttHealthy(health: VoiceHealth | null): boolean {
  const primary = health?.primary_stt ?? 'browser';
  return (primary === 'transformers' || primary === 'whisper') &&
    health?.healthy === true && health?.backend_available === true;
}

/** AD-797 (Wave 197): split a message body by lines and replace any
 *  ``[Artifact: name vN - N lines, mime]`` stubs with the inline
 *  ArtifactCard component. If ``threadId`` is undefined (1:1 cold-start
 *  before a thread exists), the stub is rendered as plain text — the
 *  card cannot resolve without the thread context.
 *
 *  AD-811a: also replaces ``[A2UI: name vN - choice]`` stubs with the
 *  interactive A2UIChoiceCard (tested BEFORE the artifact stub). The
 *  optional ``onA2UIChoice`` callback receives the Captain's pick and
 *  posts it back through the chat ``sendText`` route. */
function renderMessageBodyWithArtifacts(
  text: string, threadId: string | undefined,
  onA2UIChoice?: (option: string) => void,
  onArtifactOpen?: ArtifactOpenCallback,
): React.ReactNode {
  if (!text) return text;
  const lines = text.split('\n');
  return lines.map((line, idx) => {
    const isLast = idx === lines.length - 1;
    // AD-811a: A2UI choice stub takes precedence over the artifact stub.
    // AD-811b: dispatch on the parsed kind (choice -> A2UIChoiceCard,
    // multiselect -> A2UIMultiSelectCard). AD-811b-1: form -> A2UIFormCard.
    // An unknown kind falls through to the artifact/plain-text path below so
    // it never crashes the transcript.
    const a2ui = parseA2UIStub(line);
    if (a2ui && threadId
        && (a2ui.kind === 'choice' || a2ui.kind === 'multiselect'
            || a2ui.kind === 'form')) {
      return (
        <span key={idx} style={{ display: 'block' }}>
          {a2ui.kind === 'form' ? (
            <A2UIFormCard
              threadId={threadId}
              name={a2ui.name}
              version={a2ui.version}
              onChoice={onA2UIChoice ?? (() => {})}
            />
          ) : a2ui.kind === 'multiselect' ? (
            <A2UIMultiSelectCard
              threadId={threadId}
              name={a2ui.name}
              version={a2ui.version}
              onChoice={onA2UIChoice ?? (() => {})}
            />
          ) : (
            <A2UIChoiceCard
              threadId={threadId}
              name={a2ui.name}
              version={a2ui.version}
              onChoice={onA2UIChoice ?? (() => {})}
            />
          )}
          {!isLast && '\n'}
        </span>
      );
    }
    const stub = parseArtifactStub(line);
    if (stub && threadId) {
      return (
        <span key={idx} style={{ display: 'block' }}>
          <ArtifactCard
            threadId={threadId}
            name={stub.name}
            version={stub.version}
            lineCount={stub.lineCount}
            mime={stub.mime}
            onArtifactOpen={onArtifactOpen}
          />
          {!isLast && '\n'}
        </span>
      );
    }
    return (
      <span key={idx}>
        {line}{!isLast && '\n'}
      </span>
    );
  });
}

// AD-1056: a calendar-day separator row in the transcript (Today / Yesterday /
// date). Subtle hairline + centered label, HXI-styled (no emoji), WCAG-AA text.
function DaySeparator({ label }: { label: string }) {
  return (
    <div
      data-testid="chat-day-separator"
      style={{
        display: 'flex', alignItems: 'center', gap: 8,
        margin: '12px 4px 6px', userSelect: 'none',
      }}
    >
      <div style={{ flex: 1, height: 1, background: 'rgba(255,255,255,0.06)' }} />
      <span style={{ color: '#9a9ab2', fontSize: 11, whiteSpace: 'nowrap' }}>{label}</span>
      <div style={{ flex: 1, height: 1, background: 'rgba(255,255,255,0.06)' }} />
    </div>
  );
}

// AD-1062: the synthetic trigger sent (with system_trigger=true, so the backend
// does NOT log it as a Captain message or auto-name the thread from it) when the
// Captain opens a 1:1 call. It prompts a brief, in-voice greeting from the agent;
// only the agent's reply is persisted, so the transcript shows a one-sided hello.
const CALL_OPEN_TRIGGER =
  '(System: the Captain just opened a live video call with you — you can see and ' +
  'hear each other now. Open with a brief, warm greeting, the way you naturally ' +
  'would at the start of a call. Keep it to a sentence or two.)';

// BF-655: bounded ceiling for the PTT TTS-gate self-heal watchdog. This is a
// safety net, not a precise timer: it is meant to outlast a legitimate utterance (so
// it does not cut a real one) but stay bounded (so a stranded gate
// self-heals). It is re-armed on every fresh 'start'. A 'start' without a duration
// (every browser-spoken chunk, and a server chunk of unknown length) gets this one.
const PTT_TTS_WATCHDOG_MS = 45000;

// BF-1091 (#2034 F251): a server-path 'start' carries `expected_ms` (AD-1378 S2-H, voice.ts), the synthesizer's
// duration at the profile's rate. Emotional modulation at play time can slow the rate to 0.92 of that (the blocked
// rule, modulation_manifest.json), and the first sound can lag the 'start', so such a chunk's ceiling is its expected
// time plus a quarter plus 5 s. It is never shorter than BF-655's 45 s, and never longer than 5 min, so a bad value
// cannot keep the gate closed for long. Above an expected 236 s the cap, not the margin, sets the ceiling, so a
// legitimate chunk that plays longer than 5 min (an 80 s recording at the slowest playback rate, 0.25, expects 320 s)
// frees the gate before it ends. A value that is missing or not a finite number keeps 45 s; zero or a negative one
// gets 45 s through the floor.
const PTT_TTS_WATCHDOG_MAX_MS = 300000;
function ttsWatchdogCeilingMs(expectedMs: number | undefined): number {
  if (typeof expectedMs !== 'number' || !Number.isFinite(expectedMs)) return PTT_TTS_WATCHDOG_MS;
  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 5000));
}

// BF-918 M7 (#1626, R25): under AD-1071 pipelining the PTT gate stays closed between
// two sentences of one reply, for at most this long after a sentence's 'end' with
// `final: false`. A stop between two sentences emits no further event, so without a
// bound the gate would stay closed until BF-655's ceiling. Longer than an ordinary
// gap (the next sentence is synthesized while this one plays); a gap that outlasts
// it opens the gate, as every gap did before M7.
const PTT_SENTENCE_GAP_MS = 5000;

// BF-1025 S2a (#1959): a press that stopped speech presses again once an 'end' comes after the stop, or this long
// after the press when none comes (a stop between two sentences fires none).
const PRESS_STOP_SETTLE_MS = 500;

// #1340: identity for ONE mounted chat surface, used to scope the arbiter's
// unmount flush. Deliberately not `agentId`: this tab can be re-pointed at a
// different agent without remounting, three call sites render it, and nothing
// structurally forbids two of them being mounted at once -- so an agent id is
// neither stable across the surface's life nor unique to it. A monotonic
// counter is enough because the key never leaves the document.
let _speechOwnerSeq = 0;

const EMPTY_COMPOSER_ATTACHMENTS: ChatAttachment[] = [];

function isProgressThread(thread: AD791aChatThreadView | null): thread is AD791aChatThreadView {
  return thread !== null && isProgressIdentity(thread.id)
    && Array.isArray(thread.participants) && thread.participants.length > 0
    && thread.participants.every(isProgressIdentity);
}

function progressContextKey(agentId: string, threadId: string | undefined, roster: string): string {
  return JSON.stringify([agentId, threadId ?? null, roster]);
}

async function requestProgressThread(
  load: (signal: AbortSignal) => Promise<AD791aChatThreadView | null>,
  signal: AbortSignal,
  timeoutMs: number,
): Promise<AD791aChatThreadView | null> {
  if (signal.aborted) return null;
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let cancel = (): void => {};
  const interrupted = new Promise<null>(resolve => {
    cancel = () => { controller.abort(); resolve(null); };
    signal.addEventListener('abort', cancel, { once: true });
    timer = setTimeout(cancel, timeoutMs);
  });
  try {
    // Racing, not just aborting: a transport that ignores abort cannot delay chat.
    return await Promise.race([load(controller.signal), interrupted]);
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort', cancel);
  }
}

/** BF-1111 (#2034 F268): the per-agent buffer rows a turn posts as its `history`: the last 20 rows that are not
 *  `system`. A `system` row is a note, not a turn (AD-809's `/personality` answer is one). */
function historyTurns(messages: readonly AgentProfileMessage[] | undefined): AgentProfileMessage[] {
  return (messages ?? []).filter((message) => message.role !== 'system').slice(-20);
}

export function ProfileChatTab({ agentId, threadId, onArtifactOpen, composerRef, composerInputRef }: Props) {
  const conversation = useStore((s) => s.agentConversations.get(agentId));
  const activeThreadId = useStore((state) =>
    resolveProfileThreadId(threadId, state.activeProfileThreadId, state.threadIdByAgent, agentId),
  );
  const composerOwner = activeThreadId ? `thread:${activeThreadId}` : `agent:${agentId}`;
  const composerDraft = useStore(state => state.composerDrafts.get(composerOwner));
  const input = composerDraft?.text ?? '';
  const pendingAttachments = composerDraft?.attachments ?? EMPTY_COMPOSER_ATTACHMENTS;
  const attachError = composerDraft?.error ?? null;
  const pendingUploads = composerDraft?.pendingUploads ?? 0;
  const setInput = useCallback((text: string): void => {
    useStore.getState().updateComposerDraft(composerOwner, draft => ({ ...draft, text }));
  }, [composerOwner]);
  const setPendingAttachments = useCallback((update: React.SetStateAction<ChatAttachment[]>): void => {
    useStore.getState().updateComposerDraft(composerOwner, draft => ({
      ...draft, attachments: typeof update === 'function' ? update(draft.attachments) : update,
    }));
  }, [composerOwner]);
  const setAttachError = useCallback((error: string | null): void => {
    useStore.getState().updateComposerDraft(composerOwner, draft => ({ ...draft, error }));
  }, [composerOwner]);
  const speechOwnerRef = useRef<string | null>(null);
  if (speechOwnerRef.current === null) {
    speechOwnerRef.current = `profile-chat-${++_speechOwnerSeq}`;
  }
  const speechOwner = speechOwnerRef.current;
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [heldUtterance, setHeldUtterance] = useState<string | null>(null); // BF-1088 (#2183): call speech held until the reply ends
  // BF-1102 (#2034 F9): a refusal by the chat route's crew-scope check, kept with the agent of the refused turn and
  // shown above the composer, as the Ward Room's refusal strip is, so it shows with or without an active thread.
  // BF-1111 (#2034 F268): so is a policy refusal (BF-812) of a turn sendText posts.
  const [crewScopeNotice, setCrewScopeNotice] = useState<{ agentId: string; text: string } | null>(null);
  // BF-1102: the number of the latest attempt from this view (a send, or a transcript of the 1:1 arm).
  const crewScopeAttemptRef = useRef(0);
  // BF-294b — real-time amplitude meter for MicIndicator (0..1, smoothed
  // via EMA at RAF cadence). Stays at 0 when the voiceActivity loop
  // isn't armed (App.tsx gates it on perception.vad_engagement_enabled),
  // which is the documented graceful-degrade path (#769).
  const [audioIntensity, setAudioIntensity] = useState(0);
  const intensityRef = useRef(0);       // EMA accumulator, written from onFrame
  const rafPendingRef = useRef(false);  // RAF coalescing flag

  // BF-300 — TTS-active gate. ``ttsActiveRef`` is the synchronous source
  // of truth read by the PTT click handler; ``ttsActive`` state drives
  // the MicIndicator 'muted' visual. Both update on 'start'/'end' events
  // fired by ``audio/voice.ts`` for THIS agent (or unscoped events from
  // legacy callers that don't pass agent_id).
  const ttsActiveRef = useRef(false);
  const [ttsActive, setTtsActive] = useState(false);
  const [ttsOwn, setTtsOwn] = useState(false); // AD-1434: the speech named this agent (ttsActive also counts unnamed speech)
  const [callMicOn, setCallMicOn] = useState(false); // AD-1434: the call's open mic is armed
  // BF-655 — bounded self-heal for the BF-300 PTT gate. If a terminal 'end' is
  // ever missed (superseded audio, browser cancel/interrupt, or a future
  // producer regression), this timer clears the gate so the mic cannot lock
  // out permanently. Re-armed on every fresh 'start'; cleared on 'end' and on
  // unmount.
  const ttsWatchdogRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // BF-294b — subscribe to voiceActivity PCM tap while listening; compute
  // RMS per frame, smooth via EMA (alpha=0.3, Discord-style), and flush
  // to state at RAF cadence to bound render churn. Unsubscribe and reset
  // when listening stops or the component unmounts.
  useEffect(() => {
    if (!listening) {
      intensityRef.current = 0;
      setAudioIntensity(0);
      return;
    }
    const EMA_ALPHA = 0.3;
    const GAIN = 3.0;
    const flushToState = () => {
      rafPendingRef.current = false;
      setAudioIntensity(intensityRef.current);
    };
    const scheduleFlush = () => {
      if (rafPendingRef.current) return;
      rafPendingRef.current = true;
      if (typeof requestAnimationFrame === 'function') {
        requestAnimationFrame(flushToState);
      } else {
        flushToState();
      }
    };
    const unsubscribe = subscribePcm({
      onFrame(frame: Float32Array, _sampleRate: number, _score?: number) {
        let sumSq = 0;
        for (let i = 0; i < frame.length; i++) {
          const x = frame[i];
          sumSq += x * x;
        }
        const rms = frame.length > 0 ? Math.sqrt(sumSq / frame.length) : 0;
        const raw = Math.max(0, Math.min(1, rms * GAIN));
        intensityRef.current = EMA_ALPHA * raw + (1 - EMA_ALPHA) * intensityRef.current;
        scheduleFlush();
      },
    });
    return () => {
      try { unsubscribe(); } catch { /* Tier-2 — non-actionable on teardown */ }
      intensityRef.current = 0;
      rafPendingRef.current = false;
      setAudioIntensity(0);
    };
  }, [listening]);
  // BF-294: ``processing`` is true while whisperStt is running
  // transcribeBuffer (between speech_end and transcript delivery).
  // Browser-SR's onend → onresult is effectively instant, so we only
  // wire this to the whisper path. Falls back to false on error.
  const [processing, setProcessing] = useState(false);
  const [screenMode, setScreenMode] = useState<ScreenMode>(() => loadScreenMode(agentId));
  const [screenMenuOpen, setScreenMenuOpen] = useState(false);
  const [screenShareInFlight, setScreenShareInFlight] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const ownTextInputRef = useRef<HTMLInputElement>(null);
  const textInputRef = composerInputRef ?? ownTextInputRef;
  const screenShareButtonRef = useRef<HTMLButtonElement>(null);
  const screenShareMenuRef = useRef<HTMLDivElement>(null);
  const screenStopOriginRef = useRef<'cleanup' | null>(null);
  const previousScreenActiveRef = useRef(false);
  // AD-760: mic-mode popover (right-click on the mic button).
  const [micMode, setMicMode] = useState<MicMode>(() => loadMicMode(agentId));
  const [micMenuOpen, setMicMenuOpen] = useState(false);
  const micButtonRef = useRef<HTMLButtonElement>(null);
  const micMenuRef = useRef<HTMLDivElement>(null);
  // AD-760: empty-transcript count for the press-to-talk whisper fallback.
  const emptyTranscriptCountRef = useRef(0);
  // AD-826 — separate counter for whisper-empty transcripts so that the
  // whisper→browser fallback in primary=whisper mode is independent of
  // the browser→whisper fallback in primary=browser mode (AD-760).
  const emptyWhisperCountRef = useRef(0);
  const localCaptureReleaseRef = useRef<(() => void) | null>(null);
  const browserListeningRef = useRef<ListeningHandle | null>(null);
  const captureGeneration = useRef(0);
  const captureTimers = useRef(new Set<ReturnType<typeof setTimeout>>());
  // BF-1025 S2a (#1959): the press lifecycle's state (prompts/bf-1025-s2a-press-stops-speech.md, section 2).
  const pressWaitRef = useRef<(() => void) | null>(null); // cancels a press waiting for the speech it stopped to end
  const pressAfterStopRef = useRef(false); // marks the press made once that speech has ended
  const openMicRef = useRef<OpenMicCapture | null>(null); // the current arm's handle to the open mic's capture
  const [openMicReleased, setOpenMicReleased] = useState(false); // the controller ended the arm, not this view
  const [openMicEpoch, setOpenMicEpoch] = useState(0); // a press after a release arms the open mic again
  // BF-1025 S2b-1 (#1959): the "Still listening..." cue, and the pause the mic-mode menu shows as picked (section 2).
  const [stillListening, setStillListening] = useState(false);
  const stillListeningTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [pausePickMs, setPausePickMs] = useState(getConversationPauseMs);
  const [pauseSaveFailed, setPauseSaveFailed] = useState(false); // BF-1025 S2b-1: the browser refused the pick (section 2.7)
  const notePause = useCallback((pausing: boolean): void => {
    if (stillListeningTimerRef.current !== null) {
      clearTimeout(stillListeningTimerRef.current);
      stillListeningTimerRef.current = null;
    }
    setStillListening(false);
    if (!pausing) return;
    stillListeningTimerRef.current = setTimeout(() => {
      stillListeningTimerRef.current = null;
      setStillListening(true);
    }, STILL_LISTENING_AFTER_MS);
  }, []);
  const cancelBrowserListening = useCallback((): void => {
    const handle = browserListeningRef.current;
    browserListeningRef.current = null;
    handle?.cancel();
  }, []);
  const cancelCapture = useCallback((): void => {
    captureGeneration.current += 1;
    for (const timer of captureTimers.current) clearTimeout(timer);
    captureTimers.current.clear();
    pressWaitRef.current?.(); // BF-1025 S2a: a press waiting for speech to end starts nothing
    cancelBrowserListening();
    const release = localCaptureReleaseRef.current;
    localCaptureReleaseRef.current = null;
    release?.();
  }, [cancelBrowserListening]);
  // BF-1025 S2a: ends this view's press capture, a press waiting for speech to end, and their visuals (section 2).
  const endPressCapture = useCallback((): void => {
    cancelCapture();
    setListening(false);
    setProcessing(false);
  }, [cancelCapture]);
  useEffect(() => {
    setListening(false);
    setProcessing(false);
    return cancelCapture;
  }, [agentId, activeThreadId, cancelCapture]);
  // AD-985: refs the relocated arm effect reads at callback time without
  // re-arming on every render. ``speakingAgentIdRef`` is the meeting-wide echo
  // gate source (the AD-922 ``speakingAgentId != null`` rule); ``sendTextRef``
  // lets the meeting ``submitTranscript`` route a transcript through the live
  // group-fan-out send path (DRY) without making the unstable ``sendText``
  // callback an effect dependency.
  const speakingAgentIdRef = useRef<string | null>(null);
  const sendTextRef = useRef<((text: string, spoken?: boolean) => void | Promise<void>) | null>(null);
  const sendingRef = useRef(false); // BF-1025 S1: a reply is pending (the call's open mic holds through it)
  // AD-826 — fetch voice-health on mount. The health endpoint is cheap
  // (filesystem stat); we refetch when the agent changes so a swap to
  // a tab with different STT settings honors the new config.
  const [voiceHealth, setVoiceHealth] = useState<VoiceHealth | null>(null);
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch('/api/voice/health');
        if (!res.ok) return;
        const data = (await res.json()) as VoiceHealth;
        if (!cancelled) setVoiceHealth(data);
      } catch {
        // Tier-2 honest-degrade — without health data, the PTT handler
        // falls through to the AD-760 browser-primary path.
      }
    })();
    return () => { cancelled = true; };
  }, [agentId]);
  // BF-1011 (#1898): the model the worker loaded, its download fraction and any load
  // failure come from the transformers STT status store. The raw progress stream stays
  // below only to cancel a capture on a worker error.
  const sttStatus = useSyncExternalStore(onTransformersSttStatus, getTransformersSttStatus);
  const sttPct = sttStatus.state === 'loading' ? sttPercent(sttStatus.fraction) : null;
  // BF-1029 (#1964): "ready" is said only after this view saw that model load, and only briefly.
  const [sttReadyModel, setSttReadyModel] = useState<string | null>(null);
  const sttLoadingSeenRef = useRef<string | null>(null);
  // The 4 s belong to the load, not to the snapshot: the effect reads only the state and the model, so a change
  // of the fallback mark alone (the vessel confirming the resident model) neither re-runs it nor ends the window.
  const sttStatusModel = 'model' in sttStatus ? sttStatus.model : null;
  useEffect(() => {
    if (sttStatus.state === 'loading') {
      sttLoadingSeenRef.current = sttStatus.model;
      setSttReadyModel(null);
      return undefined;
    }
    const seen = sttLoadingSeenRef.current;
    sttLoadingSeenRef.current = null;
    if (sttStatus.state !== 'ready' || seen !== sttStatus.model) {
      setSttReadyModel(null);
      return undefined;
    }
    setSttReadyModel(sttStatus.model);
    const timer = setTimeout(() => setSttReadyModel(null), STT_READY_NOTICE_MS);
    return () => clearTimeout(timer);
  }, [sttStatus.state, sttStatusModel]);
  const sttNoticeLine = sttNotice(sttStatus, sttReadyModel);
  // BF-1022 (#1955): the speech microphone's state; a failed open or a missing chosen device is said here.
  const micStatus = useSyncExternalStore(subscribeSpeechMicStatus, getSpeechMicStatus);
  const micStatusText = speechMicStatusText(micStatus);
  useEffect(() => {
    const unsub = onTransformersProgress((event) => {
      if (event.status === 'error' && localCaptureReleaseRef.current) {
        cancelCapture();
        setListening(false);
        setProcessing(false);
      }
    });
    return () => { try { unsub(); } catch { /* Tier-2 */ } };
  }, [cancelCapture]);
  const globalVoiceEnabled = useStore((s) => s.voiceEnabled);
  // AD-949 call-scoped audio flag (default ON, session-scoped). AD-985 gates
  // the meeting open-mic on it (consistent with useMeetingVoice).
  const callAudioEnabled = useStore((s) => s.callAudioEnabled);
  const setCallAudioEnabled = useStore((s) => s.setCallAudioEnabled);
  const screenActive = useScreenStore((s) => s.active);
  // Per-agent TTS toggle: defaults to global setting; persisted in localStorage.
  const ttsKey = `hxi_chat_tts_${agentId}`;
  const [ttsEnabled, setTtsEnabled] = useState<boolean>(() => {
    const stored = localStorage.getItem(ttsKey);
    return stored === null ? globalVoiceEnabled : stored === '1';
  });
  // BF-671: async speech completions read the current ordinary-chat preference
  // from this ref. The ordinary composer click updates it synchronously before
  // React commits, so a reply resolving in the same turn cannot see stale TTS.
  const ttsEnabledRef = useRef(ttsEnabled);
  const ttsKeyRef = useRef(ttsKey);
  const skipTtsPersistRef = useRef(false);
  useEffect(() => {
    ttsEnabledRef.current = ttsEnabled;
  }, [ttsEnabled]);
  useEffect(() => {
    // AgentProfilePanel can preserve this component while changing agentId.
    // Hydrate the new agent's independent preference and return before writing,
    // so the prior agent's state is never copied into the new agent's key.
    if (ttsKeyRef.current !== ttsKey) {
      ttsKeyRef.current = ttsKey;
      const stored = localStorage.getItem(ttsKey);
      const next = stored === null ? useStore.getState().voiceEnabled : stored === '1';
      ttsEnabledRef.current = next;
      if (next !== ttsEnabled) {
        // Select the target agent's existing preference without copying the
        // previous agent's state or materializing a missing fallback key.
        skipTtsPersistRef.current = true;
        setTtsEnabled(next);
      }
      return;
    }
    if (skipTtsPersistRef.current) {
      skipTtsPersistRef.current = false;
      return;
    }
    localStorage.setItem(ttsKey, ttsEnabled ? '1' : '0');
  }, [ttsEnabled, ttsKey]);
  const [voiceProfile, setVoiceProfile] = useState<VoiceProfile | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [seedMemories, setSeedMemories] = useState<{role: string; text: string}[]>([]);

  useEffect(() => {
    setScreenMode(loadScreenMode(agentId));
    setScreenMenuOpen(false);
  }, [agentId]);

  useEffect(() => {
    localStorage.setItem(getScreenModeKey(agentId), screenMode);
  }, [agentId, screenMode]);

  // AD-760: hydrate mic mode when the active agent switches.
  useEffect(() => {
    setMicMode(loadMicMode(agentId));
    setMicMenuOpen(false);
    emptyTranscriptCountRef.current = 0;
    setOpenMicReleased(false); // BF-1025 S2a: the cue belongs to the agent whose open mic was released (section 2)
  }, [agentId]);

  // BF-1025 S2b-1 (#1959): the mic-mode menu shows this browser's stored pause, read each time it opens.
  useEffect(() => {
    if (micMenuOpen) setPausePickMs(getConversationPauseMs());
    setPauseSaveFailed(false); // a refused pick is reported until the menu next closes or opens
  }, [micMenuOpen]);

  // AD-760/BF-623/AD-985: the natural-conversation arm effect is RELOCATED
  // below ``sendText`` (search "AD-985: arm / disarm") so it can read
  // ``meetingActive`` / ``callAudioEnabled`` / ``sendText`` / ``speakingAgentId``
  // — all defined later in the component. Keeping it here would force stale
  // refs for the meeting branch. The single-armed-controller invariant is
  // unchanged (still one arm effect calling the singleton controller).

  // BF-300 — persistent TTS-lifecycle subscription. Tracks every speak
  // event for this agent so the PTT click handler can refuse to start a
  // new SR session while TTS is playing (echo-loop guard), and the
  // MicIndicator can show the 'muted' visual.
  //
  // Coexists with the per-reply subscription inside ``armConversationMode``
  // (line ~256): that one fires ``markAgentReplyComplete`` on 'end' to
  // hand back to the controller; this one is purely for PTT gating and
  // does not call into the controller.
  useEffect(() => {
    const unsub = onSpeechEvent((event) => {
      if (event.agent_id && event.agent_id !== agentId) return;
      if (event.type === 'start') {
        ttsActiveRef.current = true;
        setTtsActive(true);
        setTtsOwn(event.agent_id === agentId); // AD-1434
        // BF-655: (re)arm the bounded self-heal watchdog. Clear any prior timer
        // first so a fresh utterance resets the ceiling. BF-1091 (#2034 F251): the
        // ceiling follows the chunk's expected length when the 'start' carries one.
        const ceilingMs = ttsWatchdogCeilingMs(event.expected_ms);
        if (ttsWatchdogRef.current !== null) clearTimeout(ttsWatchdogRef.current);
        ttsWatchdogRef.current = setTimeout(() => {
          ttsWatchdogRef.current = null;
          ttsActiveRef.current = false;
          setTtsActive(false);
          console.warn(
            '[ProfileChatTab] BF-655: PTT TTS gate self-healed after ' +
            `${ceilingMs}ms with no terminal 'end' — clearing the mic ` +
            'lockout so the Captain is not stranded (a producer end was missed).',
          );
        }, ceilingMs);
      } else if (event.type === 'end' && event.final === false) {
        // BF-918 M7 (#1626, R25): an AD-1071 sentence has ended and more of the same
        // reply will play (M5's `final`). Keep the gate closed across the gap: a press
        // here used to start a capture that heard the next sentence. The gap is
        // bounded, because a stop between two sentences emits no further event: with
        // no next 'start' within PTT_SENTENCE_GAP_MS the gate opens. This replaces
        // the sentence's BF-655 ceiling; the next 'start' re-arms that one.
        clearTimeout(ttsWatchdogRef.current ?? undefined);
        ttsWatchdogRef.current = setTimeout(() => {
          ttsWatchdogRef.current = null;
          ttsActiveRef.current = false;
          setTtsActive(false);
          console.info(
            `[ProfileChatTab] BF-918 M7: no next sentence for agent ${agentId} within ` +
            `${PTT_SENTENCE_GAP_MS}ms; PTT gate reopened.`,
          );
        }, PTT_SENTENCE_GAP_MS);
      } else if (event.type === 'end') {
        ttsActiveRef.current = false;
        setTtsActive(false);
        // BF-655: the utterance ended normally — cancel the watchdog.
        if (ttsWatchdogRef.current !== null) {
          clearTimeout(ttsWatchdogRef.current);
          ttsWatchdogRef.current = null;
        }
      }
    });
    return () => {
      try { unsub(); } catch { /* Tier-2 */ }
      // BF-655: never leave a dangling watchdog timer on unmount.
      if (ttsWatchdogRef.current !== null) {
        clearTimeout(ttsWatchdogRef.current);
        ttsWatchdogRef.current = null;
      }
      // BF-918 M7 (#1626, review round 1): the gate ends with its agent's
      // subscription. A change of `agentId` keeps the composer (AgentProfilePanel and
      // CompactApp re-point it without a remount), and the next subscription ignores
      // this agent's events, so a gate left closed here, inside a reply or between
      // two of its sentences, had no 'end' and no timer left to open it. On unmount
      // both writes are harmless.
      ttsActiveRef.current = false; // the composer mic's click guard reads this
      setTtsActive(false); // the MicIndicator's 'muted' ring reads this
    };
  }, [agentId]);

  // AD-760: dismiss the mic popover on outside click or Escape.
  useEffect(() => {
    if (!micMenuOpen) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (micMenuRef.current?.contains(target) || micButtonRef.current?.contains(target)) {
        return;
      }
      setMicMenuOpen(false);
    };
    // AD-1308 S2a (S2-D6): capture phase, so this runs before React's root listener; preventDefault
    // tells the crew room's Escape (AD-1202 overlay hook) that this Escape closed the menu, not the room.
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); setMicMenuOpen(false); }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown, true);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown, true);
    };
  }, [micMenuOpen]);

  useEffect(() => {
    if (!screenMenuOpen) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (screenShareMenuRef.current?.contains(target) || screenShareButtonRef.current?.contains(target)) {
        return;
      }
      setScreenMenuOpen(false);
    };
    // AD-1308 S2a (S2-D6): capture + preventDefault, as the mic menu above.
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); setScreenMenuOpen(false); }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown, true);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown, true);
    };
  }, [screenMenuOpen]);

  useEffect(() => {
    let cancelled = false;
    if (screenMode !== 'live') return () => undefined;
    const start = async () => {
      const wasActive = useScreenStore.getState().active;
      if (!wasActive) {
        await startScreenStream({ fps: 1 });
      }
      if (cancelled) return;
      if (useScreenStore.getState().active) {
        console.info(`screen_share.started agent_id=${agentId} mode=live`);
        return;
      }
      localStorage.setItem(getScreenModeKey(agentId), 'once');
      setScreenMode('once');
    };
    void start();
    return () => {
      cancelled = true;
      if (!useScreenStore.getState().active) return;
      screenStopOriginRef.current = 'cleanup';
      void stopScreenStream().finally(() => {
        console.info(`screen_share.stopped agent_id=${agentId} reason=cleanup`);
      });
    };
  }, [agentId, screenMode]);

  useEffect(() => {
    const wasActive = previousScreenActiveRef.current;
    previousScreenActiveRef.current = screenActive;
    if (!wasActive || screenActive) return;
    if (screenStopOriginRef.current === 'cleanup') {
      screenStopOriginRef.current = null;
      return;
    }
    screenStopOriginRef.current = null;
    if (screenMode === 'live') {
      console.info(`screen_share.stopped agent_id=${agentId} reason=browser-ended`);
      localStorage.setItem(getScreenModeKey(agentId), 'once');
      setScreenMode('once');
    }
  }, [agentId, screenActive, screenMode]);

  // AD-936: host callsign for 1:1 / legacy messages that carry no per-message
  // author identity — ChatMessageRow falls back to this for the avatar label.
  const hostCallsign = useStore((s) => s.agents.get(agentId)?.callsign ?? '');
  // (selector) so the header appears as soon as the server creates/returns a
  // thread. Mirrors the send-path precedence (props.threadId wins over the
  // per-agent default in threadIdByAgent).
  // AD-937: 3-way precedence — prop > group override > per-agent 1:1 — so a
  // group opened via the override is addressed without touching threadIdByAgent.
  const liveThreadRefresh = useStore((s) => s.liveThreadRefresh);
  const liveRepairEpoch = useStore((s) => s.liveRepairEpoch);
  const progressRoster = useStore(s => JSON.stringify(
    activeThreadId ? s.chatThreads.get(activeThreadId)?.participants ?? null : null,
  ));
  const progressKey = progressContextKey(agentId, activeThreadId, progressRoster);
  const progressOwnerRef = useRef({ key: progressKey, revision: 0 });
  if (progressOwnerRef.current.key !== progressKey) {
    progressOwnerRef.current = { key: progressKey, revision: progressOwnerRef.current.revision + 1 };
  }
  const progressSendRef = useRef<{
    owner: typeof progressOwnerRef.current; controller: AbortController;
  } | null>(null);
  const [progressBinding, setProgressBinding] = useState<{
    key: string; repairEpoch: number; participants: readonly string[];
  } | null>(null);
  useEffect(() => {
    const owner = progressOwnerRef.current;
    const controller = new AbortController();
    if (isProgressIdentity(activeThreadId)
      && !(progressBinding?.key === progressKey && progressBinding.repairEpoch === liveRepairEpoch)) {
      void requestProgressThread(
        signal => getThread(activeThreadId, signal), controller.signal, RESOURCE_TIMEOUT_MS,
      ).then(serverThread => {
        if (controller.signal.aborted || progressOwnerRef.current !== owner
          || !isProgressThread(serverThread) || serverThread.id !== activeThreadId) return;
        const currentRoster = JSON.stringify(useStore.getState().chatThreads.get(activeThreadId)?.participants ?? null);
        if (currentRoster !== progressRoster) return;
        setProgressBinding({
          key: progressKey, repairEpoch: liveRepairEpoch, participants: [...serverThread.participants],
        });
      });
    }
    return () => {
      controller.abort();
      if (progressSendRef.current?.owner === owner) progressSendRef.current.controller.abort();
    };
  }, [activeThreadId, progressKey, progressRoster, liveRepairEpoch, progressBinding?.key, progressBinding?.repairEpoch]);
  const transcriptRequestRef = useRef(0);
  const transcriptInFlightRef = useRef(new Set<string>());
  const transcriptPendingRef = useRef(new Map<string, string | null>());
  const transcriptOwnerRef = useRef({ agentId, threadId: activeThreadId });
  transcriptOwnerRef.current = { agentId, threadId: activeThreadId };
  const outputPolicyAgentIdRef = useRef(agentId);
  const outputPolicyThreadIdRef = useRef(threadId);
  outputPolicyAgentIdRef.current = agentId;
  outputPolicyThreadIdRef.current = threadId;
  // BF-718: four things can speak a 1:1 reply — this effect, the send round
  // trip, the AD-1062 call greeting, and the BF-290 conversation-mode callback
  // — and each sees a different subset, so they share one claim rather than one
  // of them owning the path. A scope is seeded — recorded without speaking —
  // the first time it is seen and after any reload that was not triggered by a
  // specific message, which is exactly the set of moments when a whole
  // transcript appears at once.
  // BF-765: the ledger is module-scoped, not a ref. A claim scoped to one
  // mount is not a claim -- switching profile tabs while an in-flight sendText
  // continuation still held the old ledger gave the new mount a blank one and
  // both speakers fired. `seenScopes` moved with it for the same reason.
  const speechLedgerRef = useRef(sharedSpeechLedger());
  const speechSeedScopesRef = useRef(new Set<string>());
  // Message ids the server told us about explicitly. A push can land WHILE a
  // seeding load is in flight and be inside that load's response, so seeding
  // per-array would claim it silently — BF-718 again. Seeding skips these.
  const speechLiveIdsRef = useRef(new Set<string>());
  // Speech keys currently being uttered. Losing a claim does NOT prove someone
  // is speaking: the claim may have lost to identical text said earlier, in
  // which case no 'end' will ever fire and anything waiting on one strands.
  const speechInFlightRef = useRef(new Set<string>());

  // AD-938: the displayed transcript. In a thread context (group or warm 1:1)
  // render the thread's real messages (loaded on open below); with no thread (a
  // cold 1:1 before its first send) fall back to the per-agent buffer.
  const threadMsgs = useStore((s) => (activeThreadId ? s.threadMessages.get(activeThreadId) : undefined));
  const messages = selectTranscriptMessages(activeThreadId, threadMsgs, conversation?.messages);
  // BF-664: stable transcript revision signal. Both selected sources require
  // unique message IDs, so the tail changes even when their 200/100-item caps
  // keep the displayed count constant.
  const currentTail = messages[messages.length - 1];
  const currentTailId = currentTail?.id ?? null;
  const currentTailRole = (currentTail as { role?: string } | undefined)?.role;

  const refreshThreadTranscript = useCallback(async (
    triggerMessageId: string | null = null,
  ) => {
    const targetThreadId = activeThreadId;
    if (!targetThreadId) return;
    if (transcriptInFlightRef.current.has(targetThreadId)) {
      const pending = transcriptPendingRef.current.get(targetThreadId) ?? null;
      transcriptPendingRef.current.set(targetThreadId, triggerMessageId ?? pending);
      return;
    }
    transcriptInFlightRef.current.add(targetThreadId);
    const requestId = ++transcriptRequestRef.current;
    const authority = useStore.getState();
    const baseline = authority.threadMessages.get(targetThreadId) ?? [];
    // BF-720: capture the AUTHORITY this transcript is fetched under, and only
    // that. ``liveGeneration`` identifies the stream whose state the server is
    // serving; if it changes mid-fetch the result describes a world this client
    // no longer trusts, and a snapshot will re-establish authority and bump
    // ``liveRepairEpoch`` to refetch.
    //
    // ``liveSequence`` used to be captured here too and compared after the
    // fetch. That was a liveness bug, not a safety property: a sequence advance
    // within the same generation means only "another frame arrived", and one
    // always does at the moment a work item finishes and its report is promoted.
    // On the reference vessel it discarded a fetched-and-correct transcript and
    // left a promoted report invisible for 17.5 minutes. Ordering between two
    // refreshes of the same thread is already enforced by ``requestId`` and
    // ``transcriptInFlightRef``, which coalesce rather than race.
    const generation = authority.liveGeneration;
    try {
      const outcome = await repairThreadMessages(targetThreadId);
      const current = useStore.getState();
      const currentOwner = transcriptOwnerRef.current;
      // BF-720: a transcript that arrived and was then thrown away is the sixth
      // drop point, and the only one downstream of a successful fetch. Name the
      // discriminator so the log distinguishes "never fetched" from "fetched
      // and discarded". Checked first so ``outcome`` narrows for the rest.
      if (outcome.kind !== 'success') {
        current.recordLiveDrop(
          'stale_transcript', 'transcript_repair', targetThreadId, 'fetch_failed',
        );
        return;
      }
      const staleReason = requestId !== transcriptRequestRef.current
        ? 'superseded_request'
        : currentOwner.agentId !== agentId
          ? 'owner_agent_changed'
          : currentOwner.threadId !== targetThreadId
            ? 'owner_thread_changed'
            : current.liveGeneration !== generation
              ? 'generation_changed'
              : null;
      if (staleReason !== null) {
        current.recordLiveDrop('stale_transcript', 'transcript_repair', targetThreadId, staleReason);
        return;
      }
      if (
        triggerMessageId !== null
        && !outcome.messages.some(message => message.id === triggerMessageId)
      ) {
        current.recordLiveDrop(
          'stale_transcript', 'transcript_repair', targetThreadId, 'trigger_message_absent',
        );
        return;
      }
      current.setThreadMessages(
        targetThreadId,
        outcome.messages.map(message => threadDtoToMessage(message, current.agents)),
        baseline,
      );
      // BF-718: a load with no trigger message is a whole transcript arriving
      // at once — opening the thread, or the reconnect repair replaying what
      // was missed while the socket was down. Seed it. A load driven by a
      // specific appended message is the live arrival this AD exists to speak,
      // so it is deliberately not seeded.
      // BF-928 (#1666): except that the first load that lands for a scope is history whatever triggered it. The
      // first-sight seed is used up on the empty list the effect sees before any transcript lands, and a load
      // that failed or was superseded never counted, so the first load that lands may be one a pushed message
      // triggered (a refresh coalesced behind an in-flight one takes the trigger id, `transcriptPendingRef`).
      // The trigger message is still spoken: its id is in `speechLiveIdsRef`, which `admitMessages` admits
      // while seeding. Marked first and unconditionally: the `||` below must not skip it.
      const firstLoadOfScope = markScopeLoaded(speechLedgerRef.current, speechScopeKey(targetThreadId, agentId));
      if (triggerMessageId === null || firstLoadOfScope) speechSeedScopesRef.current.add(targetThreadId);
    } finally {
      transcriptInFlightRef.current.delete(targetThreadId);
      const requested = transcriptPendingRef.current.has(targetThreadId);
      const pending = transcriptPendingRef.current.get(targetThreadId) ?? null;
      transcriptPendingRef.current.delete(targetThreadId);
      const currentOwner = transcriptOwnerRef.current;
      if (
        requested
        && currentOwner.agentId === agentId
        && currentOwner.threadId === targetThreadId
      ) {
        queueMicrotask(() => {
          void refreshThreadTranscript(pending);
        });
      }
    }
  }, [activeThreadId, agentId, threadId]);

  // AD-920: meeting-mode flag (persisted on the shared thread). When set, the
  // avatar gallery mounts below the group-controls header. Reactive so the
  // gallery appears/disappears as the Start/End Meeting toggle flips it.
  const meetingActive = useStore((s) =>
    !!(activeThreadId && (s.chatThreads.get(activeThreadId)?.metadata as Record<string, unknown> | undefined)?.meeting_active),
  );
  // BF-1027 (#1961): which open HXI plays this call. A tab that does not play it shows the transcript
  // silently, keeps no open mic for it, and says so with a control to take the call.
  const callTakeOverRef = useRef<string | null>(null);
  const playHereFocusRef = useRef(false);
  const outputAudioToggleRef = useRef<HTMLButtonElement>(null);
  const callSpeakerRole = useCallSpeaker(activeThreadId ?? null, meetingActive, callTakeOverRef);
  const callPlaysElsewhere = !mayPlayCallAudio(callSpeakerRole);
  // BF-1029 slice 2 (#1964): a call open in this view loads the speech model, so the first mic press only listens.
  // Only when a press here would use that model, and only once this tab has won the call's election (BF-1027): an
  // election still unanswered ('none') or a takeover in flight ('claiming') asks for nothing, so a tab that then
  // loses the call has started no load. Without Web Locks ('unsupported') every tab showing the call asks, as every
  // tab plays it. A tab that loses the call later keeps its model (BF-320); the loader keeps one session per page.
  const callOwnsPlayback = callSpeakerRole === 'speaker' || callSpeakerRole === 'unsupported';
  useEffect(() => {
    if (!meetingActive || !callOwnsPlayback || !localSttHealthy(voiceHealth)) return;
    requestSpeechModelPreload();
  }, [meetingActive, callOwnsPlayback, voiceHealth]);
  // BF-1027: when "Play here instead" leaves because this tab now plays the call, the focus it held moves to
  // the call audio control rather than dropping to the page.
  useEffect(() => {
    if (callPlaysElsewhere || !playHereFocusRef.current) return;
    playHereFocusRef.current = false;
    const active = document.activeElement;
    if (active === null || active === document.body) outputAudioToggleRef.current?.focus();
  }, [callPlaysElsewhere]);
  // BF-1027 (#1961, review round 1): when another tab plays this call, the call audio this view had already
  // admitted stops here too: its queued entries, and the utterance now playing when this view queued it (a long
  // reply is one entry of many sentences). Another surface's speech is untouched. Every speaking path checks the
  // role in the same turn as it speaks, so nothing is admitted after this.
  useEffect(() => {
    if (callSpeakerRole !== 'elsewhere') return;
    stopSpeakingFor(speechOwner, 'call-played-elsewhere');
  }, [callSpeakerRole, speechOwner]);
  // BF-1027 (review round 1): a Start press takes the call only for the mount, and the view, that pressed it. Its
  // continuation runs after the server answers; by then the Captain may have moved this view to another thread,
  // or this mount may have ended and a newer one taken its seat.
  const callMountedRef = useRef(false);
  useEffect(() => {
    callMountedRef.current = true;
    return () => { callMountedRef.current = false; };
  }, []);
  const claimStartedCall = useCallback((tid: string): void => {
    if (!callMountedRef.current) return;
    const state = useStore.getState();
    const viewThread = resolveProfileThreadId(
      outputPolicyThreadIdRef.current, state.activeProfileThreadId, state.threadIdByAgent, outputPolicyAgentIdRef.current,
    );
    if (viewThread !== tid) return;
    // Recorded before the caller's store update, which renders the call live and runs the join that consumes it.
    if (!callSpeaker().takeOver(tid)) callTakeOverRef.current = tid;
  }, []);
  // AD-1291: the live-call signal, extracted so the send path's speech CLASS
  // and the output-audio policy cannot drift apart. The same reply is a
  // conversational turn during a live call and narration of already-rendered
  // text outside one, and only the caller can tell the difference.
  const isCallLiveNow = useCallback((resolvedThreadId: string | undefined): boolean => {
    const state = useStore.getState();
    return !!(
      resolvedThreadId
      && (state.chatThreads.get(resolvedThreadId)?.metadata as Record<string, unknown> | undefined)?.meeting_active
    );
  }, []);
  // BF-671: one live output policy for every 1:1 speech producer. Agent and
  // thread identify the output being decided, not whichever profile happens
  // to be mounted after an async boundary. Only the mounted agent may use the
  // immediate-click TTS ref; a different target gets a read-only key lookup.
  const isOutputAudioEnabledNow = useCallback((
    targetAgentId: string,
    targetThreadId?: string,
  ): boolean => {
    const state = useStore.getState();
    const mountedAgentId = outputPolicyAgentIdRef.current;
    const resolvedThreadId = targetThreadId ?? (
      targetAgentId === mountedAgentId
        ? resolveProfileThreadId(
            outputPolicyThreadIdRef.current,
            state.activeProfileThreadId,
            state.threadIdByAgent,
            targetAgentId,
          )
        : state.threadIdByAgent.get(targetAgentId)
    );
    const liveMeetingActive = isCallLiveNow(resolvedThreadId);
    // BF-1027: in a live call only the tab that plays the call speaks. Every caller claims the message in
    // this tab's ledger before asking, so taking the call later does not replay it.
    if (liveMeetingActive) return state.callAudioEnabled && mayPlayCallAudio(callSpeaker().role(resolvedThreadId));
    if (targetAgentId === mountedAgentId) return ttsEnabledRef.current;
    const stored = localStorage.getItem(`hxi_chat_tts_${targetAgentId}`);
    return stored === null ? state.voiceEnabled : stored === '1';
  }, [isCallLiveNow]);
  const outputAudioEnabled = meetingActive ? callAudioEnabled : ttsEnabled;
  const toggleOutputAudio = useCallback((): void => {
    if (meetingActive) {
      setCallAudioEnabled(!callAudioEnabled);
      return;
    }
    const next = !ttsEnabled;
    ttsEnabledRef.current = next;
    setTtsEnabled(next);
  }, [callAudioEnabled, meetingActive, setCallAudioEnabled, ttsEnabled]);
  // AD-929: workspace-room gate for the right-hand Files rail. Pure function
  // over store data (task_id set OR >=2 crew participants) — no fetch. A 1:1
  // DM shows no rail.
  const workspaceThread = useStore((s) => (activeThreadId ? s.chatThreads.get(activeThreadId) : undefined));
  const agentsMap = useStore((s) => s.agents);
  const showWorkspaceFiles = !!activeThreadId && isWorkspaceRoom(workspaceThread, agentsMap);
  const [boundCrewSession, setBoundCrewSession] = useState<{
    threadId: string;
    parentId: string;
  } | null>(null);
  const [crewRetryCommand, setCrewRetryCommand] = useState<CrewSessionRetryCommand | null>(null);
  const [crewArtifactCommand, setCrewArtifactCommand] = useState<CrewSessionArtifactCommand | null>(null);
  const [crewSessionFocusRequest, setCrewSessionFocusRequest] = useState<{
    threadId: string;
    parentId: string;
    generation: number;
  } | null>(null);
  const crewCommandRequestRef = useRef(0);
  const crewSessionBandRef = useRef<HTMLElement | null>(null);
  const roomTokenRef = useRef({ threadId: activeThreadId, generation: 0 });
  if (roomTokenRef.current.threadId !== activeThreadId) {
    roomTokenRef.current = {
      threadId: activeThreadId,
      generation: roomTokenRef.current.generation + 1,
    };
    crewCommandRequestRef.current += 1;
  }
  useEffect(() => {
    setBoundCrewSession(null);
    setCrewRetryCommand(null);
    setCrewArtifactCommand(null);
    setCrewSessionFocusRequest(null);
  }, [activeThreadId]);
  const boundCrewParentId = boundCrewSession && boundCrewSession.threadId === activeThreadId
    ? boundCrewSession.parentId
    : null;
  const crewPanelParentId = workspaceThread?.task_id ?? boundCrewParentId;
  const notificationNavigation = useStore(state => state.notificationNavigation);
  const notificationGeneration = useStore(state => state.liveGeneration);
  const [notificationAnnouncement, setNotificationAnnouncement] = useState<{
    threadId: string; generation: string | null; text: string;
  } | null>(null);
  useEffect(() => {
    const request = notificationNavigation;
    const destination = request?.destination;
    if (!request || !destination || destination.threadId !== activeThreadId
      || destination.parentId !== crewPanelParentId || destination.hostId !== agentId
      || request.generation !== notificationGeneration) return;
    let cancelled = false;
    const focus = (): void => {
      const current = useStore.getState();
      if (cancelled || current.notificationNavigation !== request
        || current.liveGeneration !== request.generation
        || current.activeProfileThreadId !== destination.threadId
        || current.activeProfileAgent !== destination.hostId) return;
      const band = crewSessionBandRef.current;
      if (!band?.isConnected) return;
      band.focus();
      setNotificationAnnouncement({
        threadId: destination.threadId, generation: request.generation,
        text: destination.updated
          ? 'Room context updated since this notification. Showing current session state.'
          : 'Notification room context opened. Showing current session state.',
      });
      current.setNotificationNavigation(null);
    };
    const frame = typeof requestAnimationFrame === 'function' ? requestAnimationFrame(focus) : null;
    if (frame === null) queueMicrotask(focus);
    return () => {
      cancelled = true;
      if (frame !== null) cancelAnimationFrame(frame);
    };
  }, [notificationNavigation, notificationGeneration, activeThreadId, crewPanelParentId, agentId]);
  const visibleCrewRetryCommand = crewRetryCommand?.threadId === activeThreadId
    ? crewRetryCommand
    : null;
  const visibleCrewArtifactCommand = crewArtifactCommand?.threadId === activeThreadId
    ? crewArtifactCommand
    : null;
  const handleCrewRetry = useCallback((
    projection: CrewSessionDetailProjection,
    opener: HTMLButtonElement,
  ) => {
    const roomId = roomTokenRef.current.threadId;
    if (!roomId || projection.thread_id !== roomId) return;
    setCrewRetryCommand({
      requestId: ++crewCommandRequestRef.current,
      parentId: projection.task_id,
      threadId: roomId,
      projection,
      opener,
    });
  }, []);
  const handleCrewArtifact = useCallback((
    artifactId: string,
    projection: CrewSessionDetailProjection,
  ) => {
    const roomId = roomTokenRef.current.threadId;
    if (!roomId || projection.thread_id !== roomId) return;
    setCrewArtifactCommand({
      requestId: ++crewCommandRequestRef.current,
      parentId: projection.task_id,
      threadId: roomId,
      artifactId,
    });
  }, []);
  const handleSessionBound = useCallback((result: StartWorkResult) => {
    const token = roomTokenRef.current;
    if (token.threadId !== result.thread_id) return;
    const current = useStore.getState();
    const room = current.chatThreads.get(result.thread_id);
    if (!room || room.id !== result.thread_id
      || (room.task_id != null && room.task_id !== result.parent_id)) return;
    if (room.task_id == null) current.setChatThread({ ...room, task_id: result.parent_id });
    setBoundCrewSession({
      threadId: result.thread_id,
      parentId: result.parent_id,
    });
    if (
      crewRetryCommand?.threadId === result.thread_id
      && crewRetryCommand.parentId === result.parent_id
    ) {
      setCrewSessionFocusRequest({
        threadId: result.thread_id,
        parentId: result.parent_id,
        generation: token.generation,
      });
    }
  }, [crewRetryCommand]);
  useEffect(() => {
    const request = crewSessionFocusRequest;
    if (!request || crewPanelParentId !== request.parentId) return;
    const focus = () => {
      const token = roomTokenRef.current;
      if (
        token.threadId !== request.threadId
        || token.generation !== request.generation
        || crewPanelParentId !== request.parentId
      ) return;
      const band = crewSessionBandRef.current;
      if (band?.isConnected) band.focus();
      setCrewSessionFocusRequest(current => current === request ? null : current);
    };
    if (typeof requestAnimationFrame === 'function') {
      const frame = requestAnimationFrame(focus);
      return () => cancelAnimationFrame(frame);
    }
    queueMicrotask(focus);
  }, [crewPanelParentId, crewSessionFocusRequest]);
  // AD-921: sequenced meeting voice. speakReplies self-gates on
  // meetingActive && callAudioEnabled; speakingAgentId is the AD-923 seam and the
  // AD-922 echo gate (the meeting mic refuses to arm while it is non-null).
  // AD-972: pass the room's crew participant ids so their voice profiles are
  // prewarmed when the meeting opens — the first reply then speaks without a
  // cold profile fetch on the critical path (cuts the seen-message → TTS gap).
  const meetingParticipantIds = (workspaceThread?.participants ?? []).filter(
    (id) => id !== 'captain' && agentsMap.get(id)?.isCrew,
  );
  const { speakReplies: speakMeetingReplies, speakingAgentId, stopReplies: stopMeetingReplies } = useMeetingVoice({
    meetingActive,
    participantAgentIds: meetingParticipantIds,
    owner: speechOwner,
    scopeKey: activeThreadId,
  });
  // AD-985: mirror the live speakingAgentId into a ref so the relocated arm
  // effect's echo-gate predicate reads the CURRENT value at callback time
  // (a crew member mid-TTS) without re-arming the controller on every change.
  useEffect(() => {
    speakingAgentIdRef.current = speakingAgentId;
  }, [speakingAgentId]);
  useEffect(() => {
    sendingRef.current = sending;
  }, [sending]);
  // BF-1025 S2b-2/S2b-4 (#1959): the open mic hears what plays in the call: ``true`` while this agent's reply plays in a
  // call with one crew member (BF-300's gate), ``'group'`` while the meeting voice speaks a crew reply in a group call
  // (its ``speakingAgentId``). A 1:1 chat arm ignores it. The call arm reads the ref when it starts, so an arm made
  // mid-reply listens too.
  const callSpeech: boolean | 'group' = meetingParticipantIds.length < 2 ? ttsActive : speakingAgentId != null && 'group';
  const agentSpeakingRef = useRef<boolean | 'group'>(false);
  useEffect(() => {
    agentSpeakingRef.current = callSpeech;
    openMicRef.current?.agentSpeaking(callSpeech);
  }, [callSpeech]);
  // AD-1434 (#2261): the one status of a 1:1 call's crew member; MeetingView draws it and hands it to the avatar.
  // Listening is the open mic only: armed, its microphone open, and a speech model to hear it ('idle' and 'error' are
  // the states in which the controller's capture is lost). ``ttsActive`` also closes its echo gate (``canListen``);
  // speech that names another member does not, and words said then are taken, so Listening stays. A press-to-talk is
  // not claimed: nothing says when it hears.
  const oneToOneCall = meetingActive && meetingParticipantIds.length < 2;
  const captureLive = micStatus.state === 'open' && sttStatus.state !== 'idle' && sttStatus.state !== 'error';
  const { status: callStatus, beginTurn, settleTurn } = useCallStatus({
    inCall: oneToOneCall,
    threadId: activeThreadId ?? null,
    speaking: ttsActive && ttsOwn,
    micHears: callMicOn && captureLive && !ttsActive,
    sending,
  });
  // AD-1058: Teams-style call control. The CallMenu (top of a 1:1 crew chat)
  // starts a call straight from a fresh chat — no message needed.
  // ``handleStartCall`` ensures the canonical 1:1 thread (get-or-create: the SAME
  // thread the first DM resolves to, so nothing forks), flips meeting_active, and
  // — for a video call — starts the shared camera; ``handleEndCall`` clears the
  // flag + stops the camera. Honest-degrade: a null thread aborts quietly.
  const [callBusy, setCallBusy] = useState(false);
  // AD-1062: proactive call-open greeting. ``greetedThreadsRef`` makes it once-per-call — the thread id is
  // recorded when the call's greeting is decided and cleared on End and, since BF-1027 review round 2, at a Start
  // pressed while this view's copy of the thread is not live, so a new call decides again but a mid-call re-render
  // does not. Whether a new call greets: BF-1023, in ``triggerCallGreeting``.
  // ``greetTokenRef`` is the "yield if the Captain speaks first" guard: sendText
  // bumps it on every Captain send, so a greeting still generating when the
  // Captain has already spoken is dropped (no double-greeting / no talking over).
  const greetedThreadsRef = useRef<Set<string>>(new Set());
  const greetTokenRef = useRef(0);
  // BF-1027 (#1961, review round 1): a call can now end in another tab (the started/ended notice), so a view that
  // sees the call it shows end stops the camera, as its own End does. Whether the next Start greets is decided at
  // that Start (review round 2), because this view may have shown another thread when the call ended.
  const liveCallThreadRef = useRef<string | null>(null);
  useEffect(() => {
    const ended = !meetingActive && liveCallThreadRef.current !== null && liveCallThreadRef.current === activeThreadId
      ? liveCallThreadRef.current
      : null;
    liveCallThreadRef.current = meetingActive && activeThreadId ? activeThreadId : null;
    if (ended === null) return;
    void stopCameraStream(); // BF-1027 R1: as this view's own End stops it
  }, [meetingActive, activeThreadId]);
  const triggerCallGreeting = useCallback(async (tid: string) => {
    if (!tid || greetedThreadsRef.current.has(tid)) return;
    const requestAgentId = agentId;
    greetedThreadsRef.current.add(tid);
    // BF-1023 (#1956): a call opened soon after this thread's last Captain or agent message continues it, so it
    // opens without a greeting (callGreetingRecency.ts). Read at the Start, from the transcript this view holds.
    if (hasRecentExchange(useStore.getState().threadMessages.get(tid), Date.now())) return;
    const token = greetTokenRef.current;
    try {
      // BF-1102 (#2034 F9): the page's crew-scope token. A refused greeting opens the call quietly, as any failed
      // greeting does (the checks below).
      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, { message: CALL_OPEN_TRIGGER, system_trigger: true, thread_id: tid });
      const data = await res.json();
      // Yield-if-you-speak-first: the Captain sent a message while the greeting
      // was generating -> drop it (their real turn already has the agent's
      // attention; greeting on top would talk over the answer).
      if (token !== greetTokenRef.current) return;
      const reply = (data?.response as string) || '';
      // Honest-degrade: an empty/error/system reply means the call just opens
      // quietly rather than emitting a placeholder.
      if (!reply || reply.startsWith('(') || data?.system === true) return;
      useStore.getState().addAgentMessage(requestAgentId, 'agent', reply);
      useStore.getState().appendThreadMessage(tid, {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        role: 'agent',
        text: reply,
        timestamp: Date.now() / 1000,
        authorId: requestAgentId,
      });
      const greetingMsg: AgentProfileMessage = {
        id: '', role: 'agent', text: reply, timestamp: 0, authorId: requestAgentId,
      };
      // BF-718: claim before speaking. The transcript effect may already have
      // spoken this greeting if the server's append beat this response back.
      if (
        claimSpeech(speechLedgerRef.current, speechScopeKey(tid, requestAgentId), greetingMsg)
        && isOutputAudioEnabledNow(requestAgentId, tid)
      ) {
        speechInFlightRef.current.add(speechKeyFor(greetingMsg, requestAgentId));
        // AD-1291: a call greeting is a live conversational turn, so it
        // pre-empts queued narration rather than waiting behind it.
        speakResponse(
          stripMarkdownForSpeech(reply), voiceProfile ?? undefined, requestAgentId,
          undefined, 'interactive', speechOwner,
        );
      }
    } catch {
      // Honest-degrade: a failed greeting just means the call opens quietly.
    }
  }, [agentId, voiceProfile, speechOwner]);
  const handleStartCall = useCallback(async (video: boolean) => {
    if (callBusy) return;
    setCallBusy(true);
    try {
      let tid = activeThreadId;
      if (!tid) {
        const thread = await getOrCreateAgentThread(agentId);
        if (!thread) return;
        useStore.getState().setChatThread(thread);
        useStore.getState().setThreadForAgent(agentId, thread.id);
        tid = thread.id;
      }
      // BF-1027 (#1961, review round 2): a Start pressed while this view's copy of the thread is not live begins a
      // new call, so the greeting is owed again, whatever ended the last one: this view's End, another tab's, or an
      // End this mount never saw because it showed another thread at the time (the persistent CompactApp mount).
      if (!isCallLiveNow(tid)) greetedThreadsRef.current.delete(tid);
      const updated = await setMeetingActive(tid, true);
      // BF-1027: starting the call here is the Captain choosing this tab to play it, while this mount still shows
      // that thread (review round 1). Before the store update, which renders the call live.
      if (updated && updated.metadata?.meeting_active) claimStartedCall(tid);
      if (updated) useStore.getState().setChatThread(updated);
      if (video) void startCameraStream();
      // AD-1062: greet once the call surface is live (1:1 only — the CallMenu
      // that invokes this is gated to <2 crew participants).
      void triggerCallGreeting(tid);
    } finally {
      setCallBusy(false);
    }
  }, [activeThreadId, agentId, callBusy, triggerCallGreeting, claimStartedCall, isCallLiveNow]);
  const handleEndCall = useCallback(async () => {
    if (callBusy || !activeThreadId) return;
    setCallBusy(true);
    try {
      const updated = await setMeetingActive(activeThreadId, false);
      if (updated) useStore.getState().setChatThread(updated);
      void stopCameraStream();
      // AD-1062: clear the once-per-call flag, so the next call decides its greeting again (BF-1023).
      greetedThreadsRef.current.delete(activeThreadId);
    } finally {
      setCallBusy(false);
    }
  }, [activeThreadId, callBusy]);
  // The call control shows for a 1:1 crew chat (groups keep the GroupChatHeader
  // toggle). A 1:1 has <2 crew participants (0 before its thread exists).
  const showCallMenu = !!agentsMap.get(agentId)?.isCrew && meetingParticipantIds.length < 2;
  // AD-952: the agent currently "typing" a group reply (progressive reveal).
  // Drives the TypingIndicator bubble; threadId-guarded so it only shows in the
  // thread it belongs to.
  const typingAgent = useStore((s) => s.typingAgent);
  // AD-984a: meeting-mode chat visibility. When a meeting is active and this is
  // false, the transcript message-list is hidden (avatars + voice only). Only
  // applies while meetingActive; outside a meeting the chat always shows.
  const meetingChatVisible = useStore((s) => s.meetingChatVisible);
  const showTranscript = !(meetingActive && !meetingChatVisible);
  // AD-984b: condensed transcript. While a meeting is active AND the chat is
  // shown, the transcript shrinks to a capped, scrollable strip so the avatar
  // gallery stays the focus (no message dropped — only the container shrinks).
  const meetingCondensed = meetingActive && meetingChatVisible;

  // AD-984c: interruptible auto-scroll. The scroll container ref + a
  // pinned-to-bottom ref let the auto-scroll effect move the view ONLY when the
  // Captain is already at the bottom — so a new message never yanks them down
  // while they are reading an earlier turn. Starts pinned (fresh view).
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const pinnedToBottomRef = useRef(true);

  // AD-1056 / BF-664: scroll management. Context switches, transcript remounts,
  // initial history, and replacement/bulk loads snap INSTANTLY. Ordinary and
  // bounded equal-count appends animate only when immediate tail continuity
  // proves that one new message followed the previously observed tail.
  const scrollStateRef = useRef<{
    key: string;
    count: number;
    tailId: string | null;
    visible: boolean;
  }>({ key: '', count: 0, tailId: null, visible: false });
  useEffect(() => {
    const key = `${agentId}::${activeThreadId ?? ''}`;
    const st = scrollStateRef.current;
    const switched = st.key !== key;
    const prevCount = switched ? 0 : st.count;
    const prevTailId = switched ? null : st.tailId;
    const remounted = !switched && !st.visible && showTranscript;
    const penultimateTailId = messages[messages.length - 2]?.id ?? null;
    const previousTailContinues = currentTailId !== prevTailId
      && prevTailId !== null
      && penultimateTailId === prevTailId;
    // Visibility and revisions advance even while the transcript DOM is hidden,
    // so showing it later is a remount rather than a replay of hidden appends.
    scrollStateRef.current = {
      key,
      count: messages.length,
      tailId: currentTailId,
      visible: showTranscript,
    };
    if (!showTranscript) return;
    // AD-1075: the Captain's own send ALWAYS follows to the bottom (don't leave
    // their just-sent message above the fold); an agent message follows only
    // when they're already pinned (don't yank them off an earlier turn). The
    // decision is pure + unit-tested; the DOM scroll targets the CONTAINER's
    // scrollHeight (the true bottom) after a rAF, so a message that reflows
    // (markdown / an artifact card) doesn't land the scroll a little short -
    // the BF the Captain hit on send + receive.
    const lastRole = currentTailRole;
    const lastFromSelf = lastRole === 'user' || lastRole === 'captain';
    const decision = decideScrollOnUpdate({
      switched, remounted, prevCount, count: messages.length,
      prevTailId, tailId: currentTailId, previousTailContinues,
      pinned: pinnedToBottomRef.current, lastFromSelf,
    });
    if (decision.jump) {
      pinnedToBottomRef.current = true;
      const el = scrollContainerRef.current;
      if (el) el.scrollTop = el.scrollHeight;
      else messagesEndRef.current?.scrollIntoView({ behavior: 'auto' });
      return;
    }
    if (decision.follow) {
      if (lastFromSelf) pinnedToBottomRef.current = true;
      const frameId = requestAnimationFrame(() => {
        const c = scrollContainerRef.current;
        if (!c) { messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }); return; }
        // Guard scrollTo: jsdom (tests) does not implement it — fall back to the
        // scrollTop assignment the bulk path uses (a no-op there; real in-browser).
        if (typeof c.scrollTo === 'function') c.scrollTo({ top: c.scrollHeight, behavior: 'smooth' });
        else c.scrollTop = c.scrollHeight;
      });
      return () => cancelAnimationFrame(frameId);
    }
  }, [messages.length, currentTailId, agentId, activeThreadId, showTranscript]);

  // AD-1075: independently resize the meeting transcript. In a meeting the
  // avatar gallery (MeetingView) is flex:1 and the transcript was a fixed
  // condensed strip - so shrinking the avatars (AD-974) left dead space the
  // chat couldn't reclaim. A draggable divider above the transcript lets the
  // Captain grab the top of the chat and make it taller; the gallery shrinks +
  // scrolls. Clamped + persisted (survives reopen); mirrors the AD-974 handle.
  const [meetingChatHeight, setMeetingChatHeight] = useState<number>(loadMeetingChatHeight);
  const meetingChatHeightRef = useRef(meetingChatHeight);
  useEffect(() => { meetingChatHeightRef.current = meetingChatHeight; }, [meetingChatHeight]);
  const onChatResizeMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = meetingChatHeightRef.current;
    const onMove = (ev: MouseEvent) => {
      // Drag UP (clientY decreases) -> a taller chat (the gallery yields space).
      const next = clampMeetingChatHeight(startH + (startY - ev.clientY));
      meetingChatHeightRef.current = next;
      setMeetingChatHeight(next);
    };
    const onUp = () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
      try { localStorage.setItem(MEETING_CHAT_HEIGHT_KEY, String(meetingChatHeightRef.current)); } catch { /* Tier-2 */ }
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  }, []);

  // BF-293: reset the empty-transcript counter when the agent replies so
  // the whisperStt fallback isn't surprise-triggered by stale empty
  // results from earlier conversational rounds. Counter still resets on
  // agent-switch (line ~106), on a successful browser-SR transcript
  // (line ~831), and when the fallback fires (line ~807); this closes
  // the cross-turn gap.
  useEffect(() => {
    if (currentTailRole === 'agent') {
      emptyTranscriptCountRef.current = 0;
    }
  }, [currentTailId, agentId, activeThreadId]);

  // AD-430b: Fetch cross-session memories on mount
  // BF-1108 (#2034 F264): the read carries the page's crew-scope token. A read belongs to one agent: when the agent
  // changes or the view unmounts, the earlier agent's seeds are dropped and a later answer to its read is ignored.
  useEffect(() => {
    let seedReadLive = true;
    crewScopeFetch(`/api/agent/${agentId}/chat/history`)
        .then(r => r.json())
        .then(data => { if (seedReadLive) setSeedMemories(data.memories || []); })
        .catch(() => {});  // Non-critical
    return () => {
      seedReadLive = false;
      setSeedMemories([]);
    };
  }, [agentId]);

  // AD-938/AD-1133: load the real transcript on open and repair it only for
  // the currently owned room. Failed or stale repair retains cached messages.
  useEffect(() => {
    if (!activeThreadId) return;
    void refreshThreadTranscript();
    return () => {
      transcriptRequestRef.current += 1;
      transcriptPendingRef.current.delete(activeThreadId);
    };
  }, [activeThreadId, refreshThreadTranscript]);

  useEffect(() => {
    const command = liveThreadRefresh;
    if (command !== null && command.threadId === activeThreadId) {
      // BF-718: remember this id BEFORE the fetch. The reload it triggers may
      // be coalesced into an in-flight seeding load whose response already
      // contains the row, and seeding must not swallow it.
      speechLiveIdsRef.current.add(command.requestId);
      void refreshThreadTranscript(command.requestId);
    } else if (command !== null) {
      // BF-720 gate 5. Routine when several chat surfaces are mounted -- only
      // one of them owns the thread. It matters only when NO surface accepted
      // the command, which the drop log makes visible by omission of a
      // corresponding refresh.
      useStore.getState().recordLiveDrop(
        'thread_mismatch', 'chat_thread_message_appended', command.threadId,
        `surface_thread=${activeThreadId ?? 'none'}`,
      );
    }
  }, [activeThreadId, liveThreadRefresh, refreshThreadTranscript]);

  useEffect(() => {
    if (activeThreadId && liveRepairEpoch > 0) {
      void refreshThreadTranscript();
    }
  }, [activeThreadId, liveRepairEpoch, refreshThreadTranscript]);

  // BF-718: an utterance has ended, so nothing is waiting on it any more.
  // Cleared per AGENT rather than per utterance, deliberately, even though
  // BF-767 now publishes `utterance_id` on the event and the completion
  // listener below correlates on it. This set is keyed by (agent, content) and
  // has no utterance id to match against — the key is minted before
  // `speakResponse` is called, and on the lost-claim path it is never called
  // here at all. Erring toward "not speaking" keeps a missed correlation from
  // stranding the conversation controller, which is the opposite of the
  // failure BF-767 fixes. Over-clearing here is not free (BF-918, #1626: R20):
  // clearing another same-agent key lets a later lost claim on that key skip
  // its wait and complete the turn while that utterance still plays. The
  // alternative is worse:
  // over-matching there ended the wrong turn.
  // BF-918 (#1626, review round 2): or it was dropped. A dispatched utterance that
  // lost the device before any of its audio started ends with 'dropped'
  // (`cancelled-before-audio`), never 'end', and a pre-empted or flushed entry
  // never played at all. Keeping its key made a later identical answer wait on an
  // 'end' that nothing would emit. Same per-agent rule, same direction of error (R20).
  useEffect(() => onSpeechEvent((event) => {
    if (event.type !== 'end' && event.type !== 'dropped') return;
    const ended = event.agent_id;
    for (const key of [...speechInFlightRef.current]) {
      if (!ended || key.startsWith(`agent\u0000${ended}\u0000`)) {
        speechInFlightRef.current.delete(key);
      }
    }
  }), []);

  // BF-718: speak a message because of what it IS, not because of how it got
  // here. A promoted turn's report (AD-1165) is appended server-side and
  // arrives over the WebSocket, so it never passed through the send round trip
  // that used to do the speaking — the Captain heard every ordinary reply and
  // silence for the background report saying the work had landed.
  //
  // This speaker and the other three share the ledger's claim, so an ordinary
  // reply is spoken exactly once whichever of them sees it first.
  //
  // The ONE deferral is a room the AD-921 sequencer actually serves. That
  // predicate has to match `sendText`'s group routing EXACTLY (>= 2 crew
  // participants) rather than the UI's broader `isGroupChat`, which also counts
  // an agent-created single-crew room: classifying a room as group here while
  // the send path treats it as a 1:1 hands WS-first messages to nobody and
  // makes audibility depend on network ordering. A live 1:1 CALL is likewise
  // NOT deferred — `speakMeetingReplies` is only ever handed group fan-out
  // replies, so deferring a call would silence it entirely.
  // `isOutputAudioEnabledNow` already resolves call audio for that case.
  const defersToMeetingSequencer = meetingParticipantIds.length >= 2;
  const deferredSpeechRef = useRef({ scopeKey: '', ids: new Set<string>() });
  const groupSpeechEpochRef = useRef(0);
  // BF-1025 S2a (#1959): shared with a press that stops speech. A group call's speech batch stops at its next
  // reply (its `ownsSpeech` reads this epoch), and the thread's typing or speaking beat clears.
  const endGroupSpeech = useCallback((threadKey: typeof activeThreadId): void => {
    groupSpeechEpochRef.current += 1;
    const state = useStore.getState();
    if (state.typingAgent?.threadId === threadKey) {
      state.setTypingAgent(null);
    }
  }, []);
  useEffect(() => () => endGroupSpeech(activeThreadId), [activeThreadId, meetingActive, callAudioEnabled, endGroupSpeech]);
  // BF-1025 S2b-2 (#1959): nothing of this agent plays now, so BF-300's gate opens and the call's echo gate with it
  // (``canListen`` reads ``ttsActiveRef``), also where no 'end' came. Shared by a press after a stop and a barge-in.
  const openSpeechGate = useCallback((): void => {
    if (ttsWatchdogRef.current !== null) {
      clearTimeout(ttsWatchdogRef.current);
      ttsWatchdogRef.current = null;
    }
    ttsActiveRef.current = false;
    setTtsActive(false);
  }, []);
  // BF-1025 S2b-2 (#1959): the open mic's detector heard the Captain over this agent's reply in a 1:1 call, or (S2b-4)
  // over a crew reply in a group call. The open mic is already listening and his utterance is in progress, so no press
  // follows and nothing waits for an 'end'.
  const stopSpeechForBargeIn = useCallback((): void => {
    // BF-1025 S2b-4: a crew batch is speaking (only a group send starts one): the whole room stops.
    if (speakingAgentIdRef.current != null) {
      stopMeetingReplies(); // BF-1025 S2b-4: no later reply is spoken, the replies show as text, the speaker clears
      endGroupSpeech(transcriptOwnerRef.current.threadId); // BF-1025 S2b-4: an earlier send's answer is not spoken; the speaking beat clears
    }
    stopSpeaking(); // BF-1025 S2b-2: the reply stops at once; no press follows
    openSpeechGate(); // BF-1025 S2b-2: a stop between two sentences sends no 'end' (R25)
  }, [openSpeechGate, endGroupSpeech, stopMeetingReplies]);
  // BF-1025 S2a: a press while speech plays stops it, then presses again once it has ended.
  const stopSpeechThenPress = useCallback((): void => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let unsubscribe = (): void => undefined;
    const cancel = (): void => {
      clearTimeout(timer);
      unsubscribe();
      if (pressWaitRef.current === cancel) pressWaitRef.current = null;
    };
    const press = (): void => {
      cancel();
      openSpeechGate(); // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came
      pressAfterStopRef.current = true;
      try {
        micButtonRef.current?.click();
      } finally {
        pressAfterStopRef.current = false;
      }
    };
    pressWaitRef.current = cancel;
    timer = setTimeout(press, PRESS_STOP_SETTLE_MS);
    unsubscribe = onSpeechEvent((event) => {
      if (event.type === 'start') {
        // Speech that starts while the press waits is stopped too, once this event has reached every listener.
        queueMicrotask(() => { if (pressWaitRef.current === cancel) stopSpeaking(); });
        return;
      }
      if (event.type !== 'end') return;
      clearTimeout(timer);
      timer = setTimeout(press, 0); // in its own task, after the event that ended the speech
    });
    endGroupSpeech(activeThreadId);
    if (speakingAgentIdRef.current != null) stopMeetingReplies(); // BF-1025 S2b-4: the batch ends now, also where no 'end' comes (R32)
    stopSpeaking();
  }, [activeThreadId, endGroupSpeech, openSpeechGate, stopMeetingReplies]);

  // BF-764 / AD-1291: a refresh that admits two or more arrivals used to speak
  // them in one synchronous pass, and `speakResponse` CANCELLED in-flight audio
  // before it started -- so the earlier utterances began and were immediately
  // truncated. BF-764 answered that with a queue HERE; AD-1291 moved the same
  // ownership into `voice.ts`'s arbiter, where it covers every current
  // `speakResponse` producer rather than this component's arrivals alone.
  // `speakResponse` is now an ENQUEUE, so speaking a burst in one pass is
  // exactly what serialises it, and the component-local drain that used to wrap
  // it has been retired (#1340).
  //
  // The one property that does NOT follow from enqueueing is end-of-life: an
  // unmounted tab must not keep speaking its backlog at a Captain who has
  // already navigated away. Scoped to THIS SURFACE because the arbiter's queue
  // is shared -- an unscoped flush would silence a sibling surface's backlog
  // too. The scope key is the mount's own id, not `agentId`: in a room the
  // fan-out writes a per-agent `authorId` into this tab's transcript, and the
  // arrivals effect below speaks each in its author's voice, so an
  // agent-keyed flush walked straight past the very entries a group surface
  // had queued (#1340).
  useEffect(() => () => {
    flushSpeechQueue('profile-chat-unmount', speechOwner);
  }, [speechOwner]);

  useEffect(() => {
    const scopeKey = speechScopeKey(activeThreadId, agentId);
    const firstSight = markScopeSeen(speechLedgerRef.current, scopeKey);
    const seed = firstSight || speechSeedScopesRef.current.delete(scopeKey);
    if (deferredSpeechRef.current.scopeKey !== scopeKey) {
      deferredSpeechRef.current = { scopeKey, ids: new Set<string>() };
    }
    const deferredIds = deferredSpeechRef.current.ids;
    const projectedMessages = messages.slice(-200);
    const projectedIds = new Set(projectedMessages.map(msg => msg.id));
    for (const id of deferredIds) {
      if (!projectedIds.has(id)) deferredIds.delete(id);
    }
    if (defersToMeetingSequencer && meetingActive) {
      const historicalMessages = projectedMessages.filter(msg => seed
        && !speechLiveIdsRef.current.has(msg.id) && !deferredIds.has(msg.id));
      admitMessages(speechLedgerRef.current, scopeKey, historicalMessages, {
        seed: true, defaultAuthorId: agentId,
      });
      for (const msg of projectedMessages) {
        if (!seed || speechLiveIdsRef.current.has(msg.id)) {
          deferredIds.add(msg.id);
          speechLiveIdsRef.current.delete(msg.id);
        }
      }
      return;
    }
    admitMessages(speechLedgerRef.current, scopeKey,
      projectedMessages.filter(msg => deferredIds.has(msg.id)), {
        seed: true, defaultAuthorId: agentId,
      });
    deferredIds.clear();
    const arrivals = admitMessages(speechLedgerRef.current, scopeKey, messages, {
      seed, defaultAuthorId: agentId, liveIds: speechLiveIdsRef.current,
    });
    for (const msg of arrivals) speechLiveIdsRef.current.delete(msg.id);
    if (defersToMeetingSequencer) return;
    for (const msg of arrivals) {
      const author = msg.authorId || agentId;
      if (!isOutputAudioEnabledNow(author, activeThreadId ?? undefined)) continue;
      speechInFlightRef.current.add(speechKeyFor(msg, agentId));
      // BF-766: `msg.emotion` is undefined for rows persisted before the
      // server carried it, which speakResponse omits exactly as before.
      // AD-1291: 'narration' -- this text is already rendered in the
      // transcript, so a live turn may pre-empt it rather than wait behind it.
      speakResponse(
        stripMarkdownForSpeech(msg.text),
        voiceProfile ?? undefined,
        author,
        msg.emotion,
        'narration',
        speechOwner,
      );
    }
  }, [
    messages, activeThreadId, agentId, defersToMeetingSequencer, meetingActive,
    isOutputAudioEnabledNow, voiceProfile, speechOwner,
  ]);

  // AD-795: Hydrate the input from a pending chat draft (set by the
  // Compact-mode starter chips). Subscribes via a selector so the effect
  // only fires when this agent's draft changes. The store action clears
  // the draft once we've consumed it so navigating away and back doesn't
  // re-populate the field.
  const launcherOpen = useStore(state => state.chatsOpen);
  useEffect(() => {
    if (!launcherOpen && (!document.activeElement || document.activeElement === document.body)) {
      textInputRef.current?.focus();
    }
  }, [agentId, activeThreadId, launcherOpen]);

  const pendingDraft = useStore((s) => s.chatDrafts[agentId] ?? '');
  const consumeChatDraft = useStore((s) => s.consumeChatDraft);
  useEffect(() => {
    if (!pendingDraft) return;
    const text = consumeChatDraft(agentId);
    if (!text) return;
    setInput(text);
    // Defer focus to the next tick so React has applied the value.
    queueMicrotask(() => {
      const el = textInputRef.current;
      if (el) {
        el.focus();
        try { el.setSelectionRange(text.length, text.length); } catch { /* ignore */ }
      }
    });
  }, [agentId, pendingDraft, consumeChatDraft, setInput]);

  // AD-718: Fetch per-agent voice profile (Tier-2 log-and-degrade on failure).
  // Refetches when ProfileInfoTab dispatches `voice-profile-updated` for this agent.
  useEffect(() => {
    let cancelled = false;
    const load = () => {
      fetch(`/api/agent/${agentId}/profile`)
        .then(r => r.ok ? r.json() : null)
        .then(data => { if (!cancelled && data?.voiceProfile) setVoiceProfile(data.voiceProfile); })
        .catch(() => {});
    };
    load();
    const handler = (e: Event) => {
      const detail = (e as CustomEvent).detail as { agentId?: string } | undefined;
      if (!detail || detail.agentId === agentId) load();
    };
    window.addEventListener('voice-profile-updated', handler);
    return () => {
      cancelled = true;
      window.removeEventListener('voice-profile-updated', handler);
    };
  }, [agentId]);

  // BF-292: sendText reads message body from the ``textArg`` parameter, NOT
  // from the ``input`` state. PTT paths call ``setInput(text)`` then schedule
  // a setTimeout; at scheduling time React has not re-rendered, so any
  // callback that reads ``input`` from closure would see ``''`` and bail at
  // the guard below. By taking the text as an argument we capture the
  // transcript at call-time and bypass the stale-closure race.
  // ``input`` is intentionally NOT in the deps array — it is not read here.
  // AD-1434: ``spoken`` marks recognized speech, whose words a call shows as heard.
  const sendText = useCallback(async (textArg: string, spoken = false) => {
    const requestAgentId = agentId;
    const text = textArg.trim();
    if ((!text && pendingAttachments.length === 0) || sending || progressSendRef.current) return;
    const destinationState = useStore.getState();
    let requestThreadId = resolveProfileThreadId(
      threadId, destinationState.activeProfileThreadId, destinationState.threadIdByAgent, requestAgentId,
    );
    const groupThreadId = requestThreadId;
    const destinationThread = groupThreadId ? destinationState.chatThreads.get(groupThreadId) : undefined;
    let associationOwner: typeof progressOwnerRef.current | null = null;
    let associationKey: string | null = null;
    let associationRevision = 0;
    // BF-1027 (review round 3): only where an election exists; without Web Locks a reply speaks as before.
    const callElectionSupported = callSpeaker().role(null) !== 'unsupported';
    let unheldThreadId: string | null = null;
    let unheldView: AD791aChatThreadView | null = null;
    setInput('');
    setSending(true);
    setCrewScopeNotice(null); // BF-1102: a new attempt; a refusal of it shows its own notice
    const crewScopeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this send is now the latest attempt
    // AD-1062: the Captain spoke — invalidate any in-flight call-open greeting so
    // it yields to this real turn instead of double-greeting / talking over.
    greetTokenRef.current += 1;
    const sendGeneration = greetTokenRef.current;
    // BF-1027: a send into a live call is the Captain choosing this tab, so this tab plays the call from now on.
    if (groupThreadId && isCallLiveNow(groupThreadId)) callSpeaker().takeOver(groupThreadId);

    // AD-430b: Capture conversation history BEFORE adding current message
    const conv = useStore.getState().agentConversations.get(requestAgentId);
    const history = historyTurns(conv?.messages) // BF-1111 (#2034 F268): the turns only
        .map(m => ({
            role: m.role === 'user' ? 'user' : 'agent',
            text: m.text,
        }));

    // Prepend seed memories on first message (no prior conversation)
    const fullHistory = conv?.messages?.length ? history : [...seedMemories, ...history];

    // Compose display text including attachment filenames (so the user sees
    // their own message with the attachments listed).
    const attachmentSummary = pendingAttachments.length
      ? '\n\n' + pendingAttachments.map(a => `[attached: ${a.filename || a.attachment_id}]`).join('\n')
      : '';
    const displayText = (text || '(attachment)') + attachmentSummary;

    const attachmentIds = pendingAttachments.map(a => a.attachment_id);
    const attachmentFilenames = Object.fromEntries(pendingAttachments.flatMap(attachment => {
      if (!attachment.filename || !/^[0-9a-f]{64}$/.test(attachment.attachment_id)) return [];
      const basename = (attachment.filename.split(/[\\/]/).pop() ?? '')
        .replace(/[\x00-\x1f\x7f<>:"|?*]/g, '').trim();
      const encoder = new TextEncoder();
      let label = '';
      let byteLength = 0;
      for (const character of basename) {
        const length = encoder.encode(character).length;
        if (byteLength + length > 255) break;
        byteLength += length;
        label += character;
      }
      return label && label !== '.' && label !== '..' ? [[attachment.attachment_id, label]] : [];
    }));
    setPendingAttachments([]);

    if (!requestThreadId
      && useSettingsStore.getState().snapshot?.config?.agentic_loop?.event_correlation_enabled === true) {
      const attempt = { owner: progressOwnerRef.current, controller: new AbortController() };
      progressSendRef.current = attempt;
      associationOwner = attempt.owner;
      associationKey = attempt.owner.key;
      associationRevision = attempt.owner.revision;
      try {
        const serverThread = await requestProgressThread(
          signal => getOrCreateAgentThread(requestAgentId, signal), attempt.controller.signal, 1500,
        );
        if (!attempt.controller.signal.aborted && progressOwnerRef.current === attempt.owner
          && isProgressThread(serverThread) && serverThread.participants.includes(requestAgentId)) {
          requestThreadId = serverThread.id;
          associationKey = progressContextKey(requestAgentId, serverThread.id, JSON.stringify(serverThread.participants));
          associationRevision += 1;
          setProgressBinding({
            key: associationKey, repairEpoch: useStore.getState().liveRepairEpoch,
            participants: [...serverThread.participants],
          });
          useStore.getState().setChatThread(serverThread);
          useStore.getState().setThreadForAgent(requestAgentId, serverThread.id);
        }
      } finally {
        if (progressSendRef.current === attempt) progressSendRef.current = null;
      }
    }

    // AD-917: route Captain sends to the group fan-out path once the active
    // thread has >=2 crew participants. AD-914 fan-out fires ONLY on
    // POST /api/threads/{id}/messages with role=="captain"; the 1:1
    // /api/agent/{id}/chat path below stays byte-identical for solo threads.
    // AD-937: resolve via the same 3-way precedence as the reactive selector
    // so a group opened via the override routes the send to the group, not the
    // host's 1:1 (the override no longer lives in threadIdByAgent).
    if (groupThreadId) {
      const _thread = destinationThread;
      const _agents = destinationState.agents;
      const crewParticipantCount = (_thread?.participants ?? []).filter(
        (id) => id !== 'captain' && _agents.get(id)?.isCrew,
      ).length;
      if (_thread && crewParticipantCount >= 2) {
        const speechEpoch = groupSpeechEpochRef.current;
        const clientMessageId = globalThis.crypto?.randomUUID?.()
          ?? `${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
        useStore.getState().reconcileThreadMessage(groupThreadId, {
          id: `optimistic:${clientMessageId}`,
          threadId: groupThreadId,
          role: 'user',
          authorId: 'captain',
          optimistic: true,
          metadata: { client_message_id: clientMessageId },
          text: displayText,
          timestamp: Date.now() / 1000,
        });
        const setGroupTyping = (typing: Parameters<ReturnType<typeof useStore.getState>['setTypingAgent']>[0]): void => {
          const owner = transcriptOwnerRef.current;
          const state = useStore.getState();
          if (greetTokenRef.current !== sendGeneration || groupSpeechEpochRef.current !== speechEpoch) return;
          if (owner.agentId !== requestAgentId || owner.threadId !== groupThreadId) return;
          if (typing !== null || state.typingAgent?.threadId === groupThreadId) state.setTypingAgent(typing);
        };
        // AD-962 / AD-962a: fill the dead air before the first group reply.
        // AD-962a names the LIKELY first responder — if the Captain's message
        // directly addresses a crew participant by callsign ("@ezri ..." /
        // "Ezri, ..."), the beat reads "{callsign} is thinking…"; else the
        // AD-962 generic "The crew" beat (byte-identical fallback). Cosmetic
        // only — the real fan-out reply still arrives correctly regardless.
        const _firstResponder = resolveFirstResponder(text, _thread.participants ?? [], _agents);
        setGroupTyping(
          _firstResponder
            ? { threadId: groupThreadId, agentId: _firstResponder.agentId, callsign: _firstResponder.callsign, verb: 'thinking' }
            : { threadId: groupThreadId, agentId: '', callsign: 'The crew', verb: 'thinking' },
        );
        try {
          // ``body`` has min_length=1 on AppendMessageRequest, so attach-only
          // sends MUST carry the '(attachment)' placeholder or the POST 422s.
          // BF-1108 (#2034 F266): the page's crew-scope token.
          const res = await jsonPost(`/api/threads/${groupThreadId}/messages`, {
            author_id: 'captain',
            role: 'captain',
            body: text || '(attachment)',
            attachment_ids: attachmentIds,
            ...(Object.keys(attachmentFilenames).length > 0 ? { attachment_filenames: attachmentFilenames } : {}),
            metadata: { client_message_id: clientMessageId },
          });
          if (!res.ok) {
            // BF-1108: of the answers that are not OK, only a 401 or 403 is read; a crew-scope refusal is the error line below.
            const groupRefusal = [401, 403].includes(res.status) ? crewScopeRefusal(res.status, await readJson(res)) : null;
            setGroupTyping(null);
            const state = useStore.getState();
            state.setThreadMessages(groupThreadId, (state.threadMessages.get(groupThreadId) ?? [])
              .filter(message => !(message.optimistic && message.id === `optimistic:${clientMessageId}`)));
            state.updateComposerDraft(composerOwner, draft => ({
              ...draft,
              text: draft.text || text,
              attachments: [
                ...draft.attachments,
                ...pendingAttachments.filter(attachment => !draft.attachments.some(existing => existing.attachment_id === attachment.attachment_id)),
              ],
              error: groupRefusal ?? (pendingAttachments.length > 0
                ? 'Message not sent. Attachments retained for retry.' : 'Message not sent. Draft retained for retry.'),
            }));
            return;
          }
          useStore.getState().addAgentMessage(requestAgentId, 'user', displayText);
          const data = await res.json();
          setAttachError(null);
          const captainRow = captainReplyToMessage(data, groupThreadId, clientMessageId, useStore.getState().agents);
          if (captainRow) useStore.getState().reconcileThreadMessage(groupThreadId, captainRow);
          // AD-914 returns {**msg.to_dict(), per_agent_replies: [{agent_id,
          // callsign, text}]}. Render each reply as an agent message; v1
          // attribution is a callsign prefix on the shared conversation.
          const receivedReplies: StaggerReply[] = Array.isArray(data?.per_agent_replies) ? data.per_agent_replies : [];
          const replyRows = new Map<StaggerReply, AgentProfileMessage>();
          const replies: StaggerReply[] = [];
          for (const receipt of receivedReplies) {
            const row = groupReplyToMessage(receipt, groupThreadId, useStore.getState().agents, () => ({
              id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
              timestamp: Date.now() / 1000,
            }));
            if (!row) continue;
            useStore.getState().addAgentMessage(requestAgentId, 'agent', row.text, { message: row });
            const displayed = useStore.getState().threadMessages.get(groupThreadId)
              ?.some((message) => message.id === row.id);
            if (displayed) {
              useStore.getState().reconcileThreadMessage(groupThreadId, row);
            }
            const reply = { ...receipt, text: row.text };
            replyRows.set(reply, row);
            replies.push(reply);
          }
          // AD-960: the replies are in — release the composer NOW so the
          // Captain can read at a comfortable pace (and reply) WHILE the
          // AD-952 progressive reveal paces the crew responses in the
          // background, rather than locking the input for the whole
          // (now human-speed) reveal. The reveal below is still awaited so
          // the meeting-voice call keeps its ordering; the input is simply
          // no longer gated on it. The `finally` setSending(false) remains a
          // harmless idempotent safety for the error path.
          setSending(false);
          // AD-962: the first reply has arrived — clear the generic "the crew
          // is thinking" beat. The text path's revealRepliesProgressively below
          // immediately re-sets a per-agent "{callsign} is typing" beat; the
          // meeting path leaves it cleared (AD-921 voice + AD-923 speaking
          // indicator pace the crew there).
          setGroupTyping(null);
          const appendReply = (reply: StaggerReply): void => {
            const row = replyRows.get(reply);
            if (row) useStore.getState().reconcileThreadMessage(groupThreadId, row);
          };
          const settleReplyDisplay = (): void => {
            for (const row of replyRows.values()) {
              useStore.getState().reconcileThreadMessage(groupThreadId, row);
              useStore.getState().addAgentMessage(requestAgentId, 'agent', row.text, { message: row });
            }
          };
          // AD-952 + AD-976 (BF-618): human response dynamics. Reveal the
          // replies one at a time behind a "{callsign} is typing" beat — the
          // synchronous all-at-once dump is the clearest group-chat bot tell.
          // BF-618: meetings use this SAME progressive (timer-paced) reveal as
          // text chat. The earlier AD-976 attempt coupled the text reveal to the
          // TTS ``speakingAgentId`` events; when speech fired fast or didn't
          // pace (cold Piper / muted / autoplay-blocked), the reveals burst to
          // all-at-once — exactly the Captain-reported regression. Timer-paced
          // progressive reveal has built-in inter-reply spacing and CANNOT
          // burst, so the text is always paced whether or not voice is audible.
          // BF-621: when a meeting is live AND call audio is ON, the Captain
          // wants to HEAR each reply, THEN see it pop into the chat. The voice
          // sequencer (AD-921) is the single clock — it awaits each utterance —
          // so driving the reveal off its per-utterance completion makes text
          // strictly follow speech (no drift, no burst: the BF-618 failure was a
          // SEPARATE timer racing the voice, not the voice itself). The label
          // reads "{callsign} is speaking…" for the duration of each utterance,
          // then clears and the spoken text lands. When audio is OFF/muted (or
          // this is text chat) we keep the AD-960 timer-paced reveal.
          // Exact word-level karaoke sync remains forward marker AD-976a (needs
          // Piper streaming timing metadata).
          const _meetingThread = useStore.getState().chatThreads.get(groupThreadId);
          const _meetingLive = !!(
            _meetingThread?.metadata as Record<string, unknown> | undefined
          )?.meeting_active;
          // BF-1027: a tab that does not play this call reveals the replies as text, unspoken.
          const _callAudioOn = useStore.getState().callAudioEnabled
            && mayPlayCallAudio(callSpeaker().role(groupThreadId));
          const ownsSpeech = (): boolean => greetTokenRef.current === sendGeneration
            && groupSpeechEpochRef.current === speechEpoch
            && transcriptOwnerRef.current.agentId === requestAgentId
            && transcriptOwnerRef.current.threadId === groupThreadId;
          if (!ownsSpeech()) {
            settleReplyDisplay();
          } else if (_meetingLive && _callAudioOn) {
            // Voice-driven reveal: hear, then see. speakMeetingReplies is
            // fire-and-forget; the hooks set the "speaking" label as each agent
            // begins and reveal that agent's text the instant it finishes.
            speakMeetingReplies(replies as PerAgentReply[], {
              onBatchSettled: settleReplyDisplay,
              // BF-1027 (review round 1): the batch also stops at its next reply once another tab plays the call.
              shouldContinue: () => ownsSpeech() && mayPlayCallAudio(callSpeaker().role(groupThreadId)),
              claimSpeech: (reply) => {
                const row = replyRows.get(reply as StaggerReply);
                return !!row && claimSpeech(
                  speechLedgerRef.current, speechScopeKey(groupThreadId, requestAgentId), row, requestAgentId,
                );
              },
              onUtteranceStart: (r) => setGroupTyping({
                threadId: groupThreadId,
                agentId: r.agent_id,
                callsign: r.callsign ?? '',
                verb: 'speaking',
              }),
              onUtteranceEnd: (r) => {
                setGroupTyping(null);
                appendReply(r as StaggerReply);
              },
            });
          } else {
            await revealRepliesProgressively(replies.filter((reply) => {
              const row = replyRows.get(reply);
              return row && !useStore.getState().threadMessages.get(groupThreadId)
                ?.some((message) => message.id === row.id);
            }), {
              setTyping: (tt) => setGroupTyping(
                tt ? { threadId: groupThreadId, agentId: tt.agentId, callsign: tt.callsign } : null,
              ),
              appendReply,
              sleep: (ms) => new Promise<void>((resolve) => setTimeout(resolve, ms)),
            });
          }
        } catch {
          // AD-962: clear the thinking/typing indicator on the error path so it
          // never sticks after a failed send.
          setGroupTyping(null);
          useStore.getState().addAgentMessage(requestAgentId, 'agent', '(communication error)');
        } finally {
          setSending(false);
        }
        return;
      }
    }

    useStore.getState().addAgentMessage(requestAgentId, 'user', displayText);
    if (requestThreadId) {
      useStore.getState().appendThreadMessage(requestThreadId, {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        role: 'user',
        text: displayText,
        timestamp: Date.now() / 1000,
      });
    }

    // AD-1434: a turn of a live 1:1 call. It begins inside the `try`, so the `finally` below ends it on every path.
    let callTurn: number | null = null;
    let callReplied = false;
    try {
      if (groupThreadId && isCallLiveNow(groupThreadId)) callTurn = beginTurn(groupThreadId, spoken && text ? text : null);
      // AD-791a: round-trip the chat-thread ID so subsequent turns route
      // to the same thread on the server. ``threadIdByAgent`` is empty on
      // first turn; the server creates the implicit default and returns
      // ``thread_id`` on the response, which we cache back into the map.
      // AD-792 (Wave 195): explicit ``threadId`` prop wins over the
      // per-agent default in ``threadIdByAgent``. When the prop is
      // unset, behavior is unchanged from AD-791a.
      // AD-937: include the group override in the precedence (prop > override
      // > per-agent 1:1) so a send while viewing a group routes correctly.
      const knownThreadId = requestThreadId;
      const requestBody: Record<string, unknown> = {
        message: text || '(attachment)',
        history: fullHistory,
        attachment_ids: attachmentIds,
      };
      if (knownThreadId) requestBody.thread_id = knownThreadId;
      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, requestBody); // BF-1102: the page's crew-scope token
      const data = await res.json();
      // BF-1102 (#2034 F9): a refusal by the route's crew-scope check is the vessel's answer, not the agent's: the
      // notice above the composer, never the agent-authored '(no response)' below. BF-1111 (#2034 F268): so is a
      // policy refusal (BF-812), in a chat with or without an active thread.
      const policyDenial = policyDenialOf(data);
      const sendRefusal = crewScopeRefusal(res.status, data) ?? (policyDenial ? denialNotice(policyDenial) : null);
      if (sendRefusal !== null) {
        if (crewScopeAttemptRef.current !== crewScopeAttempt) return; // BF-1102: a newer send or open-mic turn owns the notice
        setCrewScopeNotice({ agentId: requestAgentId, text: sendRefusal });
        return;
      }
      const responseThreadId = typeof data?.thread_id === 'string' && data.thread_id.length > 0
        ? data.thread_id
        : knownThreadId;
      // AD-791a: capture the server-assigned thread_id (whether it's the
      // implicit default created on first turn or the same one echoed
      // back on subsequent turns). Tolerate missing field so older
      // backends keep working.
      const associationStillCurrent = associationOwner === null
        || (progressOwnerRef.current.key === associationKey
          && progressOwnerRef.current.revision === associationRevision);
      if (associationStillCurrent && typeof data?.thread_id === 'string' && data.thread_id.length > 0) {
        const _threadView = useStore.getState().chatThreads.get(data.thread_id);
        // BF-1027 (review rounds 3 and 4): the server answers a send without a thread with the agent's EXISTING
        // default (`get_or_create_default_for_agent`), whose call may already be live in another tab. A thread this
        // tab does not hold is read below; until the read settles this view is not pointed at it and nothing is
        // installed for it, so no effect of the view (the call join, the transcript load and its speech seed) acts on
        // it early.
        if (_threadView === undefined && callElectionSupported) unheldThreadId = data.thread_id;
        else useStore.getState().setThreadForAgent(requestAgentId, data.thread_id);
        // AD-794: when the response carries an updated thread title
        // (first-turn auto-name fired) or any other thread fields,
        // hydrate the local chatThreads map so the future sidebar
        // (AD-792) sees the rename without a full reload.
        if (typeof data?.title === 'string' && data.title.length > 0) {
          const _next = _threadView
            ? { ..._threadView, title: data.title, last_active_at: Date.now() / 1000 }
            : {
                id: data.thread_id,
                title: data.title,
                participants: [requestAgentId],
                created_at: Date.now() / 1000,
                last_active_at: Date.now() / 1000,
              };
          const _defer = _threadView === undefined && callElectionSupported;
          if (_defer) unheldView = _next;
          else useStore.getState().setChatThread(_next);
        }
      }
      // BF-1027 (#1961, review round 3): the reply landed in a thread this tab did not hold. Read it (bounded like the
      // send's own thread lookup) before anything decides this reply's speech; a send into a live call is the Captain
      // choosing this tab (E5), applied now that the call is known.
      const unheld = unheldThreadId;
      if (unheld !== null) {
        // Taken before the wait: a navigation that moves this agent's thread during it wins over this send.
        const mappedAtAnswer = useStore.getState().threadIdByAgent.get(requestAgentId);
        const resolved = await requestProgressThread(
          signal => getThread(unheld, signal), new AbortController().signal, 1500,
        );
        const held = useStore.getState().chatThreads.get(unheld);
        // A view built without a read carries no flag; what this tab heard of the call fills it (mark 0: every record
        // is newer). If the read fails, a copy another writer installed during it is kept as it is; an answer replaces
        // it, and its call flag is already fenced against what this tab heard.
        const fallback = held ?? (unheldView === null ? undefined : fenceCallLive(unheldView, 0));
        const view = resolved ?? fallback;
        // BF-1027 (review round 4): the view is pointed at the thread only now. Nothing awaits from here to this reply's
        // speech claim below, so that claim and the takeover are taken before any effect of this view sees the thread.
        if (useStore.getState().threadIdByAgent.get(requestAgentId) === mappedAtAnswer) {
          useStore.getState().setThreadForAgent(requestAgentId, unheld);
        }
        // Before the store update, which renders the call live and runs the join that consumes it. The thread was not
        // held, so no seat exists: the claim is recorded for that join, and the decision below sees role 'none'.
        if (view && Boolean(view.metadata?.meeting_active)) claimStartedCall(unheld);
        if (view && view !== held) useStore.getState().setChatThread(view);
      }
      // AD-809: the /personality slash command returns {system: true,
      // response: "Personality set to ..."}. Render as a system note
      // rather than an agent reply, and skip TTS.
      if (data?.system === true) {
        callReplied = true; // AD-1434: the vessel answered the command
        const _sysReply = data.response || '(personality command)';
        useStore.getState().addAgentMessage(requestAgentId, 'system', _sysReply);
        return;
      }
      const reply = data.response || '(no response)';
      callReplied = !isNoReplyLine(reply); // AD-1434
      useStore.getState().addAgentMessage(requestAgentId, 'agent', reply);
      // AD-938: mirror the 1:1 reply into the thread transcript (a warm 1:1 with
      // a server thread). authorId=agentId so ChatMessageRow shows the agent's
      // avatar; the callsign falls back to hostCallsign in the row.
      if (requestThreadId) {
        useStore.getState().appendThreadMessage(requestThreadId, {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
          role: 'agent',
          text: reply,
          timestamp: Date.now() / 1000,
          authorId: requestAgentId,
        });
      }
      // AD-718: TTS playback for agent reply only (skip system error
      // placeholders — the claim below enforces that centrally).
      //
      // BF-718: claim first. The server appends this same reply over the
      // WebSocket BEFORE returning this response, so the transcript effect may
      // already have spoken it; the claim makes whichever arrived first the
      // only speaker. This path is kept because it is the only one that sees a
      // reply landing in a thread the Captain has navigated away from (BF-671),
      // which the mounted transcript cannot.
      const replyRow: AgentProfileMessage = {
        id: '', role: 'agent', text: reply, timestamp: 0, authorId: requestAgentId,
      };
      if (
        claimSpeech(
          speechLedgerRef.current,
          speechScopeKey(responseThreadId, requestAgentId),
          replyRow,
        )
        && isOutputAudioEnabledNow(requestAgentId, responseThreadId)
      ) {
        // AD-738e-1: forward parsed emotion (v1 name) so the TTS endpoint
        // applies per-emotion prosody. ``data.emotion`` may be null on
        // older responses or when divergence detection is OFF — pass
        // ``undefined`` so the speakResponse helper omits the field.
        const _emotion = typeof data?.emotion === 'string' && data.emotion.length > 0
          ? data.emotion
          : undefined;
        speechInFlightRef.current.add(speechKeyFor(replyRow, requestAgentId));
        // AD-1291: during a live call this reply is a conversational turn and
        // pre-empts queued narration; in ordinary chat the same text is already
        // on screen, so it takes its turn behind whatever is speaking.
        speakResponse(
          stripMarkdownForSpeech(reply),
          voiceProfile ?? undefined,
          requestAgentId,
          _emotion,
          isCallLiveNow(responseThreadId) ? 'interactive' : 'narration',
          speechOwner,
        );
      }
    } catch {
      useStore.getState().addAgentMessage(requestAgentId, 'agent', '(communication error)');
    } finally {
      setSending(false);
      if (callTurn !== null) settleTurn(callTurn, callReplied); // AD-1434
    }
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, setAttachError, composerOwner, beginTurn, settleTurn]);

  // AD-985: keep the send ref current so the meeting open-mic's
  // ``submitTranscript`` routes through the live group-fan-out path.
  sendTextRef.current = sendText;

  // AD-760/BF-623/AD-985: arm / disarm the natural-conversation controller for
  // the active surface. Relocated here (from above the agent-switch hydrate
  // effect) so it can read ``meetingActive`` / ``callAudioEnabled`` /
  // ``speakingAgentId`` / ``sendText``. Single-armed-controller invariant: the
  // singleton controller is disarmed before any re-arm; switching agent, mode,
  // or meeting state re-runs this effect. The arm decision reads
  // ``loadMicMode(agentId)`` directly to avoid stale state during agent-switch
  // renders (React-state ``micMode`` trails ``agentId`` by one commit).
  useEffect(() => {
    const mode = loadMicMode(agentId);
    const armAgentId = agentId;
    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time
    const bargeInEnabled = conversationBargeInEnabled(); // BF-1025 S2b-2: read at each arm, like the release time
    if (mode !== 'conversation') {
      setOpenMicReleased(false); // BF-1025 S2a: no open mic in press-to-talk, so no cue (section 2)
      disarmConversationMode();
      return;
    }

    // AD-985: in a live meeting, open-mic listening routes to the GROUP
    // fan-out, not the 1:1 chat endpoint. Gated on the AD-949 call-scoped
    // ``callAudioEnabled`` (consistent with useMeetingVoice + BF-623's
    // decoupling from the global Ship's-Computer flag).
    if (meetingActive) {
      if (!callAudioEnabled) {
        setOpenMicReleased(false); // BF-1025 S2a: no open mic with call audio off, so no cue (section 2)
        disarmConversationMode();
        return;
      }
      // BF-1027 (#1961): only the tab that plays the call keeps an open mic, so two tabs never both send the
      // Captain's speech. Taking the call moves the mic with the audio.
      if (callPlaysElsewhere) {
        setOpenMicReleased(false); // BF-1025 S2a: no open mic while the call plays in another tab, so no cue (section 2)
        disarmConversationMode();
        return;
      }
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
      endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (call)
      let ending = false; // BF-1025 S2a: set when this view ends the arm
      const disposeConversation = armConversationMode({
        agentId: armAgentId,
        onCapture: (capture) => {
          openMicRef.current = capture; // BF-1025 S2a
          capture.agentSpeaking(agentSpeakingRef.current); // BF-1025 S2b-2: an arm made while the reply plays listens too
        },
        historyProvider: () => {
          const conv = useStore.getState().agentConversations.get(armAgentId);
          const msgs = conv?.messages ?? [];
          return msgs.slice(-20).map((m) => ({
            role: m.role === 'user' ? 'user' : 'agent',
            content: m.text,
          }));
        },
        // AD-922 meeting-wide echo gate: never transcribe while ANY crew member
        // is mid-TTS (not BF-300's host-filtered ref, which misses non-host
        // speakers — the exact AD-922 lesson).
        // BF-1025 S1 (#1959): in a 1:1 call the reply is spoken by speakResponse, which never sets
        // speakingAgentId, so this agent's own TTS (ttsActiveRef, BF-300) is echo too.
        canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
        // BF-1025 S1: the release timer counts only quiet after the turn: a pending reply or speech holds it.
        replyActive: () => sendingRef.current || ttsActiveRef.current || speakingAgentIdRef.current != null,
        silenceTimeoutMs,
        // Route the utterance through the live group send path (DRY): sendText
        // self-routes to the AD-914 fan-out and useMeetingVoice speaks the
        // crew replies. Fire-and-forget — the controller only awaits the
        // submit's start, then goes to silence_pending (mic stays live).
        submitTranscript: async (text: string) => {
          const send = sendTextRef.current;
          if (send) void send(text, true); // AD-1434: spoken
        },
        // BF-1088 (#2183): speech while the reply is pending is held by the controller and sent when the turn ends.
        onHeldTranscript: (text) => setHeldUtterance(text),
        speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (call)
        onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (call)
        bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (call)
        onBargeIn: stopSpeechForBargeIn, // BF-1025 S2b-2: the Captain spoke over the reply (call)
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
          if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (call)
          if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the call's open mic was released
          if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the call's open mic listens again
          setCallMicOn(state !== 'inactive'); // AD-1434
        },
      });
      return () => {
        ending = true;
        openMicRef.current = null;
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (call)
        setCallMicOn(false); // AD-1434: and so does the live-mic flag
        disposeConversation();
      };
    }

    // 1:1 path. BF-623: Conversation mode is ITSELF the voice opt-in — arming
    // the hot mic depends ONLY on the mic-mode selection, not on the global
    // Ship's-Computer ``voiceEnabled`` flag (the bug) and not on the per-agent
    // TTS toggle either. The open mic is an INPUT affordance; whether the
    // agent's reply is SPOKEN is decided per-reply in ``onAgentReply`` through
    // the BF-671 live output policy (call audio in an active call, per-agent TTS
    // otherwise), so the Captain can talk to an agent and read text replies
    // without enabling any voice output.
    //
    // BF-918 (#1626, review round 3, C F1): a completion a reply of THIS arm
    // sets up is retired when React's cleanup ends the arm (an unmount, or a
    // re-run of this effect) and when the controller delivers 'inactive' to
    // this arm (a newer arm, a pre-emption, the silence timer).
    // `markAgentReplyComplete` completes whichever arm owns the controller when
    // it is called, so a listener that outlived its arm ended the next arm's
    // turn on its own late 'end' or 'dropped'. Not covered (review rounds 4 and
    // 5): the controller does not always deliver 'inactive' (R21 in BF-918's
    // contract names the case); an arm it does not tell keeps its listeners
    // until React's cleanup. The reply counter is per arm for the same reason.
    // `onAgentReply` needs no liveness check of its own: the controller calls
    // it only while this arm owns it.
    const pendingReplies = new Set<() => boolean>();
    const retirePendingReplies = (): void => {
      for (const retireReply of [...pendingReplies]) retireReply();
    };
    let replyTurn = 0;
    let armNoticeAttempt = 0; // BF-1102: the attempt number of this arm's latest transcript
    let ending = false; // BF-1025 S2a: set when this view ends the arm
    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (chat)
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
      onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (chat)
      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (chat)
      bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (chat)
      historyProvider: () => {
        const conv = useStore.getState().agentConversations.get(armAgentId);
        return historyTurns(conv?.messages).map((m) => ({ // BF-1111 (#2034 F268): the turns only
          role: m.role === 'user' ? 'user' : 'agent',
          content: m.text,
        }));
      },
      onTranscript: (text: string) => {
        setInput(text);
        armNoticeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this open-mic turn is now the latest attempt
        setCrewScopeNotice(null); // BF-1102: a new open-mic turn; a refusal of it shows its own notice
      },
      // BF-1102 (#2034 F9): a voice turn the route's crew-scope check refused is shown above the composer, not dropped,
      // unless a newer attempt has started since this arm's latest transcript (the notice is one slot).
      onRefused: (notice: string) => {
        if (crewScopeAttemptRef.current !== armNoticeAttempt) return; // BF-1102: a newer attempt owns the notice
        setCrewScopeNotice({ agentId: armAgentId, text: notice });
      },
      // BF-290: wire agent-reply path. Without this the controller posts the
      // user transcript, gets a reply, calls _opts?.onAgentReply?.(replyText)
      // which is undefined, advances to agent_speaking, and waits forever
      // for markAgentReplyComplete() to be called. Stuck state blocks the
      // next mic press because armConversationMode returns early when armed.
      onAgentReply: (replyText: string) => {
        // BF-918 (review rounds 2 and 3): this reply now holds this arm's turn.
        const ourTurn = ++replyTurn;
        // 1. Append to the per-agent conversation so the operator sees it
        // in the DM thread.
        useStore.getState().addAgentMessage(armAgentId, 'agent', replyText);
        // 2. Speak it (when TTS is enabled for this agent) and signal
        // controller completion when the TTS 'end' event fires. When TTS
        // is disabled, signal completion immediately so the controller
        // advances to silence_pending and the silence timer can run.
        //
        // BF-718: claim first, so the transcript effect does not also speak the
        // message this just appended. This runs synchronously during the
        // controller callback, before React re-renders, so it wins the claim
        // and keeps ownership of the turn-taking signal below.
        const replyMsg: AgentProfileMessage = {
          id: '', role: 'agent', text: replyText, timestamp: 0, authorId: armAgentId,
        };
        const claimed = claimSpeech(
          speechLedgerRef.current,
          speechScopeKey(
            resolveProfileThreadId(
              threadId,
              useStore.getState().activeProfileThreadId,
              useStore.getState().threadIdByAgent,
              armAgentId,
            ),
            armAgentId,
          ),
          replyMsg,
        );
        // Audio off: nothing will ever emit an 'end', so signal immediately or
        // the controller waits forever in agent_speaking and the next mic press
        // is refused (BF-290).
        if (!isOutputAudioEnabledNow(armAgentId)) {
          markAgentReplyComplete();
          return;
        }
        // BF-718: losing the claim does NOT prove someone is speaking. It also
        // happens when identical text was said earlier in this scope, in which
        // case no utterance exists and no 'end' will ever arrive — waiting on
        // one would strand the controller worse than the bug being fixed.
        // Only wait when this exact content is genuinely in flight.
        const speechKey = speechKeyFor(replyMsg, armAgentId);
        if (!claimed && !speechInFlightRef.current.has(speechKey)) {
          markAgentReplyComplete();
          return;
        }
        // Subscribe BEFORE speakResponse so we don't race the 'start' event.
        // Set up whether or not this callback won: losing to an utterance that
        // IS in flight means completion has to track that utterance's end, or
        // the barge-in guard detaches and the silence timer starts while the
        // agent is still audibly talking.
        //
        // BF-767: correlate on the UTTERANCE, not the agent. speakResponse's
        // first action is to cancel whatever is speaking, and that cancellation
        // emits a terminal 'end' carrying this same agent_id — straight into the
        // listener armed one line earlier, for an utterance that has not started.
        // The turn was completing on the death rattle of the one it cancelled.
        // ``ourUtteranceId`` is only ever written from THIS call's return value,
        // so the superseded utterance's id can never match it — and because the
        // match is on id rather than on "not yet known", it holds whether that
        // stale 'end' arrives synchronously inside speakResponse (Piper pause)
        // or in a later task (real browsers queue both pause and cancel).
        let ourUtteranceId: number | undefined;
        let completed = false;
        const retire = (): boolean => {
          if (completed) return false;
          completed = true;
          pendingReplies.delete(retire);
          try { unsub(); } catch { /* Tier-2 */ }
          return true;
        };
        const complete = (): void => {
          if (retire()) markAgentReplyComplete();
        };
        const unsub = onSpeechEvent((event) => {
          // BF-918 (#1626, review round 2): this reply's OWN utterance never reached
          // audio (a stop, or a newer dispatch, before its first 'start'), so its
          // terminal event is 'dropped' and no 'end' is coming. Retire this
          // listener, and complete the turn only if no later reply of this arm has
          // taken the controller since: a late 'dropped' must not end a newer turn.
          // Never a synthetic 'end' (BF-767). The lost-claim path cannot know the id
          // and keeps waiting on the agent's 'end' (BF-718) until its arm ends.
          if (event.type === 'dropped') {
            if (!claimed || event.utterance_id !== ourUtteranceId) return;
            if (replyTurn !== ourTurn) { retire(); return; }
            complete();
            return;
          }
          if (event.type !== 'end') return;
          // BF-918 M6 (#1626): a newer reply of this arm has taken the turn since this
          // one was set up, so this reply's turn is over. Completing now would end the
          // newer turn: `markAgentReplyComplete` completes whichever turn the controller
          // holds. A superseded listener has nothing left to complete, so any 'end'
          // retires it (the 'dropped' branch above does the same for its own drop).
          if (replyTurn !== ourTurn) {
            retire();
            return;
          }
          // BF-767: strict equality. An 'end' with NO agent_id used to match
          // every agent, so an unattributed utterance elsewhere in the app
          // could close this turn.
          if (event.agent_id !== armAgentId) return;
          // Lost the claim: a different caller owns the in-flight utterance and
          // we cannot know its id, so that path stays agent-scoped (BF-718 —
          // requiring an id we can never learn would strand the controller).
          if (claimed && event.utterance_id !== ourUtteranceId) return;
          // BF-918 M7 (#1626): under AD-1071 pipelining every sentence fires an 'end'
          // with the reply's id, and `final: false` says more of it will play (M5).
          // Completing on it moved the controller to `silence_pending` mid-reply, so
          // barge-in stopped working and the silence timer started early. The last
          // sentence, or a stop while one plays, carries `final: true`; every other
          // 'end' carries no `final` and completes as before. A stop between two
          // sentences emits no further 'end': barge-in, its one production cause, moves
          // the controller itself (GUARD 2's later dispatch is BF-918's R32).
          if (event.final === false) return;
          complete();
        });
        // BF-918 (review round 3): this arm's end retires the listener, claimed or
        // not, and it is in the set before speakResponse can emit anything for it.
        pendingReplies.add(retire);
        if (!claimed) return;
        speechInFlightRef.current.add(speechKey);
        ourUtteranceId = speakResponse(
          stripMarkdownForSpeech(replyText), voiceProfile ?? undefined, armAgentId,
          undefined, 'interactive', speechOwner,
        );
        // No TTS engine at all — nothing will ever emit an 'end' (BF-290).
        if (ourUtteranceId === undefined) complete();
      },
      onStateChange: (state) => {
        console.info(`AD-747/BF-290: conversation state for ${armAgentId}: ${state}`);
        // BF-918 (review round 3): the controller has ended this arm (a newer arm
        // took it, a pre-emption, the silence timer, or this arm's own dispose).
        // Nothing re-arms these options, so retiring is enough.
        if (state === 'inactive') retirePendingReplies();
        if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (chat)
        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released
        if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the chat's open mic listens again
      },
    };
    console.info(`AD-760: mic mode ${mode} armed for agent ${armAgentId}`);
    const disposeConversation = armConversationMode(armOpts);
    // BF-918 (review round 3): React ends the arm here (an unmount, or a change
    // of any dependency below). Retire first, whether or not the controller
    // still tells this arm it is inactive; disposing may then notify again,
    // which finds nothing left.
    return () => {
      ending = true;
      openMicRef.current = null;
      retirePendingReplies();
      notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (chat)
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);

  // AD-973: the single mic is the composer mic next to Send (the MicIndicator
  // button below). It already captures one VAD-bounded utterance via the
  // offline/whisper STT and auto-submits via ``sendText`` (which self-routes to
  // the AD-914 group fan-out), and has its own BF-300 echo guard. The separate
  // centered meeting push-to-talk (AD-922 MeetingMicButton + useMeetingMic) was
  // a SECOND mic affordance that did the same thing — removed so a meeting shows
  // exactly one mic, the one next to Send.

  // BF-292: thin shim for the textarea Enter-key + send-button paths. Reads
  // current ``input`` at call time and forwards to sendText. The Enter-key
  // and form-submit handlers are synchronous reactions to user keystrokes
  // where ``input`` is guaranteed to be current, so closure-staleness is not
  // a concern on this path.
  const handleSend = useCallback(() => {
    void sendText(input);
  }, [input, sendText]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  async function uploadAttachment(file: File): Promise<void> {
    const uploadOwner = composerOwner;
    if (file.size > MAX_ATTACHMENT_BYTES) {
      setAttachError(`Too large: ${file.name} (${file.size} bytes)`);
      return;
    }
    useStore.getState().updateComposerDraft(uploadOwner, draft => ({
      ...draft, pendingUploads: draft.pendingUploads + 1,
    }));
    try {
      const fd = new FormData();
      fd.append('file', file, file.name);
      const res = await fetch('/api/chat/attachments/multipart', { method: 'POST', body: fd });
      if (!res.ok) {
        let reason = 'unknown';
        try { reason = (await res.json())?.error ?? reason; } catch { /* ignore */ }
        setAttachError(`Upload failed: ${reason}`);
        return;
      }
      const data = await res.json() as ChatAttachment;
      setPendingAttachments(prev => [...prev, { ...data, filename: file.name }]);
      setAttachError(null);
    } catch (err) {
      setAttachError(`Upload error: ${(err as Error).message}`);
    } finally {
      useStore.getState().updateComposerDraft(uploadOwner, draft => ({
        ...draft, pendingUploads: Math.max(0, draft.pendingUploads - 1),
      }));
    }
  }

  async function onFilePickerChange(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    for (const file of files) {
      await uploadAttachment(file);
    }
    if (e.target) e.target.value = '';
  }

  function removePendingAttachment(id: string) {
    setPendingAttachments(prev => prev.filter(a => a.attachment_id !== id));
  }

  async function captureScreenOnce(): Promise<void> {
    if (screenShareInFlight) return;
    setScreenShareInFlight(true);
    setAttachError(null);
    try {
      const result = await captureScreenShareFrame({ agentId });
      if (!result) {
        setAttachError('Screen share cancelled or failed.');
        return;
      }
      setPendingAttachments(prev => [...prev, {
        attachment_id: result.attachment_id,
        url: `/api/attachments/${result.attachment_id}`,
        sha256: result.attachment_id,
        mime: result.mime,
        size_bytes: result.size_bytes,
        filename: 'screen-share.jpg',
      }]);
    } finally {
      setScreenShareInFlight(false);
    }
  }

  function selectScreenMode(nextMode: ScreenMode): void {
    setScreenMenuOpen(false);
    setScreenMode(nextMode);
    localStorage.setItem(getScreenModeKey(agentId), nextMode);
    if (nextMode === 'once') {
      void stopScreenStream();
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'row', height: '100%', position: 'relative', minWidth: 0 }}>
      {/* AD-929: chat column (primary). Wraps all existing children so the
          conversation behavior is byte-identical; the Files rail is a sibling. */}
      <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minWidth: 0, minHeight: 0, height: '100%' }}>
      {/* AD-1058: Teams-style call control at the top of a 1:1 crew chat — start
          a Video/Audio call straight from a fresh chat (no message first). */}
      {showCallMenu && (
        <div data-testid="chat-call-bar" style={{
          display: 'flex', justifyContent: 'flex-end', alignItems: 'center',
          padding: '6px 12px', borderBottom: '1px solid rgba(255,255,255,0.04)',
          flexShrink: 0,
        }}>
          <CallMenu
            active={meetingActive}
            busy={callBusy}
            onVideoCall={() => { void handleStartCall(true); }}
            onAudioCall={() => { void handleStartCall(false); }}
            onEndCall={() => { void handleEndCall(); }}
          />
        </div>
      )}
      {/* BF-1027 (#1961): one open HXI plays a live call. The region is rendered for the whole live call
          wherever Web Locks exist, so it is in place before its text changes; the control appears only
          while another tab plays the call. */}
      {meetingActive && callSpeakerRole !== 'unsupported' && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0,
          padding: callPlaysElsewhere ? '6px 12px' : 0,
        }}>
          <div role="status" aria-label="Call audio status" style={{ color: '#bbb', fontSize: 11 }}>
            {callPlaysElsewhere ? 'This call is playing in another tab.' : ''}
          </div>
          {callPlaysElsewhere && activeThreadId && (
            <Button
              pending={callSpeakerRole === 'claiming'}
              onFocus={() => { playHereFocusRef.current = true; }}
              onBlur={(event) => { if (event.relatedTarget !== null) playHereFocusRef.current = false; }}
              onClick={() => { callSpeaker().takeOver(activeThreadId); }}
              style={{
                padding: '2px 8px', fontSize: 11, color: '#f0b060',
                border: '1px solid rgba(240, 176, 96, 0.4)', borderRadius: 4,
              }}
            >
              Play here instead
            </Button>
          )}
        </div>
      )}
      {/* AD-917: in-chat group controls (rename / participants / add). Renders
          nothing until a thread exists. Mounted above the message list. */}
      {activeThreadId && <GroupChatHeader key={activeThreadId} threadId={activeThreadId} onCallStarted={claimStartedCall} />}
      <LiveToolProgress
        threadId={activeThreadId ?? null}
        participantIds={progressBinding?.key === progressKey && progressBinding.repairEpoch === liveRepairEpoch
          ? progressBinding.participants : null}
      />
      {notificationAnnouncement && notificationAnnouncement.threadId === activeThreadId
        && notificationAnnouncement.generation === notificationGeneration && (
        <div role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11, overflowWrap: 'anywhere' }}>
          {notificationAnnouncement.text}
        </div>
      )}
      {/* AD-932: discoverable "+ Add people" on a fresh/empty 1:1 (no thread
          yet). Mutually exclusive with GroupChatHeader; materializes the thread
          so the header (+ its picker) takes over on the next render. */}
      {!activeThreadId && <EmptyChatAddPeople agentId={agentId} />}
      {activeThreadId && crewPanelParentId && (
        <div
          role="region"
          aria-label="Task status"
          tabIndex={0}
          style={{ flexShrink: 1, minHeight: 0, maxHeight: 'min(180px, 25%)', overflowY: 'auto', overscrollBehavior: 'contain' }}
        >
        <CrewCollaborationPanel
          threadId={activeThreadId}
          parentId={crewPanelParentId}
          sessionBandRef={crewSessionBandRef}
          onRetryBlockedWork={handleCrewRetry}
          onOpenResultArtifact={handleCrewArtifact}
        />
        </div>
      )}
      {/* AD-920: meeting-mode avatar gallery — mounted below the controls when
          the thread is in a meeting (metadata.meeting_active). The thread
          remains the transcript below. AD-923: speakingAgentId lights the
          active speaker's avatar (already in scope from useMeetingVoice). */}
      {/* AD-1434: callStatus carries a 1:1 call's one status to its tile and avatar. */}
      {activeThreadId && meetingActive && (
        <MeetingView
          threadId={activeThreadId}
          speakingAgentId={speakingAgentId}
          callStatus={oneToOneCall ? { agentId, status: callStatus } : null}
        />
      )}
      {/* AD-1075: drag-to-resize divider between the avatar gallery and the
          transcript. Only in a meeting (where they share the column). Grab and
          drag UP to make the chat taller (the gallery shrinks + scrolls). */}
      {meetingCondensed && (
        <div
          data-testid="meeting-chat-resize"
          role="separator"
          aria-orientation="horizontal"
          aria-label="Resize chat"
          title="Drag to resize the chat"
          onMouseDown={onChatResizeMouseDown}
          style={{
            flexShrink: 0,
            height: 10,
            cursor: 'ns-resize',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            borderTop: '1px solid rgba(240,176,96,0.15)',
            background: 'rgba(240,176,96,0.04)',
          }}
        >
          <div style={{ width: 36, height: 3, borderRadius: 2, background: 'rgba(240,176,96,0.5)' }} />
        </div>
      )}
      {/* Message list. AD-984c: ref + onScroll track whether the Captain is
          pinned to the bottom, so the auto-scroll effect doesn't yank them down
          while reading earlier turns. AD-984a: hidden while a meeting is active
          and the Captain has toggled the chat off (avatars + voice only). */}
      {showTranscript && (
      <div
        ref={scrollContainerRef}
        data-testid="chat-transcript"
        data-condensed={meetingCondensed ? 'true' : 'false'}
        role="log"
        aria-live="polite"
        aria-relevant="additions text"
        aria-label="Conversation transcript"
        onScroll={() => {
          pinnedToBottomRef.current = isPinnedToBottom(scrollContainerRef.current);
        }}
        style={{
        flex: 1,
        minHeight: 0,
        overflowY: 'auto',
        padding: '8px 12px',
        // AD-984b: condensed strip while a meeting is active + chat shown.
        ...(meetingCondensed ? { flex: '0 0 auto', height: meetingChatHeight, padding: '4px 12px' } : {}),
      }}>
        {messages.length === 0 && (
          <div style={{ color: '#9a9ab2', /* AD-984b: WCAG AA 4.5:1 (was #555568, 2.59:1) */ fontSize: 12, textAlign: 'center', marginTop: 40 }}>
            Send a message to start a conversation.
          </div>
        )}
        {buildTranscriptItems(messages).map(item => (
          item.kind === 'day' ? (
            <DaySeparator key={item.id} label={item.label} />
          ) : (
          <ChatMessageRow
            activeThreadId={activeThreadId}
            key={item.id}
            msg={item.msg}
            hostAgentId={agentId}
            hostCallsign={hostCallsign}
            // BF-637: feed the RESOLVED activeThreadId. props.threadId is
            // undefined at the AgentProfilePanel mount, so passing the bare
            // prop gated every A2UI + AD-797 artifact card off to plain stub
            // text (1:1 AND group). activeThreadId is the same id the send path
            // and transcript selection already use.
            body={renderMessageBodyWithArtifacts(item.msg.text, activeThreadId, (opt) => sendText(opt), onArtifactOpen)}
          />
          )
        ))}
        {/* AD-952: typing beat for the agent composing the next group reply.
            AD-962: also the generic "the crew is thinking" beat during the
            pre-reply generation window. threadId-guarded so it only shows in
            the thread it belongs to. */}
        {typingAgent && typingAgent.threadId === (activeThreadId ?? null) && (
          <TypingIndicator callsign={typingAgent.callsign} verb={typingAgent.verb} />
        )}
        <div ref={messagesEndRef} />
      </div>
      )}

      {/* Attachment chips */}
      {pendingUploads > 0 && (
        <div role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>Uploading attachments...</div>
      )}
      {/* BF-1088 (#2183): call speech the controller holds until the reply ends, then sends as the next turn. */}
      {heldUtterance !== null && (
        <div data-testid="bf1088-held-utterance" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          {`Held until the reply ends, then sent: "${heldUtterance}"`}
        </div>
      )}
      {/* BF-1025 S2b-1 (#1959): a pause in conversation mode has run STILL_LISTENING_AFTER_MS; the open mic waits for the rest of the turn. Not shown while speech plays. */}
      {stillListening && !ttsActive && speakingAgentId == null && (
        <div data-testid="bf1025-still-listening" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Still listening...
        </div>
      )}
      {/* BF-1025 S2a (#1959): the controller ended the open mic; this view did not. A mic press arms it again. */}
      {openMicReleased && (
        <div data-testid="bf1025-open-mic-released" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Open mic off. Press the mic to turn it back on.
        </div>
      )}
      {/* A refusal of the last turn from this view, by the route's crew-scope check (BF-1102, #2034 F9) or, for a turn sendText posts, by policy (BF-1111, #2034 F268); shown while this view shows that turn's agent. */}
      {crewScopeNotice !== null && crewScopeNotice.agentId === agentId && (
        <div data-testid="bf1102-crew-scope-notice" role="status" style={{ padding: '6px 12px', color: '#f0b060', fontSize: 11 }}>
          {crewScopeNotice.text}
        </div>
      )}
      {(pendingAttachments.length > 0 || attachError) && (
        <div style={{
          padding: '4px 12px',
          borderTop: '1px solid rgba(255,255,255,0.04)',
          display: 'flex', flexWrap: 'wrap', gap: 4,
          fontSize: 11,
          flexShrink: 0,
        }}>
          {pendingAttachments.map(a => (
            <span key={a.attachment_id} style={{
              display: 'inline-flex', alignItems: 'center', gap: 4,
              background: 'rgba(240,176,96,0.10)',
              border: '1px solid rgba(240,176,96,0.25)',
              borderRadius: 4, padding: '2px 6px',
              color: '#f0b060',
              maxWidth: 200,
            }}>
              <span style={{
                overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              }}>{a.filename || a.attachment_id.slice(0, 12)}</span>
              <button
                type="button"
                onClick={() => removePendingAttachment(a.attachment_id)}
                aria-label="remove attachment"
                style={{
                  background: 'transparent', border: 'none', cursor: 'pointer',
                  color: '#f0b060', fontSize: 11, padding: 0, lineHeight: 1,
                }}
              >×</button>
            </span>
          ))}
          {attachError && (
            <span style={{ color: '#ff8080' }}>{attachError}</span>
          )}
        </div>
      )}

      {/* Input */}
      <div ref={composerRef} data-testid="profile-chat-composer" style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        minWidth: 0,
        gap: 6,
        padding: '8px 12px',
        borderTop: '1px solid rgba(255,255,255,0.06)',
        flexShrink: 0,
      }}>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept={ALLOWED_ATTACHMENT_MIMES.join(',')}
          onChange={onFilePickerChange}
          style={{
            position: 'absolute', width: 1, height: 1, opacity: 0,
            pointerEvents: 'none', left: -9999,
          }}
          tabIndex={-1}
          aria-hidden="true"
        />
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          aria-label="attach file"
          title="Attach a file"
          style={{
            background: 'transparent',
            border: 'none',
            color: '#f0b060',
            cursor: 'pointer',
            padding: '4px',
            borderRadius: 4,
            flexShrink: 0,
          }}
        >
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
               stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
            <path d="M11 4l-5 5a2 2 0 002.8 2.8l5-5a3 3 0 00-4.2-4.2l-5 5a4 4 0 005.7 5.7" />
          </svg>
        </button>
        <div style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}>
          <button
            ref={screenShareButtonRef}
            type="button"
            onClick={() => { void captureScreenOnce(); }}
            onContextMenu={(event) => {
              event.preventDefault();
              setScreenMenuOpen((open) => !open);
            }}
            aria-label="share screen"
            aria-pressed={screenMode === 'live' && screenActive}
            title={screenMode === 'live' && screenActive ? 'Screen share live for this agent' : 'Share screen'}
            disabled={screenShareInFlight}
            style={{
              background: screenShareInFlight || (screenMode === 'live' && screenActive)
                ? 'rgba(240, 176, 96, 0.15)'
                : 'transparent',
              border: 'none',
              color: screenShareInFlight || (screenMode === 'live' && screenActive) ? '#f0b060' : '#8888aa',
              cursor: screenShareInFlight ? 'wait' : 'pointer',
              padding: '4px',
              borderRadius: 4,
              flexShrink: 0,
              filter: screenShareInFlight || (screenMode === 'live' && screenActive)
                ? 'drop-shadow(0 0 4px rgba(240,176,96,0.45))'
                : 'drop-shadow(0 0 2px rgba(136, 136, 170, 0.3))',
              animation: screenShareInFlight || (screenMode === 'live' && screenActive)
                ? 'screen-share-pulse 1.6s ease-in-out infinite'
                : undefined,
            }}
          >
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                 stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="1.5" y="2.5" width="13" height="9" rx="1" />
              <path d="M5 14h6" />
              <path d="M8 11.5v2.5" />
              <path d="M8 8.5V4.5M6 6.5L8 4.5l2 2" />
            </svg>
          </button>
          {screenMenuOpen && (
            <div
              ref={screenShareMenuRef}
              data-testid="profile-chat-screen-share-menu"
              style={{
                position: 'absolute',
                right: 0,
                bottom: 'calc(100% + 6px)',
                minWidth: 160,
                background: 'rgba(10, 10, 18, 0.96)',
                border: '1px solid rgba(240, 176, 96, 0.25)',
                borderRadius: 8,
                boxShadow: '0 10px 24px rgba(0, 0, 0, 0.35)',
                zIndex: 30,
                overflow: 'hidden',
              }}
            >
              <button
                type="button"
                onClick={() => {
                  selectScreenMode('once');
                  void captureScreenOnce();
                }}
                data-testid="profile-chat-screen-share-capture-once"
                style={{
                  width: '100%',
                  display: 'block',
                  textAlign: 'left',
                  background: 'transparent',
                  border: 'none',
                  color: '#e0dcd4',
                  padding: '8px 12px',
                  cursor: 'pointer',
                  fontSize: 12,
                }}
              >
                Capture once
              </button>
              <button
                type="button"
                onClick={() => selectScreenMode('live')}
                data-testid="profile-chat-screen-share-live"
                style={{
                  width: '100%',
                  display: 'block',
                  textAlign: 'left',
                  background: 'transparent',
                  border: 'none',
                  color: '#e0dcd4',
                  padding: '8px 12px',
                  cursor: 'pointer',
                  fontSize: 12,
                }}
              >
                Live screen share
              </button>
            </div>
          )}
        </div>
        <input
          ref={textInputRef}
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Message..."
          disabled={sending}
          style={{
            flex: '1 1 160px',
            minWidth: 120,
            maxWidth: '100%',
            boxSizing: 'border-box',
            background: 'rgba(255,255,255,0.04)',
            border: '1px solid rgba(255,255,255,0.08)',
            borderRadius: 6,
            color: '#e0dcd4',
            fontSize: 12,
            fontFamily: "'JetBrains Mono', monospace",
            padding: '6px 10px',
            outline: 'none',
          }}
        />
        {/* BF-671: the sole output-audio control. It projects the persisted
            per-agent preference outside calls and session call audio inside
            any active 1:1/group call; the two backing states stay independent. */}
        <button
          ref={outputAudioToggleRef}
          type="button"
          data-testid="output-audio-toggle"
          onClick={toggleOutputAudio}
          title={outputAudioEnabled ? 'Mute call audio' : 'Unmute call audio'}
          aria-label={outputAudioEnabled ? 'Mute call audio' : 'Unmute call audio'}
          aria-pressed={outputAudioEnabled}
          style={{
            background: outputAudioEnabled ? 'rgba(240, 176, 96, 0.15)' : 'transparent',
            border: 'none',
            color: outputAudioEnabled ? '#f0b060' : '#666680',
            cursor: 'pointer',
            padding: '4px',
            borderRadius: 4,
            flexShrink: 0,
            filter: outputAudioEnabled
              ? 'drop-shadow(0 0 4px #f0b060)'
              : 'drop-shadow(0 0 2px rgba(102, 102, 128, 0.3))',
          }}
        >
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
               stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
               strokeLinejoin="round" aria-hidden="true">
            <path d="M2 6v4l3 3h1V3H5L2 6z" />
            {outputAudioEnabled ? (
              <>
                <path d="M9 5.5c.7.7 1 1.5 1 2.5s-.3 1.8-1 2.5" />
                <path d="M11 3.5c1.2 1.2 2 2.7 2 4.5s-.8 3.3-2 4.5" />
              </>
            ) : (
              <path d="M9.5 5L14 11M14 5L9.5 11" />
            )}
          </svg>
        </button>
        {/* AD-718d-1: voice modulation activity indicator (pulses while
            applyEmotionalModulation is shaping a speech utterance). */}
        <ModulationIndicator agentId={agentId} />
        {screenMode === 'live' && screenActive && (
          <span
            data-testid="profile-chat-screen-live-indicator"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              fontSize: 9,
              fontWeight: 700,
              letterSpacing: 1.2,
              color: '#f0b060',
              fontFamily: "'JetBrains Mono', monospace",
              padding: '1px 5px',
              border: '1px solid #f0b060',
              borderRadius: 2,
              flexShrink: 0,
            }}
          >
            <svg width="9" height="9" viewBox="0 0 16 16" fill="none"
                 stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="1.5" y="2.5" width="13" height="9" rx="0.5" />
              <path d="M5 14h6" />
              <path d="M8 11.5V14" />
            </svg>
            LIVE
          </span>
        )}
        {/* AD-718 / AD-760: Mic button for STT input (parity with IntentSurface).
            Right-click (or Shift+F10) opens a per-agent mode popover:
            press-to-talk (default) vs conversation mode. */}
        {isSpeechRecognitionSupported() && (
          <div style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}>
            <button
              ref={micButtonRef}
              type="button"
              onClick={() => {
                // BF-1025 S2a (#1959): the press lifecycle (prompts/bf-1025-s2a-press-stops-speech.md, section 2).
                // The press that stopSpeechThenPress makes, once the speech it stopped has ended, carries this mark.
                const afterStop = pressAfterStopRef.current;
                pressAfterStopRef.current = false;
                if (listening) {
                  cancelCapture();
                  setListening(false);
                  setProcessing(false); // BF-294: cancel any pending processing visual
                  return;
                }
                // A second press while the first waits for the speech it stopped cancels that wait.
                if (pressWaitRef.current !== null) {
                  cancelCapture();
                  return;
                }
                // BF-300's echo rule (#774) is kept: no capture starts while speech plays. A press now stops the
                // speech and listens once it has ended, instead of being ignored. The stop path above stays ungated.
                if (!afterStop && (ttsActiveRef.current || speakingAgentIdRef.current != null)) {
                  console.info(`BF-1025 S2a: mic press for agent ${agentId} stops speech first`);
                  stopSpeechThenPress();
                  return;
                }
                // Conversation mode: the open mic is the only capture. A press never opens a second one, which
                // sent each utterance twice; after a release it arms the open mic again.
                if (openMicReleased) {
                  setOpenMicEpoch((epoch) => epoch + 1);
                  return;
                }
                // A live open mic needs nothing unless the press stopped speech; one whose capture a speech-worker
                // failure cancelled restarts, and that restart is the explicit arm that retries the model.
                const openMic = openMicRef.current;
                if (openMic !== null && ((openMic.live() && !afterStop) || openMic.restart())) return;
                cancelCapture();
                const generation = captureGeneration.current;
                const destination = { agentId, threadId: activeThreadId };
                const current = (): boolean => captureGeneration.current === generation
                  && transcriptOwnerRef.current.agentId === destination.agentId
                  && transcriptOwnerRef.current.threadId === destination.threadId;
                let settled = false;
                const accept = (): boolean => {
                  if (!current() || settled) return false;
                  settled = true;
                  return true;
                };
                const scheduleCapture = (callback: () => void, delay: number): void => {
                  const timer = setTimeout(() => {
                    captureTimers.current.delete(timer);
                    if (current()) callback();
                  }, delay);
                  captureTimers.current.add(timer);
                };
                const startBrowserCapture = (countEmpty: boolean): void => {
                  const handle = startListening(
                    text => {
                      if (!accept()) return;
                      if (countEmpty) emptyTranscriptCountRef.current = 0;
                      setInput(text);
                      setListening(false);
                      cancelBrowserListening();
                      scheduleCapture(() => { void sendText(text, true); }, 100); // AD-1434: spoken (browser press)
                    },
                    () => {
                      if (!accept()) return;
                      if (countEmpty) emptyTranscriptCountRef.current += 1;
                      setListening(false);
                    },
                    () => {
                      if (!accept()) return;
                      cancelBrowserListening();
                      setListening(false);
                    },
                    { continuous: true, interimResults: true, endOfSpeechGapMs: 1500 },
                  );
                  if (!current() || settled) handle.cancel();
                  else browserListeningRef.current = handle;
                };
                const startLocalCapture = (countEmpty: boolean): void => {
                  const scope = Symbol();
                  const cleanups = new Set<() => void>();
                  let released = false;
                  const release = (): void => {
                    if (released) return;
                    released = true;
                    if (localCaptureReleaseRef.current === release) localCaptureReleaseRef.current = null;
                    for (const cleanup of [...cleanups]) {
                      cleanups.delete(cleanup);
                      try { cleanup(); } catch {
                        console.warn('Profile local capture cleanup failed; remaining owned resources will still be released.');
                      }
                    }
                  };
                  const retain = (cleanup: () => void): void => {
                    if (released || !current()) cleanup();
                    else cleanups.add(cleanup);
                  };
                  localCaptureReleaseRef.current = release;
                  try {
                    retain(onWhisperTranscribing(active => {
                      if (!released && !settled && current()) setProcessing(active);
                    }, scope));
                    if (released || !current()) return;
                    retain(onWhisperTranscript(text => {
                      if (released || !accept()) return;
                      release();
                      setListening(false);
                      setProcessing(false);
                      const meaningful = text.trim().length > 0;
                      if (countEmpty) {
                        emptyWhisperCountRef.current = meaningful ? 0 : emptyWhisperCountRef.current + 1;
                        scheduleCapture(() => setProcessing(false), 300);
                      }
                      if (meaningful) {
                        setInput(text);
                        scheduleCapture(() => { void sendText(text, true); }, 100); // AD-1434: spoken (local press)
                      }
                    }, scope));
                    if (!released && current()) { // BF-1107 (#2034 F254): the capture's lease, before it arms
                      // The lease builds no recognizer. The main chat's hands-free capture and the wake-word loop yield to
                      // it, its grant preempts a conversation's lease, and a browser press-to-talk preempts it.
                      let lease: MicLease | null = null;
                      acquireMicLease({
                        holder: 'press_to_talk',
                        priority: PRIORITY_LOCAL_PRESS_TO_TALK,
                        onAcquired: (granted) => {
                          if (released) releaseMicLease(granted); // BF-1107: a grant that comes after the capture ended
                          else lease = granted;
                        },
                        onPreempted: (by) => {
                          release(); // BF-1107: the capture ends; a browser press-to-talk has the microphone
                          if (current()) { setListening(false); setProcessing(false); } // BF-1107: the mic button shows it ended
                          try { // BF-1107: best effort; a throwing console must not stop the browser press-to-talk's grant
                            console.info(`BF-1107: profile press-to-talk for agent ${agentId} ended: ${by} took the microphone`);
                          } catch { /* BF-1107: the capture has ended and the button is reset; only the report is lost */ }
                        },
                      });
                      retain(() => { if (lease !== null) releaseMicLease(lease); });
                    }
                    if (!released && current()) retain(armWhisperStt(scope));
                  } catch {
                    release();
                    if (current()) {
                      setListening(false);
                      setProcessing(false);
                    }
                    console.warn('Profile local speech capture could not start; capture stopped and press-to-talk remains available.');
                  }
                };
                setListening(true);
                // BF-301 (was AD-826) — branch by primary_stt. Accept
                // both 'transformers' (new default) and 'whisper'
                // (deprecated alias) as the local-first engine.
                const primary = voiceHealth?.primary_stt ?? 'browser';
                const isLocalEngine = primary === 'transformers' || primary === 'whisper';
                const whisperHealthy =
                  voiceHealth?.healthy === true && voiceHealth?.backend_available === true;

                if (localSttHealthy(voiceHealth)) {
                  // AD-826 — whisper-primary path. Mirror of AD-760's
                  // structure with engines swapped: arm whisperStt first;
                  // after 2 empty whisper transcripts, fall through to
                  // browser SR for the next press.
                  if (emptyWhisperCountRef.current >= 2) {
                    emptyWhisperCountRef.current = 0;
                    console.info(
                      `AD-826: browser-SR fallback for agent ${agentId} after 2 empty whisper transcripts`,
                    );
                    startBrowserCapture(false);
                    return;
                  }
                  startLocalCapture(true);
                  return;
                }

                if (isLocalEngine && !whisperHealthy) {
                  // Honest-degrade: operator asked for the local-first
                  // engine but offline_stt_enabled is False (BF-301
                  // browser owns the model fetch, no GGML probe).
                  // Fall through to browser SR for THIS press without
                  // consuming any counter.
                  console.info(
                    `AD-826: whisper primary but unhealthy (backend_available=${voiceHealth?.backend_available}); ` +
                      `using browser SR for agent ${agentId}`,
                  );
                  startBrowserCapture(false);
                  return;
                }

                // primary === 'browser' — AD-760 legacy path preserved verbatim.
                if (emptyTranscriptCountRef.current >= 2) {
                  // AD-760: route the next capture through whisperStt
                  // after 2 consecutive empty browser-SpeechRecognition
                  // results. One-shot — reset counter.
                  emptyTranscriptCountRef.current = 0;
                  console.info(`AD-760: whisperStt fallback for agent ${agentId} after 2 empty transcripts`);
                  startLocalCapture(false);
                  setListening(false);
                  return;
                }
                startBrowserCapture(true);
              }}
              onContextMenu={(event) => {
                event.preventDefault();
                setMicMenuOpen((open) => !open);
              }}
              onKeyDown={(event) => {
                // AD-760 a11y: Shift+F10 opens the same popover.
                if (event.shiftKey && event.key === 'F10') {
                  event.preventDefault();
                  setMicMenuOpen((open) => !open);
                }
              }}
              title={
                processing ? 'Transcribing…' :
                listening ? 'Stop listening' :
                voiceHealth?.engine === 'transformers' ? transformersTitle(sttStatus) :
                voiceHealth?.engine === 'whisper' ? 'Voice input (whisper)' :
                voiceHealth?.engine === 'browser' ? 'Voice input (browser)' :
                'Voice input'
              }
              aria-label={
                processing ? 'Transcribing speech' :
                listening ? 'Stop listening' : 'Voice input'
              }
              aria-haspopup="menu"
              aria-expanded={micMenuOpen}
              style={{
                background: listening
                  ? 'rgba(240, 176, 96, 0.12)' // amber wash, matches MicIndicator listening
                  : processing
                    ? 'rgba(160, 128, 64, 0.10)' // dim-amber wash
                    : 'transparent',
                border: 'none',
                cursor: 'pointer',
                fontSize: 14,
                padding: '4px',
                borderRadius: 4,
                transition: 'background 0.2s, filter 0.2s',
                flexShrink: 0,
                // BF-313: filter glow encodes ACTIVE state only — listening
                // or processing. Previously a permanent amber drop-shadow
                // was applied whenever micMode === 'conversation', making
                // the button look "lit" at rest and indistinguishable from
                // actually-listening. Operators reported the mic icon
                // staying amber after each transcript even after BF-311
                // cleared the processing spinner — root cause was this
                // mode-driven glow, not a real state-stuck bug. The mic
                // mode is already visible in the right-click popover; a
                // permanent glow added no information and conflicted with
                // HXI Design Principle #4 (motion/glow communicates state).
                //
                // BF-313 follow-up: the idle dim drop-shadow was also too
                // easy to misread as "still slightly on" once the real
                // listening/processing glows disappeared. Idle state now
                // renders with NO filter at all — same as the other
                // resting input-row buttons. Glow = active. No glow = idle.
                // Unambiguous.
                filter: listening
                  ? 'drop-shadow(0 0 4px #f0b060)'
                  : processing
                    ? 'drop-shadow(0 0 3px #a08040)'
                    : 'none',
              }}
            >
              <MicIndicator
                state={
                  processing
                    ? 'processing'
                    : ttsActive
                      ? 'muted'
                      : listening
                        ? 'listening'
                        : 'idle'
                }
                size={14}
                intensity={audioIntensity}
              />
            </button>
            {/* BF-301: first-load STT model download progress. BF-1011: driven by the status
                store; the track is empty with no percentage until a sized file reports. */}
            {sttStatus.state === 'loading' && (
              <div
                data-testid="bf301-progress"
                role="progressbar"
                aria-label="Loading speech model"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={sttPct ?? undefined}
                style={{
                  position: 'absolute',
                  bottom: -4,
                  left: 0,
                  right: 0,
                  height: 2,
                  background: 'rgba(240, 176, 96, 0.15)',
                  overflow: 'hidden',
                  pointerEvents: 'none',
                }}
                title={sttPct === null
                  ? `Loading STT model ${sttStatus.model}…`
                  : `Loading STT model ${sttStatus.model}: ${sttPct}%`}
              >
                <div
                  style={{
                    width: `${sttPct ?? 0}%`,
                    height: '100%',
                    background: '#f0b060',
                    transition: 'width 200ms linear',
                  }}
                />
              </div>
            )}
            {/* BF-1011: a failed local speech model is named, not silent. The popover uses the
                same corner, so it takes precedence while open. */}
            {/* BF-1022 (#1955): a microphone that will not open (or a missing chosen one) is said in the
                same corner, in place of the model error: one status region. */}
            {micStatusText !== null && !micMenuOpen ? (
              <div
                data-testid="bf1022-mic-status"
                role="status"
                aria-label="Microphone status"
                style={{
                  position: 'absolute',
                  right: 0,
                  bottom: 'calc(100% + 6px)',
                  width: 260,
                  whiteSpace: 'normal',
                  fontSize: 10,
                  padding: '2px 6px',
                  borderRadius: 3,
                  pointerEvents: 'none',
                  background: 'rgba(10, 10, 18, 0.96)',
                  border: '1px solid rgba(240, 176, 96, 0.4)',
                  color: '#f0b060',
                }}
              >
                {micStatusText}
              </div>
            ) : sttStatus.state === 'error' && !micMenuOpen ? (
              <div
                data-testid="bf1011-stt-error"
                role="status"
                style={{
                  position: 'absolute',
                  right: 0,
                  bottom: 'calc(100% + 6px)',
                  whiteSpace: 'nowrap',
                  fontSize: 10,
                  padding: '2px 6px',
                  borderRadius: 3,
                  pointerEvents: 'none',
                  background: 'rgba(10, 10, 18, 0.96)',
                  border: '1px solid rgba(240, 176, 96, 0.4)',
                  color: '#f0b060',
                }}
              >
                {sttFailureText(sttStatus)}
              </div>
            ) : sttNoticeLine !== null && !micMenuOpen && (
              <div
                data-testid="bf1029-stt-notice"
                role="status"
                aria-label="Speech model status"
                style={{
                  position: 'absolute',
                  right: 0,
                  bottom: 'calc(100% + 6px)',
                  width: 260,
                  whiteSpace: 'normal',
                  fontSize: 10,
                  padding: '2px 6px',
                  borderRadius: 3,
                  pointerEvents: 'none',
                  background: 'rgba(10, 10, 18, 0.96)',
                  border: '1px solid rgba(240, 176, 96, 0.25)',
                  color: '#c4c4d4',
                }}
              >
                {sttNoticeLine.text}
                {sttNoticeLine.detail !== null && <span aria-hidden="true">{sttNoticeLine.detail}</span>}
              </div>
            )}
            {micMenuOpen && (
              <div
                ref={micMenuRef}
                data-testid="profile-chat-mic-mode-menu"
                role="menu"
                style={{
                  position: 'absolute',
                  right: 0,
                  bottom: 'calc(100% + 6px)',
                  minWidth: 160,
                  background: 'rgba(10, 10, 18, 0.96)',
                  border: '1px solid rgba(240, 176, 96, 0.25)',
                  borderRadius: 8,
                  boxShadow: '0 10px 24px rgba(0, 0, 0, 0.35)',
                  zIndex: 30,
                  overflow: 'hidden',
                }}
              >
                <button
                  type="button"
                  role="menuitemradio"
                  aria-checked={micMode === 'ptt'}
                  data-testid="profile-chat-mic-mode-ptt"
                  onClick={() => {
                    localStorage.setItem(getMicModeKey(agentId), 'ptt');
                    setMicMode('ptt');
                    setMicMenuOpen(false);
                  }}
                  style={{
                    width: '100%',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    textAlign: 'left',
                    background: 'transparent',
                    border: 'none',
                    color: '#e0dcd4',
                    padding: '8px 12px',
                    cursor: 'pointer',
                    fontSize: 12,
                  }}
                >
                  <svg width="10" height="10" viewBox="0 0 16 16" fill="none"
                       stroke={micMode === 'ptt' ? '#f0b060' : '#444459'}
                       strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M3 8.5L6.5 12 13 4" />
                  </svg>
                  Press to talk
                </button>
                <button
                  type="button"
                  role="menuitemradio"
                  aria-checked={micMode === 'conversation'}
                  data-testid="profile-chat-mic-mode-conversation"
                  onClick={() => {
                    localStorage.setItem(getMicModeKey(agentId), 'conversation');
                    setMicMode('conversation');
                    setMicMenuOpen(false);
                  }}
                  style={{
                    width: '100%',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    textAlign: 'left',
                    background: 'transparent',
                    border: 'none',
                    color: '#e0dcd4',
                    padding: '8px 12px',
                    cursor: 'pointer',
                    fontSize: 12,
                  }}
                >
                  <svg width="10" height="10" viewBox="0 0 16 16" fill="none"
                       stroke={micMode === 'conversation' ? '#f0b060' : '#444459'}
                       strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M3 8.5L6.5 12 13 4" />
                  </svg>
                  Conversation mode
                </button>
                {micMode === 'conversation' && (
                  <div
                    role="group"
                    aria-label="Pause before sending"
                    style={{ borderTop: '1px solid rgba(240, 176, 96, 0.15)', paddingTop: 4 }}
                  >
                    <div aria-hidden="true" style={{ color: '#8a8a9a', fontSize: 11, padding: '4px 12px' }}>
                      Pause before sending
                    </div>
                    {CONVERSATION_PAUSE_CHOICES_MS.map((ms) => (
                      <button
                        key={ms}
                        type="button"
                        role="menuitemradio"
                        aria-checked={pausePickMs === ms}
                        data-testid={`profile-chat-pause-${ms}`}
                        onClick={() => {
                          // BF-1025 S2b-1 (#1959): a refused save keeps the menu open, with the stored pick checked, and says so.
                          if (setConversationPauseMs(ms)) setMicMenuOpen(false);
                          else setPauseSaveFailed(true);
                        }}
                        style={{
                          width: '100%',
                          display: 'flex',
                          alignItems: 'center',
                          gap: 8,
                          textAlign: 'left',
                          background: 'transparent',
                          border: 'none',
                          color: '#e0dcd4',
                          padding: '6px 12px',
                          cursor: 'pointer',
                          fontSize: 12,
                        }}
                      >
                        <svg width="10" height="10" viewBox="0 0 16 16" fill="none"
                             stroke={pausePickMs === ms ? '#f0b060' : '#444459'}
                             strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M3 8.5L6.5 12 13 4" />
                        </svg>
                        {`${ms / 1000} s`}
                      </button>
                    ))}
                    {pauseSaveFailed && (
                      <div
                        data-testid="profile-chat-pause-save-failed"
                        role="alert"
                        style={{ color: '#f0b060', fontSize: 11, padding: '4px 12px 6px', whiteSpace: 'normal' }}
                      >
                        Could not save the pause: this browser refused to store it.
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
        <button
          onClick={handleSend}
          disabled={sending || (!input.trim() && pendingAttachments.length === 0)}
          style={{
            background: sending ? 'rgba(240, 176, 96, 0.1)' : 'rgba(240, 176, 96, 0.2)',
            border: '1px solid rgba(240, 176, 96, 0.3)',
            borderRadius: 6,
            color: '#f0b060',
            fontSize: 12,
            fontFamily: "'JetBrains Mono', monospace",
            padding: '6px 12px',
            cursor: sending ? 'default' : 'pointer',
            opacity: sending || (!input.trim() && pendingAttachments.length === 0) ? 0.5 : 1,
          }}
        >
          {sending ? '...' : 'Send'}
        </button>
      </div>
      {/* AD-718: Listening pulse keyframe (mirrors IntentSurface.tsx). */}
      <style>{`
        @keyframes pulse-mic {
          0%, 100% { opacity: 0.6; }
          50% { opacity: 1; }
        }
        @keyframes screen-share-pulse {
          0%, 100% { opacity: 0.85; }
          50% { opacity: 1; }
        }
        @keyframes bf294-mic-listen {
          0%, 100% { opacity: 0.35; transform: scale(1.0); }
          50%      { opacity: 0.85; transform: scale(1.18); }
        }
        @keyframes bf294-mic-process {
          0%   { transform: rotate(0deg);   opacity: 0.55; }
          50%  { transform: rotate(180deg); opacity: 0.85; }
          100% { transform: rotate(360deg); opacity: 0.55; }
        }
      `}</style>
      </div>
      {/* AD-929: Files rail (Inputs + Outputs) — only for workspace rooms. */}
      {showWorkspaceFiles && activeThreadId && (
        <WorkspaceFilesRail
          threadId={activeThreadId}
          taskId={workspaceThread?.task_id ?? null}
          retryCommand={visibleCrewRetryCommand}
          artifactCommand={visibleCrewArtifactCommand}
          onSessionBound={handleSessionBound}
        />
      )}
    </div>
  );
}
