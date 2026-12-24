# BF-1132: Personnel's other writes send the crew-scope token, and its role, skill and tool views say when a read failed

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (revisions 1 and 2, after rounds 1 and 2 of the contract review)
**Status:** ready to build
**Dependencies:** none in code. BF-1130 lands first and shares no file with this change.
**Anchored on:** #2034, rows F329 (the HXI half), F330 and X8
**Estimated tests:** 27 new cases in one new file, 1 case added to an existing file, 6 existing test files edited
**Save as:** `prompts/bf-1132-personnel-writes-send-the-token-and-failed-reads-say-so.md`

## 0. Scope

UI only. Ten production files:

| Key | File | Blocks |
|---|---|---|
| CR | `ui/src/components/personnel/crewReads.ts` (new) | whole file |
| CW | `ui/src/components/personnel/crewWrites.ts` | 5 |
| RP | `ui/src/components/personnel/RolePicker.tsx` | 10 |
| SL | `ui/src/components/personnel/SkillLibrary.tsx` | 10 |
| TC | `ui/src/components/personnel/ToolCertifications.tsx` | 12 |
| SR | `ui/src/components/personnel/ServiceRecord.tsx` | 2 |
| CP | `ui/src/components/profile/CapabilityPanel.tsx` | 2 |
| PH | `ui/src/components/profile/ProfileHealthTab.tsx` | 2 |
| AP | `ui/src/components/profile/AgentProfilePanel.tsx` | 3 |
| AD | `ui/src/components/crew/accessDraft.ts` | 2 |

Test files: §4. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist`, `ui/e2e/` or `ui/src/components/bridge/` changes.

## 1. Problem

1. **Nine writes send no crew-scope token.** They call `fetch` directly: `RolePicker.tsx:124`, `SkillLibrary.tsx:176` and `:202`, `ToolCertifications.tsx:268` and `:318`, `ServiceRecord.tsx:439`, `CapabilityPanel.tsx:113`, `ProfileHealthTab.tsx:82` and `AgentProfilePanel.tsx:254`. Their routes cannot be gated until the page sends the token.
2. **Four kinds of failed read look like an empty list.** These are the skill definitions, the roles, the tool catalog and the certifications. The two rosters fail to an empty picker. After a failed certifications read, a certify draft states "No records on file".
3. **Words and lists land in the wrong place.** A role's result or error shows under whichever crew member is selected when the answer arrives. A confirmed Create reads the category it was sent from, not the one shown. An older category's late answer replaces the newer list.

## 2. Solution

**Rules:**

1. **Each of the nine writes carries the page's token when the page has one.** URLs, methods and bodies do not change.
2. **Role apply and Skill retire are held by row** in `crewWrites.ts`. Their button is pending while the write runs, and the row then says what the vessel did not confirm. A role's key is `<crew member>/<role>`, so its state shows only under that crew member.
3. **Create and Save** show `unconfirmedNote` in the form and keep what was typed. When the vessel confirms, the form closes and the list is read again.
4. **The five draft writes** (certify, revoke, vision, capability, think interval) show the crew-scope words for the three answers of the crew-scope check, and then do not read again. Any other answer is handled as before. The Profile's vision switch shows the same words, and still reads the state again.
5. **A read shows its status.** A first read, a new category or crew member, and Retry start with Loading and no list. Then comes the data, or the failure with Retry. "No …" shows only for a list the vessel sent empty. A body the page cannot show is a failed read. Retry moves focus to its panel first. Rule 6 covers the read after a write, and rule 7 the certifications, where an older read can still answer.
6. **One read at a time for each catalog, roster and skill list, for the address shown now.** A new read ends the one before. The read after a confirmed Create, Save or Retire uses the category shown when the write is answered. While it runs, what is shown stays, without a further status: the last list, or its "No …" sentence if that list was empty. If it fails, its status replaces the list.
7. **Certifications:** neither a change of crew member nor Retry ends the read before it (S4's case 6.6-6).
   - Selecting a crew member, or pressing Retry, starts a read with no list. The drafts' own reads around a write keep the list.
   - Any good answer for the crew member shown brings the list, also an older read's answer that lands while a newer read or a Retry runs. If that list is empty, "No tool certifications." shows, and a certify draft can open.
   - A failure of a selection or Retry read shows only while no list is held. While one is held, it changes nothing.
   - With no list held, a certify press with the form filled in says that the list is still loading or could not be read, and drafts nothing.

**Why "did not confirm":** the registry changes its list before the database write (`skill_framework.py:1181-1200`, `:1271-1276`). The role chain stores skills one by one and catches only `ValueError` around each (`commissioning.py`, step 2). An error can therefore follow a stored change.

**Rejected:**
- `sendWrite` in the drafts: it drops the `detail` that `readAnswer` gives.
- `CrewWrites` for Create and Save: a new skill has no row.
- The read lifecycle copied into each view: five copies.
- Keeping `RolePicker`'s `deps`: only its test uses them, and they hide a wrong URL.
- Ending the certifications read on a change of member: it breaks 6.6-6.
- A loading status during the read after a write: it would remove the list, and the focus in it, after every OK answer (as in BF-1128).
- Keeping an older certifications list as stale after a failure: every user of the list would have to test the status, and an empty one would still read "No records on file".
- A fixed list of skill categories in the body check: a new category would fail the whole list.

## 3. The change

### CR

**CR (new file `ui/src/components/personnel/crewReads.ts`):** (M2)

```
/* BF-1132 (#2034 F330): one read of a Personnel view (a catalog, a roster, a list) through the resource model. It shows Loading
 * (except for `refresh`), then what the vessel sent, or the failure with Retry. A failed read has no data, so it never looks like
 * an empty list. */

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { idleResource, loadingResource, requestResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';

interface PanelRead<Data> {
  state: ResourceState<Data>;
  /** The read after a write, of the address shown now. What is shown stays until the answer: Loading would remove the list, and the
   *  focus in it, after every OK answer. A failure then replaces the list. */
  refresh: () => Promise<void>;
  /** Moves focus to `panel`, because Retry's own button goes, and reads again from Loading. */
  retry: (panel: HTMLElement | null) => void;
}

function pending<Data>(url: string): ResourceState<Data> {
  return loadingResource(idleResource<Data>(url), url);
}

/** Reads `url` when it is first shown and when it changes. One read at a time, the newest: a new one ends the one before.
 *  `validate` must be the same function on every render. */
export function usePanelRead<Data>(url: string, validate: (payload: unknown) => payload is Data): PanelRead<Data> {
  const [held, setHeld] = useState<ResourceState<Data>>(() => pending<Data>(url));
  const shownUrl = useRef(url);
  const reading = useRef<AbortController | null>(null);
  useLayoutEffect(() => { shownUrl.current = url; }, [url]);

  const refresh = useCallback(async (): Promise<void> => {
    reading.current?.abort();
    const controller = new AbortController();
    reading.current = controller;
    const identity = shownUrl.current;
    const next = await requestResource(identity, idleResource<Data>(identity), validate, () => false, controller.signal);
    if (next === null || controller.signal.aborted) return;
    setHeld(next);
  }, [validate]);

  const start = useCallback((): void => {
    setHeld(pending<Data>(shownUrl.current));
    void refresh();
  }, [refresh]);

  useEffect(() => {
    start();
    return () => { reading.current?.abort(); };
  }, [url, start]);

  const retry = useCallback((panel: HTMLElement | null): void => {
    if (panel !== null) {
      // Set here and not in the markup, so a panel whose Retry was never pressed takes no focus.
      panel.tabIndex = -1;
      panel.focus();
    }
    start();
  }, [start]);

  return {
    // A list read for another address is never shown under this one.
    state: held.identity === url ? held : pending<Data>(url),
    refresh,
    retry,
  };
}

export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

export function isOptionalText(value: unknown): boolean {
  return value === undefined || value === null || typeof value === 'string';
}

export const ROSTER_URL = '/api/crew/roster';

interface RosterEntry {
  agent_id: string;
  callsign?: string | null;
  post?: string | null;
}

// The pickers show each of these.
function isRosterEntry(member: unknown): boolean {
  return isObject(member) && typeof member.agent_id === 'string' && isOptionalText(member.callsign) && isOptionalText(member.post);
}

export function isRosterPayload(payload: unknown): payload is { crew: RosterEntry[] } {
  return isObject(payload) && Array.isArray(payload.crew) && payload.crew.every(isRosterEntry);
}
```

### CW: `ui/src/components/personnel/crewWrites.ts`

**CW-E1** (M2)

```
<<<<<<< SEARCH
/* BF-1128 (#2034 F299): the writes of Personnel's Standing Orders and Skill records panels. They are held here, outside the
 * panels, by the row they are for: a write keeps its pending state and its words while the panel shows another crew member or
=======
/* BF-1128 (#2034 F299): the writes of Personnel's Standing Orders and Skill records panels, and since BF-1132 (F329) the Role
 * picker's Apply and the Skill Library's Retire. They are held here, outside the
 * panels, by the row they are for: a write keeps its pending state and its words while the panel shows another crew member or
>>>>>>> REPLACE
```

**CW-E2** (M2)

```
<<<<<<< SEARCH
  /** Called when it does. */
  whenDone?: () => void;
=======
  /** Called with that body when it does. */
  whenDone?: (body: Record<string, unknown>) => void;
>>>>>>> REPLACE
```

**CW-E3** (M2)

```
<<<<<<< SEARCH
        write.whenDone?.();
=======
        write.whenDone?.(body as Record<string, unknown>);
>>>>>>> REPLACE
```

**CW-E4** (M2)

```
<<<<<<< SEARCH
export const skillWrites = new CrewWrites();
=======
export const skillWrites = new CrewWrites();
/** The Role picker's Apply: by crew member and role. */
export const roleWrites = new CrewWrites();
/** The Skill Library's Retire: by skill id. */
export const definitionWrites = new CrewWrites();
>>>>>>> REPLACE
```

**CW-E5** (M2)

```
<<<<<<< SEARCH
/** Renders the component again when one of `writes` changes, and calls `read` after each OK answer while it is mounted. */
export function useCrewWrites(writes: CrewWrites, read: () => Promise<void>): void {
  useSyncExternalStore(writes.subscribe, writes.snapshot);
  useEffect(() => writes.addReader(read), [writes, read]);
}
=======
/** Renders the component again when one of `writes` changes. While it is mounted, each OK answer calls `read`, when given. */
export function useCrewWrites(writes: CrewWrites, read?: () => Promise<void>): void {
  useSyncExternalStore(writes.subscribe, writes.snapshot);
  useEffect(() => (read ? writes.addReader(read) : undefined), [writes, read]);
}
>>>>>>> REPLACE
```

### RP: `ui/src/components/personnel/RolePicker.tsx`

**RP-E1** (M2)

```
<<<<<<< SEARCH
import { useState, useEffect, useCallback } from 'react';
=======
import { useRef, useState } from 'react';
>>>>>>> REPLACE
```

**RP-E2** (M2)

```
<<<<<<< SEARCH
import { Field } from '../ui/Field';
import { Select } from '../ui/Select';
=======
import { Field } from '../ui/Field';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
import { isObject, isOptionalText, isRosterPayload, ROSTER_URL, usePanelRead } from './crewReads';
import { roleWrites, useCrewWrites } from './crewWrites';
>>>>>>> REPLACE
```

**RP-E3** (M2)

```
<<<<<<< SEARCH
interface RosterEntry {
  agent_id: string;
  callsign?: string | null;
  post?: string | null;
  department?: string | null;
}

interface ApplyResult {
  applied_role: string;
  agent_type: string;
  skills_acquired: string[];
  tools_granted: string[];
}
=======
// The card shows each of these; an object where text belongs would throw while it renders.
function isRole(member: unknown): boolean {
  return isObject(member) && typeof member.role_id === 'string'
    && [member.title, member.agent_type, member.department].every(isOptionalText)
    && Array.isArray(member.skills) && member.skills.every((skill) => isObject(skill) && typeof skill.id === 'string')
    && [member.tools, member.capabilities].every((list) => Array.isArray(list) && list.every((item) => typeof item === 'string'));
}

function isRolesPayload(payload: unknown): payload is { roles: RoleView[] } {
  return isObject(payload) && Array.isArray(payload.roles) && payload.roles.every(isRole);
}

interface ApplyResult {
  /** The write's key, so a result shows only under the crew member it is for. */
  key: string;
  skills: number;
  tools: number;
}
>>>>>>> REPLACE
```

**RP-E4** (M2)

```
<<<<<<< SEARCH
export interface RolePickerProps {
  /** Optional injected fetchers (tests). Default to the real API. */
  deps?: {
    fetchRoles?: () => Promise<RoleView[]>;
    fetchRoster?: () => Promise<RosterEntry[]>;
    applyRole?: (agentId: string, roleId: string) => Promise<ApplyResult | null>;
  };
}

async function fetchRolesApi(): Promise<RoleView[]> {
  const resp = await fetch('/api/crew/roles');
  if (!resp.ok) return [];
  const data = await resp.json();
  return Array.isArray(data?.roles) ? data.roles : [];
}

async function fetchRosterApi(): Promise<RosterEntry[]> {
  const resp = await fetch('/api/crew/roster');
  if (!resp.ok) return [];
  const data = await resp.json();
  return Array.isArray(data?.crew) ? data.crew : [];
}

async function applyRoleApi(agentId: string, roleId: string): Promise<ApplyResult | null> {
  const resp = await fetch(`/api/crew/${encodeURIComponent(agentId)}/apply-role`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ role_id: roleId }),
  });
  if (!resp.ok) return null;
  return resp.json();
}

export default function RolePicker({ deps }: RolePickerProps = {}) {
  const _fetchRoles = deps?.fetchRoles ?? fetchRolesApi;
  const _fetchRoster = deps?.fetchRoster ?? fetchRosterApi;
  const _applyRole = deps?.applyRole ?? applyRoleApi;

  const [roles, setRoles] = useState<RoleView[]>([]);
  const [roster, setRoster] = useState<RosterEntry[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);
  const [busyRole, setBusyRole] = useState<string | null>(null);
  const [result, setResult] = useState<{ roleId: string; res: ApplyResult } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const [r, c] = await Promise.all([_fetchRoles(), _fetchRoster()]);
      if (!alive) return;
      setRoles(r);
      setRoster(c);
    })();
    return () => { alive = false; };
  }, [_fetchRoles, _fetchRoster]);

  const apply = useCallback(async (roleId: string) => {
    setError(null);
    setResult(null);
    if (!selectedAgentId) {
      setError('Select a crew member to apply the role to.');
      return;
    }
    setBusyRole(roleId);
    try {
      const res = await _applyRole(selectedAgentId, roleId);
      if (res) {
        setResult({ roleId, res });
      } else {
        setError('Apply failed.');
      }
    } catch {
      setError('Apply failed.');
    } finally {
      setBusyRole(null);
    }
  }, [selectedAgentId, _applyRole]);

  return (
    <div data-testid="role-picker" style={{ fontFamily: "'JetBrains Mono', monospace", color: '#c8c8d4' }}>
=======
export default function RolePicker() {
  const rolesRead = usePanelRead('/api/crew/roles', isRolesPayload);
  const rosterRead = usePanelRead(ROSTER_URL, isRosterPayload);
  const roles = rolesRead.state.data?.roles ?? null;
  const roster = rosterRead.state.data?.crew ?? [];
  const panelRef = useRef<HTMLDivElement>(null);
  const [selectedAgentId, setSelectedAgentId] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);
  const [result, setResult] = useState<ApplyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  useCrewWrites(roleWrites);

  const keyOf = (roleId: string): string => `${selectedAgentId}/${roleId}`;

  const apply = (roleId: string): void => {
    setError(null);
    setResult(null);
    if (!selectedAgentId) {
      setError('Select a crew member to apply the role to.');
      return;
    }
    const key = keyOf(roleId);
    void roleWrites.send({
      key,
      url: `/api/crew/${encodeURIComponent(selectedAgentId)}/apply-role`,
      method: 'POST',
      json: { role_id: roleId },
      name: 'Apply',
      what: 'role',
      done: 'applied',
      says: (body) => typeof body.applied_role === 'string' && Array.isArray(body.skills_acquired) && Array.isArray(body.tools_granted),
      whenDone: (body) => setResult({
        key, skills: (body.skills_acquired as unknown[]).length, tools: (body.tools_granted as unknown[]).length,
      }),
    });
  };

  return (
    <div ref={panelRef} data-testid="role-picker" style={{ fontFamily: "'JetBrains Mono', monospace", color: '#c8c8d4' }}>
>>>>>>> REPLACE
```

**RP-E5** (M2)

```
<<<<<<< SEARCH
      </Field>

      {error && (
=======
      </Field>
      <ResourceStatus label="Crew roster" state={rosterRead.state} onRetry={() => rosterRead.retry(panelRef.current)} />

      {error && (
>>>>>>> REPLACE
```

**RP-E6** (M2)

```
<<<<<<< SEARCH
      {roles.length === 0 ? (
        <div data-testid="role-empty" style={{ fontSize: 11, color: '#8888a0', padding: '8px 0' }}>
=======
      <ResourceStatus label="Roles" state={rolesRead.state} onRetry={() => rolesRead.retry(panelRef.current)} />
      {roles === null ? null : roles.length === 0 ? (
        <div data-testid="role-empty" style={{ fontSize: 11, color: '#8888a0', padding: '8px 0' }}>
>>>>>>> REPLACE
```

**RP-E7** (M2)

```
<<<<<<< SEARCH
            const isOpen = expanded === role.role_id;
=======
            const isOpen = expanded === role.role_id;
            const key = keyOf(role.role_id);
            const write = roleWrites.get(key);
>>>>>>> REPLACE
```

**RP-E8** (M2)

```
<<<<<<< SEARCH
                    disabled={busyRole === role.role_id}
                    style={chipStyle('#f0b060')}
                  >
                    {busyRole === role.role_id ? 'Applying…' : 'Apply'}
=======
                    pending={write.busy}
                    style={chipStyle('#f0b060')}
                  >
                    {write.busy ? 'Applying…' : 'Apply'}
>>>>>>> REPLACE
```

**RP-E9** (M2)

```
<<<<<<< SEARCH
                {result && result.roleId === role.role_id && (
                  <div data-testid={`role-result-${role.role_id}`} style={{ marginTop: 8, fontSize: 10, color: '#50b0a0' }}>
                    Applied — {result.res.skills_acquired.length} skills, {result.res.tools_granted.length} tools granted.
                  </div>
                )}
=======
                {result && result.key === key && (
                  <div data-testid={`role-result-${role.role_id}`} style={{ marginTop: 8, fontSize: 10, color: '#50b0a0' }}>
                    Applied — {result.skills} skills, {result.tools} tools granted.
                  </div>
                )}
                {write.text && (
                  <div
                    role="status"
                    data-testid={`role-note-${role.role_id}`}
                    style={{ marginTop: 8, fontSize: 10, color: '#d05050', overflowWrap: 'anywhere' }}
                  >
                    {write.text}
                  </div>
                )}
>>>>>>> REPLACE
```

**RP-E10** (M2)

```
<<<<<<< SEARCH
    </div>
  );
}

export { fetchRolesApi, fetchRosterApi, applyRoleApi };
=======
    </div>
  );
}
>>>>>>> REPLACE
```

### SL: `ui/src/components/personnel/SkillLibrary.tsx`

**SL-E1** (M2)

```
<<<<<<< SEARCH
import { useState, useEffect, useCallback } from 'react';
=======
import { useCallback, useRef, useState } from 'react';
>>>>>>> REPLACE
```

**SL-E2** (M2)

```
<<<<<<< SEARCH
import { Input } from '../ui/Input';
import { Select } from '../ui/Select';
import { Textarea } from '../ui/Textarea';
=======
import { Input } from '../ui/Input';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
import { Textarea } from '../ui/Textarea';
import { sendWrite, unconfirmedNote } from '../bridge/bridgeWrites';
import { isObject, isOptionalText, usePanelRead } from './crewReads';
import { definitionWrites, useCrewWrites } from './crewWrites';
>>>>>>> REPLACE
```

**SL-E3** (M2)

```
<<<<<<< SEARCH
  decay_rate_days: number;
  origin: string;
}
=======
  decay_rate_days: number;
  origin: string;
}

// The row and the form show each of these; an object where text belongs would throw while it renders. So would a category named like
// a property of every object (`constructor`): its label is not text.
function isDefinition(member: unknown): boolean {
  return isObject(member)
    && [member.skill_id, member.name, member.category].every((text) => typeof text === 'string')
    && isOptionalText(CATEGORY_LABELS[String(member.category)])
    && isOptionalText(member.description) && isOptionalText(member.domain)
    && (member.prerequisites === undefined || member.prerequisites === null || Array.isArray(member.prerequisites));
}

function isDefinitionsPayload(payload: unknown): payload is { definitions: SkillDef[] } {
  return isObject(payload) && Array.isArray(payload.definitions) && payload.definitions.every(isDefinition);
}
>>>>>>> REPLACE
```

**SL-E4** (M2)

```
<<<<<<< SEARCH
  const [definitions, setDefinitions] = useState<SkillDef[]>([]);
  const [filterCategory, setFilterCategory] = useState('');
=======
  const [filterCategory, setFilterCategory] = useState('');
  const { state: read, refresh, retry } = usePanelRead(
    filterCategory ? `/api/skills/definitions?category=${encodeURIComponent(filterCategory)}` : '/api/skills/definitions',
    isDefinitionsPayload,
  );
  const definitions = read.data?.definitions ?? null;
  const panelRef = useRef<HTMLDivElement>(null);
  useCrewWrites(definitionWrites, refresh);
>>>>>>> REPLACE
```

**SL-E5** (M2)

```
<<<<<<< SEARCH
  const [rowError, setRowError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const qs = filterCategory ? `?category=${encodeURIComponent(filterCategory)}` : '';
      const resp = await fetch(`/api/skills/definitions${qs}`);
      if (!resp.ok) {
        setDefinitions([]);
        return;
      }
      const data = await resp.json();
      setDefinitions(Array.isArray(data?.definitions) ? data.definitions : []);
    } catch {
      setDefinitions([]);
    }
  }, [filterCategory]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      await refresh();
      if (cancelled) return;
    })();
    return () => {
      cancelled = true;
    };
  }, [refresh]);

  const openCreate = useCallback(() => {
=======

  const openCreate = useCallback(() => {
>>>>>>> REPLACE
```

**SL-E6** (M2)

```
<<<<<<< SEARCH
    try {
      const resp = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) {
        let detail = 'Skill rejected.';
        try {
          const body = await resp.json();
          if (body?.detail) detail = body.detail;
        } catch {
          /* keep default */
        }
        setFormError(detail);
        return;
      }
      closeForm();
      await refresh();
    } catch {
      setFormError('Request failed.');
    }
  }, [form, mode, closeForm, refresh]);

  const retire = useCallback(async (skillId: string) => {
    setRowError(null);
    try {
      const resp = await fetch(`/api/skills/definitions/${encodeURIComponent(skillId)}`, {
        method: 'DELETE',
      });
      if (!resp.ok) {
        let detail = 'Retire rejected.';
        try {
          const body = await resp.json();
          if (body?.detail) detail = body.detail;
        } catch {
          /* keep default */
        }
        setRowError(detail);
        return;
      }
      await refresh();
    } catch {
      setRowError('Retire failed.');
    } finally {
      setConfirmDeleteId(null);
    }
  }, [refresh]);

  return (
    <div data-testid="skill-library" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
=======
    const answer = await sendWrite(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    // The registry changes its list before the database write, so an error can follow a stored change.
    if (!answer.ok) {
      setFormError(mode === 'create'
        ? unconfirmedNote(answer, 'Create', 'The skill may still have been created.')
        : unconfirmedNote(answer, 'Save', 'The skill may still have been saved.'));
      return;
    }
    closeForm();
    await refresh();
  }, [form, mode, closeForm, refresh]);

  const retire = async (skillId: string): Promise<void> => {
    await definitionWrites.send({
      key: skillId,
      url: `/api/skills/definitions/${encodeURIComponent(skillId)}`,
      method: 'DELETE',
      name: 'Retire',
      what: 'skill',
      done: 'retired',
      says: (body) => body.deleted === true,
    });
    setConfirmDeleteId((current) => (current === skillId ? null : current));
  };

  return (
    <div ref={panelRef} data-testid="skill-library" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
>>>>>>> REPLACE
```

**SL-E7** (M2)

```
<<<<<<< SEARCH
      {definitions.length === 0 ? (
        <div style={{ fontSize: 11, color: '#666680' }}>No skill definitions.</div>
      ) : (
        definitions.map(d => {
          const builtin = d.origin === 'builtin';
=======
      <ResourceStatus label="Skill definitions" state={read} onRetry={() => retry(panelRef.current)} />
      {definitions === null ? null : definitions.length === 0 ? (
        <div style={{ fontSize: 11, color: '#666680' }}>No skill definitions.</div>
      ) : (
        definitions.map(d => {
          const builtin = d.origin === 'builtin';
          const write = definitionWrites.get(d.skill_id);
>>>>>>> REPLACE
```

**SL-E8** (M2)

```
<<<<<<< SEARCH
                    data-testid={`skill-delete-confirm-${d.skill_id}`}
                    onClick={() => retire(d.skill_id)}
=======
                    data-testid={`skill-delete-confirm-${d.skill_id}`}
                    pending={write.busy}
                    onClick={() => { void retire(d.skill_id); }}
>>>>>>> REPLACE
```

**SL-E9** (M2)

```
<<<<<<< SEARCH
                    data-testid={`skill-delete-${d.skill_id}`}
                    onClick={() => {
                      setRowError(null);
                      setConfirmDeleteId(d.skill_id);
                    }}
=======
                    data-testid={`skill-delete-${d.skill_id}`}
                    pending={write.busy}
                    onClick={() => setConfirmDeleteId(d.skill_id)}
>>>>>>> REPLACE
```

**SL-E10** (M2)

```
<<<<<<< SEARCH
                )}
              </div>
            </div>
          );
        })
      )}

      {rowError && (
        <div data-testid="skill-row-error" style={{ fontSize: 10, color: '#d05050', marginTop: 6 }}>
          {rowError}
        </div>
      )}
=======
                )}
              </div>
              {write.text && (
                <div
                  role="status"
                  data-testid={`skill-row-error-${d.skill_id}`}
                  style={{ fontSize: 10, color: '#d05050', marginTop: 6, overflowWrap: 'anywhere' }}
                >
                  {write.text}
                </div>
              )}
            </div>
          );
        })
      )}
