/**
 * AD-1312 S4 (S4-D1, S4-D4, S4-D5, S4-D14), section 6.1: the pure access-draft module. Every sentence is asserted as the contract's
 * section 4.13 writes it (W1 to W11, T1 to T3, T8 to T11), so a reworded sentence fails here. Each rule of section 14's rows P1 to P14
 * has a case that asserts the value its mutant changes. Nothing here renders: the module touches no DOM, store or network.
 */
import { describe, it, expect, vi, afterEach } from 'vitest';

import {
  certFingerprint, certNowText, changeText, confirmCertify, confirmRevoke, confirmSwitch, confirmTool, draftLines, draftMessage,
  draftStatus, formatSeconds, GONE_TEXT, meshNowText, outcomeText, PRE_READ_FAILED, readAnswer, refusalMessage, REREAD_FAILED,
  revokeFingerprint, rowIdentities, shipDoes, skillNowText, staleText, switchFingerprint, toggleTestId, toolFingerprint,
  toolNowText, visionNowText,
  type AccessDraft, type CertRow, type Confirmation, type SwitchKind, type SwitchRow, type ToolRow, type Via, type WriteAnswer,
} from '../accessDraft';

const W1 = 'Adds a restriction at none and revokes every record of this tool already on file for this crew member, Tool Certifications records included. It lowers the tool to none.';
const W2 = 'Adds a grant at read and revokes every restriction on this tool and every grant below write already on file for this crew member, Tool Certifications records included. A grant at write or full stays. It raises a lower permission to read.';
const W3 = "Adds a restriction and revokes every record of this skill already on file for this crew member, so the skill is out of this crew member's effective skill set.";
const W4 = "Adds a grant and revokes every record of this skill already on file for this crew member, restrictions included, so the skill is in this crew member's effective skill set.";
const W5 = 'Replaces the earlier decision with a restriction: this crew member cannot request it.';
const W6 = 'Replaces the earlier decision with a grant: this crew member may request it.';
const W7_COUNSELOR = 'Sets ambient vision for crew type counselor: every crew member of that type, now and after a restart.';
const W7B = "Sets ambient vision for this crew member's type, now and after a restart. The type is not reported, so who else shares it is not known.";
const W8 = "Replaces any think-interval override, including one the Counselor set; the Counselor's reason is removed.";
const W9_WRITE = 'Adds a grant at write. It raises a lower permission to write. Records already on file stay, and the ship applies them in the order it holds them.';
const W10 = 'Adds a restriction at none. It lowers the tool to none. Records already on file stay, and the ship applies them in the order it holds them.';
const W11 = 'Revokes this record. The ship keeps it for audit and stops applying it.';

const BASE = {
  agentId: 'kirk', callsign: 'Kirk', itemId: 'file_reader', itemName: 'File Reader', rowKey: 'g1', from: 'F',
  fromText: 'Granted explicitly · read', sourceText: 'Explicit records only; the effective permission is not reported',
};
const switchDraft = (kind: SwitchKind, enabled: boolean): AccessDraft => ({ ...BASE, kind, enabled });
const visionDraft = (agentType?: string, enabled = true): AccessDraft => ({ ...BASE, kind: 'vision', enabled, ...(agentType === undefined ? {} : { agentType }) });
const cooldownDraft = (seconds: number): AccessDraft => ({ ...BASE, kind: 'cooldown', seconds });
const certifyDraft = (permission: string, isRestriction: boolean): Extract<AccessDraft, { kind: 'certify' }> => (
  { ...BASE, kind: 'certify', permission, isRestriction, reason: 'Captain certified' }
);
const revokeDraft: AccessDraft = { ...BASE, kind: 'revoke', toolId: 'file_writer' };

