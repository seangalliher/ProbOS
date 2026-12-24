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
