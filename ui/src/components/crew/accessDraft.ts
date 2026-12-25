/* AD-1312 S4 (S4-D1, S4-D4, S4-D5, S4-D14): the one-change access draft as data and words. No DOM, store or network. */
import { crewScopeRefusal } from '../../utils/crewScopeFetch';
import { provenanceWord } from './crewTruth';

export type SwitchKind = 'tool' | 'skill' | 'capability' | 'vision';

interface DraftBase {
  readonly agentId: string;
  readonly callsign: string;
  readonly itemId: string;
  readonly itemName: string;
  readonly rowKey: string;
  readonly from: string;
  readonly fromText: string;
  readonly sourceText: string;
}

export type AccessDraft =
  | (DraftBase & { readonly kind: SwitchKind; readonly enabled: boolean; readonly agentType?: string })
  | (DraftBase & { readonly kind: 'cooldown'; readonly seconds: number })
  | (DraftBase & { readonly kind: 'certify'; readonly permission: string; readonly isRestriction: boolean; readonly reason: string })
  | (DraftBase & { readonly kind: 'revoke'; readonly toolId: string });

export interface ToolRow { readonly id: string; readonly granted: boolean; readonly source: string; readonly permission?: string; readonly grant_id?: string }
export interface SwitchRow { readonly id: string; readonly granted?: boolean; readonly source?: string }
export interface CertRow { readonly grant_id: string; readonly tool_id: string; readonly permission: string; readonly is_restriction: boolean }

export type DraftStatus = 'open' | 'stale' | 'gone' | 'foreign';

export function draftStatus(draft: AccessDraft, agentId: string, current: string | null): DraftStatus {
  if (draft.agentId !== agentId) return 'foreign';
  if (current === null) return 'gone';
  return current === draft.from ? 'open' : 'stale';
}

export function toolFingerprint(rows: readonly ToolRow[], toolId: string): string | null {
  const records = rows.filter(row => row.id === toolId);
  if (records.length === 0) return null;
  return records.map(row => `${row.grant_id ?? ''}:${row.source}:${row.permission ?? ''}:${String(row.granted)}`).join('|');
}

export function switchFingerprint(row: SwitchRow | undefined): string | null {
  return row === undefined ? null : `${String(row.granted ?? true)}:${row.source ?? ''}`;
}

export function certFingerprint(certs: readonly CertRow[], toolId: string): string {
  return certs.filter(cert => cert.tool_id === toolId)
    .map(cert => `${cert.grant_id}:${cert.permission}:${String(cert.is_restriction)}`).join('|');
}

export function revokeFingerprint(certs: readonly CertRow[], grantId: string): string | null {
  const cert = certs.find(row => row.grant_id === grantId);
  return cert === undefined ? null : `${cert.grant_id}:${cert.permission}:${String(cert.is_restriction)}`;
}

export interface RowIdentity { readonly key: string; readonly occurrence: number }

export function rowIdentities(rows: readonly { id: string; grant_id?: string }[]): RowIdentity[] {
  const seen = new Map<string, number>();
  return rows.map(row => {
    const occurrence = (seen.get(row.id) ?? 0) + 1;
    seen.set(row.id, occurrence);
    const key = typeof row.grant_id === 'string' && row.grant_id !== '' ? row.grant_id : `${row.id}#${occurrence}`;
    return { key, occurrence };
  });
}

export function toggleTestId(prefix: string, id: string, occurrence: number): string {
  return occurrence === 1 ? `${prefix}-${id}` : `${prefix}-${id}-${occurrence}`;
}

export function formatSeconds(seconds: number): string {
  const whole = Math.round(seconds);
  const minutes = Math.floor(whole / 60);
  const rest = whole % 60;
  if (minutes === 0) return `${rest} s`;
  return rest === 0 ? `${minutes} min` : `${minutes} min ${rest} s`;
}

export const EXPLICIT_ONLY = 'Explicit records only; the effective permission is not reported';
export const SOURCE_NOT_REPORTED = 'Source not reported';
export const GONE_TEXT = 'No longer listed. Discard this draft.';
export const PRE_READ_FAILED = 'Could not read the current value. Nothing was sent.';
export const REREAD_FAILED = 'Sent, but the result could not be read. Check before trying again.';
export const FINISH_FIRST = 'Finish the open change first';