>>>>>>> REPLACE
```

### TC: `ui/src/components/personnel/ToolCertifications.tsx`

**TC-E1** (M2)

```
<<<<<<< SEARCH
import { Input } from '../ui/Input';
import { Select } from '../ui/Select';
=======
import { Input } from '../ui/Input';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
>>>>>>> REPLACE
```

**TC-E2** (M2)

```
<<<<<<< SEARCH
import { readResource } from '../../utils/resourceState';
import { isCertificationsPayload } from './ServiceRecord';
=======
import { crewScopeFetch } from '../../utils/crewScopeFetch';
import { failedResource, idleResource, loadingResource, readErrorStatus, readResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { isObject, isOptionalText, isRosterPayload, ROSTER_URL, usePanelRead } from './crewReads';
import { isCertificationsPayload } from './ServiceRecord';
>>>>>>> REPLACE
```

**TC-E3** (M2)

```
<<<<<<< SEARCH
  enabled: boolean;
}

interface RosterEntry {
  agent_id: string;
  callsign?: string | null;
  post?: string | null;
  department?: string | null;
}
=======
  enabled: boolean;
}

// The page shows a tool's name, or its id.
function isCatalogPayload(payload: unknown): payload is { tools: CatalogTool[] } {
  return isObject(payload) && Array.isArray(payload.tools) && payload.tools.every(
    (tool) => isObject(tool) && typeof tool.tool_id === 'string' && isOptionalText(tool.name),
  );
}
>>>>>>> REPLACE
```

**TC-E4** (M2)

```
<<<<<<< SEARCH
const isRevokeDraft = (draft: AccessDraft): draft is RevokeDraft => draft.kind === 'revoke';
=======
const isRevokeDraft = (draft: AccessDraft): draft is RevokeDraft => draft.kind === 'revoke';

// This page also shows a record's reason; an object there would throw while it renders.
function isCertList(payload: unknown): payload is { certifications: Certification[] } {
  return isCertificationsPayload(payload) && payload.certifications.every((cert) => !isObject(cert.reason));
}

/** Rejects with the status of a failed read. */
const readCerts = async (agentId: string): Promise<Certification[]> => (
  (await readResource(`/api/crew/${encodeURIComponent(agentId)}/tools`, isCertList)).certifications
);
>>>>>>> REPLACE
```

**TC-E5** (M2)

```
<<<<<<< SEARCH
  const [catalog, setCatalog] = useState<CatalogTool[]>([]);
  const [roster, setRoster] = useState<RosterEntry[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState('');
  // The list is tagged with the crew member it was read for: another member's rows are never shown under this one.
  const [certs, setCerts] = useState<{ agentId: string; rows: Certification[] }>({ agentId: '', rows: [] });
=======
  const catalogRead = usePanelRead('/api/tools', isCatalogPayload);
  const rosterRead = usePanelRead(ROSTER_URL, isRosterPayload);
  const catalog = catalogRead.state.data?.tools ?? [];
  const roster = rosterRead.state.data?.crew ?? [];
  const [selectedAgentId, setSelectedAgentId] = useState('');
  // The state is tagged with the crew member it was read for: another member's rows are never shown under this one.
  const [certs, setCerts] = useState<ResourceState<Certification[]>>(() => idleResource<Certification[]>());
  const [certAttempt, setCertAttempt] = useState(0);
>>>>>>> REPLACE
```

**TC-E6** (M2)

```
<<<<<<< SEARCH
    if (selectedRef.current === agentId) setCerts({ agentId, rows });
  }, []);
  const certifications = certs.agentId === selectedAgentId ? certs.rows : null;

  const refreshCatalog = useCallback(async () => {
    try {
      const resp = await fetch('/api/tools');
      if (!resp.ok) {
        setCatalog([]);
        return;
      }
      const data = await resp.json();
      setCatalog(Array.isArray(data?.tools) ? data.tools : []);
    } catch {
      setCatalog([]);
    }
  }, []);

  const refreshRoster = useCallback(async () => {
    try {
      const resp = await fetch('/api/crew/roster');
      if (!resp.ok) {
        setRoster([]);
        return;
      }
      const data = await resp.json();
      setRoster(Array.isArray(data?.crew) ? data.crew : []);
    } catch {
      setRoster([]);
    }
  }, []);

  const refreshCertifications = useCallback(async (agentId: string) => {
    if (!agentId) {
      showCerts(agentId, []);
      return;
    }
    try {
      const resp = await fetch(`/api/crew/${encodeURIComponent(agentId)}/tools`);
      if (!resp.ok) {
        showCerts(agentId, []);
        return;
      }
      const data = await resp.json();
      showCerts(agentId, Array.isArray(data?.certifications) ? data.certifications : []);
    } catch {
      showCerts(agentId, []);
    }
  }, [showCerts]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      await Promise.all([refreshCatalog(), refreshRoster()]);
      if (cancelled) return;
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshCatalog, refreshRoster]);

  useEffect(() => {
    refreshCertifications(selectedAgentId);
  }, [selectedAgentId, refreshCertifications]);

  const selectedCallsign = roster.find((r) => r.agent_id === selectedAgentId)?.callsign || selectedAgentId;

  // null: the read failed, or answered a body the page does not accept; the draft then sends nothing (T3).
  const readCertifications = async (agentId: string): Promise<Certification[] | null> => {
    try {
      return (await readResource(`/api/crew/${encodeURIComponent(agentId)}/tools`, isCertificationsPayload)).certifications;
    } catch {
      return null;
    }
  };
=======
    if (selectedRef.current !== agentId) return;
    setCerts({ ...idleResource<Certification[]>(agentId), status: 'ready', data: rows, observedAt: Date.now(), lastSuccess: 'ready' });
  }, []);
  const certsView = certs.identity === selectedAgentId
    ? certs
    : loadingResource(idleResource<Certification[]>(selectedAgentId), selectedAgentId);
  const certifications = certsView.data;

  // BF-1132 (#2034 X8): a selection or a Retry starts with no list, and only a good answer brings one: a failure never brings an empty
  // list. Neither ends the read before it (S4, 6.6-6): its good answer still shows, and a failure changes nothing while a list is held.
  useEffect(() => {
    if (!selectedAgentId) return;
    setCerts(loadingResource(idleResource<Certification[]>(selectedAgentId), selectedAgentId));
    readCerts(selectedAgentId).then(
      (rows) => showCerts(selectedAgentId, rows),
      (error: unknown) => setCerts((held) => (
        held.identity === selectedAgentId && held.status === 'loading' ? failedResource(held, readErrorStatus(error)) : held
      )),
    );
  }, [selectedAgentId, certAttempt, showCerts]);

  // Retry's own button goes when the read starts, so focus moves to the region first.
  const retryCerts = (): void => {
    host.regionRef.current?.focus();
    setCertAttempt((n) => n + 1);
  };

  const selectedCallsign = roster.find((r) => r.agent_id === selectedAgentId)?.callsign || selectedAgentId;

  // null: the read failed, or answered a body the page does not accept; the draft then sends nothing (T3).
  const readCertifications = async (agentId: string): Promise<Certification[] | null> => {
    try {
      return await readCerts(agentId);
    } catch {
      return null;
    }
  };
>>>>>>> REPLACE
```

**TC-E7** (M2)

```
<<<<<<< SEARCH
    if (certifications === null) { setGrantError('Tool qualifications were still loading. Try again.'); return; }
=======
    if (certifications === null) {
      setGrantError(certsView.status === 'loading'
        ? 'Tool qualifications were still loading. Try again.'
        : 'Tool qualifications could not be read, so nothing was drafted.');
      return;
    }
>>>>>>> REPLACE
```

**TC-E8** (M2)

```
<<<<<<< SEARCH
  }, [selectedAgentId, selectedCallsign, grant, certifications, catalog, host]);
=======
  }, [selectedAgentId, selectedCallsign, grant, certifications, certsView.status, catalog, host]);
