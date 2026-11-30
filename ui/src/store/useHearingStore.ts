/* AD-1378 (#1935) S1-H: the app-wide hearing state, fed by GET /api/hearing/state and the two S1
 * events, in a domain store of its own (the useSettingsStore shape; useStore delegates one case per
 * event to `applyHearingEvent` and this module never imports useStore).
 *
 * The shown mute state changes only on the server's word: a GET, an event, or the answer to a mute
 * route. Never an optimistic flip. A GET that an event overtook is discarded entry by entry through
 * `liveReadFence` (issue #1375) and the read runs once more. */
import { create } from 'zustand';

import type { SpeechRefusal } from '../audio/speechMicGuard';
import {
  fetchHearingState,
  isListeningChanged,
  isMuteChanged,
  postMute,
  type HearingAgentView,
  type HearingInput,
  type HearingState,
  type HearingStateResult,
  type MuteAnswer,
  type MuteResult,
} from '../components/perception/hearingApi';
import { liveReadFence } from './liveReadFence';

export type HearingStatusKind = 'unknown' | 'ready' | 'unavailable' | 'error';

/** An agent's entry in the store. `muteKnown` is false for the minimal entry a listening-only event
 *  creates: until a GET, a mute event or a mute answer arrives, nothing says whether she is muted. */
export type HearingAgent = HearingAgentView & { muteKnown: boolean };

type MuteAction = 'mute' | 'unmute';

/** What the speech path opened (S1 item 3) and whether capture is armed on it. */
export interface SpeechState {
  label: string;
  channelCount: number | null;
  armed: boolean;
  refusal: SpeechRefusal | null;
}

/** A GET that has not answered by now counts as an error, so one hung read cannot block every later one. */
export const HEARING_READ_TIMEOUT_MS = 10_000;

const NOTICE_MUTE_NOT_DURABLE = 'Muted until the next restart: the mute was not saved.';
const NOTICE_UNMUTE_NOT_SAVED = 'Still muted: the unmute was not saved.';
const NOTICE_UNMUTE_NO_PROFILE = 'Still muted: there is no profile to save the unmute in.';
const NOTICE_UNREACHABLE = 'Could not reach the vessel. The state shown is the last one it reported.';
const NOTICE_NOT_UNDERSTOOD = "The vessel's answer was not understood.";

interface HearingData {
  status: HearingStatusKind;
  /** The last read failed: what is shown is the last state the vessel reported. */
  stale: boolean;
  /** The last read answered 200 with a body that failed validation. */
  notUnderstood: boolean;
  agents: Record<string, HearingAgent>;
  input: HearingInput | null;
  inputProblem: string | null;
  /** Per agent: the text of the last refused or failed mute action (role="alert"). */
  notice: Record<string, string | null>;
  /** Per agent: a mute or unmute POST is in flight. The button is never disabled by it. */
  pending: Record<string, boolean>;
  /** Per agent with a POST in flight: the direction of the latest one. Absent when none is. */
  pendingAction: Record<string, MuteAction>;
  speech: SpeechState | null;
}

export interface HearingStoreState extends HearingData {
  /** One read in flight at a time; a call during a read runs it once more after. Never rejects. */
  load: (signal?: AbortSignal) => Promise<void>;
  mute: (agentId: string) => Promise<void>;
  unmute: (agentId: string) => Promise<void>;
  setSpeech: (speech: SpeechState | null) => void;
}

function initialData(): HearingData {
  return {
    status: 'unknown',
    stale: false,
    notUnderstood: false,
    agents: {},
    input: null,
    inputProblem: null,
    notice: {},
    pending: {},
    pendingAction: {},
    speech: null,
  };
}

let inflight: Promise<void> | null = null;
let rereadRequested = false;
let storeEpoch = 0;
const postsInFlight = new Map<string, Array<{ action: MuteAction }>>();

const fenceKey = (agentId: string): string => `hearing:${agentId}`;

function minimalEntry(agentId: string): HearingAgent {
  return {
    muteKnown: false,
    agent_id: agentId,
    agent_type: '',
    callsign: '',
    hearing: 'on',
    muted: false,
    mute_changed_at: null,
    mute_durable: true,
    problem: null,
    listening: false,
    listen_id: null,
    listen_started_at: null,
  };
}

async function readWithTimeout(external: AbortSignal | undefined): Promise<HearingStateResult> {
  const controller = new AbortController();
  const abort = (): void => controller.abort();
  if (external?.aborted) abort();
  else external?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, HEARING_READ_TIMEOUT_MS);
  try {
    return await fetchHearingState(controller.signal);
  } finally {
    clearTimeout(timer);
    external?.removeEventListener('abort', abort);
  }
}