export const W1_TOOL_RESTRICT = 'Adds a restriction at none and revokes every record of this tool already on file for this crew member, Tool Certifications records included. It lowers the tool to none.';
export const W2_TOOL_GRANT = 'Adds a grant at read and revokes every restriction on this tool and every grant below write already on file for this crew member, Tool Certifications records included. A grant at write or full stays. It raises a lower permission to read.';
export const W3_SKILL_RESTRICT = "Adds a restriction and revokes every record of this skill already on file for this crew member, so the skill is out of this crew member's effective skill set.";
export const W4_SKILL_GRANT = "Adds a grant and revokes every record of this skill already on file for this crew member, restrictions included, so the skill is in this crew member's effective skill set.";
export const W5_MESH_DISABLE = 'Replaces the earlier decision with a restriction: this crew member cannot request it.';
export const W6_MESH_ENABLE = 'Replaces the earlier decision with a grant: this crew member may request it.';
export const W7B_VISION_UNTYPED = "Sets ambient vision for this crew member's type, now and after a restart. The type is not reported, so who else shares it is not known.";
export const W8_COOLDOWN = "Replaces any think-interval override, including one the Counselor set; the Counselor's reason is removed.";
export const W10_CERT_RESTRICT = 'Adds a restriction at none. It lowers the tool to none. Records already on file stay, and the ship applies them in the order it holds them.';
export const W11_REVOKE = 'Revokes this record. The ship keeps it for audit and stops applying it.';

export function toolNowText(rows: readonly ToolRow[], toolId: string): string {
  const records = rows.filter(record => record.id === toolId);
  if (records.length === 0) return GONE_TEXT;
  return records.map(record => `${provenanceWord(record.source, 'tool')}${typeof record.permission === 'string' && record.permission !== '' ? ` · ${record.permission}` : ''}`).join('; ');
}

export function skillNowText(row: SwitchRow): string {
  return `${row.granted === true ? 'On' : 'Off'} (${provenanceWord(row.source, 'skill')})`;
}

export function meshNowText(row: SwitchRow): string {
  return row.granted === false ? 'Disabled for this crew member' : provenanceWord(row.source, 'mesh');
}

export function visionNowText(value: boolean): string {
  return value ? 'Granted' : 'Off';
}

export function certNowText(certs: readonly CertRow[], toolId: string): string {
  const records = certs.filter(cert => cert.tool_id === toolId);
  if (records.length === 0) return 'No records on file';
  return records.map(cert => `${cert.permission}${cert.is_restriction ? ' (restriction)' : ''}`).join('; ');
}

const KIND_WORDS: Record<AccessDraft['kind'], string> = {
  tool: 'tool', skill: 'cognitive skill', capability: 'mesh capability', vision: 'camera and screen access',
  cooldown: 'how often this crew member reviews activity independently', certify: 'tool certification', revoke: 'tool certification',
};

export interface DraftLine { readonly label: string; readonly text: string }

export function draftMessage(draft: AccessDraft): string {
  switch (draft.kind) {
    case 'cooldown': return `Change the think interval for ${draft.callsign}?`;
    case 'revoke': return `Revoke a ${draft.toolId} record for ${draft.callsign}?`;
    default: return `Change ${draft.itemName} for ${draft.callsign}?`;
  }
}

export function changeText(draft: AccessDraft): string {
  switch (draft.kind) {
    case 'tool': return draft.enabled ? 'A grant at read' : 'A restriction at none';
    case 'skill': return draft.enabled ? 'A grant' : 'A restriction';
    case 'capability': return draft.enabled ? 'Enabled for this crew member' : 'Disabled for this crew member';
    case 'vision': return draft.enabled ? 'Granted' : 'Off';
    case 'cooldown': return formatSeconds(draft.seconds);
    case 'certify': return draft.isRestriction ? 'A restriction at none' : `A grant at ${draft.permission}`;
    case 'revoke': return 'Revoked';
  }
}

export function shipDoes(draft: AccessDraft): string {
  switch (draft.kind) {
    case 'tool': return draft.enabled ? W2_TOOL_GRANT : W1_TOOL_RESTRICT;
    case 'skill': return draft.enabled ? W4_SKILL_GRANT : W3_SKILL_RESTRICT;
    case 'capability': return draft.enabled ? W6_MESH_ENABLE : W5_MESH_DISABLE;
    case 'vision': return draft.agentType ? `Sets ambient vision for crew type ${draft.agentType}: every crew member of that type, now and after a restart.` : W7B_VISION_UNTYPED;
    case 'cooldown': return W8_COOLDOWN;
    case 'certify': return draft.isRestriction ? W10_CERT_RESTRICT : `Adds a grant at ${draft.permission}. It raises a lower permission to ${draft.permission}. Records already on file stay, and the ship applies them in the order it holds them.`;
    case 'revoke': return W11_REVOKE;
  }
}