const answer = (status: number, detail: string | null = null): WriteAnswer => ({ status, detail, body: null });

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('the access draft: data and words (AD-1312 S4, 6.1)', () => {
  it('6.1-1 shipDoes and changeText give W1 to W6 and their Change texts for tool, skill and capability, each both ways', () => {
    expect(shipDoes(switchDraft('tool', false))).toBe(W1);
    expect(shipDoes(switchDraft('tool', true))).toBe(W2);
    expect(shipDoes(switchDraft('skill', false))).toBe(W3);
    expect(shipDoes(switchDraft('skill', true))).toBe(W4);
    expect(shipDoes(switchDraft('capability', false))).toBe(W5);
    expect(shipDoes(switchDraft('capability', true))).toBe(W6);
    expect(changeText(switchDraft('tool', false))).toBe('A restriction at none');
    expect(changeText(switchDraft('tool', true))).toBe('A grant at read');
    expect(changeText(switchDraft('skill', false))).toBe('A restriction');
    expect(changeText(switchDraft('skill', true))).toBe('A grant');
    expect(changeText(switchDraft('capability', false))).toBe('Disabled for this crew member');
    expect(changeText(switchDraft('capability', true))).toBe('Enabled for this crew member');
  });

  it('6.1-2 vision names its type or says it is unknown; cooldown, certify and revoke state W8 to W11; draftMessage has three forms', () => {
    expect(shipDoes(visionDraft('counselor'))).toBe(W7_COUNSELOR);
    expect(shipDoes(visionDraft(''))).toBe(W7B);
    expect(shipDoes(visionDraft())).toBe(W7B);
    expect(changeText(visionDraft('counselor'))).toBe('Granted');
    expect(changeText(visionDraft('counselor', false))).toBe('Off');

    expect(shipDoes(cooldownDraft(330))).toBe(W8);
    expect(changeText(cooldownDraft(330))).toBe(formatSeconds(330));
    expect(changeText(cooldownDraft(330))).toBe('5 min 30 s');

    expect(shipDoes(certifyDraft('write', false))).toBe(W9_WRITE);
    expect(changeText(certifyDraft('write', false))).toBe('A grant at write');
    expect(shipDoes(certifyDraft('write', true))).toBe(W10);
    expect(changeText(certifyDraft('write', true))).toBe('A restriction at none');

    expect(shipDoes(revokeDraft)).toBe(W11);
    expect(changeText(revokeDraft)).toBe('Revoked');

    expect(draftMessage(switchDraft('tool', false))).toBe('Change File Reader for Kirk?');
    expect(draftMessage(cooldownDraft(300))).toBe('Change the think interval for Kirk?');
    expect(draftMessage(revokeDraft)).toBe('Revoke a file_writer record for Kirk?');
  });

  it('6.1-3 draftLines gives the six labels in order, and Item reads the name and the kind word for each kind', () => {
    const KINDS: Array<[AccessDraft, string]> = [
      [switchDraft('tool', true), 'tool'],
      [switchDraft('skill', true), 'cognitive skill'],
      [switchDraft('capability', true), 'mesh capability'],
      [visionDraft('counselor'), 'camera and screen access'],
      [cooldownDraft(300), 'how often this crew member reviews activity independently'],
      [certifyDraft('write', false), 'tool certification'],
      [revokeDraft, 'tool certification'],
    ];

    for (const [draft, word] of KINDS) {
      const lines = draftLines(draft);
      expect(lines.map(line => line.label), draft.kind).toEqual(['Crew member', 'Item', 'Now', 'Change', 'Source', 'What the ship does']);
      expect(lines[1].text, draft.kind).toBe(`File Reader (${word})`);
    }
    expect(draftLines(switchDraft('tool', false)).map(line => line.text)).toEqual([
      'Kirk', 'File Reader (tool)', BASE.fromText, 'A restriction at none', BASE.sourceText, W1,
    ]);
  });

  it('6.1-4 draftStatus: foreign beats gone, then gone, stale and open', () => {
    const draft = switchDraft('skill', false);

    expect(draftStatus(draft, 'spock', null)).toBe('foreign');
    expect(draftStatus(draft, 'spock', 'F')).toBe('foreign');
    expect(draftStatus(draft, 'kirk', null)).toBe('gone');
    expect(draftStatus(draft, 'kirk', 'G')).toBe('stale');
    expect(draftStatus(draft, 'kirk', 'F')).toBe('open');
  });

  it('6.1-5 the fingerprints list every record of the item in order, see each field change, and ignore other items', () => {
    const rows: ToolRow[] = [
      { id: 'file_reader', granted: true, source: 'grant', permission: 'read', grant_id: 'g1' },
      { id: 'web_search', granted: false, source: 'restriction', permission: 'read', grant_id: 'g2' },
      { id: 'file_reader', granted: false, source: 'restriction', permission: 'read', grant_id: 'g3' },
    ];
    expect(toolFingerprint(rows, 'missing')).toBeNull();
    expect(toolFingerprint([], 'file_reader')).toBeNull();

    const both = toolFingerprint(rows, 'file_reader');
    expect(both).not.toBeNull();
    expect(both).toBe(toolFingerprint([rows[0], rows[2]], 'file_reader'));
    expect(both).not.toBe(toolFingerprint([rows[2], rows[0]], 'file_reader'));
    expect(both).not.toBe(toolFingerprint([rows[0]], 'file_reader'));
    expect(toolFingerprint([{ id: 'a', granted: true, source: 'grant' }], 'a')).not.toContain('undefined');

    const single = (change: Partial<ToolRow>): string | null => toolFingerprint([{ ...rows[0], ...change }], 'file_reader');
    const same = single({});
    expect(same).toBe(toolFingerprint([rows[0]], 'file_reader'));
    for (const change of [{ grant_id: 'g9' }, { source: 'restriction' }, { permission: 'write' }, { granted: false }]) {
      expect(single(change), JSON.stringify(change)).not.toBe(same);
    }

    expect(switchFingerprint(undefined)).toBeNull();
    expect(switchFingerprint({ id: 's' })).toBe(switchFingerprint({ id: 's', granted: true }));
    expect(switchFingerprint({ id: 's' })).not.toBe(switchFingerprint({ id: 's', granted: false }));
    expect(switchFingerprint({ id: 's', granted: true, source: 'grant' })).not.toBe(switchFingerprint({ id: 's', granted: true }));

    const certs: CertRow[] = [
      { grant_id: 'c1', tool_id: 'file_reader', permission: 'read', is_restriction: false },
      { grant_id: 'c2', tool_id: 'web_search', permission: 'write', is_restriction: false },
    ];
    expect(certFingerprint([], 'file_reader')).toBe('');
    expect(certFingerprint(certs, 'missing')).toBe('');
    const certSame = certFingerprint(certs, 'file_reader');
    expect(certSame).not.toBe('');
    expect(certFingerprint([certs[0]], 'file_reader')).toBe(certSame);
    expect(certFingerprint([{ ...certs[0], permission: 'write' }], 'file_reader')).not.toBe(certSame);
    expect(certFingerprint([{ ...certs[0], is_restriction: true }], 'file_reader')).not.toBe(certSame);

    expect(revokeFingerprint(certs, 'missing')).toBeNull();
    const revokeSame = revokeFingerprint(certs, 'c1');
    expect(revokeSame).not.toBeNull();
    expect(revokeFingerprint([{ ...certs[0], permission: 'write' }], 'c1')).not.toBe(revokeSame);
  });

  it('6.1-6 refusalMessage refuses 400, 404, 422 and 503 and returns null for every other status; readAnswer keeps only a string detail', async () => {
    expect(refusalMessage(answer(400, 'Unknown tool'))).toBe('Refused: Unknown tool. Nothing changed.');
    expect(refusalMessage(answer(404, 'No such agent'))).toBe('Refused: No such agent. Nothing changed.');
    expect(refusalMessage(answer(400))).toBe('Refused: no reason given. Nothing changed.');
    expect(refusalMessage(answer(422, 'a detail that is ignored'))).toBe('Refused as malformed. Nothing changed.');
    expect(refusalMessage(answer(503, 'Registry offline'))).toBe('Unavailable: Registry offline. Nothing changed; Apply can be tried again.');
    expect(refusalMessage(answer(503))).toBe('Unavailable: no reason given. Nothing changed; Apply can be tried again.');
    for (const status of [200, 401, 403, 409, 500]) expect(refusalMessage(answer(status, 'x')), String(status)).toBeNull();

    const kept = await readAnswer(new Response(JSON.stringify({ detail: 'Unknown tool' }), { status: 400 }));
    expect(kept).toEqual({ status: 400, detail: 'Unknown tool', body: { detail: 'Unknown tool' } });

    const list = await readAnswer(new Response(JSON.stringify({ detail: [{ msg: 'field required' }] }), { status: 400 }));
    expect(list.status).toBe(400);
    expect(list.detail).toBeNull();
    expect(refusalMessage(list)).toBe('Refused: no reason given. Nothing changed.');

    const text = await readAnswer(new Response('<html>Bad Gateway</html>', { status: 502 }));
    expect(text).toEqual({ status: 502, detail: null, body: null });
  });

  it('6.1-7 confirmTool, confirmCertify and confirmRevoke find the one new record the change makes', () => {
    const before: ToolRow[] = [{ id: 'file_reader', granted: true, source: 'grant', permission: 'read', grant_id: 'g1' }];
    const restriction: ToolRow = { id: 'file_reader', granted: false, source: 'restriction', permission: 'read', grant_id: 'g2' };
    const grant: ToolRow = { ...restriction, granted: true, source: 'grant' };

    // BF-1061 (#2155): Off leaves one restriction at none, and On adds a grant at read and keeps a grant at write.
    const restrictionAtNone: ToolRow = { ...restriction, permission: 'none', grant_id: 'g3' };
    const writeGrant: ToolRow = { id: 'file_reader', granted: true, source: 'grant', permission: 'write', grant_id: 'g4' };
    expect(confirmTool(before, [restrictionAtNone], 'file_reader', false)).toBe('applied');
    expect(confirmTool([writeGrant, restrictionAtNone], [writeGrant, { ...grant, grant_id: 'g5' }], 'file_reader', true)).toBe('applied');
    // A fresh restriction at read is the old route's row, which the route no longer writes.
    expect(confirmTool(before, [...before, restriction], 'file_reader', false)).toBe('unchanged');
    expect(confirmTool(before, [...before, grant], 'file_reader', true)).toBe('applied');
    expect(confirmTool(before, [...before, { ...restriction, permission: 'write' }], 'file_reader', false)).toBe('unchanged');
    expect(confirmTool(before, before, 'file_reader', false)).toBe('unchanged');
    expect(confirmTool([...before, restriction], before, 'file_reader', false)).toBe('unchanged');
    expect(confirmTool(before, [...before, { ...restriction, id: 'web_search' }], 'file_reader', false)).toBe('unchanged');
    expect(confirmTool(before, [...before, restriction], 'file_reader', true)).toBe('unchanged');

    // A record with no grant_id is known by its id and its place among that id's records.
    const unkeyed: ToolRow = { id: 'web_search', granted: true, source: 'grant', permission: 'read' };
    expect(confirmTool([unkeyed], [unkeyed], 'web_search', true)).toBe('unchanged');
    expect(confirmTool([unkeyed], [unkeyed, { ...unkeyed }], 'web_search', true)).toBe('applied');

    const certs: CertRow[] = [{ grant_id: 'c1', tool_id: 'file_reader', permission: 'read', is_restriction: false }];
    const added: CertRow = { grant_id: 'c2', tool_id: 'file_reader', permission: 'write', is_restriction: false };
    expect(confirmCertify(certs, [...certs, added], certifyDraft('write', false))).toBe('applied');
    expect(confirmCertify(certs, [...certs, { ...added, permission: 'read' }], certifyDraft('write', false))).toBe('unchanged');
    expect(confirmCertify(certs, [...certs, { ...added, tool_id: 'web_search' }], certifyDraft('write', false))).toBe('unchanged');
    expect(confirmCertify(certs, certs, certifyDraft('write', false))).toBe('unchanged');
    const none: CertRow = { grant_id: 'c3', tool_id: 'file_reader', permission: 'none', is_restriction: true };
    expect(confirmCertify(certs, [...certs, none], certifyDraft('write', true))).toBe('applied');
    expect(confirmCertify(certs, [...certs, { ...none, is_restriction: false }], certifyDraft('write', true))).toBe('unchanged');

    expect(confirmRevoke([], 'c1')).toBe('applied');
    expect(confirmRevoke(certs, 'c2')).toBe('applied');
    expect(confirmRevoke(certs, 'c1')).toBe('unchanged');
  });

  it('6.1-8 confirmSwitch: a row that still reads the other way is unchanged for a skill as for a capability, and an absent row is unchanged', () => {
    const row = (granted?: boolean): SwitchRow => (granted === undefined ? { id: 'summarize' } : { id: 'summarize', granted });

    expect(confirmSwitch('skill', row(false), true)).toBe('unchanged');
    expect(confirmSwitch('skill', row(true), false)).toBe('unchanged');
    expect(confirmSwitch('skill', row(true), true)).toBe('applied');
    expect(confirmSwitch('skill', row(false), false)).toBe('applied');
    expect(confirmSwitch('capability', row(false), true)).toBe('unchanged');
    expect(confirmSwitch('capability', row(true), false)).toBe('unchanged');
    expect(confirmSwitch('capability', row(), true)).toBe('applied');
    expect(confirmSwitch('capability', row(), false)).toBe('unchanged');
    for (const kind of ['skill', 'capability'] as const) {
      for (const enabled of [true, false]) expect(confirmSwitch(kind, undefined, enabled), `${kind} ${enabled}`).toBe('unchanged');
    }
  });

  it('6.1-9 formatSeconds and every outcome, status and Now sentence read exactly as section 4.13 writes them', () => {
    expect(formatSeconds(60)).toBe('1 min');
    expect(formatSeconds(90)).toBe('1 min 30 s');
    expect(formatSeconds(300)).toBe('5 min');
    expect(formatSeconds(330)).toBe('5 min 30 s');
    expect(formatSeconds(1800)).toBe('30 min');
    expect(formatSeconds(45)).toBe('45 s');
    expect(formatSeconds(0)).toBe('0 s');
    expect(formatSeconds(299.6)).toBe('5 min');

    const skill = switchDraft('skill', true);
    const T9_YES = 'No answer, but a fresh read shows the change applied.';
    const T9_NO = 'No answer, and a fresh read shows no change.';
    const grid: Array<[Via, Confirmation, string]> = [
      ['network', 'applied', T9_YES],
      ['network', 'unchanged', T9_NO],
      [500, 'applied', 'The ship answered HTTP 500, and a fresh read shows the change applied.'],
      [500, 'unchanged', 'The ship answered HTTP 500, and a fresh read shows no change.'],
      ['answer', 'unchanged', 'Sent, but a fresh read shows no change.'],
    ];
    for (const [via, confirmation, text] of grid) expect(outcomeText(skill, confirmation, via, 'x'), `${via} ${confirmation}`).toBe(text);
    expect(outcomeText(switchDraft('tool', true), 'applied', 'answer', 'x')).toBe('Applied. The ship lists a new grant at read.');
    expect(outcomeText(switchDraft('tool', false), 'applied', 'answer', 'x')).toBe('Applied. The ship lists a new restriction at none.');
    expect(outcomeText(skill, 'applied', 'answer', 'On (Granted explicitly)')).toBe('Applied. The ship now reports: On (Granted explicitly).');
    expect(outcomeText(switchDraft('capability', false), 'applied', 'answer', 'Disabled for this crew member')).toBe('Applied. The ship now reports: Disabled for this crew member.');

    expect(REREAD_FAILED).toBe('Sent, but the result could not be read. Check before trying again.');
    expect(PRE_READ_FAILED).toBe('Could not read the current value. Nothing was sent.');
    expect(GONE_TEXT).toBe('No longer listed. Discard this draft.');
    expect(staleText('Off (Restricted)', 'On (Granted explicitly)')).toBe('Now Off (Restricted); this draft was made from On (Granted explicitly).');

    const records: ToolRow[] = [
      { id: 'file_reader', granted: true, source: 'grant', permission: 'read', grant_id: 'g1' },
      { id: 'file_reader', granted: false, source: 'restriction', permission: 'read', grant_id: 'g2' },
      { id: 'web_search', granted: true, source: 'grant', grant_id: 'g3' },
    ];
    expect(toolNowText(records, 'file_reader')).toBe('Granted explicitly · read; Restricted · read');
    expect(toolNowText(records, 'web_search')).toBe('Granted explicitly');
    expect(toolNowText([{ id: 'x', granted: true, source: 'role_default', permission: '' }], 'x')).toBe('Source not reported');
    expect(toolNowText(records, 'missing')).toBe(GONE_TEXT);
    expect(skillNowText({ id: 's', granted: true, source: 'dept_default' })).toBe('On (From department and rank)');
    expect(skillNowText({ id: 's', granted: false, source: 'restriction' })).toBe('Off (Restricted)');
    expect(meshNowText({ id: 'm', granted: false })).toBe('Disabled for this crew member');
    expect(meshNowText({ id: 'm', source: 'role_default' })).toBe('Default (no explicit decision)');
    expect(meshNowText({ id: 'm', granted: true, source: 'grant' })).toBe('Granted explicitly');
    expect(visionNowText(true)).toBe('Granted');
    expect(visionNowText(false)).toBe('Off');
    const certs: CertRow[] = [
      { grant_id: 'c1', tool_id: 'file_reader', permission: 'write', is_restriction: false },
      { grant_id: 'c2', tool_id: 'file_reader', permission: 'none', is_restriction: true },
      { grant_id: 'c3', tool_id: 'web_search', permission: 'read', is_restriction: false },
    ];
    expect(certNowText(certs, 'file_reader')).toBe('write; none (restriction)');
    expect(certNowText(certs, 'missing')).toBe('No records on file');
  });

  it('6.1-10 rowIdentities keys a record by its grant_id, else by its id and place, and toggleTestId numbers the second record on', () => {
    const identities = rowIdentities([
      { id: 'file_reader', grant_id: 'g1' },
      { id: 'file_reader', grant_id: 'g2' },
      { id: 'web_search' },
      { id: 'web_search', grant_id: '' },
      { id: 'file_reader' },
      { id: 'file_writer', grant_id: undefined },
    ]);

    expect(identities.map(identity => identity.key)).toEqual(['g1', 'g2', 'web_search#1', 'web_search#2', 'file_reader#3', 'file_writer#1']);
    expect(identities.map(identity => identity.occurrence)).toEqual([1, 2, 1, 2, 3, 1]);

    expect(toggleTestId('cap-toggle', 'file_reader', 1)).toBe('cap-toggle-file_reader');
    expect(toggleTestId('cap-toggle', 'file_reader', 2)).toBe('cap-toggle-file_reader-2');
    expect(toggleTestId('cap-toggle', 'file_reader', 3)).toBe('cap-toggle-file_reader-3');
  });
});