/** Whether the state just accepted for an agent contradicts the notice shown for her (asked about the state
 *  a read just accepted). Only these notices make a claim about the state; every other one stays until the
 *  next mute action or mute event. */
function disprovedBy(notice: string, muted: boolean, durable: boolean, problem: string | null): boolean {
  if (notice === NOTICE_UNMUTE_NO_PROFILE) return !muted || problem !== 'profile_missing';
  if (notice === NOTICE_UNMUTE_NOT_SAVED) return !muted;
  if (notice === NOTICE_MUTE_NOT_DURABLE) return !muted || durable;
  return notice === NOTICE_UNREACHABLE;
}

/** Applies a ready read entry by entry; an entry an event overtook keeps the event's state.
 *  Returns whether anything was kept, so the read runs once more. */
function applyReady(state: HearingState, issuedAt: number): boolean {
  const { agents: current, notice: shown } = useHearingStore.getState();
  const next: Record<string, HearingAgent> = {};
  const notice = { ...shown };
  let overtaken = false;
  for (const entry of state.agents) {
    const key = fenceKey(entry.agent_id);
    if (liveReadFence.accepts(key, issuedAt)) {
      next[entry.agent_id] = { ...entry, muteKnown: true };
      liveReadFence.markApplied(key, issuedAt);
      const text = notice[entry.agent_id];
      if (text && disprovedBy(text, entry.muted, entry.mute_durable, entry.problem)) notice[entry.agent_id] = null;
    } else {
      next[entry.agent_id] = current[entry.agent_id] ?? { ...entry, muteKnown: true };
      overtaken = true;
    }
  }
  for (const [agentId, kept] of Object.entries(current)) {
    if (agentId in next) continue;
    const key = fenceKey(agentId);
    if (liveReadFence.accepts(key, issuedAt)) {
      liveReadFence.markApplied(key, issuedAt);
    } else {
      next[agentId] = kept;
      overtaken = true;
    }
  }
  useHearingStore.setState({
    status: 'ready',
    stale: false,
    notUnderstood: false,
    agents: next,
    notice,
    input: state.input,
    inputProblem: state.input_problem ?? null,
  });
  return overtaken;
}

