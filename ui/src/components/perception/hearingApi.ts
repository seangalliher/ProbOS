/* AD-1378 (#1935) S1-H: the hearing routes and the shapes the HXI checks.
 *
 * Every body is validated by its listed keys and their types; extra keys are ignored (forward
 * compatible). An answer that fails is "not understood": the caller keeps its last state. The routes
 * are S1 4d: GET /api/hearing/state and POST /api/hearing/{agent_id}/(mute|unmute). */
import { crewScopeFetch, errorCode, readJson } from '../../utils/crewScopeFetch';

export interface HearingInput {
  label: string;
  /** The Windows device name the hearing worker opens; the speech-mic guard compares against it. */
  device?: string;
  /** A clip stands in for a device; the guard then compares the channel count only. */
  clip?: string;
  channel: number;
}

export interface HearingAgentEntry {
  agent_id: string;
  agent_type: string;
  callsign: string;
  hearing: 'on' | 'muted';
  muted: boolean;
  mute_changed_at: string | null;
  mute_durable: boolean;
  problem: string | null;
  listening: boolean;
  listen_id: string | null;
  listen_started_at: string | null;
}

/** An entry as the store holds it: the server's fields, plus the input label a `listening` event named. */
export interface HearingAgentView extends HearingAgentEntry {
  listen_input_label?: string | null;
}

export interface HearingState {
  agents: HearingAgentEntry[];
  input: HearingInput | null;
  input_problem?: string | null;
}

export interface MuteAnswer {
  agent_id: string;
  muted: boolean;
  changed: boolean;
  changed_at: string | null;
  durable: boolean;
}

export interface MuteChanged {
  agent_id: string;
  muted: boolean;
  changed_at: string;
  durable: boolean;
}

export interface ListeningChanged {
  agent_id: string;
  listen_id: string;
  listening: boolean;
  input_label: string;
  channel: number;
  started_at: string;
  ended_by: string | null;
}

export type HearingStateResult =
  | { kind: 'ready'; state: HearingState }
  | { kind: 'unavailable' }
  | { kind: 'error'; status: number | null };

export type MuteResult =
  | { kind: 'ok'; answer: MuteAnswer }
  | { kind: 'refused'; status: number; code: string | null; body: unknown }
  | { kind: 'error'; status: number | null };

export const HEARING_STATE_URL = '/api/hearing/state';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

const isString = (value: unknown): value is string => typeof value === 'string';
const isBoolean = (value: unknown): value is boolean => typeof value === 'boolean';
const isStringOrNull = (value: unknown): value is string | null => value === null || typeof value === 'string';
const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const isOptionalString = (value: unknown): boolean => value === undefined || typeof value === 'string';

export function isHearingAgentEntry(value: unknown): value is HearingAgentEntry {
  return isRecord(value)
    && isString(value.agent_id) && value.agent_id.length > 0
    && isString(value.agent_type)
    && isString(value.callsign)
    && (value.hearing === 'on' || value.hearing === 'muted')
    && isBoolean(value.muted)
    && isStringOrNull(value.mute_changed_at)
    && isBoolean(value.mute_durable)
    && isStringOrNull(value.problem)
    && isBoolean(value.listening)
    && isStringOrNull(value.listen_id)
    && isStringOrNull(value.listen_started_at);
}

/** BF-1097 (#1990 UH-F1): one source, `device` or `clip`, as a string; an input with both or with neither is not understood. */
function isHearingInput(value: unknown): value is HearingInput {
  return isRecord(value)
    && isString(value.label)
    && isNumber(value.channel)
    && isOptionalString(value.device)
    && isOptionalString(value.clip)
    && (value.device === undefined) !== (value.clip === undefined);
}

export function isHearingState(value: unknown): value is HearingState {
  return isRecord(value)
    && Array.isArray(value.agents) && value.agents.every(isHearingAgentEntry)
    && (value.input === null || isHearingInput(value.input))
    && (value.input_problem === undefined || isStringOrNull(value.input_problem));
}

export function isMuteAnswer(value: unknown): value is MuteAnswer {
  return isRecord(value)
    && isString(value.agent_id)
    && isBoolean(value.muted)
    && isBoolean(value.changed)
    && isStringOrNull(value.changed_at)
    && isBoolean(value.durable);
}

export function isMuteChanged(value: unknown): value is MuteChanged {
  return isRecord(value)
    && isString(value.agent_id) && value.agent_id.length > 0
    && isBoolean(value.muted)
    && isString(value.changed_at)
    && isBoolean(value.durable);
}

export function isListeningChanged(value: unknown): value is ListeningChanged {
  return isRecord(value)
    && isString(value.agent_id) && value.agent_id.length > 0
    && isString(value.listen_id)
    && isBoolean(value.listening)
    && isString(value.input_label)
    && isNumber(value.channel)
    && isString(value.started_at)
    && isStringOrNull(value.ended_by);
}

/** 200 with a valid body is `ready`; 503 `hearing_unavailable` or a 404 (a vessel without S1) is
 *  `unavailable`; anything else (network, timeout, invalid body, other status) is `error`. */
export async function fetchHearingState(signal?: AbortSignal): Promise<HearingStateResult> {
  try {
    const response = await crewScopeFetch(HEARING_STATE_URL, { method: 'GET', signal });
    if (response.status === 404) return { kind: 'unavailable' };
    const body = await readJson(response);
    if (response.status === 503) {
      return errorCode(body) === 'hearing_unavailable' ? { kind: 'unavailable' } : { kind: 'error', status: 503 };
    }
    if (response.status === 200 && isHearingState(body)) return { kind: 'ready', state: body };
    return { kind: 'error', status: response.status };
  } catch {
    return { kind: 'error', status: null };
  }
}

/** POST /api/hearing/{agent_id}/mute or /unmute, no body. An error with status 200 is an answer that
 *  was not understood; with null, no answer at all. BF-1097 (#1990 UH-F2): an answer whose `agent_id` is not
 *  the requested id is not understood either. */
export async function postMute(agentId: string, muted: boolean): Promise<MuteResult> {
  try {
    const response = await crewScopeFetch(
      `/api/hearing/${encodeURIComponent(agentId)}/${muted ? 'mute' : 'unmute'}`,
      { method: 'POST' },
    );
    const body = await readJson(response);
    if (response.ok) return isMuteAnswer(body) && body.agent_id === agentId ? { kind: 'ok', answer: body } : { kind: 'error', status: response.status };
    return { kind: 'refused', status: response.status, code: errorCode(body), body };
  } catch {
    return { kind: 'error', status: null };
  }
}