>>>>>>> REPLACE
```

**TC-E9** (M2)

```
<<<<<<< SEARCH
      const resp = await fetch(`/api/crew/${encodeURIComponent(draft.agentId)}/tools`, {
=======
      const resp = await crewScopeFetch(`/api/crew/${encodeURIComponent(draft.agentId)}/tools`, {
>>>>>>> REPLACE
```

**TC-E10** (M2)

```
<<<<<<< SEARCH
      const resp = await fetch(
        `/api/crew/${encodeURIComponent(draft.agentId)}/tools/${encodeURIComponent(draft.itemId)}`,
        { method: 'DELETE' },
      );
=======
      const grantUrl = `/api/crew/${encodeURIComponent(draft.agentId)}/tools/${encodeURIComponent(draft.itemId)}`;
      const resp = await crewScopeFetch(grantUrl, { method: 'DELETE' });
>>>>>>> REPLACE
```

**TC-E11** (M2)

```
<<<<<<< SEARCH
      <section ref={host.regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Tool qualifications">
=======
      <ResourceStatus label="Crew roster" state={rosterRead.state} onRetry={() => rosterRead.retry(host.regionRef.current)} />
      <ResourceStatus label="Tool catalog" state={catalogRead.state} onRetry={() => catalogRead.retry(host.regionRef.current)} />
      <section ref={host.regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Tool qualifications">
>>>>>>> REPLACE
```

**TC-E12** (M2)

```
<<<<<<< SEARCH
      {/* Certification list */}
=======
      {/* Certification list */}
      {selectedAgentId !== '' && <ResourceStatus label="Tool certifications" state={certsView} onRetry={retryCerts} />}
>>>>>>> REPLACE
```

### SR: `ui/src/components/personnel/ServiceRecord.tsx`

**SR-E1** (M2)

```
<<<<<<< SEARCH
import { isCapabilityRequestView, useStore } from '../../store/useStore';
=======
import { isCapabilityRequestView, useStore } from '../../store/useStore';
import { crewScopeFetch } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

**SR-E2** (M2)

```
<<<<<<< SEARCH
      const resp = await fetch(`/api/agent/${agentId}/vision-capability/set`, {
=======
      const resp = await crewScopeFetch(`/api/agent/${agentId}/vision-capability/set`, {
>>>>>>> REPLACE
```

### CP: `ui/src/components/profile/CapabilityPanel.tsx`

**CP-E1** (M2)

```
<<<<<<< SEARCH
import { ResourceStatus } from '../ui/ResourceStatus';
=======
import { ResourceStatus } from '../ui/ResourceStatus';
import { crewScopeFetch } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

**CP-E2** (M2)

```
<<<<<<< SEARCH
  const resp = await fetch(`/api/agent/${agentId}/capabilities/set`, {
=======
  const resp = await crewScopeFetch(`/api/agent/${agentId}/capabilities/set`, {
>>>>>>> REPLACE
```

### PH: `ui/src/components/profile/ProfileHealthTab.tsx`

**PH-E1** (M2)

```
<<<<<<< SEARCH
import { readResource } from '../../utils/resourceState';
=======
import { crewScopeFetch } from '../../utils/crewScopeFetch';
import { readResource } from '../../utils/resourceState';
>>>>>>> REPLACE
```

**PH-E2** (M2)

```
<<<<<<< SEARCH
      const response = await fetch(`/api/agent/${agent.id}/proactive-cooldown`, {
=======
      const response = await crewScopeFetch(`/api/agent/${agent.id}/proactive-cooldown`, {
>>>>>>> REPLACE
```

### AP: `ui/src/components/profile/AgentProfilePanel.tsx`

**AP-E1** (M2)

```
<<<<<<< SEARCH
import { RESOURCE_TIMEOUT_MS } from '../../utils/resourceState';
=======
import { crewScopeFetch, crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';
import { RESOURCE_TIMEOUT_MS } from '../../utils/resourceState';
>>>>>>> REPLACE
```

**AP-E2** (M2)

```
<<<<<<< SEARCH
      const response = await fetch(`/api/agent/${agentId}/vision-capability/set`, {
=======
      const response = await crewScopeFetch(`/api/agent/${agentId}/vision-capability/set`, {
>>>>>>> REPLACE
```

**AP-E3** (M2)

```
<<<<<<< SEARCH
      if (!response.ok) error = 'Ambient vision update failed. The current state has been requested.';
=======
      if (!response.ok) {
        error = crewScopeRefusal(response.status, await readJson(response))
          ?? 'Ambient vision update failed. The current state has been requested.';
      }
>>>>>>> REPLACE
```

### AD: `ui/src/components/crew/accessDraft.ts`

**AD-E1** (M2)

```
<<<<<<< SEARCH
import { provenanceWord } from './crewTruth';
=======
import { crewScopeRefusal } from '../../utils/crewScopeFetch';
import { provenanceWord } from './crewTruth';
>>>>>>> REPLACE
```

**AD-E2** (M2)

```
<<<<<<< SEARCH
  const why = answer.detail ?? 'no reason given';
=======
  // BF-1132 (#2034 F329): the crew-scope check answers before the route's handler, so nothing changed and no read is needed.
  const crewScope = crewScopeRefusal(answer.status, answer.body);
  if (crewScope !== null) return crewScope;
  const why = answer.detail ?? 'no reason given';
>>>>>>> REPLACE
```

## 4. Tests

| Key | File | What |
|---|---|---|
| TP | `ui/src/components/personnel/__tests__/PersonnelReadsAndWrites.bf1132.test.tsx` (new) | 27 cases |
| T1 | `ui/src/components/personnel/__tests__/ToolCertifications.draft.ad1312s4.test.tsx` | one header assertion |
| T2 | `ui/src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx` | one header assertion |
| T3 | `ui/src/components/profile/__tests__/CapabilityPanel.draft.ad1312s4.test.tsx` | one header assertion |
| T4 | `ui/src/components/profile/__tests__/ProfileHealth.ad1312s4.test.tsx` | one header assertion |
| T5 | `ui/src/components/personnel/RolePicker.test.tsx` | `fetch` stubbed in place of `deps` |
| T6 | `ui/src/components/personnel/SkillLibrary.test.tsx` | one test id |
| T7 | `ui/src/__tests__/AgentProfilePanel.visionToggle.test.tsx` | case A-1 added |

**Stages:**
- stage `tests` = TP, T1-E1, T2-E1, T3-E1, T4-E1, T5-E1, T5-E2, T5-E3, T5-E4, T5-E5, T5-E6, T6-E1, T7-E1
- stage `final` = stage `tests`, then CR, CW-E1 to CW-E5, RP-E1 to RP-E10, SL-E1 to SL-E10, TC-E1 to TC-E12, SR-E1, SR-E2, CP-E1, CP-E2, PH-E1, PH-E2, AP-E1 to AP-E3, AD-E1, AD-E2

**The cases on the base:**

| Case | Instances | On the base | First failing assertion |
|---|---|---|---|
| W-1 | 9 | red | the sent request: `token` is `null`, not `Bearer tok-1` |
| W-2 | 1 | red | `role-note-w2-gone` is not found |
| W-3 | 1 | red | the pressed Apply has no `aria-busy` |
| W-4 | 1 | red | the pressed Confirm retire has no `aria-busy` |
| W-5 | 2 | red | the form shows the raw reason, not "The vessel did not confirm …" |
| W-6 | 1 | red | `null` for `missing_or_malformed_authorization` |
| R-1 | 6 | red | no status with the read's label while it is pending |
| R-2 | 1 | red | the shown category is read once, not twice |
| R-3 | 1 | red | `skill-row-r3-acq` is gone after the late answer |
| R-4 | 1 | red | `tool-grant-error` is not found (a draft opened) |
| R-5 | 1 | red | `tool-cert-r5` is gone after the late failure |
| R-6 | 1 | red | `tool-cert-empty` shows after the failed read |
| G-1 | 1 | green guard | none |
| A-1 (T7) | 1 | red | `Authorization` is `null` |

**Totals.** TP has 26 red and 1 green on the base. In the edited files:
- T5 `surfaces an apply failure inline` is red (`role-note-post.yeoman` is not found); its other six cases are green.
- T6 case 4 is red (the test id); its other four are green.
- T7 has A-1 red and the rest green.
- T1 to T4 are all green.

**TP (new file `ui/src/components/personnel/__tests__/PersonnelReadsAndWrites.bf1132.test.tsx`):** (M1)

```
/** BF-1132 (#2034 F329, F330, X8): the other Personnel writes carry the page's crew-scope token, and the Role picker, the Skill
 * Library and Tool Certifications say when a read failed. The real components with fetch stubbed; the answers have the shapes of
 * src/probos/routers/crew.py, skills.py, tools.py and agents.py. An Apply or a Retire is held for the page's lifetime, by its row,
 * so each case uses its own ids. */
import { Profiler } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { refusalMessage } from '../../crew/accessDraft';
import { CapabilityPanel } from '../../profile/CapabilityPanel';
import { ProfileHealthTab } from '../../profile/ProfileHealthTab';
import type { Agent, AgentProfileData } from '../../../store/types';
import RolePicker from '../RolePicker';
import ServiceRecord from '../ServiceRecord';
import SkillLibrary from '../SkillLibrary';
import ToolCertifications from '../ToolCertifications';

type Answer = () => Response | Promise<Response>;
interface Call { at: string; token: string | null; contentType: string | null; body: unknown }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** The vessel: `METHOD url` takes the next answer of its list (the last one repeats). An unscripted request answers 404. */
function vessel(script: Record<string, Answer[]>): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const at = `${init?.method ?? 'GET'} ${String(input)}`;
    const headers = new Headers(init?.headers);
    calls.push({
      at, token: headers.get('Authorization'), contentType: headers.get('Content-Type'),
      body: init?.body ? JSON.parse(String(init.body)) : null,
    });
    const list = script[at];
    if (list === undefined) return json({ detail: 'not stubbed' }, 404);
    const n = served.get(at) ?? 0;
    served.set(at, n + 1);
    return list[Math.min(n, list.length - 1)]();
  }));
  return calls;
}

const sent = (calls: Call[], at: string): Call[] => calls.filter((call) => call.at === at);

/** An answer the case gives by hand. Giving it again does nothing, so a case with two of them gives both in one outer `finally`. */
function hold(response: Response): { answer: Answer; release: () => Promise<void> } {
  let give: (value: Response) => void = () => {};
  const promise = new Promise<Response>((done) => { give = done; });
  return { answer: () => promise, release: () => act(async () => { give(response); }) };
}

/** Time for an answer to land, before an assertion that it changed nothing. */
const settle = (): Promise<void> => act(async () => { await new Promise((done) => { setTimeout(done, 50); }); });

const click = async (testId: string): Promise<void> => { fireEvent.click(await screen.findByTestId(testId)); };
const fill = (testId: string, value: string): void => { fireEvent.change(screen.getByTestId(testId), { target: { value } }); };
/** Selects crew member `id` once the roster lists it. */
async function choose(testId: string, id: string): Promise<void> {
  await screen.findByRole('option', { name: `Crew ${id}` });
  fill(testId, id);
}

const role = (id: string): object => ({
  role_id: id, agent_type: 'yeoman', callsign: '', title: `Role ${id}`, department: 'operations',
  skills: [{ id: 'duty', min_proficiency: 3 }], tools: ['read_file'], capabilities: [],
});
const roles = (...ids: string[]): Response => json({ roles: ids.map(role) });
const applied = (agent: string, id: string): Response => json({
  agent_id: agent, applied_role: id, agent_type: 'yeoman', skills_acquired: ['duty'], tools_granted: ['read_file', 'grep'],
});
const crew = (...ids: string[]): Response => json({
  crew: ids.map((id) => ({ agent_id: id, agent_type: 'yeoman', callsign: `Crew ${id}`, post: null, department: null })), count: ids.length,
});
const definition = (id: string): object => ({
  skill_id: id, name: `Skill ${id}`, category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14, origin: 'designed',
});
const definitions = (...ids: string[]): Response => json({ definitions: ids.map(definition), count: ids.length });
const catalog = (): Response => json({
  tools: [{
    tool_id: 'file_reader', name: 'File Reader', tool_type: 'deterministic_function', description: 'Read files.', domain: '*',
    department: 'science', enabled: true,
  }],
  count: 1,
});
const certs = (...grants: string[]): Response => json({
  agent_id: 'c1',
  certifications: grants.map((id) => ({
    grant_id: id, tool_id: 'file_reader', permission: 'read', is_restriction: false, reason: 'Duty', issued_by: 'captain',
  })),
  count: grants.length,
});

const ROLES = 'GET /api/crew/roles';
const ROSTER = 'GET /api/crew/roster';
const TOOLS = 'GET /api/tools';
const C1_TOOLS = 'GET /api/crew/c1/tools';
const LIST = 'GET /api/skills/definitions';
const ACQUIRED = 'GET /api/skills/definitions?category=acquired';
const CREATE = 'POST /api/skills/definitions';
const SHOP: Record<string, Answer[]> = { [TOOLS]: [catalog], [ROSTER]: [() => crew('c1', 'c2')] };

const AGENT: Agent = {
  id: 'c1', agentType: 'CognitiveAgent', callsign: 'Ezri', displayName: 'Counselor', pool: 'crew', state: 'active',
  confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
};
const PROFILE: AgentProfileData = {
  id: 'c1', agentType: 'CognitiveAgent', callsign: 'Ezri', displayName: 'Counselor', rank: 'lieutenant', agencyLevel: 'autonomous',
  department: 'medical', personality: {}, specialization: ['counseling'], trust: 0.62, trustHistory: [0.5], confidence: 0.8,
  state: 'active', tier: 'domain', pool: 'crew', hebbianConnections: [], memoryCount: 0, uptime: 0, proactiveCooldown: 300, isCrew: true,
};

const REFUSED = "The token in this page's address was refused. Nothing was sent.";

interface Site { control: string; at: string; body: object | null; reads: Record<string, Answer[]>; view: React.JSX.Element; press: () => Promise<void> }

const SITES: Site[] = [
  {
    control: 'Apply', at: 'POST /api/crew/c1/apply-role', body: { role_id: 'w1' }, view: <RolePicker />,
    reads: { [ROLES]: [() => roles('w1')], [ROSTER]: [() => crew('c1')] },
    press: async () => { await choose('role-agent-select', 'c1'); await click('role-apply-w1'); },
  },
  {
    control: 'Create', at: CREATE, view: <SkillLibrary />, reads: { [LIST]: [() => definitions()] },
    body: { skill_id: 'w1-new', name: 'New skill', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14 },
    press: async () => {
      await click('skill-new');
      fill('skill-form-id', 'w1-new');
      fill('skill-form-name', 'New skill');
      await click('skill-form-submit');
    },
  },
  {
    control: 'Save', at: 'PUT /api/skills/definitions/w1-save', view: <SkillLibrary />, reads: { [LIST]: [() => definitions('w1-save')] },
    body: { skill_id: 'w1-save', name: 'Skill w1-save', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14 },
    press: async () => { await click('skill-edit-w1-save'); await click('skill-form-submit'); },
  },
  {
    control: 'Retire', at: 'DELETE /api/skills/definitions/w1-retire', body: null, view: <SkillLibrary />,
    reads: { [LIST]: [() => definitions('w1-retire')] },
    press: async () => { await click('skill-delete-w1-retire'); await click('skill-delete-confirm-w1-retire'); },
  },
  {
    control: 'Certify', at: 'POST /api/crew/c1/tools', view: <ToolCertifications />, reads: { ...SHOP, [C1_TOOLS]: [() => certs()] },
    body: { tool_id: 'file_reader', permission: 'read', reason: '', is_restriction: false },
    press: async () => {
      await choose('tool-agent-select', 'c1');
      await screen.findByTestId('tool-cert-empty');
      await screen.findByRole('option', { name: 'File Reader' });
      fill('tool-grant-tool', 'file_reader');
      await click('tool-grant-submit');
      await click('tool-cert-draft-confirm');
    },
  },
  {
    control: 'Revoke', at: 'DELETE /api/crew/c1/tools/g1', body: null, view: <ToolCertifications />,
    reads: { ...SHOP, [C1_TOOLS]: [() => certs('g1')] },
    press: async () => {
      await choose('tool-agent-select', 'c1');
      await click('tool-revoke-g1');
      await click('tool-cert-draft-confirm');
    },
  },
  {
    control: 'Grant vision', at: 'POST /api/agent/c1/vision-capability/set', view: <ServiceRecord agentId="c1" summary={null} />,
    body: { enabled: true, reason: 'Captain granted ambient vision' },
    reads: { 'GET /api/crew/c1/record': [() => json({ agent_id: 'c1', callsign: 'Crew c1', vision_capable: false })] },
    press: async () => { await click('sr-vision-toggle'); await click('sr-vision-draft-confirm'); },
  },
  {
    control: 'Capability', at: 'POST /api/agent/c1/capabilities/set', view: <CapabilityPanel agentId="c1" />,
    body: { kind: 'skill', id: 'summarize', enabled: false, reason: 'Captain disabled capability' },
    reads: {
      'GET /api/agent/c1/capabilities': [() => json({
        tools: [], skills: [{ id: 'summarize', name: 'Summarize', granted: true, source: 'grant' }], mesh_intents: [],
      })],
    },
    press: async () => { await click('cap-toggle-skill-summarize'); await click('cap-draft-confirm'); },
  },
  {
    control: 'Think interval', at: 'PUT /api/agent/c1/proactive-cooldown', body: { cooldown: 330 },
    view: <ProfileHealthTab profileData={PROFILE} agent={AGENT} />,
    reads: { 'GET /api/agent/c1/profile': [() => json(PROFILE)] },
    press: async () => {
      fireEvent.change(screen.getByRole('slider', { name: 'Proactive think interval' }), { target: { value: '330' } });
      await click('cooldown-draft-confirm');
    },
  },
];

interface ReadCase {
  read: string; label: string; at: string; view: React.JSX.Element; others: Record<string, Answer[]>; open: () => Promise<void>;
  bad: object; good: Answer; none: string | null; panel: () => HTMLElement; shown: () => Promise<HTMLElement>;
}
const nothing = async (): Promise<void> => {};
const region = (): HTMLElement => screen.getByRole('region', { name: 'Tool qualifications' });

const READS: ReadCase[] = [
  {
    read: 'definitions', label: 'Skill definitions', at: LIST, view: <SkillLibrary />, others: {}, open: nothing,
    bad: { definitions: [{ ...definition('r1'), category: 'constructor' }] }, good: () => definitions('r1'), none: 'No skill definitions.',
    panel: () => screen.getByTestId('skill-library'), shown: () => screen.findByText('Skill r1'),
  },
  {
    read: 'roles', label: 'Roles', at: ROLES, view: <RolePicker />, others: { [ROSTER]: [() => crew('c1')] }, open: nothing,
    bad: { roles: [{ role_id: 'r1' }] }, good: () => roles('r1'), none: 'No roles available.',
    panel: () => screen.getByTestId('role-picker'), shown: () => screen.findByTestId('role-r1'),
  },
  {
    read: 'roles-roster', label: 'Crew roster', at: ROSTER, view: <RolePicker />, others: { [ROLES]: [() => roles('r1')] }, open: nothing,
    bad: { crew: [{ callsign: 'x' }] }, good: () => crew('c1'), none: null,
    panel: () => screen.getByTestId('role-picker'), shown: () => screen.findByRole('option', { name: 'Crew c1' }),
  },
  {
    read: 'catalog', label: 'Tool catalog', at: TOOLS, view: <ToolCertifications />, others: { [ROSTER]: [() => crew('c1')] }, open: nothing,
    bad: { tools: [{ name: 'x' }] }, good: catalog, none: null,
    panel: region, shown: () => screen.findByRole('option', { name: 'File Reader' }),
  },
  {
    read: 'certs-roster', label: 'Crew roster', at: ROSTER, view: <ToolCertifications />, others: { [TOOLS]: [catalog] }, open: nothing,
    bad: { crew: [{ callsign: 'x' }] }, good: () => crew('c1'), none: null,
    panel: region, shown: () => screen.findByRole('option', { name: 'Crew c1' }),
  },
  {
    read: 'certifications', label: 'Tool certifications', at: C1_TOOLS, view: <ToolCertifications />, others: SHOP,
    open: () => choose('tool-agent-select', 'c1'),
    bad: { certifications: [{ grant_id: 'g1', tool_id: 'file_reader', permission: 'read', is_restriction: false, reason: {} }] },
    good: () => certs('g1'), none: 'No tool certifications.',
    panel: region, shown: () => screen.findByTestId('tool-cert-g1'),
  },
];

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
});

describe('The other Personnel writes (BF-1132)', () => {
  it.each(SITES)("W-1 $control: the write carries the page's token; a refused token shows its words and reads nothing again", async (site) => {
    const calls = vessel({ ...site.reads, [site.at]: [() => json({ detail: 'invalid_token' }, 401)] });
    window.history.replaceState(null, '', '/?token=tok-1');
    render(site.view);
    await site.press();
    await waitFor(() => expect(sent(calls, site.at)).toHaveLength(1));
    expect(sent(calls, site.at)).toEqual([{
      at: site.at, token: 'Bearer tok-1', contentType: site.body === null ? null : 'application/json', body: site.body,
    }]);

    expect(await screen.findByText(REFUSED)).toBeInTheDocument();
    await settle();
    expect(calls[calls.length - 1].at).toBe(site.at);
  });

  it('W-2 Apply: each answer that does not confirm shows its words under its own role, and a confirmed one shows what was applied', async () => {
    const may = 'The role may still have been applied.';
    const steps: Array<[string, Answer, string]> = [
      ['w2-gone', () => json({ detail: 'Role not found: w2-gone' }, 404), 'The vessel did not confirm Apply (404: Role not found: w2-gone).'],
      ['w2-down', () => json({ detail: 'acm_unavailable' }, 503), 'The vessel did not confirm Apply (503: acm_unavailable).'],
      ['w2-error', () => new Response('Internal Server Error', { status: 500 }), `The vessel did not confirm Apply (500). ${may}`],
      ['w2-none', () => { throw new TypeError('Failed to fetch'); }, `Apply got no answer from the vessel. ${may}`],
      ['w2-silent', () => json({}), "The vessel's answer does not say that the role was applied."],
    ];
    const at = 'POST /api/crew/w2/apply-role';
    const calls = vessel({
      [ROLES]: [() => roles(...steps.map(([id]) => id), 'w2-good')],
      [ROSTER]: [() => crew('w2')],
      [at]: [...steps.map(([, answer]) => answer), () => applied('w2', 'w2-good')],
    });
    render(<RolePicker />);
    await choose('role-agent-select', 'w2');
    for (const [id, , words] of steps) {
      await click(`role-apply-${id}`);
      expect(sent(calls, at).map((call) => call.body).pop(), id).toEqual({ role_id: id });
      expect((await screen.findByTestId(`role-note-${id}`)).textContent, id).toBe(words);
    }

    await click('role-apply-w2-good');
    expect(sent(calls, at)).toHaveLength(6);
    expect((await screen.findByTestId('role-result-w2-good')).textContent).toBe('Applied — 1 skills, 2 tools granted.');
    expect(screen.queryByTestId('role-note-w2-good')).toBeNull();
    expect(screen.getByTestId('role-note-w2-gone').textContent).toBe(steps[0][2]);
  });

  it('W-3 Apply: pending and focusable while it runs, one request for a press, and a late answer shows nothing under another crew member', async () => {
    const at = 'POST /api/crew/w3-a/apply-role';
    const refused = hold(json({ detail: 'acm_unavailable' }, 503));
    const good = hold(applied('w3-a', 'w3'));
    const calls = vessel({ [ROLES]: [() => roles('w3')], [ROSTER]: [() => crew('w3-a', 'w3-b')], [at]: [refused.answer, good.answer] });
    render(<RolePicker />);
    await choose('role-agent-select', 'w3-a');
    const button = await screen.findByTestId('role-apply-w3');
    try {
      fireEvent.click(button);
      expect(sent(calls, at)).toHaveLength(1);
      expect(button).toHaveAttribute('aria-busy', 'true');
      expect(button).toBeEnabled();
      fireEvent.click(button);
      expect(sent(calls, at)).toHaveLength(1);
      await choose('role-agent-select', 'w3-b');
      expect(button).not.toHaveAttribute('aria-busy');
      await refused.release();
      await settle();
      expect(screen.queryByTestId('role-note-w3')).toBeNull();
      expect(screen.queryByTestId('role-error')).toBeNull();

      await choose('role-agent-select', 'w3-a');
      expect((await screen.findByTestId('role-note-w3')).textContent).toBe('The vessel did not confirm Apply (503: acm_unavailable).');
      fireEvent.click(button);
      expect(sent(calls, at)).toHaveLength(2);
      await choose('role-agent-select', 'w3-b');
      await good.release();
      await settle();
      expect(screen.queryByTestId('role-result-w3')).toBeNull();
      expect(screen.queryByTestId('role-note-w3')).toBeNull();
    } finally {
      await refused.release();
      await good.release();
    }
  });

  it('W-4 Retire: pending while it runs, its words stay on its own row, another armed Retire stays armed, and only an OK answer reads the list again', async () => {
    const at = 'DELETE /api/skills/definitions/w4-a';
    const other = 'DELETE /api/skills/definitions/w4-b';
    const inUse = "Skill 'w4-a' is in use by 3 agent(s) and cannot be deleted";
    const held = hold(json({ detail: inUse }, 400));
    const calls = vessel({
      [LIST]: [() => definitions('w4-a', 'w4-b'), () => definitions('w4-a')],
      [at]: [held.answer, () => json({})],
      [other]: [() => json({ deleted: true, skill_id: 'w4-b' })],
    });
    render(<SkillLibrary />);
    await click('skill-delete-w4-a');
    try {
      await click('skill-delete-confirm-w4-a');
      expect(sent(calls, at)).toHaveLength(1);
      const confirm = screen.getByTestId('skill-delete-confirm-w4-a');
      expect(confirm).toHaveAttribute('aria-busy', 'true');
      fireEvent.click(confirm);
      expect(sent(calls, at)).toHaveLength(1);
      await click('skill-delete-w4-b');
      expect(screen.getByTestId('skill-delete-confirm-w4-b')).toBeInTheDocument();
    } finally {
      await held.release();
    }
    const words = `The vessel did not confirm Retire (400: ${inUse}).`;
    const note = await within(screen.getByTestId('skill-row-w4-a')).findByTestId('skill-row-error-w4-a');
    expect(note.textContent).toBe(words);
    await settle();
    expect(sent(calls, LIST)).toHaveLength(1);
    expect(screen.getByTestId('skill-delete-w4-a')).not.toHaveAttribute('aria-busy');
    expect(screen.getByTestId('skill-delete-confirm-w4-b')).toBeInTheDocument();

    await click('skill-delete-confirm-w4-b');
    expect(sent(calls, other)).toHaveLength(1);
    await waitFor(() => expect(screen.queryByTestId('skill-row-w4-b')).toBeNull());
    expect(sent(calls, LIST)).toHaveLength(2);
    expect(screen.getByTestId('skill-row-error-w4-a').textContent).toBe(words);

    await click('skill-delete-w4-a');
    await click('skill-delete-confirm-w4-a');
    expect(sent(calls, at)).toHaveLength(2);
    await waitFor(() => expect(screen.getByTestId('skill-row-error-w4-a').textContent)
      .toBe("The vessel's answer does not say that the skill was retired."));
    await settle();
    expect(sent(calls, LIST)).toHaveLength(3);
  });

  it.each([
    { control: 'Create', at: CREATE, status: 400, reason: "Skill 'w5-new' already exists", done: 'created' },
    { control: 'Save', at: 'PUT /api/skills/definitions/w5-old', status: 404, reason: 'Skill not found: w5-old', done: 'saved' },
  ])('W-5 $control: the form keeps what was typed and says what was not confirmed; a confirmed one closes it and reads the list again', async ({
    control, at, status, reason, done,
  }) => {
    const may = `The skill may still have been ${done}.`;
    const calls = vessel({
      [LIST]: [() => definitions('w5-old')],
      [at]: [
        () => json({ detail: reason }, status), () => new Response('Internal Server Error', { status: 500 }),
        () => { throw new TypeError('Failed to fetch'); }, () => json(definition('w5-old')),
      ],
    });
    render(<SkillLibrary />);
    await screen.findByTestId('skill-row-w5-old');
    if (control === 'Create') {
      await click('skill-new');
      fill('skill-form-id', 'w5-new');
    } else {
      await click('skill-edit-w5-old');
    }
    fill('skill-form-name', 'Typed name');
    const words = [
      `The vessel did not confirm ${control} (${status}: ${reason}).`,
      `The vessel did not confirm ${control} (500). ${may}`,
      `${control} got no answer from the vessel. ${may}`,
    ];
    for (const [n, text] of words.entries()) {
      await click('skill-form-submit');
      expect(sent(calls, at)).toHaveLength(n + 1);
      await waitFor(() => expect(screen.getByTestId('skill-form-error').textContent).toBe(text));
      expect(screen.getByTestId('skill-form-name')).toHaveValue('Typed name');
      expect(sent(calls, LIST)).toHaveLength(1);
    }

    await click('skill-form-submit');
    expect(sent(calls, at)).toHaveLength(4);
    await waitFor(() => expect(screen.queryByTestId('skill-form')).toBeNull());
    await settle();
    expect(sent(calls, LIST)).toHaveLength(2);
  });

  it('W-6 a draft refused by the crew-scope check says so; any other 401 or 403 is left to the fresh read', () => {
    const of = (status: number, detail: string): string | null => refusalMessage({ status, detail, body: { detail } });
    expect(of(401, 'missing_or_malformed_authorization'))
      .toBe('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
    expect(of(401, 'invalid_token')).toBe(REFUSED);
    expect(of(403, 'crew_scope_token_unavailable')).toBe('The crew-scope token cannot be read on the vessel. Nothing was sent.');
    expect(of(401, 'other')).toBeNull();
    expect(of(403, 'other')).toBeNull();
    expect(of(503, 'Registry offline')).toBe('Unavailable: Registry offline. Nothing changed; Apply can be tried again.');
  });
});

describe('The other Personnel reads (BF-1132)', () => {
  it.each(READS)('R-1 $read: Loading, then the failure with Retry, never an empty list; Retry keeps focus in the panel, and the data shows', async (item) => {
    const down = hold(json({ detail: 'down' }, 503));
    const unreadable = hold(json(item.bad));
    const calls = vessel({ ...item.others, [item.at]: [down.answer, unreadable.answer, item.good] });
    const status = (): string | null => screen.queryByRole('status', { name: `${item.label} status` })?.textContent ?? null;
    const notEmpty = (): void => { if (item.none !== null) expect(screen.queryByText(item.none)).toBeNull(); };
    try {
      render(item.view);
      await item.open();
      await waitFor(() => expect(sent(calls, item.at)).toHaveLength(1));
      expect(status()).toBe(`${item.label}: Loading.`);
      notEmpty();
      await down.release();
      await waitFor(() => expect(status()).toBe(`${item.label}: Unavailable. Retry the request.`));
      notEmpty();

      fireEvent.click(screen.getByRole('button', { name: `Retry ${item.label}` }));
      expect(sent(calls, item.at)).toHaveLength(2);
      expect(item.panel()).toHaveFocus();
      expect(status()).toBe(`${item.label}: Loading.`);
      notEmpty();
      await unreadable.release();
      await waitFor(() => expect(status()).toBe(`${item.label}: Request failed. Retry the request.`));
      notEmpty();

      fireEvent.click(screen.getByRole('button', { name: `Retry ${item.label}` }));
      expect(await item.shown()).toBeInTheDocument();
      expect(status()).toBeNull();
    } finally {
      await down.release();
      await unreadable.release();
    }
  });

  it('R-2 a Create confirmed after the category changed reads the shown category again, and its rows never show under another category', async () => {
    const held = hold(json(definition('r2-new')));
    const calls = vessel({ [LIST]: [() => definitions('r2-all')], [ACQUIRED]: [() => definitions('r2-acq')], [CREATE]: [held.answer] });
    const wrong: boolean[] = [];
    const look = (): void => {
      const shown = (screen.getByTestId('skill-filter-category') as HTMLSelectElement).value;
      wrong.push(shown === 'acquired' && screen.queryByTestId('skill-row-r2-all') !== null);
    };
    render(<Profiler id="skill-library" onRender={look}><SkillLibrary /></Profiler>);
    await screen.findByTestId('skill-row-r2-all');
    await click('skill-new');
    fill('skill-form-id', 'r2-new');
    fill('skill-form-name', 'New skill');
    try {
      await click('skill-form-submit');
      expect(sent(calls, CREATE)).toHaveLength(1);
      fill('skill-filter-category', 'acquired');
      expect(await screen.findByTestId('skill-row-r2-acq')).toBeInTheDocument();
    } finally {
      await held.release();
    }
    await waitFor(() => expect(sent(calls, ACQUIRED)).toHaveLength(2));
    await settle();
    expect(sent(calls, LIST)).toHaveLength(1);
    expect(screen.getByTestId('skill-row-r2-acq')).toBeInTheDocument();
    expect(wrong.length).toBeGreaterThan(0);
    expect(wrong).not.toContain(true);
  });

  it("R-3 a late answer for the category shown before changes nothing", async () => {
    const held = hold(definitions('r3-all'));
    const calls = vessel({ [LIST]: [held.answer], [ACQUIRED]: [() => definitions('r3-acq')] });
    try {
      render(<SkillLibrary />);
      expect(sent(calls, LIST)).toHaveLength(1);
      fill('skill-filter-category', 'acquired');
      expect(await screen.findByTestId('skill-row-r3-acq')).toBeInTheDocument();
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.getByTestId('skill-row-r3-acq')).toBeInTheDocument();
    expect(screen.queryByTestId('skill-row-r3-all')).toBeNull();
  });

  it('R-4 a certify press after a failed certifications read says so, drafts nothing and sends nothing', async () => {
    const calls = vessel({ ...SHOP, [C1_TOOLS]: [() => json({ detail: 'Tool permission store unavailable' }, 503)] });
    render(<ToolCertifications />);
    await choose('tool-agent-select', 'c1');
    await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(1));
    await settle();
    await screen.findByRole('option', { name: 'File Reader' });
    fill('tool-grant-tool', 'file_reader');
    await click('tool-grant-submit');
    expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications could not be read, so nothing was drafted.');
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(calls.filter((call) => !call.at.startsWith('GET '))).toEqual([]);
  });

  it('R-5 a failure of an older certifications read that lands after a newer answer changes nothing', async () => {
    const late = hold(json({ detail: 'down' }, 503));
    const calls = vessel({ ...SHOP, [C1_TOOLS]: [late.answer, () => certs('r5')], 'GET /api/crew/c2/tools': [() => certs()] });
    render(<ToolCertifications />);
    try {
      await choose('tool-agent-select', 'c1');
      await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(1));
      await choose('tool-agent-select', 'c2');
      await screen.findByTestId('tool-cert-empty');
      await choose('tool-agent-select', 'c1');
      expect(await screen.findByTestId('tool-cert-r5')).toBeInTheDocument();
      expect(sent(calls, C1_TOOLS)).toHaveLength(2);
    } finally {
      await late.release();
    }
    await settle();
    expect(screen.getByTestId('tool-cert-r5')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Tool certifications status' })).toBeNull();
  });

  it('R-6 selecting a crew member again clears the empty list shown before: no sentence and no draft after the read fails, nor during Retry', async () => {
    const again = hold(certs('r6'));
    const calls = vessel({ ...SHOP, [C1_TOOLS]: [() => certs(), () => json({ detail: 'down' }, 503), again.answer] });
    const status = (): string | null => screen.queryByRole('status', { name: 'Tool certifications status' })?.textContent ?? null;
    render(<ToolCertifications />);
    await choose('tool-agent-select', 'c1');
    await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(1));
    await screen.findByTestId('tool-cert-empty');
    await screen.findByRole('option', { name: 'File Reader' });
    fill('tool-grant-tool', 'file_reader');
    fill('tool-agent-select', '');
    expect(screen.queryByTestId('tool-cert-empty')).toBeNull();
    await choose('tool-agent-select', 'c1');
    await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(2));
    await settle();
    expect(screen.queryByTestId('tool-cert-empty')).toBeNull();
    expect(status()).toBe('Tool certifications: Unavailable. Retry the request.');
    await click('tool-grant-submit');
    expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications could not be read, so nothing was drafted.');

    try {
      fireEvent.click(screen.getByRole('button', { name: 'Retry Tool certifications' }));
      expect(sent(calls, C1_TOOLS)).toHaveLength(3);
      expect(status()).toBe('Tool certifications: Loading.');
      expect(screen.queryByTestId('tool-cert-empty')).toBeNull();
      await click('tool-grant-submit');
      expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications were still loading. Try again.');
      expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    } finally {
      await again.release();
    }
    expect(await screen.findByTestId('tool-cert-r6')).toBeInTheDocument();
    expect(status()).toBeNull();
  });

  it('G-1 a list the vessel sent empty says "No …" with no status, and no panel takes a tabindex', async () => {
    vessel({ ...SHOP, [LIST]: [() => definitions()], [ROLES]: [() => roles()], [C1_TOOLS]: [() => certs()] });
    render(<SkillLibrary />);
    expect(await screen.findByText('No skill definitions.')).toBeInTheDocument();
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.getByTestId('skill-library')).not.toHaveAttribute('tabindex');
    cleanup();

    render(<RolePicker />);
    expect(await screen.findByText('No roles available.')).toBeInTheDocument();
    await screen.findByRole('option', { name: 'Crew c1' });
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.getByTestId('role-picker')).not.toHaveAttribute('tabindex');
    cleanup();

    render(<ToolCertifications />);
    await choose('tool-agent-select', 'c1');
    expect(await screen.findByText('No tool certifications.')).toBeInTheDocument();
    await screen.findByRole('option', { name: 'File Reader' });
    expect(screen.queryByRole('status')).toBeNull();
  });
});
```

**T1-E1** (M1)

```
<<<<<<< SEARCH
    expect(sent[1].headers).toEqual({ 'Content-Type': 'application/json' });
=======
    expect(Object.fromEntries(new Headers(sent[1].headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
>>>>>>> REPLACE
```

**T2-E1** (M1)

```
<<<<<<< SEARCH
    expect(sent[1].headers).toEqual({ 'Content-Type': 'application/json' });
=======
    expect(Object.fromEntries(new Headers(sent[1].headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
>>>>>>> REPLACE
```

**T3-E1** (M1)

```
<<<<<<< SEARCH
    expect(post.headers).toEqual({ 'Content-Type': 'application/json' });
=======
    expect(Object.fromEntries(new Headers(post.headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
>>>>>>> REPLACE
```

**T4-E1** (M1)

```
<<<<<<< SEARCH
    expect(calls[1].headers).toEqual({ 'Content-Type': 'application/json' });
=======
    expect(Object.fromEntries(new Headers(calls[1].headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
>>>>>>> REPLACE
```

**T5-E1** (M1)

```
<<<<<<< SEARCH
 * skill+tool template (POST /api/crew/{id}/apply-role). Uses the `deps`
 * injection so no global fetch mock is needed. Upholds the HXI no-emoji guard. */
=======
 * skill+tool template (POST /api/crew/{id}/apply-role), with fetch answering as
 * src/probos/routers/crew.py does (BF-1132). Upholds the HXI no-emoji guard. */
>>>>>>> REPLACE
```

**T5-E2** (M1)

```
<<<<<<< SEARCH
afterEach(cleanup);
=======
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
>>>>>>> REPLACE
```

**T5-E3** (M1)

```
<<<<<<< SEARCH
function deps(overrides: any = {}) {
  return {
    fetchRoles: vi.fn(async () => roles()),
    fetchRoster: vi.fn(async () => roster()),
    applyRole: vi.fn(async () => ({
      applied_role: 'post.counselor', agent_type: 'counselor',
      skills_acquired: ['active-listening'], tools_granted: ['read_file'],
    })),
    ...overrides,
  };
}
=======
const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

const APPLIED = (): Response => json({
  agent_id: 'yeo-1', applied_role: 'post.counselor', agent_type: 'counselor',
  skills_acquired: ['active-listening'], tools_granted: ['read_file'],
});

/** The vessel: the two reads, and `answer` for an apply. Returns the applies it was sent. */
function vessel(roleList: object[] = roles(), answer: () => Response = APPLIED): { url: string; body: unknown }[] {
  const applies: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(input);
    if (init?.method === 'POST') {
      applies.push({ url, body: JSON.parse(String(init.body)) });
      return answer();
    }
    if (url === '/api/crew/roles') return json({ roles: roleList });
    if (url === '/api/crew/roster') return json({ crew: roster(), count: roster().length });
    return json({ detail: 'not stubbed' }, 404);
  }));
  return applies;
}
>>>>>>> REPLACE
```

**T5-E4** (M1)

```
<<<<<<< SEARCH
  it('renders every role with its loadout summary', async () => {
    render(<RolePicker deps={deps()} />);
=======
  it('renders every role with its loadout summary', async () => {
    vessel();
    render(<RolePicker />);
>>>>>>> REPLACE
```

**T5-E5** (M1)

```
<<<<<<< SEARCH
  it('expands a role to show skills, tools, and served capabilities', async () => {
    render(<RolePicker deps={deps()} />);
=======
  it('expands a role to show skills, tools, and served capabilities', async () => {
    vessel();
    render(<RolePicker />);
>>>>>>> REPLACE
```

**T5-E6** (M1)

```
<<<<<<< SEARCH
  it('requires a crew member before applying', async () => {
    const d = deps();
    render(<RolePicker deps={d} />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    expect(screen.getByTestId('role-error').textContent).toContain('Select a crew member');
    expect(d.applyRole).not.toHaveBeenCalled();
  });

  it('applies a role to the selected agent and shows the result', async () => {
    const d = deps();
    render(<RolePicker deps={d} />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    fireEvent.change(screen.getByTestId('role-agent-select'), { target: { value: 'yeo-1' } });
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    await waitFor(() => expect(d.applyRole).toHaveBeenCalledWith('yeo-1', 'post.counselor'));
    await waitFor(() =>
      expect(screen.getByTestId('role-result-post.counselor').textContent).toContain('1 skills, 1 tools'),
    );
  });

  it('surfaces an apply failure inline', async () => {
    const d = deps({ applyRole: vi.fn(async () => null) });
    render(<RolePicker deps={d} />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    fireEvent.change(screen.getByTestId('role-agent-select'), { target: { value: 'yeo-1' } });
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    await waitFor(() => expect(screen.getByTestId('role-error').textContent).toContain('Apply failed'));
  });

  it('renders empty-state copy when no roles are available', async () => {
    render(<RolePicker deps={deps({ fetchRoles: vi.fn(async () => []) })} />);
    await waitFor(() => expect(screen.getByTestId('role-empty')).toBeTruthy());
  });

  it('uses NO emoji (HXI #3)', async () => {
    const { container } = render(<RolePicker deps={deps()} />);
=======
  it('requires a crew member before applying', async () => {
    const applies = vessel();
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    expect(screen.getByTestId('role-error').textContent).toContain('Select a crew member');
    expect(applies).toEqual([]);
  });

  it('applies a role to the selected agent and shows the result', async () => {
    const applies = vessel();
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    await screen.findByRole('option', { name: 'Yeo — Yeoman' });
    fireEvent.change(screen.getByTestId('role-agent-select'), { target: { value: 'yeo-1' } });
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    await waitFor(() => expect(applies).toEqual([{ url: '/api/crew/yeo-1/apply-role', body: { role_id: 'post.counselor' } }]));
    await waitFor(() =>
      expect(screen.getByTestId('role-result-post.counselor').textContent).toContain('1 skills, 1 tools'),
    );
  });

  it('surfaces an apply failure inline', async () => {
    const applies = vessel(roles(), () => json({ detail: 'Role not found: post.yeoman' }, 404));
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.yeoman'));
    await screen.findByRole('option', { name: 'Yeo — Yeoman' });
    fireEvent.change(screen.getByTestId('role-agent-select'), { target: { value: 'yeo-1' } });
    fireEvent.click(screen.getByTestId('role-apply-post.yeoman'));
    await waitFor(() => expect(applies).toEqual([{ url: '/api/crew/yeo-1/apply-role', body: { role_id: 'post.yeoman' } }]));
    await waitFor(() => expect(screen.getByTestId('role-note-post.yeoman').textContent)
      .toBe('The vessel did not confirm Apply (404: Role not found: post.yeoman).'));
  });

  it('renders empty-state copy when no roles are available', async () => {
    vessel([]);
    render(<RolePicker />);
    await waitFor(() => expect(screen.getByTestId('role-empty')).toBeTruthy());
  });

  it('uses NO emoji (HXI #3)', async () => {
    vessel();
    const { container } = render(<RolePicker />);
>>>>>>> REPLACE
```

**T6-E1** (M1)

```
<<<<<<< SEARCH
      expect(screen.getByTestId('skill-row-error').textContent).toContain('in active use');
=======
      expect(screen.getByTestId('skill-row-error-skill-diag').textContent).toContain('in active use');
>>>>>>> REPLACE
```

**T7-E1** (M1)

```
<<<<<<< SEARCH
    await waitFor(() => expect(sets.length).toBe(1));
    expect(sets[0].enabled).toBe(true);
  });
=======
    await waitFor(() => expect(sets.length).toBe(1));
    expect(sets[0].enabled).toBe(true);
  });

  it("A-1 the write carries the page's crew-scope token, and a refused token shows its words after the state is read again", async () => {
    const requests = controlledRequests();
    window.history.replaceState(null, '', '/?token=tok-1');
    try {
      render(<AgentProfilePanel />);
      await settleRead(requests.profiles[0], true);
      fireEvent.click(screen.getByLabelText('Disable ambient vision'));
      expect(requests.writes).toHaveLength(1);
      const write = vi.mocked(global.fetch).mock.calls.find(([input]) => String(input) === `/api/agent/${AGENT_ID}/vision-capability/set`);
      expect(new Headers(write?.[1]?.headers).get('Authorization')).toBe('Bearer tok-1');
      const before = requests.profiles.length;
      await act(async () => requests.writes[0].resolve(Response.json({ detail: 'invalid_token' }, { status: 401 })));
      expect(requests.profiles).toHaveLength(before + 1);
      await settleRead(requests.profiles[before], true);
      expect(screen.getByRole('alert')).toHaveTextContent("The token in this page's address was refused. Nothing was sent.");
      expect(screen.getByLabelText('Disable ambient vision')).toBeEnabled();
    } finally {
      window.history.replaceState(null, '', '/');
    }
  });
>>>>>>> REPLACE
```

In A-1 the held requests need no release: the file's `cleanup` unmounts the panel, which aborts them.

**The caller and the route of each stub:**

| Stub | Production caller | Route |
|---|---|---|
| `POST /api/crew/{id}/apply-role` | `RolePicker` `apply` | `crew.py:594` |
| `GET /api/crew/roles`, `/roster` | `RolePicker`; roster also `ToolCertifications` | `crew.py:582`, `:39` |
| `/api/skills/definitions` (GET, POST, PUT, DELETE) | `SkillLibrary` | `skills.py:422`, `:445`, `:463`, `:480` |
| `GET /api/tools` | `ToolCertifications` | `routers/tools.py` |
| `/api/crew/{id}/tools` (GET, POST, DELETE) | `ToolCertifications` | `crew.py:374`, `:406`, `:454` |
| `POST /api/agent/{id}/vision-capability/set` | `ServiceRecord`, `AgentProfilePanel` | `agents.py:1145` |
| `POST /api/agent/{id}/capabilities/set` | `CapabilityPanel` | `agents.py:1806` |
| `PUT /api/agent/{id}/proactive-cooldown` | `ProfileHealthTab` | `agents.py:427` |

The 401 and its code are what `require_crew_scope` answers (`routers/auth.py:53`, `:68`). No route above gives it today.

## 5. Enumeration (for the reviewer)

- **Writers of the changed routes.** The nine sites of §1. The search was `vision-capability/set|proactive-cooldown|apply-role|/api/skills/definitions` over `ui/src` and `ui/e2e`. The `capabilities/set` and `/tools` writes were found by the `fetch\(` search of §15.
- **Callers of `refusalMessage` (5):** `ServiceRecord.tsx:451`, `ToolCertifications.tsx:284` and `:326`, `CapabilityPanel.tsx:262`, `ProfileHealthTab.tsx:91`. All five now send the token.
- **Callers of `CrewWrites.send` (9 after this change):** three in `StandingOrders.tsx`, four in `SkillManagement.tsx`, and the new ones in `RolePicker.tsx` and `SkillLibrary.tsx`. BF-1130's test also calls it. The existing `whenDone` callbacks take no parameter, and the wider type accepts them.
- **Callers of `useCrewWrites` (4):** `StandingOrders.tsx`, `SkillManagement.tsx`, `SkillLibrary.tsx`, and `RolePicker.tsx` (without a reader).
- **Uses of `usePanelRead` (5):** the definitions, the roles, the catalog, and the roster twice.
- **Mounts:** `CrewPersonnelConsole.tsx` mounts `SkillLibrary`, `ToolCertifications` and `RolePicker`, one tab at a time.
- **Removed exports:** `fetchRolesApi`, `fetchRosterApi`, `applyRoleApi` and `RolePickerProps`. Nothing imports them. `mcp/McpAgentAccess.tsx` has its own `fetchRosterApi`.
- **Test id changed:** `skill-row-error` becomes `skill-row-error-<skill id>`. Its one reader is T6.
- **Callers of `isCertificationsPayload` (2):** `ServiceRecord.tsx:353`, and `ToolCertifications.tsx` through `isCertList`. The check itself does not change.
- **Source readers:** `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` scans these files for raw controls. None is added.

## 6. Mutation table (orchestrator, guarded runner, one worker)

**Rules:**
- Each `old` is one line and occurs once in its file at stage `final`, compared without its leading spaces.
- The baseline passes first, and the file is restored after every row.
- A row runs TP unless it names another file.
- Record the base tree and each mutated file's sha256: this is the campaign of record.

`\|` stands for `|`, "(none)" means that the line is removed, and `×n` is the number of failing instances to expect.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| C1 | CR | `const identity = shownUrl.current;` | `const identity = url;` | R-2, R-3 |
| C2 | CR | `setHeld(pending<Data>(shownUrl.current));` | (none) | R-1 ×5: all but `'certifications'` |
| C3 | CR | `panel.focus();` | (none) | R-1 ×5: all but `'certifications'` |
| C4 | CR | `panel.tabIndex = -1;` | (none) | R-1 ×3: `'definitions'`, `'roles'`, `'roles-roster'` |
| C5 | CR | `state: held.identity === url ? held : pending<Data>(url),` | `state: held,` | R-2 |
| C6 | CR | `reading.current = controller;` | (none) | R-3 |
| C7 | CR | `return isObject(payload) && Array.isArray(payload.crew) && payload.crew.every(isRosterEntry);` | `return isObject(payload) && Array.isArray(payload.crew);` | R-1 ×2: `'roles-roster'`, `'certs-roster'` |
| K1 | CW | `write.whenDone?.(body as Record<string, unknown>);` | (none) | W-2 |
| K2 | CW | `useEffect(() => (read ? writes.addReader(read) : undefined), [writes, read]);` | (none) | W-4 |
| P1 | RP | `pending={write.busy}` | (none) | W-3 |
| P2 | RP | ``const keyOf = (roleId: string): string => `${selectedAgentId}/${roleId}`;`` | `const keyOf = (roleId: string): string => roleId;` | W-3 |
| P3 | RP | `{result && result.key === key && (` | `{result && (` | W-3 |
| P4 | RP | `says: (body) => typeof body.applied_role === 'string' && Array.isArray(body.skills_acquired) && Array.isArray(body.tools_granted),` | `says: () => false,` | W-2 |
| P5 | RP | `{roles === null ? null : roles.length === 0 ? (` | `{roles === null \|\| roles.length === 0 ? (` | R-1 `'roles'` |
| P6 | RP | `<ResourceStatus label="Roles" state={rolesRead.state} onRetry={() => rolesRead.retry(panelRef.current)} />` | (none) | R-1 `'roles'` |
| P7 | RP | `<ResourceStatus label="Crew roster" state={rosterRead.state} onRetry={() => rosterRead.retry(panelRef.current)} />` | (none) | R-1 `'roles-roster'` |
| P8 | RP | `return isObject(payload) && Array.isArray(payload.roles) && payload.roles.every(isRole);` | `return isObject(payload) && Array.isArray(payload.roles);` | R-1 `'roles'` |
| L1 | SL | `const answer = await sendWrite(url, {` | `const answer: any = await fetch(url, {` | W-1 `'Create'` and `'Save'`, W-5 ×2 |
| L2 | SL | `closeForm();` | (none) | W-5 ×2 |
| L3 | SL | `await refresh();` | (none) | W-5 ×2, R-2 |
| L4 | SL | `says: (body) => body.deleted === true,` | `says: () => true,` | W-4 |
| L5 | SL | `setConfirmDeleteId((current) => (current === skillId ? null : current));` | `setConfirmDeleteId(null);` | W-4 |
| L6 | SL | `const write = definitionWrites.get(d.skill_id);` | `const write = { busy: false, text: null };` | W-4, W-1 `'Retire'` |
| L7 | SL | `{definitions === null ? null : definitions.length === 0 ? (` | `{definitions === null \|\| definitions.length === 0 ? (` | R-1 `'definitions'` |
| L8 | SL | `<ResourceStatus label="Skill definitions" state={read} onRetry={() => retry(panelRef.current)} />` | (none) | R-1 `'definitions'` |
| L9 | SL | `? unconfirmedNote(answer, 'Create', 'The skill may still have been created.')` | `? unconfirmedNote(answer, 'Save', 'The skill may still have been saved.')` | W-5 `'Create'` |
| L10 | SL | `return isObject(payload) && Array.isArray(payload.definitions) && payload.definitions.every(isDefinition);` | `return isObject(payload) && Array.isArray(payload.definitions);` | R-1 `'definitions'` |
| L11 | SL | `useCrewWrites(definitionWrites, refresh);` | `useCrewWrites(definitionWrites);` | W-4 |
| L12 | SL | `&& isOptionalText(CATEGORY_LABELS[String(member.category)])` | (none) | R-1 `'definitions'` |
| Q1 | TC | ``const resp = await crewScopeFetch(`/api/crew/${encodeURIComponent(draft.agentId)}/tools`, {`` | ``const resp = await fetch(`/api/crew/${encodeURIComponent(draft.agentId)}/tools`, {`` | W-1 `'Certify'` |
| Q2 | TC | `const resp = await crewScopeFetch(grantUrl, { method: 'DELETE' });` | `const resp = await fetch(grantUrl, { method: 'DELETE' });` | W-1 `'Revoke'` |
| Q3 | TC | `held.identity === selectedAgentId && held.status === 'loading' ? failedResource(held, readErrorStatus(error)) : held` | `held.identity === selectedAgentId ? failedResource(held, readErrorStatus(error)) : held` | R-5 |
| Q4 | TC | `setCerts(loadingResource(idleResource<Certification[]>(selectedAgentId), selectedAgentId));` | (none) | R-1 `'certifications'`, R-4, R-6 |
| Q5 | TC | `{selectedAgentId !== '' && <ResourceStatus label="Tool certifications" state={certsView} onRetry={retryCerts} />}` | (none) | R-1 `'certifications'`, R-6 |
| Q6 | TC | `<ResourceStatus label="Crew roster" state={rosterRead.state} onRetry={() => rosterRead.retry(host.regionRef.current)} />` | (none) | R-1 `'certs-roster'` |
| Q7 | TC | `<ResourceStatus label="Tool catalog" state={catalogRead.state} onRetry={() => catalogRead.retry(host.regionRef.current)} />` | (none) | R-1 `'catalog'` |
| Q8 | TC | `setGrantError(certsView.status === 'loading'` | `setGrantError(certsView.status !== 'ready'` | R-4, R-6 |
| Q9 | TC | `host.regionRef.current?.focus();` | (none) | R-1 `'certifications'` |
| Q10 | TC | `(tool) => isObject(tool) && typeof tool.tool_id === 'string' && isOptionalText(tool.name),` | `() => true,` | R-1 `'catalog'` |
| Q11 | TC | `if (selectedRef.current !== agentId) return;` | (none) | run T1: 6.6-5 |
| Q12 | TC | `setCerts(loadingResource(idleResource<Certification[]>(selectedAgentId), selectedAgentId));` | `setCerts((held) => loadingResource(held, selectedAgentId));` | R-6 |
| Q13 | TC | `return isCertificationsPayload(payload) && payload.certifications.every((cert) => !isObject(cert.reason));` | `return isCertificationsPayload(payload);` | R-1 `'certifications'` |
| D1 | AD | `if (crewScope !== null) return crewScope;` | (none) | W-6, W-1 ×5: `'Certify'`, `'Revoke'`, `'Grant vision'`, `'Capability'`, `'Think interval'` |
| V1 | SR | ``const resp = await crewScopeFetch(`/api/agent/${agentId}/vision-capability/set`, {`` | ``const resp = await fetch(`/api/agent/${agentId}/vision-capability/set`, {`` | W-1 `'Grant vision'` |
| V2 | CP | ``const resp = await crewScopeFetch(`/api/agent/${agentId}/capabilities/set`, {`` | ``const resp = await fetch(`/api/agent/${agentId}/capabilities/set`, {`` | W-1 `'Capability'` |
| V3 | PH | ``const response = await crewScopeFetch(`/api/agent/${agent.id}/proactive-cooldown`, {`` | ``const response = await fetch(`/api/agent/${agent.id}/proactive-cooldown`, {`` | W-1 `'Think interval'` |
| V4 | AP | ``const response = await crewScopeFetch(`/api/agent/${agentId}/vision-capability/set`, {`` | ``const response = await fetch(`/api/agent/${agentId}/vision-capability/set`, {`` | run T7: A-1 |
| V5 | AP | `error = crewScopeRefusal(response.status, await readJson(response))` | `error = null` | run T7: A-1 |

Rows: C 7, K 2, P 8, L 12, Q 13, D 1, V 5: 48.

**No row for:**
- `|| controller.signal.aborted` in CR: `requestResource` already answers `null` for an aborted read in the paths the tests reach.
- The two `pending` lines of SL, which are the same line twice (L6 covers both).
- The other clauses of `isDefinition`: R-1's body fails only the label clause, and L10 covers the whole check.
- `held.identity === selectedAgentId` in Q3's line: no case fails one crew member's read while another's still runs.
- Imports and comments.

If a row survives or another case kills it, report it to the Architect before M3.

## 7. Milestones (one Builder delegation of about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB, about 290 s; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (7 files):** TP, T1, T2, T3, T4, T5, T6.

**Run A (12 files):** TP, T1, T5, T6, and
- `src/components/personnel/ToolCertifications.test.tsx`
- `src/components/personnel/StandingOrders.test.tsx`
- `src/components/personnel/SkillManagement.test.tsx`
- `src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`
- `src/components/personnel/__tests__/SkillManagement.reads.ad1312s4.test.tsx`
- `src/components/personnel/__tests__/PersonnelLifecycle.ad1312s4.test.tsx`
- `src/components/crew/__tests__/accessDraft.ad1312s4.test.ts`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`

**Run B (12 files):** T2, T3, T4, and
- `src/components/personnel/ServiceRecord.test.tsx`
- `src/components/personnel/ServiceRecord.vision.test.tsx`
- `src/components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx`
- `src/components/personnel/__tests__/ServiceRecord.identity.ad1312s1b.test.tsx`
- `src/components/personnel/CrewPersonnelConsole.test.tsx`
- `src/components/personnel/__tests__/CrewPersonnelConsole.preselect.ad1312s1a.test.tsx`
- `src/components/profile/__tests__/CapabilityPanel.test.tsx`
- `src/components/profile/__tests__/CapabilityPanel.inspect.ad1312s1a.test.tsx`
- `src/components/bridge/__tests__/writesSettle.bf1130.test.tsx` (it is there once BF-1130 has landed)

**Run C (1 file, alone):** T7. **Run D (1 file, alone):** `src/__tests__/AgentTelemetry.issue1370.test.tsx`.

**Memory:** runs C and D mount the whole profile panel, so they are the largest and need a measurement on the base first. The peak of the other runs is not measured either. If a run hits the cap, split it and report it.

**Warning lines** (`not wrapped in act`). The orchestrator counts them on the base for Runs A and B without TP, and for C and D. By reading, no count changes in an existing file and TP prints none. T5 is the file most likely to move, because its two reads now land separately. Report a different count with the case that prints it; it is not a hard stop.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once. Type-check stage `final` in a scratch tree. | the base tree; each stage's sha256 |
| Base runs | orchestrator, before M1 | none | Runs A and B without TP; Runs C and D | warning-line counts; peak memory; test counts |
| M1 | Builder | stage `tests` | Run M1, then Run C, on the base's production files. §4's table must hold. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | the rest of stage `final` | Runs A, B, C and D: all green. | the runs' counts and warning lines; the ten files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or a test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- The writes' URLs, methods and bodies, and the routes. No route is gated by this change.
- The reads do not carry the token.
- Once the reads have ended with a good answer, the three views show what the base shows. The "Loading." status is new. It shows for a first read, a new category or crew member, and Retry.
- During the read after a confirmed Create, Save or Retire, the last skill list stays, without a status, as on the base. If that list was empty, "No skill definitions." stays until the new read ends. A failed read then shows its status in place of the list.
- When the drafts read before and after a write, their words for every other answer to the write, and their focus. A failed read of theirs leaves the list as it is. In Tool Certifications these reads now also refuse a record whose reason is an object.
- Role apply and Skill retire have no time limit. If their request never settles, the row stays pending until the page is reloaded. The Profile's vision write keeps its own 15 s limit, and the state is then read again.
- A late good answer for an older certifications read of the crew member shown still replaces the list (S4, 6.6-6). If it lands while a newer read or a Retry runs, it ends the Loading status and brings the list, also an empty one, and a certify draft can then open.
- While a certifications list is held for the crew member shown, a failure of another selection or Retry read of the same list changes nothing, whichever was sent first. The page shows what the vessel sent, and a draft still reads the list again before it writes.
- With no certifications list held, the first failure shows, also when it is an older read's and a newer read still runs. A good answer then replaces it.
- If the vessel denies access to a selection or Retry read of the certifications while no list is held, the page says so and shows no list. No answer of the vessel does this today.
- A role result that arrives while another crew member is selected is not shown later. A failure is: its words wait on that row.
- The Skill Library's form buttons have no pending state, and an answer that arrives after Cancel still writes to the form (§9).
- A Create answered after the tab was left still sends one more read, as on the base.
- An empty list that the vessel sends because its store is missing (F328's class): the page cannot tell.

## 9. Follow-ups

**Settled here:** F330, X8, and F329's HXI step for the nine sites. F329 stays unticked until the routes are gated.

**For the main lane, in F329:**
1. Step (2) covers three routers, not one: `crew.py`; `skills.py` (the three definition writes); and `agents.py` (vision, capabilities, think interval).
2. Six appearance writes of `AgentProfilePanel.tsx` (`:567`, `:641`, `:919`, `:943`, `:961`, `:978`) still send no token. They need the HXI step before their routes are gated.
3. The Captain needs a rebuilt `ui/dist` before any of these routes is gated.

**Left out:** F332, for the wave that takes F331, F334 and F335 in `StandingOrders.tsx` and `SkillManagement.tsx`. Recommended there: keep the text, the priority and the pick per crew member.

**New rows to file on #2034** (after a duplicate search; all by reading, reach not measured):
1. Saving an edited skill sends no `origin`, and `_definition_from_body` builds a new definition (`skills.py:396-419`). The origin becomes `designed`, and the preferred tools, composites and synergy partners are lost (`skill_framework.py:622-629`, `:1181-1200`). For the main lane, P2: a normal edit loses data.
2. The Skill Library's BUILT-IN badge tests `origin === 'builtin'`, while the vessel sends `built_in` (`skill_framework.py:622`). The badge does not show for a skill with that origin.
3. The Skill Library's Create and Save have no pending state, and an answer after Cancel is written to a closed form.
4. Applying a role answers 200 with empty lists when the skill service is missing or a step fails (`commissioning.py:40-46`, `:104`, `:150`). The page then says "Applied — 0 skills, 0 tools granted." It belongs beside F328, for the main lane.
5. After a confirmed Retire removes its row, focus falls to the page: the class of F334.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1132 (#2034 F329's HXI step, F330, X8), UI only. Contract: `prompts/bf-1132-personnel-writes-send-the-token-and-failed-reads-say-so.md`, section 2.
>
> **Verify these properties:**
> 1. Each of the nine writes sends the same URL, method and body as before, once for a press, with the page's token when it has one.
> 2. Each text is true on every path that shows it. No text says that a write was refused after it may have taken effect.
> 3. "No skill definitions.", "No roles available." and "No tool certifications." show only for a list the vessel sent empty; a failure never brings one of them. The first two do not show while a first read, the read of a new category, or a Retry runs. During the read after a confirmed Create, Save or Retire, the last skill list stays by design (section 2 rule 6, section 8). "No tool certifications." needs an empty list held for the crew member shown. Selecting a crew member and Retry clear the list. An older read's good answer may bring it back while the newer read runs, or after that read failed, by design (section 2 rule 7, section 8).
> 4. A body the route sends today is accepted. A body with a value the page would throw on while it renders is a failed read.
> 5. Of two reads by `usePanelRead`, the older never replaces the newer. A list read for one category never shows under another, not even for one frame.
> 6. A read after a write uses the category shown when the write is answered.
> 7. A role's pending state, words and result show only under the crew member they are for.
> 8. The answer for one Retire does not close another row's confirmation, and only an OK answer reads the list again.
> 9. A certify draft opens only while the page holds a list that the vessel sent for the crew member shown. Selecting a crew member and Retry clear the list, and until a good answer lands a certify press drafts nothing. An older read's good answer counts, also while a newer read or a Retry runs or after it failed (S4's late good read, by design). While a list is held, a failed read of it changes nothing in it.
> 10. For any answer to its write other than the three of the crew-scope check, each of the five drafts behaves as before.
> 11. Retry leaves focus in its panel. With no Retry pressed, no panel gains a `tabindex`.
> 12. Each new case asserts its premise first. Every request TP holds is released in a `finally`, and a case with two holds releases both in one outer `finally`. The edited cases keep their assertions.
> 13. No file outside §0's list and §4's table changes, apart from §11's tracking files.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1132 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts and warning lines, the campaign of record, §12's checks, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date.
   - Heading: `**BF-1132 (<date>), #2034 F329 (HXI step), F330 and X8 -- Personnel's other writes send the page's crew-scope token, and its role, skill and tool views say when a read failed.**`
   - Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom and Chromium with stubs; live reach not measured), the contract path.
   - The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1132 -- a Personnel view reads through one hook, and its writes carry the token (`<date>`, #2034 F329, F330, X8)
   - **The rule.** The Role picker, the Skill Library and Tool Certifications read their catalogs and rosters through `usePanelRead`. There, a failed read shows its status, never an empty list, and a new read ends the one before. The read after a confirmed skill write keeps the list shown until its answer. The certifications list keeps its own read: selecting a crew member or pressing Retry clears the list, any good answer for the crew member shown brings it back, also an older read's while a newer one runs, and a failure shows only while no list is held. Role apply and Skill retire are held by row in `crewWrites.ts`. The access drafts keep their own reads around a write, which leave the list shown when they fail, and gain the token and its words.
   - **Why.** Nine writes sent no crew-scope token, so their routes could not be gated. A failed certifications read made a draft state that there were no records.
   - **Rejected.** Moving the drafts to `sendWrite`, which drops the reason they show; ending a certifications read when the crew member changes, which S4 pins against.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **#2034, after the merge:** tick F330 and X8; add §9's three points to F329 and leave it unticked; file §9's rows after a duplicate search; comment with the pull request and the merge commit.

## 12. PR text rules and the live check

**Title:** `HXI: Personnel's remaining writes send the page's crew-scope token, and its role, skill and tool views say when a read failed`

**Body:**
- UI only; the Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the live check; the follow-ups.
- The last line is `Refs #2034`. No closing line. The title carries no `AD-` or `BF-` and none of close, fix or resolve.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain, optional).**
- **Prerequisites:** `ui/dist` rebuilt from this merge and the page reloaded with Ctrl+Shift+R, so the page runs this change; the vessel running, so the lists load. Step 4 needs the vessel stopped with the page left open, so do it only at a stop that is planned anyway.
- **Actions:**
  1. Open Personnel, then Roles, Skills and Tool Certs. **Expected:** each list looks as before.
  2. Open the HXI with its `?token=` address, and open the browser's Network tab. In Skills, create a skill named `captain-check`. **Expected:** the form closes and the skill shows. The POST request has `Authorization: Bearer …`.
  3. Press Retire on `captain-check`, then Confirm retire. **Expected:** the row goes, and the DELETE request has the same header. Repeat steps 2 and 3 from an address without a token: both work, with no such header.
  4. Vessel stopped, same page: open Roles. **Expected:** "Crew roster: Unavailable. Retry the request." and "Roles: Unavailable. Retry the request.", not "No roles available.". Start the vessel and press both Retry buttons: the lists show.
- **Not visible on demand:** a refused token, because none of these routes checks it yet.
- **Not known:** how the rest of the page behaves while the vessel is stopped.

**Without the Captain (the orchestrator, Chromium, in the lab tree, outside any gate window; the result goes in the Build notes).** Check first that nothing listens on port 5173. Every request is answered inside the browser.
1. **Idle, base against candidate, at 390 px and 1440 px:** with two roles, two skills, two tools and one certification, the `outerHTML` and the boxes of the three views are equal once the reads have ended, after generated ids are normalized.
2. **Reads:** fail each of the six reads. The status shows, and nothing scrolls sideways that does not on the base. Press each Retry from the keyboard: focus is in its panel, and Escape still closes Personnel. Record the focus ring as seen.
3. **Writes:** with `?token=tok-1`, send each write of W-1 and record its `Authorization` header. Answer 401 `invalid_token`: the words show at the control.
4. **Pending:** hold an Apply and a Confirm retire started from the keyboard. The button keeps focus, and Enter sends nothing more.
5. **Another crew member:** hold an Apply, select another crew member, and answer 503. Nothing shows. Select the first one: the words show.
6. **The longest words** at 390 px: a Retire answered 400 with a long skill id.
7. Run `ui/e2e/ad1312s4-administration.spec.ts` and `ui/e2e/ad1312s1b-records.spec.ts` on the candidate, and compare any failure with the base.

A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named cases.
3. `git diff --name-only origin/main...HEAD` lists §0's files, §4's test files, this prompt and §11's tracking files.
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1132 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **Internal, absorbed:**
  - BF-1128: `crewWrites.ts`, the read lifecycle of `StandingOrders.tsx`, and focus before a Retry goes.
  - BF-1102 and BF-1118: the crew-scope words, and the token before the gate.
  - AD-1312 S4: the drafts, and case 6.6-6.
- **External:** not searched. This is repair work on patterns the repository already has.
- **Blind spots settled:**
  - Two writers of the same routes outside the filed list.
  - A draft that states "No records on file" after a failed read.
  - A read after a write that uses an old category.
  - A late failure that drops newer rows.
  - An empty list kept from before a selection or a Retry, which would stand in for the read that then failed.
  - Crew-scope words on a page that never sends the token.
- **Considered, deferred:** §9.

## 15. Verified Against Codebase (2026-12-24 at `refs/review/w8-base` = `c68be017fae83f1af104e0d3664e229620db7dff`)

```
git ls-tree refs/review/w8-base <files>
  268e3a789221ea5aa990d6296a893afb80f5675a ui/src/components/personnel/RolePicker.tsx
  2c1fb7adfa5800af216c2006a15a4ff80072da1c ui/src/components/personnel/SkillLibrary.tsx
  dd4511193f3b2514cf1125033ff8346d766b35d0 ui/src/components/personnel/ToolCertifications.tsx
  a2ea93036265f369abd981eb7e0ee11e95e886b4 ui/src/components/personnel/ServiceRecord.tsx
  552c96b68a4f71dcca6f6771ec6317cceef1bb09 ui/src/components/personnel/crewWrites.ts
  e66f7debd870bb0ae57b74f7c010a7eaf53ee565 ui/src/components/profile/CapabilityPanel.tsx
  2ce7bcd8aea0ca5a3ab5718ce547e5b8ac487867 ui/src/components/profile/ProfileHealthTab.tsx
  68da24c33e2633563e8b573094ca10e3d70ab321 ui/src/components/profile/AgentProfilePanel.tsx
  c2e68988cc62bc27e0459b2aedf4f48327507791 ui/src/components/crew/accessDraft.ts
  38083b34a0ac92818500148915067b6cf964ea5b ui/src/components/personnel/RolePicker.test.tsx
  bfe459485194a853646b387f8506e1e32fec4297 ui/src/components/personnel/SkillLibrary.test.tsx
  ef5d49d4fda984e75b6dd4e6f133d74c92bba04e ui/src/components/personnel/__tests__/ToolCertifications.draft.ad1312s4.test.tsx
  ad7731a754a4e29de1cbc8e2a9d40c734c002655 ui/src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx
  f6963130111707cb3d03b13fbbfefa69119b5bef ui/src/components/profile/__tests__/CapabilityPanel.draft.ad1312s4.test.tsx
  c79f7b51762f34d26c3abc37cf81eb60d59e1de7 ui/src/components/profile/__tests__/ProfileHealth.ad1312s4.test.tsx
  0bcf74b8db359d004a23e4e559b20beb7439b9cf ui/src/__tests__/AgentProfilePanel.visionToggle.test.tsx
  d02e3500e0d16dcd5ac20560f0f8f02ac6bc2eca ui/src/components/bridge/bridgeWrites.ts
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
  9e0da392e888e3de727d263b246245b808202fbf ui/src/utils/resourceState.ts
  3c3f1acb59f99cd74bd57215b5c0fb911478a2aa ui/src/components/ui/ResourceStatus.tsx
  90614d553cf8f0f14c80a40309b21bd0a40a738d src/probos/routers/crew.py
  4daecf28dd242ba7b61f8df880fed008f14f30f4 src/probos/routers/skills.py
  0dff949eec116617848eeaab9fd05fd7fe0cc6a1 src/probos/routers/agents.py
Read whole: RolePicker.tsx, SkillLibrary.tsx, ToolCertifications.tsx, crewWrites.ts, accessDraft.ts, AccessDraftStrip.tsx, ConfirmStrip.tsx,
  ProfileHealthTab.tsx, StandingOrders.tsx, bridgeWrites.ts, crewScopeFetch.ts, resourceState.ts, ResourceStatus.tsx, Button.tsx,
  RolePicker.test.tsx, SkillLibrary.test.tsx, ToolCertifications.test.tsx, ToolCertifications.draft, visionToggle
Read by range: ServiceRecord.tsx 196-245, 381-505; CapabilityPanel.tsx 1-330; AgentProfilePanel.tsx 1-50, 211-330; crew.py 36-80,
  374-451, 539-665; skills.py 385-496; skill_framework.py 589-593, 1169-1280; commissioning.py 39-156; tools/permissions.py 92-168;
  the edited blocks of T2, T3 and T4
Revision 1: SkillCategory has three values, pcc, role and acquired (skill_framework.py:589-593). A grant's reason is a TEXT column that
  cannot take an object, but a number sent to crew.py:441 stays in the cache as a number (permissions.py:142-159). ServiceRecord.tsx
  shows no reason. resourceState.ts:34-48: loadingResource keeps the data of the state it is given unless the identity changes, and
  failedResource keeps it unless the status is unauthorized.
skills.py and crew.py answers: definitions {definitions, count}; delete {deleted: true, skill_id}; roles {roles}; roster {crew, count};
  apply-role {agent_id, applied_role, agent_type, skills_acquired, tools_granted}
bridgeWrites.ts imports ../../utils/crewScopeFetch only, and that file imports nothing: no import cycle through SL, AD or CW
git diff --name-only refs/review/w8-base origin/main -- ui   prints nothing
```

### Absence Verified (2026-12-24)

The bridge denies `git grep`, so A1, A3 and A4 used the Grep tool in the work tree `D:\ProbOS-worktrees\speech-hxi-f136`. That tree also holds BF-1130's new test file. The files edited here were read at the ref itself.

```
A1 CLAIM: no other write under components/personnel sends no token
   RUN:   Grep "fetch\(|crewScopeFetch\(|sendWrite\(|requestResource\(|readResource\(" in ui/src/components/personnel/*.ts and *.tsx
   FOUND: writes by fetch: RolePicker.tsx:124; ServiceRecord.tsx:439; SkillLibrary.tsx:176, :202; ToolCertifications.tsx:268, :318.
          The other fetch lines are reads: RolePicker.tsx:110, :117; SkillLibrary.tsx:99; ToolCertifications.tsx:141, :155, :173
   HOLDS: yes
A2 CLAIM: none of the nine writes' routes is gated today
   RUN:   git show refs/review/w8-base:src/probos/routers/crew.py | grep -n -c "require_crew_scope"; the same file read for agents.py;
          skills.py searched in the same way
   FOUND: crew.py 0; skills.py 0; agents.py :63 (import), :2002 and :2033, none of them at :427, :1145 or :1806
   HOLDS: yes
A3 CLAIM: no Python test names a changed production file
   RUN:   Grep "AgentProfilePanel|ProfileHealthTab|CapabilityPanel|crewWrites|RolePicker|SkillLibrary|ToolCertifications|accessDraft" in tests
   FOUND: none
   HOLDS: yes
A4 CLAIM: four test assertions compare the headers of these writes as a plain object
   RUN:   Grep for header assertions in ui/src/**/*.test.tsx
   FOUND: ToolCertifications.draft :130, ServiceRecord.access :161, CapabilityPanel.draft :199, ProfileHealth :204. The others are on
          other routes
   HOLDS: yes
A5 CLAIM: BF-1132 is free
   RUN:   git log --all --format=%s --grep="BF-113"; git branch --list -a "*bf-113*"; Glob */prompts/bf-113*.md in D:\ProbOS-worktrees and
          D:\ProbOS-speech; gh issue list --state all; Grep "BF-113[0-9]" in docs/development/roadmap.md
   FOUND: BF-1130 (subject, branch, prompt); BF-1131 (a prompt in draft-m1); issues up to BF-1129; none in the roadmap
   HOLDS: on 2026-12-24. PENDING: run again before the commit
```

## Build notes

Written at M3 on 2026-12-24 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1132-personnel-writes-send-the-token-and-failed-reads-say-so-20261224` (the code is `75a267417`, one commit over the tests `094c2627a`, which is one commit over the contract `940915860`, revision 2; the contract sits on `91871d8bc`, the head of the BF-1130 branch, and its anchors were verified at `refs/review/w8-base` = `c68be017f`, main after pull request #2256 (BF-1128) merged; the branch is not pushed), the Builders' runs and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (27 new test instances of 13 case definitions in 1 new test file, 26 red on the base and 1, G-1, the contract's green guard; 12 edit blocks in 7 existing test files, one of which adds the case A-1; 48 mutation rows; 62 blocks in all: 48 production edit blocks, 12 test edit blocks and 2 new files); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-24 (wave 8 of the HXI queue, one contract for #2034 F329's HXI half, F330 and X8; Opus 5.6; the consult `w21-w8` ran 15:51:10 to 16:11:35Z by the stamps of its files), written against `refs/review/w8-base` and revised twice by the Architect (revisions 1 and 2). The build took three review rounds of the contract and one review of the built candidate: round 1 returned `NOT READY` with six findings (four P2, one P3 and one P4; `Size findings: 0`), round 2 (the delta) `NOT READY` with three findings (P2, P3 and P4), round 3 (the delta) `READY` with no finding, and the candidate review `READY`, `Size findings: 0`, no finding (Review).

### What was built

- `940915860` BF-1132: the build prompt (Personnel's other writes send the crew-scope token, and its role, skill and tool views say when a read failed) (c0; 2,493 lines; revision 2; 19:50:20Z)
- `094c2627a` BF-1132: tests for the other Personnel writes and reads (red on the base; M1; 8 test-side files, 669 insertions and 33 deletions; 20:51:43Z)
- `75a267417` BF-1132: the other Personnel writes send the crew-scope token, and the role, skill and tool views say when a read failed (M2; 10 production files, 311 insertions and 262 deletions; 20:51:44Z)

The commit messages are `msg-c0-bf1132.txt`, `commit-bf1132-m1.msg.txt` and `commit-bf1132-m2.msg.txt`. The candidate review read the staged change (index tree `aac46be205a88ac1b13e136904997659e003ea20`, on HEAD c0; 18 files, 980 insertions and 295 deletions); M1 and M2 together commit that index: `git rev-parse HEAD:` at `75a267417` prints `aac46be205a88ac1b13e136904997659e003ea20`, the review's index tree, and `git diff --shortstat 940915860 75a267417` prints 18 files changed, 980 insertions and 295 deletions. The `ui/` tree is `f883a084ef4c54231e1e9c91a552f5b9519e160b` at c0 (the same as at `91871d8bc`), `e46ccf68c63318311bd49437518a270bb1a5e0bf` after M1 and `104c17168a0531cb2fdc241c2f419f61fbb88c53` at `75a267417` (`git rev-parse <commit>:ui`, read when these notes were drafted). Against `91871d8bc` the branch changes 19 files: the 18 below and the contract (`git diff --shortstat 91871d8bc 75a267417`: 3,473 insertions and 295 deletions; 980 and 295 of them under `ui/`, `git diff --name-only 91871d8bc 75a267417` lists the 18 files, all under `ui/src`, and the contract, and nothing else).

The branch is stacked on the BF-1130 branch's head `91871d8bc` (`git merge-base --is-ancestor` exits 0 for both `c68be017f` and main `a3c1122f5`, pull request #2259, against `91871d8bc`), not on main. The `ui/` tree of `a3c1122f5` is `60cbe46ebcdc0ba8e4703f26f70e06a1f46be633`, the same as that of the contract's anchor `c68be017f` (`git rev-parse c68be017f:ui a3c1122f5:ui` printed the same id twice), and the `ui/` tree of `91871d8bc` differs from it by BF-1130's seven files and nothing else (`git diff --name-only c68be017f 91871d8bc -- ui` lists `crew-session-live-refresh.spec.ts`, `BuildReviewButtons.tsx`, `FullSystem.test.tsx`, `BridgeNotifications.test.tsx`, `BridgeSystemComms.ad1202.test.tsx`, `writesSettle.bf1130.test.tsx` and `bridgeWrites.ts`). The 23 blob ids of the contract's section 15 equal the blobs at `refs/review/w8-base` (`git rev-parse refs/review/w8-base:<path>`, compared for each path when these notes were drafted: 23 of 23); at c0 22 of the 23 equal (`git rev-parse 940915860:<path>`), and the one that differs is `ui/src/components/bridge/bridgeWrites.ts`, which is BF-1130's file: this contract reads it (`sendWrite` and `unconfirmedNote`, which it imports, are unchanged by BF-1130, as the c0 message says) and does not edit it. The contract needed no re-anchoring. The committed contract (blob `2d96de544c9a428a557931ba0abd6238e69df492`, 118,631 bytes) equals the saved revision 2 (`prompt-bf1132.md`) by `git hash-object --path=`.

The change's own files, `git diff --numstat 940915860 75a267417 -- ui` (the tests of M1 are 669 insertions and 33 deletions in eight files and the production files of M2 are 311 insertions and 262 deletions in ten, `git show --shortstat`; 980 insertions and 295 deletions in all):

```
21	0	ui/src/__tests__/AgentProfilePanel.visionToggle.test.tsx
4	0	ui/src/components/crew/accessDraft.ts
50	28	ui/src/components/personnel/RolePicker.test.tsx
62	85	ui/src/components/personnel/RolePicker.tsx
2	1	ui/src/components/personnel/ServiceRecord.tsx
1	1	ui/src/components/personnel/SkillLibrary.test.tsx
68	87	ui/src/components/personnel/SkillLibrary.tsx
63	78	ui/src/components/personnel/ToolCertifications.tsx
593	0	ui/src/components/personnel/__tests__/PersonnelReadsAndWrites.bf1132.test.tsx
1	1	ui/src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx
1	1	ui/src/components/personnel/__tests__/ToolCertifications.draft.ad1312s4.test.tsx
90	0	ui/src/components/personnel/crewReads.ts
12	7	ui/src/components/personnel/crewWrites.ts
6	2	ui/src/components/profile/AgentProfilePanel.tsx
2	1	ui/src/components/profile/CapabilityPanel.tsx
2	1	ui/src/components/profile/ProfileHealthTab.tsx
1	1	ui/src/components/profile/__tests__/CapabilityPanel.draft.ad1312s4.test.tsx
1	1	ui/src/components/profile/__tests__/ProfileHealth.ad1312s4.test.tsx
```

What each production file does (the contract's section 3; the keys are its keys):

- `crewReads.ts` (CR, new, 90 lines) exports `usePanelRead(url, validate)`, which reads `url` through `requestResource` and gives `{ state, refresh, retry }`; the roster check `isRosterPayload` with `ROSTER_URL`; and the helpers `isObject` and `isOptionalText`. A first read, a changed address and Retry start from Loading with no list (`start`); a new read aborts the one before it, so only the newest publishes; `refresh`, the read after a write, reads the address shown now (`shownUrl`, set in a layout effect) and keeps what is shown until its answer, without a Loading status, and a failure then replaces the list; `retry(panel)` sets `tabIndex = -1` on the panel and focuses it before it starts the read, so a panel whose Retry was never pressed takes no focus; and a state read for another address is masked (`held.identity === url ? held : pending(url)`), so a list read for one category is never shown under another, not even for one frame. A body that the `validate` function does not accept is a failed read, never an empty list.
- `crewWrites.ts` (CW; 12 insertions and 7 deletions): `whenDone` now receives the answer's body; two new instances, `roleWrites` (the Role picker's Apply, keyed by crew member and role) and `definitionWrites` (the Skill Library's Retire, keyed by skill id), join `skillWrites`; and `useCrewWrites` takes its reader as optional, so the Role picker subscribes without one.
- `RolePicker.tsx` (RP): the roles and the crew roster are read through `usePanelRead` (a failed read shows its status and Retry, and "No roles available." shows only for a list the vessel sent empty; `isRole` and `isRosterPayload` refuse a body whose values the card would throw on); Apply goes through `roleWrites.send` (the same URL, method and body as before, and the page's crew-scope token through `sendWrite`), so the button is pending while the write runs and the words and the result show only under the crew member and role they are for (key `<crew member>/<role>`); the removed `deps` of the base are gone with `fetchRolesApi`, `fetchRosterApi`, `applyRoleApi` and `RolePickerProps` (nothing imports them: the contract's section 5).
- `SkillLibrary.tsx` (SL): the definitions of the category shown are read through `usePanelRead`; Create and Save go through `sendWrite` and `unconfirmedNote` (the vessel's words in the form, what was typed kept; a confirmed write closes the form and reads the category shown when the write is answered, not the one it was sent from); Retire goes through `definitionWrites.send` (pending while it runs; only an OK answer reads the list again; the confirmation of another row is left armed); `isDefinition` refuses a category whose label is not text (a name such as `constructor` reaches an inherited function in the label table); and the row's error test id is now `skill-row-error-<skill id>`.
- `ToolCertifications.tsx` (TC): the roster and the tool catalog are read through `usePanelRead`; the certifications keep their own read (selecting a crew member or pressing Retry clears the list and starts Loading; only a good answer for the crew member shown brings a list, an older read's good answer too, so S4's case 6.6-6 holds; a failure is shown only while no list is held); a certify press with no list says that the list is still loading or could not be read and drafts nothing; Certify and Revoke go through `crewScopeFetch`; and `isCertList` refuses a record whose reason is an object.
- `ServiceRecord.tsx` (SR), `CapabilityPanel.tsx` (CP) and `ProfileHealthTab.tsx` (PH) each change one line: the vision, capability and think-interval writes call `crewScopeFetch` in place of `fetch`.
- `AgentProfilePanel.tsx` (AP): the Profile's vision switch calls `crewScopeFetch` and shows the crew-scope words for the three answers of the crew-scope check in place of "Ambient vision update failed. The current state has been requested."; it still reads the state again.
- `accessDraft.ts` (AD): `refusalMessage` answers the three crew-scope answers first (401 `missing_or_malformed_authorization`, 401 `invalid_token` and 403 `crew_scope_token_unavailable`, through `crewScopeRefusal`), so the five drafts (certify, revoke, vision, capability, think interval) show the crew-scope words and do not read again for them; any other answer is handled as before.

Unchanged, as the contract's section 8 lists (repeated under Findings recorded, Stated limits): the URL, method and body of each of the nine writes and the routes; the reads carry no token; no route is gated by this change; once the reads have ended with a good answer, the three views show what the base shows; during the read after a confirmed Create, Save or Retire the last skill list stays, without a status, as on the base (and "No skill definitions." stays if that list was empty); Role apply and Skill retire have no time limit; and the Skill Library's form buttons have no pending state. No route, setting, stored value or log line changes.

What each case proves (the contract's section 4; every case asserts its premise first, and every request TP holds is released in a `finally`, with the two holds of W-3 and R-1 released in one outer `finally`). TP, `PersonnelReadsAndWrites.bf1132.test.tsx` (new, 593 lines, 27 instances of 13 definitions), mounts the real components with `fetch` stubbed (`vessel(script)`: `METHOD url` takes the next answer of its list, an unscripted request answers 404; the answers have the shapes of `crew.py`, `skills.py`, `tools.py` and `agents.py`, as its header says):

- **W-1** (9 instances, red): for each of Apply, Create, Save, Retire, Certify, Revoke, Grant vision, Capability and Think interval, with the page address holding `?token=tok-1`: one request is sent, with the same URL, method and body, `Authorization: Bearer tok-1` and the content type; a 401 `invalid_token` shows "The token in this page's address was refused. Nothing was sent." and nothing is read again (the last call is the write).
- **W-2** (red): Apply answered 404, 503, 500, with no answer and with an OK body that does not say the role was applied shows its words under its own role (`The vessel did not confirm Apply (404: Role not found: w2-gone).`, and so on), and a confirmed one shows what was applied.
- **W-3** (red): a held Apply is pending (`aria-busy`) and still focusable, a second press sends nothing, and a late answer shows nothing under another crew member and its words wait on its own row.
- **W-4** (red): a held Retire is pending, its words stay on its own row, another armed Retire stays armed, and only an OK answer reads the list again.
- **W-5** (2 instances, red): Create and Save keep what was typed and say what was not confirmed for a 400 or 404 with a reason, a 500 and no answer; a confirmed one closes the form and reads the list again.
- **W-6** (red): `refusalMessage` gives the crew-scope words for the three crew-scope answers and `null` for any other 401 or 403; a 503 keeps its own words.
- **R-1** (6 instances, red): for the skill definitions, the roles, the roster (twice: the Role picker's and Tool Certifications') and the tool catalog, and the certifications: Loading first, then "Unavailable. Retry the request." for a 503, Retry moves focus into the panel and shows Loading again, "Request failed. Retry the request." for a body the page cannot show, and then the data; never an empty sentence.
- **R-2** (red): a Create confirmed after the category changed reads the category shown, and its rows never show under another category.
- **R-3** (red): a late answer for the category shown before changes nothing.
- **R-4** (red): a certify press after a failed certifications read says so, drafts nothing and sends nothing.
- **R-5** (red): a failure of an older certifications read that lands after a newer answer changes nothing.
- **R-6** (red): selecting a crew member again clears the empty list shown before: no sentence and no draft after the read fails, nor while Retry runs; the case asserts its first, second and third request before the assertions that depend on them.
- **G-1** (the green guard): a list the vessel sent empty says "No skill definitions.", "No roles available." or "No tool certifications." with no status, and neither the Skill Library nor the Role picker takes a `tabindex` (Tool Certifications already renders its "Tool qualifications" region with `tabIndex={-1}`, at `ToolCertifications.tsx:404` on the base and `:388` on the candidate, and G-1 does not assert on it); green on the base and on the candidate (no mutation row names it).

The edits of the seven existing test files (the contract's T1 to T7): T1 to T4 (`ToolCertifications.draft.ad1312s4`, `ServiceRecord.access.ad1312s4`, `CapabilityPanel.draft.ad1312s4` and `ProfileHealth.ad1312s4`) each compare the sent headers as headers (`new Headers(...)`) in place of a plain object, so the token can be asserted (one line each); T5 (`RolePicker.test.tsx`, six edits) stubs `fetch` with the vessel's routes in place of the removed `deps` and asserts the real apply request (`/api/crew/yeo-1/apply-role`, body `{ role_id: ... }`), and its case `surfaces an apply failure inline` now expects `role-note-post.yeoman` with "The vessel did not confirm Apply (404: Role not found: post.yeoman)."; T6 (`SkillLibrary.test.tsx`) reads the new test id `skill-row-error-skill-diag`; and T7 (`AgentProfilePanel.visionToggle.test.tsx`) gains the case **A-1** (red on the base): the vision write carries `Bearer tok-1`, and a 401 `invalid_token` shows the refused-token words after the state is read again, with the switch enabled.

| File | At the base (the oracle's `base` map: sha256 of the working-tree CRLF file; its bytes (the committed blob's bytes plus its line count); the blob's bytes at c0) | At `75a267417` (the oracle's stage final: sha256 of the working-tree CRLF file, its bytes; the committed blob's id and bytes) |
|---|---|---|
| `crewReads.ts` (CR, new) | none | `8F298D56F520ED09B545CEC9A22A0E3464D23A6AFCF920244060301816D77462` (3,640 bytes; blob `e00039750`, 3,550) |
| `crewWrites.ts` (CW) | `E71993B2C8CC9F9100274AFE41750800379D1B857EB658F58B6C8D298C226612` (3,017 bytes; blob 2,953) | `17EDE32A416AA0E9C0C9FDF233833F6EE4D5A26E363B749F553F767D7B8A13E8` (3,405 bytes; blob `7e514fdd5`, 3,336) |
| `RolePicker.tsx` (RP) | `7706CF899BEBFFD2A528A91F6136A05164A87C6A92ED860C8887E23AF8E66E76` (10,816 bytes; blob 10,521) | `DACFE53DA66E6CB4613547C07381F650D83E7910CDB65A66099AF2DD2A3E09C4` (11,008 bytes; blob `800b53d95`, 10,736) |
| `SkillLibrary.tsx` (SL) | `D08F83E33F50E140B7799A6A652DC55538139ADD4CAC25EC86ADC8928267BA32` (13,966 bytes; blob 13,539) | `A4B2F98FE87926E088EB5D2D726F5020E53E252D5488DD1CCE9088756AB7623D` (14,744 bytes; blob `593c0bb4e`, 14,336) |
| `ToolCertifications.tsx` (TC) | `0DD4AB056F3FA73A8BBFC931113AD7B169FFF6E58AE52F3F807004C1D842C3DB` (23,089 bytes; blob 22,499) | `BFBF1FEC39065B9D3BF3429344B0865643D6528207F3724CBC721B34EDC84233` (24,390 bytes; blob `adf4e9309`, 23,815) |
| `ServiceRecord.tsx` (SR) | `906A343B72729B6160880044822669BCC99D3B28D0F6B66424B543A874FD245F` (33,812 bytes; blob 33,083) | `33652B342E7BAA65FCCE5C6F3E8C37FFF4F1D950A0065FD80B9732BC37ACC926` (33,883 bytes; blob `5c4f43fa2`, 33,153) |
| `CapabilityPanel.tsx` (CP) | `F13F250C672BF2FC23DD9A0AD18E69E0A3D144BCA82CFAB2F4EF8F5A207807FC` (31,295 bytes; blob 30,645) | `97E82C4F3D1555F10958CF9603B1E6E825D75FA620C916BE7335C71F67F2BC38` (31,366 bytes; blob `b4ab83521`, 30,715) |
| `ProfileHealthTab.tsx` (PH) | `E692EB3FFF385E2A0AA5DE7507331C0A275BC12CA696AE5896F99308FCFC67D0` (10,301 bytes; blob 10,071) | `AE5ABFB2E49EA20ABBC2F8357D27C45E57776C0B09542DF375CABA13BCD260D5` (10,372 bytes; blob `e90e603eb`, 10,141) |
| `AgentProfilePanel.tsx` (AP) | `4278611C242DC42427395C0FB0FC48BF57ED3D6FD38FDF7785AF33E6647740EC` (50,496 bytes; blob 49,469) | `8F2C0A11A7D6963145BA99BA3E07438C722C0D29C131D823A35590980FDC390A` (50,689 bytes; blob `098ebd618`, 49,658) |
| `accessDraft.ts` (AD) | `158C0D95003EFDD1F4606911491A6CF6E1BBFDBF614864C128CA6B5CA4E90A62` (13,091 bytes; blob 12,859) | `784234C31E602D1AF5E278C893162B5D5FA6937DEABEA2F3A5311E452963BCEE` (13,394 bytes; blob `75b53b10f`, 13,158) |
| `PersonnelReadsAndWrites.bf1132.test.tsx` (TP, new) | none | `BFC6A83965907C5B8496493B851155D8D0C245D3414503D905A2447418D60BAB` (31,208 bytes; blob `51218f692`, 30,615) |
| `ToolCertifications.draft.ad1312s4.test.tsx` (T1) | `AF614D777394BC90D8BE8F2026C442A69705F15F807C4905A0BEFC38F0C0CC75` (23,054 bytes; blob 22,672) | `BFC7856387EF21093D1021902B11AA36FED61DE1D4434B81B920509DD649D9CA` (23,102 bytes; blob `00e2413ee`, 22,720) |
| `ServiceRecord.access.ad1312s4.test.tsx` (T2) | `1BE4FC875C8D6ECD869A68FCF82377D040F2233F6BF059EBC0744CCC5C92B0DB` (22,260 bytes; blob 21,888) | `125F39E29B8AF6EF1847504343BD2D6AA60B6C9586FE3CC3E1327F29EF20ABEA` (22,308 bytes; blob `a1a494c08`, 21,936) |
| `CapabilityPanel.draft.ad1312s4.test.tsx` (T3) | `C32C949B319AB20F7E4FDDC5B37CCD3C8F828720A8052A914D0E6CE5E078C2BA` (37,131 bytes; blob 36,480) | `C53A3A70F1810AD4E9288B8B02BEA850697A00994F78F4A2EE936697C174774C` (37,179 bytes; blob `07e237c8b`, 36,528) |
| `ProfileHealth.ad1312s4.test.tsx` (T4) | `FE76C8292221C0EB13F93112E3670967833FD74124B78A22AAA33523DF12E0E2` (21,870 bytes; blob 21,468) | `49C17191DD789C1952A7D3AC0AAD3D2A1CDBA6EE1BAA49D6AB3DC1B9F3D47B0B` (21,918 bytes; blob `ddbb01829`, 21,516) |
| `RolePicker.test.tsx` (T5) | `F373A79BD2551A979D5B8B67357017805255827B9115797CB4CF1F36F9369BE1` (4,899 bytes; blob 4,788) | `11BC15E9F23F60CDE0FB03DF106CB533E6042A4B37B0CAD6B109CFF62A4AB351` (6,024 bytes; blob `cc0a92b5e`, 5,891) |
| `SkillLibrary.test.tsx` (T6) | `9B5AB52EE0B78576F2E75CA68EA3323B5651737AE3C0056F17438935539A1909` (5,226 bytes; blob 5,091) | `7BFF471C4214968DA4D2777B9A5817D7172AD3C9B16D6716DE43A437E57B75B4` (5,237 bytes; blob `d9055af92`, 5,102) |
| `AgentProfilePanel.visionToggle.test.tsx` (T7) | `C4C2EB675B8FD88156A0E58FA61B2E3B850441BF3BC6480AA20CB4CCBE8E218D` (18,594 bytes; blob 18,244) | `5DB6C7D1A1EEA5AC646209FBB266009D0C7FEAAA661C3F4487D1706A0A450A16` (19,867 bytes; blob `7f666c346`, 19,496) |

The 18 files equal the files the orchestrator's script emitted from the contract's blocks (`oracle-w8-f138\hashes.json`, `stages.final`): `Get-FileHash` (sha256) over the 18 paths in the branch work tree (clean: `git status --short` printed nothing) at `75a267417` gave 18 of 18 equal when these notes were drafted, and the same over the scratch tree `speech-hxi-f139` (the Builders' tree and the campaign's, detached at c0 `940915860`, with the 18 files in place) gave 18 of 18 equal. The eight test-side files hash the same at stage `tests` and at stage `final`, so M1's files are M2's. The base column is the oracle's `base` map (the sixteen existing files); the base bytes of a file are its committed blob's bytes at c0 plus its line count (`git cat-file -s 940915860:<path>` and the number of lines of `git show 940915860:<path>`), because the working-tree files are CRLF and the committed blobs LF (`git ls-files --eol` prints `i/lf w/crlf` for the two files checked, `crewReads.ts` and `RolePicker.tsx`), so each blob is smaller by the file's line count; the blob sizes before and after are `git cat-file -s 940915860:<path>` and `git cat-file -s 75a267417:<path>`, and the sixteen existing files' blobs at c0 are the base's blobs (22 of the 23 anchors equal; the nine existing production files and the seven test files here are among them). The orchestrator's checks of the contract before the commit (the c0 message): its 62 blocks each apply once (48 production edit blocks, 12 test edit blocks and 2 new files), its 48 mutation rows' `old` texts each occur once, and the emitted files' sha256 equal those of the same check against `c68be017f` (`check_blocks_bf1130.py`: 42 hashes, 0 differences); the emitted files type-check (below).

### Red first (M1) and the focused set (M2)

The guarded runs: ten Vitest runs, each one worker, a 1,024 MB tree cap and 290 s, with the saved log of each in `%TEMP%\hxi-capped` and the wrapper's record in `hxi\beside-*-bf1132.*` (the `RESULT` line, the guard's first line and the sample csv). Each ran beside a gate: the first line of every record reads `gate running True` (the start charge 52.6% to 66.9%, bound 85%; the four base runs' record does not name the gate that ran at 18:19Z, and the six runs of the Builders ran beside this lane's broad gate `hxi-bf1130`, 19:54:59 to 20:47:39Z; its guard log holds its start line and its closing line and no warning). The four base runs were made by the orchestrator at the clean base `c68be017f` in the work tree `speech-hxi-f134` (`measure_base_runs.ps1`, summary `w8-prep\base-bf1132-summary.md`: 0 overlays, `changes left (tracked and untracked): 0`; the files `beside-*` show the watched wrapper `vitest_beside.ps1`, with `--reporter=verbose`); the Builders' six ran in the scratch tree `speech-hxi-f139` at c0 through `w8-run-beside.ps1` (`vitest_beside.ps1` with the gate's guard log and tree), Run M1 and Run C of M1 with `--reporter=verbose` and the four runs of M2 with `--reporter=default`, as the briefs say. The time in each row is the run's UTC end time from the runner's `vitest-guarded.csv`. Run M1 is TP, T1, T2, T3, T4, T5 and T6 (the test blocks at stage `tests` over the production files of c0, which are the base's); Run A is TP, T1, T5, T6 and eight existing files, 12 in all; Run B is T2, T3, T4 and nine existing files, the last being BF-1130's `writesSettle.bf1130.test.tsx` (it is not in the base, so the base's Run B has 11 files); Run C is T7 alone and Run D is `AgentTelemetry.issue1370.test.tsx` alone (the contract's section 7).

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run A on the base (the orchestrator, `runA-base-bf1132`, 35.6 s, peak 473 MB; its 11 existing files) (ended 18:20:14Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 11 | 151 passed; 1 line with `not wrapped in act` (`ToolCertifications.test.tsx`, case 3, `grant validates a missing tool before POSTing`) |
| Run B on the base (`runB-base-bf1132`, 35.0 s, peak 463 MB; its 11 existing files) (ended 18:21:00Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 11 | 114 passed; 4 `not wrapped in act` lines |
| Run C on the base (`runC-base-bf1132`, 8.8 s, peak 472 MB; T7 alone) (ended 18:21:14Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 1 | 26 passed; 0 such lines; stdout holds one Three.js warning ("Multiple instances of Three.js being imported.") |
| Run D on the base (`runD-base-bf1132`, 8.1 s, peak 482 MB) (ended 18:21:28Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 1 | 40 passed; 3 such lines |
| Run M1 on the base's production files (the Builder, `m1-bf1132-red`, 46.5 s, peak 425 MB; the test blocks at stage `tests`) (ended 20:00:07Z) | scratch tree `speech-hxi-f139` at c0, the eight test-side files over the production files of c0 | 7 | 28 failed, 51 passed (79; exit 1): TP 26 failed and 1 passed, `RolePicker.test.tsx` 1 failed (of 7) and `SkillLibrary.test.tsx` 1 failed (of 5), T1 6, T2 10, T3 17 and T4 7 passed; 4 `not wrapped in act` lines, in the stderr blocks of TP's W-1 `Apply`, R-4 and R-6 |
| Run C of M1 (`m1-bf1132-runC`, 10.8 s, peak 474 MB; T7 alone) (ended 20:02:15Z) | scratch tree `speech-hxi-f139` at c0, as above | 1 | 1 failed (A-1), 26 passed (27; exit 1); 0 such lines |
| Run A (the Builder, `m2-bf1132-runA`, 48.8 s, peak 457 MB; the ten production files at stage `final`) (ended 20:32:08Z) | scratch tree `speech-hxi-f139`, the 18 files over c0 | 12 | 178 passed (the base's 151 and TP's 27); 1 such line, the same as the base's |
| Run B (the Builder, `m2-bf1132-runB`, 37.5 s, peak 497 MB) (ended 20:33:10Z) | scratch tree `speech-hxi-f139`, the 18 files over c0 | 12 | 119 passed (the base's 114 and BF-1130's 5); 4 such lines, as the base's |
| Run C (the Builder, `m2-bf1132-runC`, 9.8 s, peak 498 MB; T7 alone) (ended 20:33:39Z) | scratch tree `speech-hxi-f139`, the 18 files over c0 | 1 | 27 passed (the base's 26 and A-1); 0 such lines; the same Three.js warning as the base's |
| Run D (the Builder, `m2-bf1132-runD`, 9.1 s, peak 431 MB) (ended 20:34:09Z) | scratch tree `speech-hxi-f139`, the 18 files over c0 | 1 | 40 passed; 3 such lines, as the base's |

Run A's 178 cases by file (the saved log) are TP 27, `PersonnelPanels.bf1128` 29, `PersonnelLifecycle.ad1312s4` 8, T1 6, `accessDraft.ad1312s4` 10, `convertedAreas.guard` 64, `ToolCertifications` 8, `SkillManagement.reads.ad1312s4` 2, `SkillManagement` 7, T5 7, `StandingOrders` 5 and T6 5; Run B's 119 are `CapabilityPanel.draft.ad1312s4` 17, `ServiceRecord.truth.ad1312s1b` 19, T2 10, T4 7, `CapabilityPanel.inspect.ad1312s1a` 10, `CrewPersonnelConsole.preselect.ad1312s1a` 11, `CapabilityPanel` 19, `ServiceRecord` 5, `ServiceRecord.identity.ad1312s1b` 2, `ServiceRecord.vision` 6, `writesSettle.bf1130` 5 and `CrewPersonnelConsole` 8.

The 28 red cases of Run M1 are exactly TP's 26 red instances and the two edited cases the contract names (T5's `surfaces an apply failure inline` and T6's case 4), its one green case in TP is G-1, and every case of T1 to T4 is green with the counts above. Run C's one red case is A-1. The first failure of each red case, as the saved logs give it, is the assertion the contract's section 4 table names, after its premise (every one an assertion, none an exception; the lines are the test file's, the first test-file line of each failure in the saved stderr log): W-1 (9 instances) at TP:245, the comparison of the sent request, where the log's diff shows `"token": null` against the expected `"token": "Bearer tok-1"` (9 such lines in the log), after the premise at TP:244 that one request was sent; W-2 at TP:274, `Unable to find an element by: [data-testid="role-note-w2-gone"]`; W-3 at TP:295 and W-4 at TP:337, both `expect(element).toHaveAttribute("aria-busy", "true")`, after the request-count premise; W-5 (2 instances) at TP:399, the form shows the raw reason (`Skill 'w5-new' already exists`, `Skill not found: w5-old`) where "The vessel did not confirm Create (400: ...)" and "... Save (404: ...)" are expected; W-6 at TP:414, `expected null to be 'The vessel requires its crew-scope to...'`; R-1 (6 instances) at TP:434, `expected null to be '<label>: Loading.'` (the label of each of the six reads); R-2 at TP:479 (`expected [ { ...(4) } ] to have a length of 2 but got 1`: the shown category was read once, not twice); R-3 at TP:499 (`skill-row-r3-acq` not found); R-4 at TP:512 (`tool-grant-error` not found); R-5 at TP:533 (`tool-cert-r5` not found); R-6 at TP:552 (`expected <div ...> to be null`: the empty sentence shows after the failed read), after its request-count premises; T5's case at `RolePicker.test.tsx:116` (`role-note-post.yeoman` not found); T6's case at `SkillLibrary.test.tsx:124` (`skill-row-error-skill-diag` not found); and A-1 (Run C of M1) `expected null to be 'Bearer tok-1'`. R-1's instance `roles-roster` fails with the same message as its five siblings. So no case failed at its premise and G-1 is green on the base, as the contract says it is. After the ten production files are in place all 27 instances are green in Run A (178) and A-1 in Run C (27).

Runs A to D with the build print what the base prints. The `.err.txt` of each of Runs A, B, C and D of M2 is byte-identical to the base run's (sha256, compared when these notes were drafted): Run A `62F20C53DE5FA807AA36E6E5E7B6213ED0749EE371197B6D7D63E9EBA7973483` (525 bytes, 1 line with `not wrapped in act`), Run B `D8640B0759102A2C60CD9A78BED6F7258C07C3EFE8C3EAE64DE50822F1C53DDF` (2,203 bytes, 4 such lines), Run C `E05DD39B772D643F991A40AFE5BF0AC088FF3A29D7DC10FF34A0F8886FB6B260` (120 bytes, none) and Run D `F892441E4D3735BD74D5AE2A305470D403AA9A3FED7960C49DD8805DDF2A552F` (1,590 bytes, 3 such lines). TP prints no such line in Run A. The contract expected this (section 7: no count changes in an existing file and TP prints none). A case-sensitive search of the saved logs of M2's four runs (stdout and stderr) for `BF-1132`, `Cannot update a component`, `Unhandled`, `Error:`, `Warning:` and `FAIL` finds nothing, so no line is new in kind and no wait or `act` was added beyond the contract's blocks. A search of the 30 files `beside-*-bf1132.*` (the ten runs' wrapper records) for `TRIPPED`, `REFUSED`, `killed=yes` and `WARNING` finds only the Three.js warning in the two Run C records (the base's and M2's, a line the test code prints); none was stopped (every `RESULT` line reads `killed=no`). The base runs and the Builders' runs differ in two things that the counts account for: BF-1130's file is in Run B only on the stack (114 and 5 make 119), and the base's trees hold no BF-1130 change (the nine existing production files and the seven test files are the same blobs at both). The contract's section 7 left the peaks of the runs unmeasured: they are 473, 463, 472 and 482 MB on the base and 457, 497, 498 and 431 MB with the build, under the 1,024 MB cap.

### Campaign of record

The orchestrator's runner `run_rows_bf1128.py` (not in the repository; the BF-1128 copy of `run_rows_spec.py`: a row counts as killed only when each case its cell names fails (one failing instance of an id is enough unless the spec gives a count or names an instance, as here; the record's `failed_names` lists every case that failed), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run per row through `vitest_guarded.ps1` (one worker, a 1,024 MB tree cap and 290 s; 45 rows run TP, Q11 runs T1 and V4 and V5 run T7, as their cells say), the file restored and hashed after each run, on the scratch tree `speech-hxi-f139` at c0 (its 18 files equal the committed candidate's, sha256, compared when these notes were drafted), no gate running (this lane's gate `hxi-bf1130` had ended at 20:47:39Z and the START note of the campaign says that no gate of either lane ran; the start charge of each of the 49 runs is 37.8% to 40.6% in `vitest-guarded.csv`) (20:57:56Z, the stamp of the baseline's log, to 21:09:22Z on 2026-12-24, the end time of the last row in `vitest-guarded.csv` and the time the record was saved; record `campaign-bf1132.json`, console `campaign-bf1132.run.log`, spec `rows-bf1132.json`, generated from the contract's killer cells by `make_rows_spec_bf1132.py`, oracle `oracle-w8-f138\hashes.json`). 49 runs, one at a time: the BASE (TP, T1 and T7, three files) passed 60 of 60, and each of the 48 rows of section 6 was killed by every case its cell names; 0 restore failures (`restored_hash_equal` is true in all 49 records), and no run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 49 records, so the wrapper delayed none; every `exit` is 0 for the baseline and 1 for each row; each record is complete with its stderr log found, and none reports an unhandled error or a timeout). Each row run took 7.3 s to 12.5 s, the baseline 20.9 s, the 49 records' wall time adds up to 689.9 s, and the highest peak was 498 MB (V4; V5 is 496 MB and L10 461 MB; the baseline's is 442 MB and the lowest, 431 MB, is D1).

The 48 rows are the contract's section 6 (C 7, K 2, P 8, L 12, Q 13, D 1 and V 5), each a one-line scratch edit of the file the row names; their `old` text occurs once in the emitted file (the c0 message). In every row the cases that failed are exactly the cases its cell names (the record's `failed_names` against the spec: `named_not_failed` is empty in all 48 rows, and in the table below no failed case is without its bold mark): 35 rows fail one case, 6 fail two, 3 fail three, 1 fails four (L1), 2 fail five (C2 and C3) and 1 fails six (D1), 76 failed instances in all. For instance: C1 (the identity taken from the url, not from the address shown now) fails R-2 and R-3; C2 and C3 (no start-of-read Loading, no focus on Retry) fail the five `R-1` instances that the cell names (all but `'certifications'`); C4 (no `tabIndex`) fails three; L1 to L3 (the write not through `sendWrite`, the form not closed, the list not read again) fail W-5 (both instances), L1 also W-1 `'Create'` and `'Save'`, and L3 also R-2; K1 (`whenDone` never called) fails W-2 and K2 (no reader registered) W-4; P1, P2 and P3 fail W-3 each; Q3 (a failure published from any state, not only from `loading`) fails R-5 alone; Q4 fails R-1 `'certifications'`, R-4 and R-6, Q8 fails R-4 and R-6, and Q12 (the previous list kept when a read starts) fails R-6 alone; D1 (the crew-scope words dropped from `refusalMessage`) fails W-6 and five W-1 instances; V1 to V3 fail one W-1 instance each; and V4 and V5 fail A-1 in T7. The runner's own flag `expect_ok` is true in all 49 records (the console's last line reads `49 runs; restore failures: 0; runs not as expected: []`). The table's BASE row names TP only (the script's default label, `--base-label`); the baseline ran the three files above, and its 60 are TP's 27, T1's 6 and T7's 27. The table is `campaign-table-bf1132.md`, made from the record by `campaign_table_bf1132.py`: one row per run, with the cases that failed (the named killer in bold).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: TP (the new test file)) | none | 60 passed (60) | none |
| C1 | `crewReads.ts` | R-2, R-3 | 2 failed, 25 passed (27) | **R-2**, **R-3** |
| C2 | `crewReads.ts` | R-1 x5: all but `'certifications'` | 5 failed, 22 passed (27) | **R-1 'catalog'**, **R-1 'certs-roster'**, **R-1 'definitions'**, **R-1 'roles'**, **R-1 'roles-roster'** |
| C3 | `crewReads.ts` | R-1 x5: all but `'certifications'` | 5 failed, 22 passed (27) | **R-1 'catalog'**, **R-1 'certs-roster'**, **R-1 'definitions'**, **R-1 'roles'**, **R-1 'roles-roster'** |
| C4 | `crewReads.ts` | R-1 x3: `'definitions'`, `'roles'`, `'roles-roster'` | 3 failed, 24 passed (27) | **R-1 'definitions'**, **R-1 'roles'**, **R-1 'roles-roster'** |
| C5 | `crewReads.ts` | R-2 | 1 failed, 26 passed (27) | **R-2** |
| C6 | `crewReads.ts` | R-3 | 1 failed, 26 passed (27) | **R-3** |
| C7 | `crewReads.ts` | R-1 x2: `'roles-roster'`, `'certs-roster'` | 2 failed, 25 passed (27) | **R-1 'certs-roster'**, **R-1 'roles-roster'** |
| K1 | `crewWrites.ts` | W-2 | 1 failed, 26 passed (27) | **W-2** |
| K2 | `crewWrites.ts` | W-4 | 1 failed, 26 passed (27) | **W-4** |
| P1 | `RolePicker.tsx` | W-3 | 1 failed, 26 passed (27) | **W-3** |
| P2 | `RolePicker.tsx` | W-3 | 1 failed, 26 passed (27) | **W-3** |
| P3 | `RolePicker.tsx` | W-3 | 1 failed, 26 passed (27) | **W-3** |
| P4 | `RolePicker.tsx` | W-2 | 1 failed, 26 passed (27) | **W-2** |
| P5 | `RolePicker.tsx` | R-1 `'roles'` | 1 failed, 26 passed (27) | **R-1 'roles'** |
| P6 | `RolePicker.tsx` | R-1 `'roles'` | 1 failed, 26 passed (27) | **R-1 'roles'** |
| P7 | `RolePicker.tsx` | R-1 `'roles-roster'` | 1 failed, 26 passed (27) | **R-1 'roles-roster'** |
| P8 | `RolePicker.tsx` | R-1 `'roles'` | 1 failed, 26 passed (27) | **R-1 'roles'** |
| L1 | `SkillLibrary.tsx` | W-1 `'Create'` and `'Save'`, W-5 x2 | 4 failed, 23 passed (27) | **W-1 'Create'**, **W-1 'Save'**, **W-5 'Create'**, **W-5 'Save'** |
| L2 | `SkillLibrary.tsx` | W-5 x2 | 2 failed, 25 passed (27) | **W-5 'Create'**, **W-5 'Save'** |
| L3 | `SkillLibrary.tsx` | W-5 x2, R-2 | 3 failed, 24 passed (27) | **R-2**, **W-5 'Create'**, **W-5 'Save'** |
| L4 | `SkillLibrary.tsx` | W-4 | 1 failed, 26 passed (27) | **W-4** |
| L5 | `SkillLibrary.tsx` | W-4 | 1 failed, 26 passed (27) | **W-4** |
| L6 | `SkillLibrary.tsx` | W-4, W-1 `'Retire'` | 2 failed, 25 passed (27) | **W-1 'Retire'**, **W-4** |
| L7 | `SkillLibrary.tsx` | R-1 `'definitions'` | 1 failed, 26 passed (27) | **R-1 'definitions'** |
| L8 | `SkillLibrary.tsx` | R-1 `'definitions'` | 1 failed, 26 passed (27) | **R-1 'definitions'** |
| L9 | `SkillLibrary.tsx` | W-5 `'Create'` | 1 failed, 26 passed (27) | **W-5 'Create'** |
| L10 | `SkillLibrary.tsx` | R-1 `'definitions'` | 1 failed, 26 passed (27) | **R-1 'definitions'** |
| L11 | `SkillLibrary.tsx` | W-4 | 1 failed, 26 passed (27) | **W-4** |
| L12 | `SkillLibrary.tsx` | R-1 `'definitions'` | 1 failed, 26 passed (27) | **R-1 'definitions'** |
| Q1 | `ToolCertifications.tsx` | W-1 `'Certify'` | 1 failed, 26 passed (27) | **W-1 'Certify'** |
| Q2 | `ToolCertifications.tsx` | W-1 `'Revoke'` | 1 failed, 26 passed (27) | **W-1 'Revoke'** |
| Q3 | `ToolCertifications.tsx` | R-5 | 1 failed, 26 passed (27) | **R-5** |
| Q4 | `ToolCertifications.tsx` | R-1 `'certifications'`, R-4, R-6 | 3 failed, 24 passed (27) | **R-1 'certifications'**, **R-4**, **R-6** |
| Q5 | `ToolCertifications.tsx` | R-1 `'certifications'`, R-6 | 2 failed, 25 passed (27) | **R-1 'certifications'**, **R-6** |
| Q6 | `ToolCertifications.tsx` | R-1 `'certs-roster'` | 1 failed, 26 passed (27) | **R-1 'certs-roster'** |
| Q7 | `ToolCertifications.tsx` | R-1 `'catalog'` | 1 failed, 26 passed (27) | **R-1 'catalog'** |
| Q8 | `ToolCertifications.tsx` | R-4, R-6 | 2 failed, 25 passed (27) | **R-4**, **R-6** |
| Q9 | `ToolCertifications.tsx` | R-1 `'certifications'` | 1 failed, 26 passed (27) | **R-1 'certifications'** |
| Q10 | `ToolCertifications.tsx` | R-1 `'catalog'` | 1 failed, 26 passed (27) | **R-1 'catalog'** |
| Q11 | `ToolCertifications.tsx` | run T1: 6.6-5 | 1 failed, 5 passed (6) | **6.6-5** |
| Q12 | `ToolCertifications.tsx` | R-6 | 1 failed, 26 passed (27) | **R-6** |
| Q13 | `ToolCertifications.tsx` | R-1 `'certifications'` | 1 failed, 26 passed (27) | **R-1 'certifications'** |
| D1 | `accessDraft.ts` | W-6, W-1 x5: `'Certify'`, `'Revoke'`, `'Grant vision'`, `'Capability'`, `'Think interval'` | 6 failed, 21 passed (27) | **W-1 'Capability'**, **W-1 'Certify'**, **W-1 'Grant vision'**, **W-1 'Revoke'**, **W-1 'Think interval'**, **W-6** |
| V1 | `ServiceRecord.tsx` | W-1 `'Grant vision'` | 1 failed, 26 passed (27) | **W-1 'Grant vision'** |
| V2 | `CapabilityPanel.tsx` | W-1 `'Capability'` | 1 failed, 26 passed (27) | **W-1 'Capability'** |
| V3 | `ProfileHealthTab.tsx` | W-1 `'Think interval'` | 1 failed, 26 passed (27) | **W-1 'Think interval'** |
| V4 | `AgentProfilePanel.tsx` | run T7: A-1 | 1 failed, 26 passed (27) | **A-1** |
| V5 | `AgentProfilePanel.tsx` | run T7: A-1 | 1 failed, 26 passed (27) | **A-1** |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the candidate tree at HEAD `75a267417` (the `ui/` tree `104c17168a0531cb2fdc241c2f419f61fbb88c53`): `npx tsc -b`: exit 0 in 22.9 s through `tsc_guarded.ps1` (milestone `w8-cand`, label `tsc-w8-cand`; a 2,048 MB cap and 300 s; peak 1,408 MB; the start charge read 37.9% and the highest charge 40.4%; the row of `tsc-guarded.csv` is stamped 21:11:36Z; `tsc-w8-cand-20261224-141112.out.txt` and its `.err.txt` are empty; no gate of either lane was running). The whole UI suite, two shards: both passed, one worker each, through the orchestrator's runner `run_suite_bf1089.ps1` (no gate was running; the runner also compares the live archive file before and after), on the branch tree `speech-hxi-f138` at HEAD `75a267417` (the `ui/` tree `104c17168a0531cb2fdc241c2f419f61fbb88c53`): shard 1 of 2 291 files and 3,674 tests in 735.9 s (peak 1,386 MB of the process tree; 21:11:37Z to 21:23:55Z on 2026-12-24; console `w8-suite-s1.run.log`, the runner's log `w8-suite-s1-20261224-141139.out.txt` under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`) and shard 2 of 2 290 files, 3,431 tests and 1 skipped in 606.5 s (peak 1,495 MB; 21:23:56Z to 21:34:05Z; console `w8-suite-s2.run.log`, log `w8-suite-s2-20261224-142358.out.txt`); together 581 test files and 7,105 tests passed with 1 skipped, and 581 is the number of files under `ui/src` whose names end in `.test.ts`, `.test.tsx`, `.spec.ts` or `.spec.tsx` (a count by name made after the runs), the runner running each file in exactly one shard; the live archive file was unchanged each time (`LIVE UNCHANGED: True`). Against the whole-suite run of the BF-1130 branch (580 files and 7,077 tests passed with 1 skipped, in its Build notes) this change adds 1 file and 28 tests: TP's 27 and A-1 of T7. The type check and the two shards were started as one chain by `run-w8-measure.ps1` and announced on #2173 (START note `8046468794`); a read-only Architect consult for another change ran beside shard 2 (21:23:38Z to 21:27:51Z). The emitted files over the base type-checked at exit 0 before any build: `npx tsc -b` through `tsc_guarded.ps1` (milestone `w8-oracle-r2`, label `tsc-w8-oracle-r2`; the contract's emitted files of revision 2, which are the committed files, laid over the base; a 2,048 MB cap and 300 s) exited 0 in 25.1 s (peak 1,378 MB; the start charge read 64.6% and the highest charge 66.4%; the row of `tsc-guarded.csv` is stamped 18:19:21Z; `tsc-w8-oracle-r2-20261224-111852.out.txt` and its `.err.txt` are empty; the row names the milestone and the label, not the tree, so the tree is the brief's and the c0 message's: "the emitted files over the base"). CI's `ui-tests` job (`.github/workflows/ci.yml:232`) runs `npm run test` (`vitest run`, line 276) and then `npm run build` (`tsc -b && vite build`, line 280) in `ui/` on the pull request.
- **A real browser.** The orchestrator's Chromium runs of the contract's section 12, "Without the Captain", on the base and on the candidate, in the lab tree, with every request answered inside the browser (the idle markup and boxes of the three views at 390 px and 1440 px, the six failed reads with each Retry pressed from the keyboard, each write's `Authorization` header with `?token=tok-1` and a 401 `invalid_token`, a held Apply and a held Confirm retire, an Apply held while another crew member is selected, the longest words at 390 px, and the two existing specs `ad1312s4-administration` and `ad1312s1b-records`): done on 2026-12-24 from 22:24Z to 22:44Z, in the lab tree `speech-hxi-lab1312s3`, whose `ui/src` and `ui/e2e` were made equal to the tree under test by `sync_lab_s4.ps1` (it proves every file by SHA-1): the candidate at HEAD `75a267417` (973 and 51 files) and the base `267615180`, main with BF-1130 merged (971 and 51 files, the `ui/` tree `f883a084ef4c54231e1e9c91a552f5b9519e160b` that c0 carries). The browser is Chromium under Playwright, with a probe of the orchestrator's own, `bf1132-probe.spec.ts` (44 tests in two projects, 390 px and 1440 px; a lab file, not part of the change; sha256 beginning `459D46BF8D24`), on its own Vite server at port 5232 (nothing listened on 5173 when the first run started, by the START note `8048108992`, and nothing on 5232 or 5173 when the first batch of seven runs had ended, by the END note `8048474805`; the wrapper keeps no per-run listener record). Every request is answered inside the browser: each test's hygiene record lists no denied request, no escaped request and no browser error. The runs were one process at a time and each was watched by `playwright_beside.ps1`, which stops the run above 3,800 MB, after 12 minutes or at a new warning of the other lane's gate guard, and never did. The candidate's two probe runs and its `ad1312s4` run were beside the main lane's gate `vision1`, in the one-process slot of #2173 (START note `8048108992`, END note `8048474805`), not outside every gate window as this section's text has it; its `ad1312s1b` run started at 22:33:44Z, after that gate ended green at 22:33:27Z, and so did the base runs. A first base taken on `c68be017f` (the merge of BF-1128, which lacks BF-1130) was redone on `267615180` with the same results.
  - **Runs.** Candidate: `bf1132-probe-1` passed 40 and failed 4 (122 s, peak 2,213 MB of the process tree; the four were the probe's own filter, which counted the profile room's chat-history read, a read that already carries the token by an earlier change, as a read of a Personnel view; it was narrowed in the probe and the product was not touched) and `bf1132-probe-2` passed all 44 (105 s, peak 2,081 MB). The two existing specs passed on the candidate through their own configurations, `playwright.ad1312s4.config.ts` and `playwright.ad1312s1b.config.ts` (the default `playwright.config.ts` has a `localhost` base URL that the isolation helper refuses and proxies to the live vessel): `ad1312s4-administration` 9 of 9 (38 s, 2,286 MB) and `ad1312s1b-records` 8 of 8 (29 s, 1,935 MB). Base: the probe's 2 idle tests passed (`bf1132-probe-base2`; the other 42 skip by design on the base; 22 s, 1,976 MB), `ad1312s4-administration` 9 of 9 (`bf1132-s4-base2`, 38 s, 1,965 MB) and `ad1312s1b-records` 8 of 8 (`bf1132-s1b-base2`, 24 s, 2,205 MB); there was no failure to compare. `compare_probe_w8.py` over the idle files of the two trees: `EQUAL everywhere, no new sideways scroll`.
  - **1, idle** (two roles, two skills, two tools and one certification): the `outerHTML` (generated ids normalized) of Roles (5,135 characters), Skills (4,941), Skills with a Retire armed (4,957) and Tool Certs (7,168) and the boxes of their parts (7, 12, 12 and 10 selector entries; each Skills state holds eleven boxes and one `null`, an expected absence: `skill-delete-confirm-s-alpha` before a Retire is armed and `skill-delete-s-alpha` once it is) are equal between the base and the candidate at both widths, and so are the scroll widths (at 390 px the pane 388/388, the view 348/348 and the document 390/390; at 1440 px 878/878, 838/838 and 1440/1440).
  - **2, reads.** Each of the six (roles, the roles roster, the skill definitions, the tool catalog, the certification roster and the certifications) at both widths shows `<name>: Loading.`, then `<name>: Unavailable. Retry the request.` with one Retry button and no empty-list sentence; Retry pressed from the keyboard shows `<name>: Loading.` again and leaves focus in its panel, then and when the data shows; Escape closes Personnel after each; and the scroll widths at every step equal the idle ones. **The focus ring as seen:** the Retry button shows the HXI ring (`rgb(240, 176, 96) solid 1px`, offset -1px), and after Retry the Tool Certs panel (`section[aria-label="Tool qualifications"]`, `tabindex` -1, `data-hxi-focus`) shows the same amber ring, but the Role picker and the Skill Library panels (`div`, `tabindex` -1, no `data-hxi-focus`) show the browser's default ring (computed `rgb(16, 16, 16) auto 1px`), which the screenshots show painted as a light ring around the whole panel, not the HXI amber ring (the 12 screenshots `cand-<project>-reads-<name>-focus.png` are taken while Retry is loading; the orchestrator opened two of them, Roles at 390 px and Skill Library at 1440 px, and the Architect four of the Roles and Skills ones, across both widths); the computed outline is the same when the data shows. The base has no Retry, so the state exists only on the candidate; by the Architect's ruling of 22:51Z it is recorded, not repaired inside this change, and goes on #2034 as an addition to F101.
  - **3, writes.** With `?token=tok-1` in the page address, each of the ten write sites of W-1 at both widths (Apply, Create, Save, Retire, Certify, Revoke, Capability, Think interval, and the vision switch in the Service Record and in the profile panel: nine routes) sent `Authorization: Bearer tok-1` with the body the contract names, and an answer of 401 `invalid_token` showed "The token in this page's address was refused. Nothing was sent." inside the control's own container (`role-note-<role>`, `skill-form-error`, `skill-row-error-<skill>`, `tool-cert-draft`, `cap-draft`, `cooldown-draft`, `sr-vision-draft`, and a `div[role=alert]` for the profile panel's switch). No request followed a refusal within the 400 ms the probe waited, except the profile panel's switch's `GET /api/agent/ezri/profile`, its own `reconcileVision` after any write; and no read of a Personnel view carried the token (the room's chat history and `/api/lessons/status` do, by earlier changes).
  - **4, pending.** A held Apply and a held Confirm retire, started from the keyboard, keep focus on the busy button (`aria-busy="true"`, the wait cursor, and the label "Applying" followed by an ellipsis for Apply), and two more Enters and a Space leave one request (counted after the 400 ms the probe waited). After the answer the Apply button keeps focus (the amber ring) and the note reads "Applied -- 1 skills, 2 tools granted." (the page's dash is the em dash, written here as `--`); after a confirmed Retire focus falls to `body`, because the row is gone (this goes on #2034 as a row, with the class of F334).
  - **5, another crew member.** An Apply held under Ezri and answered 503 after Kira was selected shows nothing under Kira (the button is not busy, and Roles shows no note, result or error), and the words wait under Ezri: "The vessel did not confirm Apply (503: acm_unavailable).".
  - **6, the longest words.** A Retire answered 400 with a 60-character skill id and a 171-character detail wraps on 4 lines at 390 px (`overflow-wrap: anywhere`, the box 326/326, inside its 348-pixel row and the 388-pixel pane, and the scroll widths before and after equal the idle ones) and on 2 lines at 1440 px (816/816).
  - **7, the two specs:** above, equal on the base and the candidate.
  - **Departures from the section's list, none changing a claim** (all six accepted by the Architect before the merge, as the contract asks: consult `architect-w8-departures`, 22:50Z to 22:52Z, with the two wording changes in D4 and D6 made here): the token is put into the address after the page opened at `/#desktop` (`history.replaceState`), because the isolation helper denies `/ws/events?token=...`; selects use `selectOption` and inputs `fill`, and every button is pressed by focus and Enter; the six reads fail with 503 only, so the words of a bad body ("Request failed") were not measured in the browser; no variant of the page without a token was compared (the Captain's optional step; the pending, other-member and longest-words checks ran with no token in the address, and their request headers were not saved); the probe's configuration sets `actionTimeout` to 15 s; and the candidate's two probe runs and its `ad1312s4` run were beside another lane's gate, as above.
- **Reach.** Ordinary, by the contract's section 8: a failed read of the roles, a roster, the skill definitions, the tool catalog or the certifications shows its status and Retry in place of an empty list (and a certify press after a failed certifications read says so and drafts nothing, in place of a draft that says "No records on file"), the Apply and Retire writes show what the vessel did not confirm under their own row, Create and Save show it in the form, and each of the five drafts and the Profile's vision switch show the crew-scope words for the three answers of the crew-scope check. The nine writes send the page's token when the page address has one, and none of their routes checks it yet (the contract's A2, by the Architect's search of the base: `crew.py` has no `require_crew_scope`, `skills.py` none and `agents.py` only at `:2002` and `:2033`, none of them at the three routes here), so a page with a token and one without behave alike except for the header (by reading; not compared in Chromium), and a refused token cannot be shown on demand. The validation is in jsdom (the focused runs, with every request stubbed) and, for the views and the writes, in the Chromium runs above, in which every request is answered inside the browser (stubs); a routed stub cannot show a real vessel's answer, live reach was not measured, and the Captain's optional live check (four steps: the three views as before, a skill created and retired with the `Authorization` header seen in the browser's Network tab, the same from an address without a token, and Roles with the vessel stopped; its step 4 needs a stop that is planned anyway; the contract's section 12) was not run.

### Review

Each review is a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders, `claude-sonnet-5.5`, and from the Architect, `claude-opus-5-6`), read-only, by reading and searches: three of the contract (the whole contract, then the delta of each of two repairs) and one of the built candidate. Each report's own header holds its agent id and its seconds, which are given here.

- **The design and draft** (the Architect, one read-only consult, call `w21-w8`: 15:51:10 to 16:11:35Z on 2026-12-24 by the stamps of its files, through `tools\run_consult_guarded.ps1`; request `architect-wave21-w8.req.md` of 12,968 bytes, answer `architect-wave21-w8.out.txt` of 120,597 bytes; `claude-opus-5-6`, effort high, exit 4 because three of its read commands were denied (a `wc -c` and two `git grep` commands), and the answer stands): one contract, BF-1132, for #2034 F329's HXI half, F330 and X8, with F332 left out. All the premises held at `c68be017f`: nine writes (the seven filed sites and two more on the same routes, `AgentProfilePanel.tsx:254` and `ProfileHealthTab.tsx:82`, which shares `refusalMessage`) call `fetch` with no token; F329's owner step 2 is too narrow (the routes are in three routers: `crew.py`, `skills.py` and `agents.py`, and none declares `require_crew_scope` at these routes); three views turn a failed read into an empty list; and a certify draft states "No records on file" after a failed certifications read (X8). It found in the same lines that a role's result or error can show under another crew member, that a confirmed Create reads the old category, and that an older category's late answer replaces the newer list. Its design: `CrewWrites` for Apply and Retire (rows with a confirmation), `sendWrite` with `unconfirmedNote` for Create and Save, `crewScopeFetch` for the five drafts, one read hook `usePanelRead` over `requestResource`, and the certifications read left in `ToolCertifications.tsx` because S4's case 6.6-6 pins that an older read still lands. The rejected alternatives are in the contract's section 2. The saved draft is `prompt-bf1132.r0.md` (110,218 bytes, 2,427 lines).
- **Round 1** (the whole contract, revision 0; brief `review-bf1132-contract-brief.md` of 12,352 bytes saved at 16:45:46Z, a correction message that the mutation table has 45 rows, not 55, report `review-bf1132-contract-report.md` saved at 17:44:34Z; agent `c4aee996-cb6e-4f0f-a3c4-835bc049c368`, 1,473 s): `NOT READY`, six findings, `Size findings: 0`. 1 (P2, ordinary; CR, SL-E6, section 2 rule 5): the read after a confirmed Create, Save or Retire does not enter Loading, so "No skill definitions." stays visible while it runs against an empty library, which the governing rule contradicted (the reviewer noted that BF-1128 kept the last list by design). 2 (P2, ordinary; TC-E6, TC-E7, TC-E12): a failed certifications read kept an empty list, so "No tool certifications." could show and a "No records on file" draft could open. 3 (P2, injected-only; TP W-3, under mutation P1): a second held request stayed unanswered when the duplicate-press assertion failed. 4 (P2, injected-only, pre-existing renderer hazards; SL-E3, TC-E4): the validators accepted a category `constructor` and an object-valued reason, which throw while the view renders. 5 (P3, text; section 8): the no-time-limit statement was broader than the behaviour in scope (the Profile's own abort timer). 6 (P4, text; section 5): the converted-controls guard's path was wrong. Nine of its sixteen properties held.
- **The Architect's revision 1** (`w21-w8-rev1`, 17:45:34 to 17:51:16Z by the stamps of its files, `claude-opus-5-6`, effort high, exit 0, no denied command; request `architect-wave21-w8-rev1.req.md`, answer `architect-wave21-w8-rev1.out.txt`; all six findings accepted, 35 exact-text patches applied mechanically, each OLD text once; the saved result `prompt-bf1132.r1.md`, 116,692 bytes, 2,486 lines): 1 text only, by BF-1128's precedent (a Loading status there would remove the list, and the focus in it, after every OK answer; `refresh` entering Loading was rejected, and rules 5 and 6, the CR comments, section 8 and property 3 were qualified); 2 repaired by removing the retained list in TC-E6 (every certifications read starts idle and a failure is noted only while the state is `loading`, so `certifications !== null` means the list is ready; the new case R-6 and the new row Q12); 3 repaired (W-3 and R-1, the two cases with two holds, each have one `try` and one `finally` that releases both); 4 repaired in SL-E3 and TC-E4 (the category's label must be text or absent, a TC wrapper refuses an object as a reason, R-1's two malformed bodies were replaced; rows L12 and Q13); 5 and 6 accepted as read. The counts went from 26 to 27 TP instances, from 25 to 26 red and from 45 to 48 rows; the blocks stayed 62.
- **Round 2, the delta** (revision 1 against revision 0; brief `review-bf1132-contract-r1-brief.md` of 14,422 bytes saved at 17:54:13Z, report `review-bf1132-contract-r1-report.md` saved at 18:07:16Z; agent `3126d333-80a2-47cf-9fff-42559d7b3a24`, 728 s): `NOT READY`, three findings, `Size findings: 0`. 1 (P2, ordinary; section 10 properties 3 and 9, section 2 rules 5 to 7, contract text): the new Retry guarantees contradicted the accepted late good answer (an older read's good answer can restore the list, also an empty one, during a Retry, and a certify draft can then open); the repair asked is to state the guarantee as no accepted list being held and to scope "every read starts with no list" to selection and Retry reads. 2 (P3; section 15): the claim that `loadingResource` and `failedResource` keep their supplied state's data omitted the two cases that clear it (a changed identity; `unauthorized`). 3 (P4; TP R-6): R-6 never asserted its first certifications request. Round 1's six findings were resolved, and four of its eight properties held.
- **The Architect's revision 2** (`w21-w8-rev2`, 18:07:51 to 18:09:39Z by the stamps of its files (the brief of this change gave 18:09:41Z), `claude-opus-5-6`, effort medium, exit 0; request `architect-wave21-w8-rev2.req.md`, answer `architect-wave21-w8-rev2.out.txt`; all three findings upheld, 17 exact-text patches applied mechanically; the saved result is `prompt-bf1132.md`, 118,631 bytes, 2,493 lines, the contract as committed): 1 text only (a generation check would drop the late good read that S4's 6.6-6 accepts; the guarantees are now stated in terms of a list being held, "starts with no list" covers selection and Retry reads, the TC-E6 comment changed (a comment, but TC's stage-final sha256 changed with it), and section 8 states the companion fact that with no list held an older read's failure shows even while a newer read runs); 2 the section 15 sentence names both clearing conditions; 3 R-6 asserts its first request and its title was corrected. No executable production line changed; the blocks, rows and cases stayed 62, 48 and 27 (26 red, 1 green).
- **Round 3, the delta** (revision 2 against revision 1; brief `review-bf1132-contract-r2-brief.md` of 7,261 bytes saved at 18:10:51Z, report `review-bf1132-contract-r2-report.md` saved at 18:38:49Z; agent `4230b886-f210-4361-b416-389bb5070363`, 526 s): `READY`, no finding, `Size findings: 0`. Its five properties held: the certifications wording of sections 2, 8, 10, 11 and 14 matches the accepted-list behaviour (a case-insensitive sweep of the contract, `ToolCertifications.tsx` and TP found 77 matches and no contradicting guarantee); both clearing conditions are named; R-6 still discriminates and asserts its requests 1, 2 and 3; the delta is the 17 specified replacements in 9 hunks of context, with 62 blocks (60 numbered edit blocks, CR and TP), 48 rows, 27 TP cases and the run lists (M1 7 files, A 12, B 12, C 1, D 1) unchanged; and the mutation anchors are unaffected (TC-E6 changed only comment lines).
- **The checks of the draft before any build** (the orchestrator, by command; they are not a review): the 23 blob ids of section 15 (above); each of the 62 blocks applies once and each of the 48 mutation rows' `old` occurs once (`check_blocks_bf1130.py`, run again after each patch list, as the c0 message records); and the emitted files type-check over the base (exit 0, above) and the base runs (Red first).
- **The built candidate** (the staged change in `speech-hxi-f138` on HEAD c0, 18 files, 980 insertions and 295 deletions, index tree `aac46be205a88ac1b13e136904997659e003ea20`; brief `review-bf1132-candidate-brief.md` of 10,492 bytes saved at 20:38:48Z, report `review-bf1132-candidate-report.md` saved at 20:51:06Z; agent `03f96a3d-bc77-4fff-99c7-360b070b2518`, 694 s): `READY`, `Size findings: 0`, no finding. The brief gave 11 properties with the seams named; the report holds all eleven, by reading and searches, among them: the nine writes keep their URL, method and body and send the token (the header merge of `crewScopeFetch.ts:20-24`); the texts are true on every path and the empty sentences need accepted empty data; the validators reject a category `constructor` and an object-valued reason; `usePanelRead` aborts its predecessor and masks another address's data; the row isolation of Apply and Retire; the certifications lifecycle; the five drafts' compatibility and the Profile's vision switch; focus only on Retry; the 26 red TP instances and A-1 by static tracing, with every consumed hold in a `finally`; the consumers (nine `CrewWrites.send` callers, four `useCrewWrites` callers, five `refusalMessage` callers, both certification-predicate consumers; the removed exports have no importer; `skill-row-error` is read only by T6; the two source guards accept the changed constructs); and the scope, exactly the 18 files (`git diff --cached --check` printed nothing, and no change-created unused binding or import was found). It ran no test, build, mutation, browser or server, and its list of what it did not verify is in the report (it did not check the supplied hashes, the oracle or the reported run counts).

### Departures

None from the contract's blocks. The 18 files equal the oracle's stage final, and the two Builders (fresh `claude-sonnet-5.5` agents, one phase each: M1 the test-side files with the briefs `builder-bf1132-m1-brief.md` of 16,362 bytes (saved 19:52:25Z) and M2 the production blocks with `builder-bf1132-m2-brief.md` of 16,901 bytes (saved 20:01:45Z)) worked in the scratch tree `speech-hxi-f139` and the files were then copied into the branch tree after their sha256 equalled the oracle's. The Builders' own reports were not saved as files, so what these notes say of their runs comes from the saved run outputs above and from commands run when the notes were drafted, not from the reports.

Three departures of the process, not of the contract's blocks. First, all ten Vitest runs of the focused set were made beside a gate: the Builders' six (19:59 to 20:34Z) beside this lane's own broad gate `hxi-bf1130`, in windows the orchestrator opened by a file and announced on #2173 (START and END notes `8044740530` and `8044865832` for M1's two runs and `8045428029` and `8045596988` for M2's four), through `w8-run-beside.ps1`, which runs `vitest_beside.ps1` with the gate's guard log and tree; the M1 brief printed the `vitest_guarded.ps1` command and said that while a gate runs the orchestrator would give a watched variant, and the M2 brief names `w8-run-beside.ps1`; the campaign and the base runs' wrapper are described above. Second, the first campaign was stopped: its record (`campaign-bf1132.aborted-1.json` and `campaign-bf1132.run.aborted-1.log`) holds the 20 runs that finished (the baseline, C1 to C7, K1, K2, P1 to P8, L1 and L2; 20:52:41Z to 20:57:12Z by `vitest-guarded.csv` and the record's stamp), 9 of which (C2, C3, C4, C7, P5, P6, P7, P8 and L1) were not as expected (`expect_ok` false) because the rows spec named the instances of three `it.each` cases (R-1, W-1 and W-5) without the quotes Vitest prints (`R-1 'roles'`), so an instance row could not be matched (`named not failed` read, for instance, `R-1 roles (0 of 1 failed)` while the failed case was `R-1 'roles': ...`); the orchestrator stopped it, the generator `make_rows_spec_bf1132.py` was corrected (its line 84 now writes each instance as `<case> '<label>'`, and it asserts that each named label is an instance of its case), the spec was regenerated (`rows-bf1132.json`, stamped 20:57:45Z), and the whole campaign was rerun (49 runs, above): the aborted record is not the record of the campaign. Third, the branch is stacked on the head of the BF-1130 branch, not on main, and the contract's anchors are main's (`c68be017f`): the c0 message records the check that makes the difference one file (`bridgeWrites.ts`, BF-1130's, which this contract reads and does not edit), and the base runs were measured at the clean `c68be017f`, while the Builders' runs and the campaign ran at c0, which holds BF-1130's files (hence Run B's 12 files against the base's 11).

### Findings recorded

- **Nothing from the candidate review is left to file:** it returned no finding. The findings of round 1 (six) and round 2 (three) were repaired in the contract (Review), and round 3 returned none.
- **Settled here, for #2034 after the merge (the contract's sections 9 and 11):** F330 and X8, to tick. F329's HXI step is done for the nine sites, but F329 stays unticked until its routes are gated: the three points of section 9 go on F329 (its step 2 covers three routers, `crew.py`, `skills.py` and `agents.py`, not one; six appearance writes of `AgentProfilePanel.tsx` (`:567`, `:641`, `:919`, `:943`, `:961` and `:978`) still send no token and need the HXI step before their routes are gated; and the Captain needs a rebuilt `ui/dist` before any of these routes is gated).
- **New rows to file on #2034 after a duplicate search** (the contract's section 9; items 1 to 4 by reading, reach not measured; item 5 as seen in Chromium with stubs, live reach not measured): 1. Saving an edited skill sends no `origin`, and `_definition_from_body` builds a new definition (`skills.py:396-419`): the origin becomes `designed` and the preferred tools, composites and synergy partners are lost (`skill_framework.py:622-629`, `:1181-1200`); for the main lane, P2, a normal edit loses data. 2. The Skill Library's BUILT-IN badge tests `origin === 'builtin'` while the vessel sends `built_in` (`skill_framework.py:622`), so the badge does not show for that origin. 3. The Skill Library's Create and Save have no pending state, and an answer after Cancel is written to a closed form. 4. Applying a role can answer 200 with empty or partial lists when commissioning degrades: with no skill service the lists are empty (`commissioning.py:40-46`), and a failing step leaves any entries already recorded in the summary intact (`:104`, `:150-155`; a failed profile read can omit skills acquired earlier); the page shows the lists' lengths, and says "Applied -- 0 skills, 0 tools granted." for an empty result; it belongs beside F328, for the main lane. 5. After a confirmed Retire removes its row, focus falls to the page (the class of F334; `body` in Chromium). An addition to the existing row **F101** (the focus ring after a keyboard Retry on the Role picker and Skill Library panels, seen in Chromium; the Architect's ruling of 22:51Z) goes with them.
- **F332 left out**, for the wave that takes F331, F334 and F335 in `StandingOrders.tsx` and `SkillManagement.tsx`; the Architect recommends keeping the text, the priority and the pick per crew member (a map by agent id), because a remount `key` would lose what was typed.
- **The number.** BF-1132 was allocated by the Architect in the consult `w21-w8` (section 3 of its answer lists six sources: `scripts/ad_ceiling.py` (ceiling AD-1433, no AD needed), the `git log --all` subjects (BF-1130 the newest), the prompts on refs and in the work trees (BF-1129, BF-1130, and BF-1131 in `draft-m1`), `git branch --list -a "*bf-11*"` (up to BF-1130), the issue titles in all states (up to BF-1129, #2254) and the roadmap (no `BF-113x`)), with the instruction to run it again before the commit (the contract's absence A5: "HOLDS: on 2026-12-24. PENDING: run again before the commit"); the c0 message, dated 19:50:20Z, records that BF-1132 was free in every source of the numbering rule and that the highest in any other source was BF-1131, and that the branch name of the commit claims it.
- **Stated limits** (the contract's sections 2, 8, 9, 12 and 14): the writes' URLs, methods and bodies and the routes are unchanged, and the reads do not carry the token; no route is gated by this change; Role apply and Skill retire have no time limit, so a request that never settles leaves the row pending until the page is reloaded (the Profile's vision write keeps its own 15 s limit); during the read after a confirmed Create, Save or Retire the last skill list stays, without a status, and a failed read then replaces it; a late good answer for an older certifications read of the crew member shown still replaces the list, also an empty one, and a certify draft can then open; while a certifications list is held, a failure of another selection or Retry read changes nothing, and with no list held the first failure shows, also an older read's while a newer one runs; a role result that arrives while another crew member is selected is not shown later, a failure is (its words wait on its row); the Skill Library's form buttons have no pending state and an answer after Cancel still writes to the form; a Create answered after the tab was left sends one more read, as on the base; an empty list that the vessel sends because its store is missing (F328's class) cannot be told apart by the page; a denial of a selection or Retry certifications read would be shown, and no answer of the vessel does that today; and external prior art was not searched, because this is repair work on patterns the repository already has (section 14).