function applyRead(result: HearingStateResult, issuedAt: number): boolean {
  if (result.kind === 'ready') return applyReady(result.state, issuedAt);
  if (result.kind === 'unavailable') {
    // A read an event overtook is no news about the agents the event reported: keep them and read again.
    const known = Object.keys(useHearingStore.getState().agents);
    if (!known.every((agentId) => liveReadFence.accepts(fenceKey(agentId), issuedAt))) return true;
    useHearingStore.setState({
      status: 'unavailable', stale: false, notUnderstood: false, agents: {}, input: null, inputProblem: null, notice: {},
    });
    return false;
  }
  // A failed read is no news: a state the vessel already reported stays, marked as not current.
  const known = useHearingStore.getState().status;
  useHearingStore.setState({
    status: known === 'ready' || known === 'unavailable' ? known : 'error',
    stale: true,
    notUnderstood: result.status === 200,
  });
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

function noticeFor(muted: boolean, result: Exclude<MuteResult, { kind: 'ok' }>): string | null {
  if (result.kind === 'error') return result.status === null ? NOTICE_UNREACHABLE : NOTICE_NOT_UNDERSTOOD;
  const { code, status } = result;
  if (code === 'hearing_unavailable') return null;
  if (muted && code === 'mute_not_durable') return NOTICE_MUTE_NOT_DURABLE;
  if (!muted && code === 'mute_store_write_failed') return NOTICE_UNMUTE_NOT_SAVED;
  if (!muted && code === 'profile_not_found') return NOTICE_UNMUTE_NO_PROFILE;
  return `The vessel refused: ${code ?? status}.`;
}

/** Applies the answer to a mute route unless an event for the agent arrived after the POST was issued:
 *  that event is newer than the answer, which describes the vessel as it was when it answered. */
function applyAnswer(agentId: string, answer: MuteAnswer, issuedAt: number): void {
  const key = fenceKey(agentId);
  if (!liveReadFence.accepts(key, issuedAt)) return;
  // The answer is newer than any read already on its way.
  liveReadFence.observe(key);
  useHearingStore.setState((state) => {
    const agent = state.agents[agentId];
    return {
      agents: agent === undefined ? state.agents : {
        ...state.agents,
        [agentId]: {
          ...agent,
          muteKnown: true,
          muted: answer.muted,
          hearing: answer.muted ? 'muted' : 'on',
          mute_changed_at: answer.changed_at,
          mute_durable: answer.durable,
        },
      },
      notice: { ...state.notice, [agentId]: null },
    };
  });
}

function beginPost(agentId: string, action: MuteAction): { action: MuteAction } {
  const post = { action };
  postsInFlight.set(agentId, [...(postsInFlight.get(agentId) ?? []), post]);
  useHearingStore.setState((state) => ({
    pending: { ...state.pending, [agentId]: true },
    pendingAction: { ...state.pendingAction, [agentId]: action },
  }));
  return post;
}

function endPost(agentId: string, post: { action: MuteAction }): void {
  const posts = (postsInFlight.get(agentId) ?? []).filter((one) => one !== post);
  if (posts.length > 0) postsInFlight.set(agentId, posts);
  else postsInFlight.delete(agentId);
  useHearingStore.setState((state) => {
    const pendingAction = { ...state.pendingAction };
    if (posts.length > 0) pendingAction[agentId] = posts[posts.length - 1].action;
    else delete pendingAction[agentId];
    return { pending: { ...state.pending, [agentId]: posts.length > 0 }, pendingAction };
  });
}

async function changeMute(agentId: string, muted: boolean): Promise<void> {
  const epoch = storeEpoch;
  const post = beginPost(agentId, muted ? 'mute' : 'unmute');
  const issuedAt = liveReadFence.begin();
  const result = await postMute(agentId, muted);
  if (epoch !== storeEpoch) return;
  if (result.kind === 'ok') {
    applyAnswer(agentId, result.answer, issuedAt);
  } else {
    useHearingStore.setState((state) => ({ notice: { ...state.notice, [agentId]: noticeFor(muted, result) } }));
  }
  endPost(agentId, post);
  await runLoad();
}

export const useHearingStore = create<HearingStoreState>((set) => ({
  ...initialData(),
  load: (signal) => runLoad(signal),
  mute: (agentId) => changeMute(agentId, true),
  unmute: (agentId) => changeMute(agentId, false),
  setSpeech: (speech) => set({ speech }),
}));

/** `useStore.handleEvent` delegates `hearing_mute_changed` and `hearing_listening_changed` here. An
 *  invalid payload, or an event for an agent not shown yet, is a discontinuity: the GET reconciles it. */
export function applyHearingEvent(type: string, data: Record<string, unknown>): void {
  const reload = (): void => { void useHearingStore.getState().load(); };
  if (type === 'hearing_mute_changed') {
    if (!isMuteChanged(data)) {
      reload();
      return;
    }
    liveReadFence.observe(fenceKey(data.agent_id));
    const known = useHearingStore.getState().agents[data.agent_id] !== undefined;
    useHearingStore.setState((state) => ({
      agents: {
        ...state.agents,
        [data.agent_id]: {
          ...(state.agents[data.agent_id] ?? minimalEntry(data.agent_id)),
          muteKnown: true,
          muted: data.muted,
          hearing: data.muted ? 'muted' : 'on',
          mute_changed_at: data.changed_at,
          mute_durable: data.durable,
        },
      },
      notice: { ...state.notice, [data.agent_id]: null },
    }));
    if (!known) reload();
    return;
  }
  if (type === 'hearing_listening_changed') {
    if (!isListeningChanged(data)) {
      reload();
      return;
    }
    liveReadFence.observe(fenceKey(data.agent_id));
    const known = useHearingStore.getState().agents[data.agent_id] !== undefined;
    useHearingStore.setState((state) => {
      const agent = state.agents[data.agent_id] ?? minimalEntry(data.agent_id);
      let next: HearingAgent = agent;
      if (data.listening) {
        next = {
          ...agent,
          listening: true,
          listen_id: data.listen_id,
          listen_started_at: data.started_at,
          listen_input_label: data.input_label,
        };
      } else if (agent.listen_id === null || agent.listen_id === data.listen_id) {
        // A late `false` for an older listen never closes a newer one.
        next = { ...agent, listening: false, listen_id: null, listen_started_at: null, listen_input_label: null };
      }
      return { agents: { ...state.agents, [data.agent_id]: next } };
    });
    if (!known) reload();
  }
}

export function resetHearingStoreForTests(): void {
  storeEpoch += 1;
  inflight = null;
  rereadRequested = false;
  postsInFlight.clear();
  useHearingStore.setState(initialData());
}