export function draftLines(draft: AccessDraft): DraftLine[] {
  return [
    { label: 'Crew member', text: draft.callsign },
    { label: 'Item', text: `${draft.itemName} (${KIND_WORDS[draft.kind]})` },
    { label: 'Now', text: draft.fromText },
    { label: 'Change', text: changeText(draft) },
    { label: 'Source', text: draft.sourceText },
    { label: 'What the ship does', text: shipDoes(draft) },
  ];
}

export function staleText(nowText: string, fromText: string): string {
  return `Now ${nowText}; this draft was made from ${fromText}.`;
}

export interface WriteAnswer { readonly status: number; readonly detail: string | null; readonly body: unknown }

export const isSuccess = (answer: WriteAnswer): boolean => answer.status >= 200 && answer.status < 300;

export async function readAnswer(response: Response): Promise<WriteAnswer> {
  let body: unknown = null;
  try { body = await response.json(); } catch { body = null; }
  const raw = body !== null && typeof body === 'object' ? (body as { detail?: unknown }).detail : undefined;
  const detail = typeof raw === 'string' ? raw : null;
  return { status: response.status, detail, body };
}

export function refusalMessage(answer: WriteAnswer): string | null {
  // BF-1132 (#2034 F329): the crew-scope check answers before the route's handler, so nothing changed and no read is needed.
  const crewScope = crewScopeRefusal(answer.status, answer.body);
  if (crewScope !== null) return crewScope;
  const why = answer.detail ?? 'no reason given';
  switch (answer.status) {
    case 400:
    case 404: return `Refused: ${why}. Nothing changed.`;
    case 422: return 'Refused as malformed. Nothing changed.';
    case 503: return `Unavailable: ${why}. Nothing changed; Apply can be tried again.`;
    default: return null;
  }
}

export type Confirmation = 'applied' | 'unchanged';
export type Via = 'answer' | 'network' | number;

export function confirmTool(before: readonly ToolRow[], after: readonly ToolRow[], toolId: string, enabled: boolean): Confirmation {
  const known = new Set(rowIdentities(before).map(identity => identity.key));
  const keys = rowIdentities(after);
  const fresh = after.filter((row, index) => row.id === toolId && !known.has(keys[index].key));
  // BF-1061 (#2155): On is a grant at read, Off a restriction at none.
  const permission = enabled ? 'read' : 'none';
  return fresh.some(row => row.granted === enabled && row.permission === permission) ? 'applied' : 'unchanged';
}

export function confirmSwitch(kind: 'skill' | 'capability', after: SwitchRow | undefined, enabled: boolean): Confirmation {
  if (after === undefined) return 'unchanged';
  return (after.granted ?? true) === enabled ? 'applied' : 'unchanged';
}

export function confirmCertify(before: readonly CertRow[], after: readonly CertRow[], draft: Extract<AccessDraft, { kind: 'certify' }>): Confirmation {
  const known = new Set(before.map(cert => cert.grant_id));
  const permission = draft.isRestriction ? 'none' : draft.permission;
  return after.some(cert => !known.has(cert.grant_id) && cert.tool_id === draft.itemId
    && cert.permission === permission && cert.is_restriction === draft.isRestriction) ? 'applied' : 'unchanged';
}

export function confirmRevoke(after: readonly CertRow[], grantId: string): Confirmation {
  return after.some(cert => cert.grant_id === grantId) ? 'unchanged' : 'applied';
}

export function outcomeText(draft: AccessDraft, confirmation: Confirmation, via: Via, nowAfter: string): string {
  if (via === 'network') return confirmation === 'applied' ? 'No answer, but a fresh read shows the change applied.' : 'No answer, and a fresh read shows no change.';
  if (typeof via === 'number') return `The ship answered HTTP ${via}, and a fresh read shows ${confirmation === 'applied' ? 'the change applied' : 'no change'}.`;
  if (confirmation === 'unchanged') return 'Sent, but a fresh read shows no change.';
  if (draft.kind === 'tool') return draft.enabled ? 'Applied. The ship lists a new grant at read.' : 'Applied. The ship lists a new restriction at none.';
  return `Applied. The ship now reports: ${nowAfter}.`;
}
