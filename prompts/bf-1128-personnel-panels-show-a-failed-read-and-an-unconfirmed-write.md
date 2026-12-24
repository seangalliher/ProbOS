# BF-1128 -- Personnel's Standing Orders and Skill records say when a read failed and when the vessel did not confirm a write (#2034 F171, F174, F299)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24, contract review round 1
**Status:** Ready for review. Written against `refs/review/w6-base` `2ba8238437ec828774503ddd2971896e8aa822d3`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none in code. No file of this change is in the open pull request of BF-1126.
**Estimated tests:** §4. 29 new test instances (28 red, 1 green guard) in 1 new test file.
**Save as:** `prompts/bf-1128-personnel-panels-show-a-failed-read-and-an-unconfirmed-write.md`

## 0. Scope

**In scope (UI only):** the standing-orders read and the directives read of the Service Record; the three writes of the Standing Orders panel (issue, approve, revoke) and the four of the Skill records panel (acquire, re-level, suspend, reinstate).

Files:
- production:
  - `ui/src/components/personnel/crewWrites.ts` (new)
  - `ui/src/components/personnel/StandingOrders.tsx`
  - `ui/src/components/personnel/SkillManagement.tsx`
  - `ui/src/components/personnel/ServiceRecord.tsx`
- tests:
  - `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx` (new)

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `ui/src/components/bridge/bridgeWrites.ts`, `ui/src/utils/`, and the shared controls in `ui/src/components/ui/`;
- the other Personnel views (`RolePicker.tsx`, `SkillLibrary.tsx`, `SkillCoverage.tsx`, `ToolCertifications.tsx`), `CapabilityPanel.tsx`, and the vision write in `ServiceRecord.tsx`;
- the URLs, methods and bodies of the seven writes;
- every existing test file, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `2ba823843`)

1. **F171.** `ServiceRecord.tsx:347-362` reads the standing orders and drops a failure. `StandingOrders.tsx:150-151` then says "No standing orders.". It says the same while the read is loading.
2. **F174, the open half.** `StandingOrders.tsx:74-87` turns a failed directives read into an empty list, shown as "No active directives.".
3. **F299.** Approve, revoke, re-level, suspend and reinstate (`StandingOrders.tsx:127-145`, `SkillManagement.tsx:196-234`) are `if (resp.ok) await refresh();` with an empty `catch`. A refusal, an error or no answer shows nothing, and the confirmation closes.
4. **State lands on the wrong crew member.** The directives read has no abort and no identity check. The confirmation of Revoke is keyed by directive id only, and the two skill confirmations by skill id only. The errors of Issue Order and Acquire show under whoever is selected when they arrive.
5. **The seven writes do not send the page's crew-scope token.** The vessel cannot gate their routes before the HXI does (the order of work of F266 and F301).

## 2. Solution (where another section restates a rule, this section governs)

1. **Reads.** Both reads go through `requestResource`. While the first read for a crew member or a Retry runs, and when a read has failed, the page shows its status, with Retry where the resource model allows one, and no list. Rule 6 covers the read after a write. "No standing orders." and "No active directives." show only for a list the vessel sent empty.
2. **A body is accepted** only when each member's values have the types that the page shows. Otherwise the read has failed. §9 row 8 records a tier name that passes and still throws.
3. **Writes.** The seven writes go through `CrewWrites.send`, and so through `sendWrite`: one request, with the page's token when it has one.
4. **While a write runs** its row's controls are the shared Button's `pending`: focusable, `aria-busy`, and a press does nothing. Level up at level 7 and Level down at level 1 stay natively disabled, as at idle. Issue Order and Acquire are each a row of their own.
5. **The words.** An answer that is not OK, or no answer, shows `unconfirmedNote`'s text under the row: the reason when the vessel gave one, and otherwise that the write may still have taken effect. An OK answer that does not say that it was done says so.
6. **After an OK answer** the list on screen is read again. What is on screen stays, without a further status, until that read ends. After any other answer it is not, so the row keeps the words.
7. **A confirmation** closes when its own write is answered. It is keyed by crew member and row: the directive, or the skill.
8. **What was typed.** The order's text and the skill pick empty only when the vessel says that the write was done, and only if they still hold what was sent.
9. **Where a write lives.** `crewWrites.ts` holds the writes by row, outside the panels. A write keeps its pending state and its words while the panel shows another crew member or is unmounted. The next write on that row clears the words.
10. **The newest directives read wins.** A new one ends the one before.
11. **Retry focus.** Retry moves focus to its section, which is focusable only while a Retry shows or after one was pressed.
12. **At idle** (both reads succeeded, no Retry pressed, no write running, no words) the rendered markup is the base's. G-1 pins it, and §12 measures it.

**Rejected:**
- Component state for the writes: a change of Personnel tab unmounts the panel and would lose a refusal.
- Reading the list again after a refusal: with the vessel down, the failed read would remove the row that carries the words.
- A loading status during the read after a write: it would remove the list, and the focus in it, after every OK answer.
- `&& !write.busy` on the two level limits: an unavailable control would be focusable only while a write runs.
- A toast: it does not say which row it is about.
- The access-draft strip of the capability rows: it adds a step to every press.
- Moving `sendWrite` to a neutral file: churn in its callers and no new behaviour.
- Moving the standing-orders read into `StandingOrders`: it would rewrite five existing tests to avoid one nullable prop.

*Decided by the Architect within the delegated envelope:* UI wording, pending states and where they are held. No control is weakened.

## 3. The change

### 3.1 `ui/src/components/personnel/crewWrites.ts`

**CW (new file `ui/src/components/personnel/crewWrites.ts`):**
```ts
/* BF-1128 (#2034 F299): the writes of Personnel's Standing Orders and Skill records panels. They are held here, outside the
 * panels, by the row they are for: a write keeps its pending state and its words while the panel shows another crew member or
 * is unmounted, and they show only at that row. `run` sends through `sendWrite`, so a write carries the page's crew-scope
 * token when the page has one. */

import { useEffect, useSyncExternalStore } from 'react';
import { NotificationWrites, unconfirmedNote } from '../bridge/bridgeWrites';

/** One write. `key` is its row and `name` its control; `what` and `done` are the words for what it asks ("directive",
 *  "approved"). */
interface CrewWrite {
  key: string;
  url: string;
  method: 'POST' | 'PATCH' | 'DELETE';
  json?: unknown;
  name: string;
  what: string;
  done: string;
  /** Does the body of an OK answer say that it was done? */
  says: (body: Record<string, unknown>) => boolean;
  /** Called when it does. */
  whenDone?: () => void;
}

export class CrewWrites extends NotificationWrites {
  private readonly readers = new Set<() => Promise<void>>();

  /** Calls `read` after each OK answer, until the returned function is called. */
  readonly addReader = (read: () => Promise<void>): (() => void) => {
    this.readers.add(read);
    return () => { this.readers.delete(read); };
  };

  /** Sends `write` and resolves when its answer is noted. A handler can fail after it stored the change
   *  (`src/probos/routers/crew.py`), so an answer that is not OK reads "did not confirm". */
  async send(write: CrewWrite): Promise<void> {
    const init: RequestInit = { method: write.method };
    if (write.json !== undefined) {
      init.headers = { 'Content-Type': 'application/json' };
      init.body = JSON.stringify(write.json);
    }
    await this.run(write.key, write.url, init, (answer) => {
      if (!answer.ok) return unconfirmedNote(answer, write.name, `The ${write.what} may still have been ${write.done}.`);
      this.readers.forEach((read) => { void read(); });
      const { body } = answer;
      if (typeof body === 'object' && body !== null && write.says(body as Record<string, unknown>)) {
        write.whenDone?.();
        return null;
      }
      return `The vessel's answer does not say that the ${write.what} was ${write.done}.`;
    });
  }
}

/** Standing Orders: by directive id, and `issue/<crew member>` for a new order. */
export const directiveWrites = new CrewWrites();
/** Skill records: by crew member and skill, and `acquire/<crew member>` for a new skill. */
export const skillWrites = new CrewWrites();

/** Renders the component again when one of `writes` changes, and calls `read` after each OK answer while it is mounted. */
export function useCrewWrites(writes: CrewWrites, read: () => Promise<void>): void {
  useSyncExternalStore(writes.subscribe, writes.snapshot);
  useEffect(() => writes.addReader(read), [writes, read]);
}
```

### 3.2 `ui/src/components/personnel/StandingOrders.tsx`

**SO-E1**
SEARCH:
```tsx
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */
```
REPLACE:
```tsx
 * BF-1128 (#2034 F171, F174, F299): `tiers` is null while the Service Record shows its read's status instead. The directives
 * read shows its own status. A write is pending on its row while it runs, and the row then says what the vessel did not confirm.
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */
```

**SO-E2**
SEARCH:
```tsx
import { useState, useEffect, useCallback } from 'react';

import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Textarea } from '../ui/Textarea';
```
REPLACE:
```tsx
import { useState, useEffect, useCallback, useRef } from 'react';

import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Textarea } from '../ui/Textarea';
import { idleResource, loadingResource, requestResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { directiveWrites, useCrewWrites } from './crewWrites';
```

**SO-E3**
SEARCH:
```tsx
interface Props {
  agentId: string;
  tiers: OrderTier[];
}
```
REPLACE:
```tsx
interface DirectivesPayload {
  directives: Directive[];
}

interface Props {
  agentId: string;
  tiers: OrderTier[] | null;
}

// The page shows a string or a number; an object would throw while it renders.
function isShown(value: unknown): boolean {
  return typeof value === 'string' || typeof value === 'number';
}

function isDirective(member: unknown): member is Directive {
  if (typeof member !== 'object' || member === null) return false;
  const { id, status, content, priority } = member as Record<string, unknown>;
  return typeof id === 'string' && typeof status === 'string' && isShown(content)
    && (priority === undefined || priority === null || isShown(priority));
}

function isDirectivesPayload(payload: unknown): payload is DirectivesPayload {
  const directives = typeof payload === 'object' && payload !== null ? (payload as { directives?: unknown }).directives : undefined;
  return Array.isArray(directives) && directives.every(isDirective);
}
```

**SO-E4**
SEARCH:
```tsx
  const [directives, setDirectives] = useState<Directive[]>([]);
  const [draft, setDraft] = useState('');
  const [priority, setPriority] = useState(5);
  const [confirmRevokeId, setConfirmRevokeId] = useState<string | null>(null);
```
REPLACE:
```tsx
  const [directivesState, setDirectivesState] = useState<ResourceState<DirectivesPayload>>(
    () => loadingResource(idleResource<DirectivesPayload>(agentId), agentId),
  );
  const [attempt, setAttempt] = useState(0);
  const directivesRef = useRef<HTMLDivElement>(null);
  const reading = useRef<AbortController | null>(null);
  const [draft, setDraft] = useState('');
  const [priority, setPriority] = useState(5);
  const [confirmRevokeKey, setConfirmRevokeKey] = useState<string | null>(null);
```

**SO-E5**
SEARCH:
```tsx
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!agentId) return;
    try {
      const resp = await fetch(`/api/crew/${agentId}/directives`);
      if (!resp.ok) {
        setDirectives([]);
        return;
      }
      const data = await resp.json();
      setDirectives(Array.isArray(data?.directives) ? data.directives : []);
    } catch {
      setDirectives([]);
    }
  }, [agentId]);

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

  const issueOrder = useCallback(async () => {
    if (!draft.trim()) return;
    setError(null);
    try {
      const resp = await fetch(`/api/crew/${agentId}/directives`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: draft.trim(), priority }),
      });
      if (!resp.ok) {
        let detail = 'Order rejected.';
        try {
          const body = await resp.json();
          if (body?.detail) detail = body.detail;
        } catch {
          /* keep default */
        }
        setError(detail);
        return;
      }
      setDraft('');
      await refresh();
    } catch {
      setError('Order failed to dispatch.');
    }
  }, [agentId, draft, priority, refresh]);

  const approve = useCallback(async (id: string) => {
    try {
      const resp = await fetch(`/api/crew/directives/${id}/approve`, { method: 'POST' });
      if (resp.ok) await refresh();
    } catch {
      /* honest-degrade: leave the queue as-is */
    }
  }, [refresh]);

  const revoke = useCallback(async (id: string) => {
    try {
      const resp = await fetch(`/api/crew/directives/${id}`, { method: 'DELETE' });
      if (resp.ok) await refresh();
    } catch {
      /* honest-degrade */
    } finally {
      setConfirmRevokeId(null);
    }
  }, [refresh]);
```
REPLACE:
```tsx

  // One read at a time, the newest: a new one ends the one before, and so does a change of crew member.
  const readDirectives = useCallback(async (): Promise<void> => {
    if (!agentId) return;
    reading.current?.abort();
    const controller = new AbortController();
    reading.current = controller;
    const next = await requestResource(
      `/api/crew/${agentId}/directives`, idleResource<DirectivesPayload>(agentId), isDirectivesPayload, () => false,
      controller.signal,
    );
    if (next === null || controller.signal.aborted) return;
    setDirectivesState(next);
  }, [agentId]);

  useEffect(() => {
    setDirectivesState(loadingResource(idleResource<DirectivesPayload>(agentId), agentId));
    void readDirectives();
    return () => reading.current?.abort();
  }, [agentId, attempt, readDirectives]);

  useCrewWrites(directiveWrites, readDirectives);

  // Retry unmounts its own button, so focus moves to the section first.
  const retry = (): void => {
    directivesRef.current?.focus();
    setAttempt((n) => n + 1);
  };

  // A state for another crew member is never shown under this one while its own read is pending.
  const view = directivesState.identity === agentId
    ? directivesState
    : loadingResource(idleResource<DirectivesPayload>(agentId), agentId);
  const directives = view.data?.directives ?? null;
  const issueKey = `issue/${agentId}`;
  const issuing = directiveWrites.get(issueKey);

  const issueOrder = (): void => {
    if (!draft.trim()) return;
    void directiveWrites.send({
      key: issueKey,
      url: `/api/crew/${agentId}/directives`,
      method: 'POST',
      json: { content: draft.trim(), priority },
      name: 'Issue Order',
      what: 'order',
      done: 'issued',
      says: (body) => typeof body.id === 'string',
      // What was typed after the press stays.
      whenDone: () => setDraft((current) => (current === draft ? '' : current)),
    });
  };

  const approve = (id: string): void => {
    void directiveWrites.send({
      key: id,
      url: `/api/crew/directives/${id}/approve`,
      method: 'POST',
      name: 'Approve',
      what: 'directive',
      done: 'approved',
      says: (body) => body.approved === true,
    });
  };

  // A broadcast directive is listed under every crew member: its write is the same one, its confirmation is not.
  const confirmKey = (id: string): string => `${agentId}/${id}`;

  const revoke = async (id: string): Promise<void> => {
    const key = confirmKey(id);
    await directiveWrites.send({
      key: id,
      url: `/api/crew/directives/${id}`,
      method: 'DELETE',
      name: 'Revoke',
      what: 'directive',
      done: 'revoked',
      says: (body) => body.revoked === true,
    });
    setConfirmRevokeKey((current) => (current === key ? null : current));
  };
```

**SO-E6**
SEARCH:
```tsx
      {tiers.length === 0 ? (
```
REPLACE:
```tsx
      {tiers === null ? null : tiers.length === 0 ? (
```

**SO-E7**
SEARCH:
```tsx
      <div data-testid="so-directives" style={{ marginTop: 16 }}>
```
REPLACE:
```tsx
      <div
        ref={directivesRef}
        tabIndex={attempt > 0 || view.retryable ? -1 : undefined}
        data-testid="so-directives"
        style={{ marginTop: 16 }}
      >
```

**SO-E8**
SEARCH:
```tsx
        {directives.length === 0 ? (
```
REPLACE:
```tsx
        <ResourceStatus label="Directives" state={view} onRetry={retry} />
        {directives === null ? null : directives.length === 0 ? (
```

**SO-E9**
SEARCH:
```tsx
            const accent = pending ? '#d0a030' : '#50b0a0';
```
REPLACE:
```tsx
            const accent = pending ? '#d0a030' : '#50b0a0';
            const write = directiveWrites.get(d.id);
```

**SO-E10**
SEARCH:
```tsx
                      onClick={() => approve(d.id)}
```
REPLACE:
```tsx
                      pending={write.busy}
                      onClick={() => approve(d.id)}
```

**SO-E11**
SEARCH:
```tsx
                  {confirmRevokeId === d.id ? (
                    <Button
                      type="button"
                      data-testid={`so-revoke-confirm-${d.id}`}
                      onClick={() => revoke(d.id)}
```
REPLACE:
```tsx
                  {confirmRevokeKey === confirmKey(d.id) ? (
                    <Button
                      type="button"
                      data-testid={`so-revoke-confirm-${d.id}`}
                      pending={write.busy}
                      onClick={() => { void revoke(d.id); }}
```

**SO-E12**
SEARCH:
```tsx
                      onClick={() => setConfirmRevokeId(d.id)}
```
REPLACE:
```tsx
                      pending={write.busy}
                      onClick={() => setConfirmRevokeKey(confirmKey(d.id))}
```

**SO-E13**
SEARCH:
```tsx
                      Revoke
                    </Button>
                  )}
                </div>
              </div>
```
REPLACE:
```tsx
                      Revoke
                    </Button>
                  )}
                </div>
                {write.text && (
                  <div
                    role="status"
                    data-testid={`so-note-${d.id}`}
                    style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
                  >
                    {write.text}
                  </div>
                )}
              </div>
```

**SO-E14**
SEARCH:
```tsx
              onClick={issueOrder}
              disabled={!draft.trim()}
```
REPLACE:
```tsx
              pending={issuing.busy}
              onClick={issueOrder}
              disabled={!draft.trim() && !issuing.busy}
```

**SO-E15**
SEARCH:
```tsx
          {error && (
            <div data-testid="so-issue-error" style={{ fontSize: 10, color: '#d05050', marginTop: 4 }}>
              {error}
            </div>
          )}
```
REPLACE:
```tsx
          {issuing.text && (
            <div
              role="status"
              data-testid="so-issue-error"
              style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
            >
              {issuing.text}
            </div>
          )}
```

### 3.3 `ui/src/components/personnel/SkillManagement.tsx`

**SM-E1**
SEARCH:
```tsx
import type { ResourceState } from '../../utils/resourceState';
```
REPLACE:
```tsx
import type { ResourceState } from '../../utils/resourceState';
import { skillWrites, useCrewWrites } from './crewWrites';
```

**SM-E2**
SEARCH:
```tsx
  const [confirmDownId, setConfirmDownId] = useState<string | null>(null);
  const [confirmSuspendId, setConfirmSuspendId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
```
REPLACE:
```tsx
  // BF-1128: a confirmation is keyed as its write is, by crew member and skill, so it never shows armed under another member.
  const [confirmDownKey, setConfirmDownKey] = useState<string | null>(null);
  const [confirmSuspendKey, setConfirmSuspendKey] = useState<string | null>(null);
```

**SM-E3**
SEARCH:
```tsx
  const acquire = useCallback(async () => {
    if (!pick) return;
    setError(null);
    try {
      const resp = await fetch(`/api/crew/${agentId}/skills`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ skill_id: pick, proficiency: 1 }),
      });
      if (!resp.ok) {
        let detail = 'Skill could not be acquired.';
        try {
          const body = await resp.json();
          if (body?.detail) detail = body.detail;
        } catch {
          /* keep default */
        }
        setError(detail);
        return;
      }
      setPick('');
      await refresh();
    } catch {
      setError('Acquisition failed.');
    }
  }, [agentId, pick, refresh]);

  const reLevel = useCallback(async (skillId: string, level: number) => {
    if (level < 1 || level > 7) return;
    try {
      const resp = await fetch(`/api/crew/${agentId}/skills/${skillId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ proficiency: level }),
      });
      if (resp.ok) await refresh();
    } catch {
      /* honest-degrade */
    } finally {
      setConfirmDownId(null);
    }
  }, [agentId, refresh]);

  const suspend = useCallback(async (skillId: string) => {
    try {
      const resp = await fetch(`/api/crew/${agentId}/skills/${skillId}`, { method: 'DELETE' });
      if (resp.ok) await refresh();
    } catch {
      /* honest-degrade */
    } finally {
      setConfirmSuspendId(null);
    }
  }, [agentId, refresh]);

  const reinstate = useCallback(async (skillId: string) => {
    try {
      const resp = await fetch(`/api/crew/${agentId}/skills/${skillId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ suspended: false }),
      });
      if (resp.ok) await refresh();
    } catch {
      /* honest-degrade */
    }
  }, [agentId, refresh]);
```
REPLACE:
```tsx
  // BF-1128 (#2034 F299): each write is pending on its row while it runs, and the row then says what the vessel did not confirm.
  useCrewWrites(skillWrites, refresh);
  const rowKey = (skillId: string): string => `skill/${agentId}/${skillId}`;
  const acquireKey = `acquire/${agentId}`;
  const acquiring = skillWrites.get(acquireKey);

  const acquire = (): void => {
    if (!pick) return;
    void skillWrites.send({
      key: acquireKey,
      url: `/api/crew/${agentId}/skills`,
      method: 'POST',
      json: { skill_id: pick, proficiency: 1 },
      name: 'Acquire',
      what: 'skill',
      done: 'acquired',
      says: (body) => body.skill_id === pick,
      whenDone: () => setPick((current) => (current === pick ? '' : current)),
    });
  };

  const reLevel = async (skillId: string, level: number, name: string): Promise<void> => {
    if (level < 1 || level > 7) return;
    const key = rowKey(skillId);
    await skillWrites.send({
      key,
      url: `/api/crew/${agentId}/skills/${skillId}`,
      method: 'PATCH',
      json: { proficiency: level },
      name,
      what: 'skill',
      done: `set to ${PROFICIENCY_LABELS[level]}`,
      says: (body) => body.proficiency === level,
    });
    setConfirmDownKey((current) => (current === key ? null : current));
  };

  const suspend = async (skillId: string): Promise<void> => {
    const key = rowKey(skillId);
    await skillWrites.send({
      key,
      url: `/api/crew/${agentId}/skills/${skillId}`,
      method: 'DELETE',
      name: 'Suspend',
      what: 'skill',
      done: 'suspended',
      says: (body) => body.suspended === true,
    });
    setConfirmSuspendKey((current) => (current === key ? null : current));
  };

  const reinstate = (skillId: string): void => {
    void skillWrites.send({
      key: rowKey(skillId),
      url: `/api/crew/${agentId}/skills/${skillId}`,
      method: 'PATCH',
      json: { suspended: false },
      name: 'Reinstate',
      what: 'skill',
      done: 'reinstated',
      says: (body) => body.suspended === false,
    });
  };
```

**SM-E4**
SEARCH:
```tsx
          const label = PROFICIENCY_LABELS[level] || (s.proficiency_label || '').toUpperCase();
```
REPLACE:
```tsx
          const label = PROFICIENCY_LABELS[level] || (s.proficiency_label || '').toUpperCase();
          const key = rowKey(s.skill_id);
          const write = skillWrites.get(key);
```

**SM-E5**
SEARCH:
```tsx
                  onClick={() => reLevel(s.skill_id, level + 1)}
```
REPLACE:
```tsx
                  pending={write.busy}
                  onClick={() => { void reLevel(s.skill_id, level + 1, 'Level up'); }}
```

**SM-E6**
SEARCH:
```tsx
                {confirmDownId === s.skill_id ? (
```
REPLACE:
```tsx
                {confirmDownKey === key ? (
```

**SM-E7**
SEARCH:
```tsx
                    onClick={() => reLevel(s.skill_id, level - 1)}
```
REPLACE:
```tsx
                    pending={write.busy}
                    onClick={() => { void reLevel(s.skill_id, level - 1, 'Level down'); }}
```

**SM-E8**
SEARCH:
```tsx
                    onClick={() => setConfirmDownId(s.skill_id)}
```
REPLACE:
```tsx
                    pending={write.busy}
                    onClick={() => setConfirmDownKey(key)}
```

**SM-E9**
SEARCH:
```tsx
                    onClick={() => reinstate(s.skill_id)}
```
REPLACE:
```tsx
                    pending={write.busy}
                    onClick={() => reinstate(s.skill_id)}
```

**SM-E10**
SEARCH:
```tsx
                ) : confirmSuspendId === s.skill_id ? (
```
REPLACE:
```tsx
                ) : confirmSuspendKey === key ? (
```

**SM-E11**
SEARCH:
```tsx
                    onClick={() => suspend(s.skill_id)}
```
REPLACE:
```tsx
                    pending={write.busy}
                    onClick={() => { void suspend(s.skill_id); }}
```

**SM-E12**
SEARCH:
```tsx
                    onClick={() => setConfirmSuspendId(s.skill_id)}
```
REPLACE:
```tsx
                    pending={write.busy}
                    onClick={() => setConfirmSuspendKey(key)}
```

**SM-E13**
SEARCH:
```tsx
                    Suspend
                  </Button>
                )}
              </div>
            </div>
```
REPLACE:
```tsx
                    Suspend
                  </Button>
                )}
              </div>
              {write.text && (
                <div
                  role="status"
                  data-testid={`skill-note-${s.skill_id}`}
                  style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
                >
                  {write.text}
                </div>
              )}
            </div>
```

**SM-E14**
SEARCH:
```tsx
          onClick={acquire}
          disabled={!pick}
```
REPLACE:
```tsx
          pending={acquiring.busy}
          onClick={acquire}
          disabled={!pick && !acquiring.busy}
```

**SM-E15**
SEARCH:
```tsx
      {error && (
        <div data-testid="skill-acquire-error" style={{ fontSize: 10, color: '#d05050', marginTop: 4 }}>
          {error}
        </div>
      )}
```
REPLACE:
```tsx
      {acquiring.text && (
        <div
          role="status"
          data-testid="skill-acquire-error"
          style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
        >
          {acquiring.text}
        </div>
      )}
```

### 3.4 `ui/src/components/personnel/ServiceRecord.tsx`

**SR-E1**
SEARCH:
```tsx
interface ToolCert {
  grant_id: string;
```
REPLACE:
```tsx
interface OrdersPayload {
  tiers: OrderTier[];
}

interface ToolCert {
  grant_id: string;
```

**SR-E2**
SEARCH:
```tsx
// A count the ship did not send is not 0.
```
REPLACE:
```tsx
function isOrderTier(member: unknown): boolean {
  return isObject(member) && isString(member.tier) && typeof member.present === 'boolean' && isString(member.text);
}

function isOrdersPayload(payload: unknown): payload is OrdersPayload {
  return isObject(payload) && Array.isArray(payload.tiers) && payload.tiers.every(isOrderTier);
}

// A count the ship did not send is not 0.
```

**SR-E3**
SEARCH:
```tsx
  const [tiers, setTiers] = useState<OrderTier[]>([]);
```
REPLACE:
```tsx
  const [ordersState, setOrdersState] = useState<ResourceState<OrdersPayload>>(
    () => loadingResource(idleResource<OrdersPayload>(agentId), agentId),
  );
  const [ordersAttempt, setOrdersAttempt] = useState(0);
  const ordersRef = useRef<HTMLDivElement>(null);
```

**SR-E4**
SEARCH:
```tsx
  // F171: the standing-orders read keeps its behaviour (an unreadable answer reads as no tiers); it is aborted with
  // the others when the crew member changes.
  useEffect(() => {
    if (!agentId) return;
    const controller = new AbortController();
    setTiers([]);
    (async () => {
      try {
        const resp = await fetch(`/api/crew/${agentId}/standing-orders`, { signal: controller.signal });
        if (!resp.ok) return;
        const orders = await resp.json();
        if (!controller.signal.aborted && Array.isArray(orders?.tiers)) setTiers(orders.tiers);
      } catch {
        // no tiers
      }
    })();
    return () => controller.abort();
  }, [agentId]);
```
REPLACE:
```tsx
  // BF-1128 (#2034 F171): a failed standing-orders read shows its status, never "No standing orders.". An empty list is ready:
  // StandingOrders has the words for it.
  useEffect(() => {
    if (!agentId) return;
    const controller = new AbortController();
    setOrdersState(loadingResource(idleResource<OrdersPayload>(agentId), agentId));
    void requestResource(
      `/api/crew/${agentId}/standing-orders`, idleResource<OrdersPayload>(agentId),
      isOrdersPayload, () => false, controller.signal,
    ).then((next) => {
      if (next === null || controller.signal.aborted) return;
      setOrdersState(next);
    });
    return () => controller.abort();
  }, [agentId, ordersAttempt]);
```

**SR-E5**
SEARCH:
```tsx
  const recordSettled = record.status !== 'idle' && record.status !== 'loading';
```
REPLACE:
```tsx
  const orders = ordersState.identity === agentId
    ? ordersState
    : loadingResource(idleResource<OrdersPayload>(agentId), agentId);
  const recordSettled = record.status !== 'idle' && record.status !== 'loading';
```

**SR-E6**
SEARCH:
```tsx
      <div data-testid="sr-section-orders">
        <div style={sectionHeader('Standing Orders')}>Standing Orders</div>
        <StandingOrders agentId={agentId} tiers={tiers} />
```
REPLACE:
```tsx
      <div
        ref={ordersRef}
        tabIndex={ordersAttempt > 0 || orders.retryable ? -1 : undefined}
        data-testid="sr-section-orders"
      >
        <div style={sectionHeader('Standing Orders')}>Standing Orders</div>
        <ResourceStatus
          label="Standing orders"
          state={orders}
          onRetry={() => { ordersRef.current?.focus(); setOrdersAttempt((n) => n + 1); }}
        />
        <StandingOrders agentId={agentId} tiers={orders.data?.tiers ?? null} />
```

## 4. Tests

**Test files (keys).** A block whose id begins with this key is a test block:

| Test file |
|---|
| TP `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx` (new) |

**Stages.** Stage `tests` is the block annotated `(M1)`, and stage `final` is every block.
- stage `tests` = TP;
- stage `final` = every block (adding CW, SO-E1 to SO-E15, SM-E1 to SM-E15, SR-E1 to SR-E6).

**Harness notes.**
- The real components and the real store are used, with `fetch` stubbed. `vessel()` answers `METHOD url` from a list in order, and the last answer repeats. An unscripted request answers 404.
- A request is held by an `Answer` that waits. The press that starts it is inside the `try`, and the `finally` releases it.
- `crewWrites.ts` is not imported, because it does not exist on the base. Its state lasts for the whole file, so every case and every loop step uses its own ids. Nothing needs a reset.
- `Frame` runs a check at the first commit under a new crew member, before the effects.
- `settle()` waits 50 ms before an assertion that something did not happen.
- Six controls stand for the five handlers of F299: re-level has two.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| W-1 (6 controls) | red | premise: one request was sent. The words under the row are not found |
| W-2 (6 controls) | red | premise: one request was sent, and the row's controls are found. None has `aria-busy` |
| W-3 | red | premise: the confirmation is armed under the first member. Under the second it is armed too |
| W-4 | red | premise: one Approve request was sent. After the remount the button has no `aria-busy` |
| W-5 | red | premise: one request with the typed order was sent. The button has no `aria-busy` |
| W-6 | red | premise: one request was sent. With the pick emptied the button is natively disabled |
| W-7 (3 controls) | red | premise: the second row's confirmation is open. After the first row's answer it is closed |
| W-8 | red | premise: the Revoke is armed under the first member. Under the second it is armed too |
| R-1 | red | the status `Standing orders: Unavailable. Retry the request.` is not found |
| R-2 | red | the status `Standing orders: Request failed. Retry the request.` is not found |
| R-3 | red | the status `Directives: Unavailable. Retry the request.` is not found |
| R-4 | red | premise: the first member's directive shows. The first frame of the second member still has it |
| R-5 | red | the status `Directives: Request failed. Retry the request.` is not found |
| R-6 | red | premise: one Approve request was sent. The status `Directives: Unavailable. Retry the request.` is not found |
| R-7 | red | premise: both rows read ACTIVE. After the older read's answer only one does |
| R-8 | red | premise: the first member's order shows. The first frame of the second member still has it |
| G-1 | green guard | at idle, with no Retry pressed, no status, busy mark or `tabindex` in the orders section or in a skill row |

Totals: 29 new instances, 28 red, 1 green.

**Green guards (existing, unchanged):** `StandingOrders.test.tsx`, `SkillManagement.test.tsx`, `SkillManagement.reads.ad1312s4.test.tsx`, `ServiceRecord.test.tsx`, `ServiceRecord.truth.ad1312s1b.test.tsx` (a late standing-orders answer never lands on the next member), `ServiceRecord.identity.ad1312s1b.test.tsx`.

### 4.1 `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`

**TP (new file `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`):** (M1)
```tsx
/** BF-1128 (#2034 F171, F174, F299): Personnel's Standing Orders and Skill records say when a read failed and when the vessel
 * did not confirm a write. The real components with fetch stubbed; the answers have the shapes of src/probos/routers/crew.py.
 * A write is held for the page's lifetime, by its row, so each case and each loop step uses its own ids. */
import { useLayoutEffect } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import ServiceRecord from '../ServiceRecord';
import SkillManagement from '../SkillManagement';
import StandingOrders from '../StandingOrders';

type Answer = () => Response | Promise<Response>;
interface Call { at: string; token: string | null; contentType: string | null; body: unknown }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** The vessel: `METHOD url` takes the next answer of its list (the last one repeats). An unscripted request answers 404. */
function vessel(script: Record<string, Answer[]>): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  const answers: Record<string, Answer[]> = { 'GET /api/skills/registry': [() => json({ skills: [] })], ...script };
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const at = `${init?.method ?? 'GET'} ${String(input)}`;
    const headers = new Headers(init?.headers);
    calls.push({
      at, token: headers.get('Authorization'), contentType: headers.get('Content-Type'),
      body: init?.body ? JSON.parse(String(init.body)) : null,
    });
    const list = answers[at];
    if (list === undefined) return json({ detail: 'not stubbed' }, 404);
    const n = served.get(at) ?? 0;
    served.set(at, n + 1);
    return list[Math.min(n, list.length - 1)]();
  }));
  return calls;
}

const sent = (calls: Call[], at: string): Call[] => calls.filter((call) => call.at === at);

/** An answer the case gives by hand. */
function hold(response: Response): { answer: Answer; release: () => Promise<void> } {
  let give: (value: Response) => void = () => {};
  const promise = new Promise<Response>((done) => { give = done; });
  return { answer: () => promise, release: () => act(async () => { give(response); }) };
}

/** Time for an answer to land, before an assertion that it changed nothing. */
const settle = (): Promise<void> => act(async () => { await new Promise((done) => { setTimeout(done, 50); }); });

/** Runs `look` when a new crew member is first committed, before the effects. */
function Frame({ look, children }: { look: () => void; children: React.ReactNode }): React.JSX.Element {
  useLayoutEffect(look);
  return <>{children}</>;
}

const directive = (id: string, over: object = {}): object => ({
  id, directive_type: 'learned_lesson', content: `Order ${id}`, status: 'active', priority: 3, issued_by: 'captain',
  target_department: null, ...over,
});
const PENDING = { status: 'pending_approval' };
const skill = (id: string, over: object = {}): object => ({
  skill_id: id, name: `Skill ${id}`, category: 'acquired', proficiency: 3, proficiency_label: 'apply', suspended: false, ...over,
});
const tier = (text: string): object => ({ tier: 'ship', source_file: 'ship.md', present: true, text });
const directives = (...rows: object[]): Response => json({ directives: rows });

type Panel = 'orders' | 'skills';
interface Write {
  control: string; panel: Panel; before: object; presses: string[]; method: string; path: (id: string) => string; body: object | null;
  ok: object; what: string; done: string; after: object | null; shows: string;
}
const skillPath = (id: string): string => `/api/crew/c1/skills/${id}`;

const WRITES: Write[] = [
  {
    control: 'Approve', panel: 'orders', before: PENDING, presses: ['so-approve'], method: 'POST',
    path: (id) => `/api/crew/directives/${id}/approve`, body: null, ok: { approved: true }, what: 'directive', done: 'approved',
    after: {}, shows: 'ACTIVE',
  },
  {
    control: 'Revoke', panel: 'orders', before: {}, presses: ['so-revoke', 'so-revoke-confirm'], method: 'DELETE',
    path: (id) => `/api/crew/directives/${id}`, body: null, ok: { revoked: true }, what: 'directive', done: 'revoked',
    after: null, shows: 'No active directives.',
  },
  {
    control: 'Level up', panel: 'skills', before: {}, presses: ['skill-up'], method: 'PATCH', path: skillPath,
    body: { proficiency: 4 }, ok: { proficiency: 4 }, what: 'skill', done: 'set to ENABLE', after: { proficiency: 4 }, shows: 'ENABLE',
  },
  {
    control: 'Level down', panel: 'skills', before: {}, presses: ['skill-down', 'skill-down-confirm'], method: 'PATCH', path: skillPath,
    body: { proficiency: 2 }, ok: { proficiency: 2 }, what: 'skill', done: 'set to ASSIST', after: { proficiency: 2 }, shows: 'ASSIST',
  },
  {
    control: 'Suspend', panel: 'skills', before: {}, presses: ['skill-suspend', 'skill-suspend-confirm'], method: 'DELETE', path: skillPath,
    body: null, ok: { suspended: true }, what: 'skill', done: 'suspended', after: { suspended: true }, shows: '(suspended)',
  },
  {
    control: 'Reinstate', panel: 'skills', before: { suspended: true }, presses: ['skill-reinstate'], method: 'PATCH', path: skillPath,
    body: { suspended: false }, ok: { suspended: false }, what: 'skill', done: 'reinstated', after: {}, shows: 'Suspend',
  },
];

const listAt = (write: Write): string => `GET /api/crew/c1/${write.panel === 'orders' ? 'directives' : 'skills'}`;
const listOf = (write: Write, ...rows: object[]): Response => json(write.panel === 'orders' ? { directives: rows } : { skills: rows });
const rowOf = (write: Write, id: string, over: object): object => (write.panel === 'orders' ? directive(id, over) : skill(id, over));
const mount = (write: Write): void => {
  render(write.panel === 'orders' ? <StandingOrders agentId="c1" tiers={[]} /> : <SkillManagement agentId="c1" />);
};
const noteId = (write: Write, id: string): string => `${write.panel === 'orders' ? 'so' : 'skill'}-note-${id}`;
const idOf = (write: Write, step: string): string => `${step}-${write.control.toLowerCase().replace(' ', '-')}`;
async function press(write: Write, id: string): Promise<void> {
  for (const button of write.presses) fireEvent.click(await screen.findByTestId(`${button}-${id}`));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
});

describe('Personnel writes show the answer (BF-1128)', () => {
  it.each(WRITES)('W-1 $control: a refusal, an error, no answer, a refused token and an answer that does not say so each show their words under the row', async (write) => {
    const may = `The ${write.what} may still have been ${write.done}.`;
    const steps: Array<[string, Answer, string, number]> = [
      ['refused', () => json({ detail: 'No such record' }, 404), `The vessel did not confirm ${write.control} (404: No such record).`, 1],
      ['error', () => new Response('Internal Server Error', { status: 500 }), `The vessel did not confirm ${write.control} (500). ${may}`, 1],
      ['none', () => { throw new TypeError('Failed to fetch'); }, `${write.control} got no answer from the vessel. ${may}`, 1],
      ['token', () => json({ detail: 'invalid_token' }, 401), "The token in this page's address was refused. Nothing was sent.", 1],
      ['silent', () => json({}), `The vessel's answer does not say that the ${write.what} was ${write.done}.`, 2],
    ];
    for (const [step, answer, words, reads] of steps) {
      const id = idOf(write, step);
      const at = `${write.method} ${write.path(id)}`;
      const calls = vessel({ [listAt(write)]: [() => listOf(write, rowOf(write, id, write.before))], [at]: [answer] });
      mount(write);
      await press(write, id);
      expect(sent(calls, at), step).toHaveLength(1);

      expect((await screen.findByTestId(noteId(write, id))).textContent, step).toBe(words);
      // The confirmation is closed and the row offers its first step again.
      expect(await screen.findByTestId(`${write.presses[0]}-${id}`), step).toBeInTheDocument();
      // Only an OK answer reads the list again.
      await settle();
      expect(sent(calls, listAt(write)), step).toHaveLength(reads);
      cleanup();
    }
  });

  it.each(WRITES)('W-2 $control: while it runs every control of the row is pending and a press sends nothing; then the list is read again and no words show', async (write) => {
    const id = idOf(write, 'held');
    const at = `${write.method} ${write.path(id)}`;
    const held = hold(json(write.ok));
    const after = write.after === null ? [] : [rowOf(write, id, write.after)];
    const calls = vessel({
      [listAt(write)]: [() => listOf(write, rowOf(write, id, write.before)), () => listOf(write, ...after)],
      [at]: [held.answer],
    });
    window.history.replaceState(null, '', '/?token=crew-token');
    mount(write);
    try {
      await press(write, id);
      expect(sent(calls, at)).toHaveLength(1);
      const row = screen.getByTestId(`${write.panel === 'orders' ? 'so-directive' : 'skill-row'}-${id}`);
      const controls = within(row).getAllByRole('button');
      expect(controls.map((control) => control.getAttribute('aria-busy'))).toEqual(controls.map(() => 'true'));
      for (const control of controls) fireEvent.click(control);
      expect(sent(calls, at)).toEqual([{
        at, token: 'Bearer crew-token', contentType: write.body === null ? null : 'application/json', body: write.body,
      }]);
    } finally {
      await held.release();
    }
    expect(await screen.findByText(write.shows)).toBeInTheDocument();
    expect(screen.queryByTestId(noteId(write, id))).toBeNull();
    expect(sent(calls, listAt(write))).toHaveLength(2);
  });

  it('W-3 a skill two crew members hold: an armed confirmation and a late refusal stay with the crew member they are for', async () => {
    const held = hold(json({ detail: 'Skill service not available' }, 503));
    const at = 'DELETE /api/crew/w3-a/skills/shared';
    const calls = vessel({
      'GET /api/crew/w3-a/skills': [() => json({ skills: [skill('shared')] })],
      'GET /api/crew/w3-b/skills': [() => json({ skills: [skill('shared')] })],
      [at]: [held.answer],
    });
    const view = render(<SkillManagement agentId="w3-a" />);
    fireEvent.click(await screen.findByTestId('skill-suspend-shared'));
    expect(screen.getByTestId('skill-suspend-confirm-shared')).toBeInTheDocument();

    view.rerender(<SkillManagement agentId="w3-b" />);
    expect(await screen.findByTestId('skill-suspend-shared')).toBeInTheDocument();
    view.rerender(<SkillManagement agentId="w3-a" />);
    try {
      fireEvent.click(await screen.findByTestId('skill-suspend-confirm-shared'));
      expect(sent(calls, at)).toHaveLength(1);
      view.rerender(<SkillManagement agentId="w3-b" />);
      expect(await screen.findByTestId('skill-suspend-shared')).not.toHaveAttribute('aria-busy');
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.queryByTestId('skill-note-shared')).toBeNull();

    view.rerender(<SkillManagement agentId="w3-a" />);
    expect((await screen.findByTestId('skill-note-shared')).textContent)
      .toBe('The vessel did not confirm Suspend (503: Skill service not available).');
  });

  it('W-4 an Approve that runs while the panel is gone is still pending when it comes back, and its answer reads the list once', async () => {
    const held = hold(json({ approved: true }));
    const list = 'GET /api/crew/w4-a/directives';
    const calls = vessel({
      [list]: [() => directives(directive('w4', PENDING)), () => directives(directive('w4', PENDING)), () => directives(directive('w4'))],
      'POST /api/crew/directives/w4/approve': [held.answer],
    });
    const first = render(<StandingOrders agentId="w4-a" tiers={[]} />);
    try {
      fireEvent.click(await screen.findByTestId('so-approve-w4'));
      expect(sent(calls, 'POST /api/crew/directives/w4/approve')).toHaveLength(1);
      first.unmount();
      render(<StandingOrders agentId="w4-a" tiers={[]} />);
      expect(await screen.findByTestId('so-approve-w4')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect(await screen.findByText('ACTIVE')).toBeInTheDocument();
    await settle();
    expect(sent(calls, list)).toHaveLength(3);
  });

  it('W-5 Issue Order: one order for a press, what is typed meanwhile stays, and the box empties only when the answer says that the order was issued', async () => {
    const held = hold(json(directive('w5')));
    const at = 'POST /api/crew/w5-a/directives';
    const calls = vessel({
      'GET /api/crew/w5-a/directives': [() => directives()],
      'GET /api/crew/w5-b/directives': [() => directives()],
      [at]: [held.answer, () => { throw new TypeError('Failed to fetch'); }, () => json({}), () => json(directive('w5'))],
    });
    const view = render(<StandingOrders agentId="w5-a" tiers={[]} />);
    const box = screen.getByTestId('so-issue-content');
    const submit = screen.getByTestId('so-issue-submit');
    const type = (value: string): void => { fireEvent.change(box, { target: { value } }); };
    type('Hold station.');
    try {
      fireEvent.click(submit);
      expect(sent(calls, at).map((call) => call.body)).toEqual([{ content: 'Hold station.', priority: 5 }]);
      expect(submit).toHaveAttribute('aria-busy', 'true');
      fireEvent.click(submit);
      expect(sent(calls, at)).toHaveLength(1);
      // Emptied while it runs, the button is still not natively disabled, so focus stays on it.
      type('');
      expect(submit).toBeEnabled();
      type('Hold station until relieved.');
    } finally {
      await held.release();
    }
    await settle();
    expect(box).toHaveValue('Hold station until relieved.');
    expect(screen.queryByTestId('so-issue-error')).toBeNull();

    fireEvent.click(submit);
    const none = 'Issue Order got no answer from the vessel. The order may still have been issued.';
    expect((await screen.findByTestId('so-issue-error')).textContent).toBe(none);
    expect(box).toHaveValue('Hold station until relieved.');
    view.rerender(<StandingOrders agentId="w5-b" tiers={[]} />);
    expect(screen.queryByTestId('so-issue-error')).toBeNull();
    view.rerender(<StandingOrders agentId="w5-a" tiers={[]} />);
    expect(screen.getByTestId('so-issue-error').textContent).toBe(none);

    fireEvent.click(submit);
    await waitFor(() => expect(screen.getByTestId('so-issue-error').textContent)
      .toBe("The vessel's answer does not say that the order was issued."));
    expect(box).toHaveValue('Hold station until relieved.');

    fireEvent.click(submit);
    await waitFor(() => expect(box).toHaveValue(''));
    expect(screen.queryByTestId('so-issue-error')).toBeNull();
  });

  it('W-6 Acquire: a late refusal shows only under its own crew member, and the pick empties only when the answer says that the skill was acquired', async () => {
    const held = hold(json({ detail: "Prerequisite 'basic' not met" }, 400));
    const at = 'POST /api/crew/w6-a/skills';
    const calls = vessel({
      'GET /api/skills/registry': [() => json({ skills: [{ skill_id: 'advanced', name: 'Advanced Skill' }] })],
      'GET /api/crew/w6-a/skills': [() => json({ skills: [] })],
      'GET /api/crew/w6-b/skills': [() => json({ skills: [] })],
      [at]: [held.answer, () => json({}), () => json({ skill_id: 'advanced' })],
    });
    const pick = (): HTMLElement => screen.getByTestId('skill-acquire-pick');
    const submit = (): HTMLElement => screen.getByTestId('skill-acquire-submit');
    const choose = async (): Promise<void> => {
      await screen.findByRole('option', { name: 'Advanced Skill' });
      fireEvent.change(pick(), { target: { value: 'advanced' } });
    };
    const view = render(<SkillManagement agentId="w6-a" />);
    await choose();
    try {
      fireEvent.click(submit());
      expect(sent(calls, at)).toHaveLength(1);
      // Emptied while it runs, the button is still not natively disabled, so focus stays on it.
      fireEvent.change(pick(), { target: { value: '' } });
      expect(submit()).toBeEnabled();
      expect(submit()).toHaveAttribute('aria-busy', 'true');
      view.rerender(<SkillManagement agentId="w6-b" />);
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.queryByTestId('skill-acquire-error')).toBeNull();
    view.rerender(<SkillManagement agentId="w6-a" />);
    expect(screen.getByTestId('skill-acquire-error').textContent)
      .toBe("The vessel did not confirm Acquire (400: Prerequisite 'basic' not met).");

    await choose();
    fireEvent.click(submit());
    await waitFor(() => expect(screen.getByTestId('skill-acquire-error').textContent)
      .toBe("The vessel's answer does not say that the skill was acquired."));
    expect(pick()).toHaveValue('advanced');

    fireEvent.click(submit());
    await waitFor(() => expect(pick()).toHaveValue(''));
    expect(screen.queryByTestId('skill-acquire-error')).toBeNull();
  });

  it.each(WRITES.filter((write) => write.presses.length === 2))('W-7 $control: the answer for one row leaves the confirmation of another open', async (write) => {
    const [first, second] = [idOf(write, 'first'), idOf(write, 'second')];
    const held = hold(json({ detail: 'Not now' }, 503));
    vessel({
      [listAt(write)]: [() => listOf(write, rowOf(write, first, write.before), rowOf(write, second, write.before))],
      [`${write.method} ${write.path(first)}`]: [held.answer],
    });
    mount(write);
    try {
      await press(write, first);
      fireEvent.click(screen.getByTestId(`${write.presses[0]}-${second}`));
      expect(screen.getByTestId(`${write.presses[1]}-${second}`)).toBeInTheDocument();
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.getByTestId(`${write.presses[1]}-${second}`)).toBeInTheDocument();
    expect(screen.getByTestId(noteId(write, first)).textContent).toBe(`The vessel did not confirm ${write.control} (503: Not now).`);
    expect(screen.queryByTestId(noteId(write, second))).toBeNull();
  });

  it('W-8 a broadcast directive two crew members list: an armed Revoke stays with the crew member it was armed for, and the running write and its words show under both', async () => {
    const held = hold(json({ detail: 'Directive store unavailable' }, 503));
    const at = 'DELETE /api/crew/directives/w8';
    const calls = vessel({
      'GET /api/crew/w8-a/directives': [() => directives(directive('w8'))],
      'GET /api/crew/w8-b/directives': [() => directives(directive('w8'))],
      [at]: [held.answer],
    });
    const words = 'The vessel did not confirm Revoke (503: Directive store unavailable).';
    const view = render(<StandingOrders agentId="w8-a" tiers={[]} />);
    fireEvent.click(await screen.findByTestId('so-revoke-w8'));
    expect(screen.getByTestId('so-revoke-confirm-w8')).toBeInTheDocument();

    view.rerender(<StandingOrders agentId="w8-b" tiers={[]} />);
    expect(await screen.findByTestId('so-revoke-w8')).toBeInTheDocument();
    view.rerender(<StandingOrders agentId="w8-a" tiers={[]} />);
    try {
      fireEvent.click(await screen.findByTestId('so-revoke-confirm-w8'));
      expect(sent(calls, at)).toHaveLength(1);
      view.rerender(<StandingOrders agentId="w8-b" tiers={[]} />);
      expect(await screen.findByTestId('so-revoke-w8')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('so-note-w8')).textContent).toBe(words);

    view.rerender(<StandingOrders agentId="w8-a" tiers={[]} />);
    expect(await screen.findByTestId('so-revoke-w8')).toBeInTheDocument();
    expect(screen.getByTestId('so-note-w8').textContent).toBe(words);
  });
});

describe('Personnel reads show their failure (BF-1128)', () => {
  it('R-1 a failed standing-orders read says Unavailable, not "No standing orders."; Retry reads again, keeps focus in the section, and the tiers show', async () => {
    const at = 'GET /api/crew/r1/standing-orders';
    const held = hold(json({ tiers: [tier('Maintain readiness.')] }));
    const calls = vessel({ [at]: [() => json({ detail: 'down' }, 503), held.answer] });
    render(<ServiceRecord agentId="r1" summary={null} />);
    expect(await screen.findByText('Standing orders: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByText('No standing orders.')).toBeNull();
    const section = screen.getByTestId('sr-section-orders');
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Retry Standing orders' }));
      expect(section).toHaveFocus();
      expect(await screen.findByText('Standing orders: Loading.')).toBeInTheDocument();
      expect(section).toHaveAttribute('tabindex', '-1');
      expect(screen.queryByText('No standing orders.')).toBeNull();
      expect(sent(calls, at)).toHaveLength(2);
    } finally {
      await held.release();
    }
    expect(await screen.findByText('Maintain readiness.')).toBeInTheDocument();
    expect(section).toHaveFocus();
    expect(section).toHaveAttribute('tabindex', '-1');
  });

  it('R-2 a standing-orders body without tiers, or with a tier that cannot be shown, is a failed read; an empty list says "No standing orders."', async () => {
    const at = 'GET /api/crew/r2/standing-orders';
    for (const body of [{}, { tiers: [null] }, { tiers: [{ tier: 'ship', present: true, text: {} }] }]) {
      vessel({ [at]: [() => json(body)] });
      render(<ServiceRecord agentId="r2" summary={null} />);
      expect(await screen.findByText('Standing orders: Request failed. Retry the request.'), JSON.stringify(body)).toBeInTheDocument();
      expect(screen.queryByText('No standing orders.')).toBeNull();
      cleanup();
    }
    vessel({ [at]: [() => json({ tiers: [] })] });
    render(<ServiceRecord agentId="r2" summary={null} />);
    expect(await screen.findByText('No standing orders.')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Standing orders status' })).toBeNull();
  });

  it('R-3 a failed directives read says Unavailable, not "No active directives."; Retry reads again, keeps focus in the section, and the rows show', async () => {
    const at = 'GET /api/crew/r3/directives';
    const held = hold(directives(directive('r3-row')));
    const calls = vessel({ [at]: [() => json({ detail: 'down' }, 503), held.answer] });
    render(<StandingOrders agentId="r3" tiers={[]} />);
    expect(await screen.findByText('Directives: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByText('No active directives.')).toBeNull();
    const section = screen.getByTestId('so-directives');
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Retry Directives' }));
      expect(section).toHaveFocus();
      expect(await screen.findByText('Directives: Loading.')).toBeInTheDocument();
      expect(section).toHaveAttribute('tabindex', '-1');
      expect(screen.queryByText('No active directives.')).toBeNull();
      expect(sent(calls, at)).toHaveLength(2);
    } finally {
      await held.release();
    }
    expect(await screen.findByTestId('so-directive-r3-row')).toBeInTheDocument();
    expect(section).toHaveFocus();
    expect(section).toHaveAttribute('tabindex', '-1');
  });

  it("R-4 another crew member: the previous one's directives are gone from the first frame, and a late answer for the previous one changes nothing", async () => {
    const heldB = hold(directives(directive('r4-b')));
    const heldA = hold(directives(directive('r4-a')));
    vessel({
      'GET /api/crew/r4-ka/directives': [() => directives(directive('r4-a')), heldA.answer],
      'GET /api/crew/r4-kb/directives': [heldB.answer, () => directives(directive('r4-b'))],
    });
    const frames: boolean[] = [];
    const look = (): void => { frames.push(screen.queryByTestId('so-directive-r4-a') !== null); };
    const page = (crew: string): React.JSX.Element => <Frame look={look}><StandingOrders agentId={crew} tiers={[]} /></Frame>;
    const view = render(page('r4-ka'));
    await screen.findByTestId('so-directive-r4-a');
    frames.length = 0;
    try {
      view.rerender(page('r4-kb'));
      expect(frames).toEqual([false]);
      expect(screen.getByText('Directives: Loading.')).toBeInTheDocument();
      expect(screen.queryByText('No active directives.')).toBeNull();
      await heldB.release();
      expect(await screen.findByTestId('so-directive-r4-b')).toBeInTheDocument();
      view.rerender(page('r4-ka'));
      view.rerender(page('r4-kb'));
      expect(await screen.findByTestId('so-directive-r4-b')).toBeInTheDocument();
    } finally {
      await heldB.release();
      await heldA.release();
    }
    await settle();
    expect(screen.getByTestId('so-directive-r4-b')).toBeInTheDocument();
    expect(screen.queryByTestId('so-directive-r4-a')).toBeNull();
  });

  it('R-5 a directives body without a list, or with a member that cannot be shown, is a failed read; a missing priority shows as P5', async () => {
    const at = 'GET /api/crew/r5/directives';
    for (const body of [{}, { directives: [null] }, { directives: [directive('r5-bad', { content: {} })] }]) {
      vessel({ [at]: [() => json(body)] });
      render(<StandingOrders agentId="r5" tiers={[]} />);
      expect(await screen.findByText('Directives: Request failed. Retry the request.'), JSON.stringify(body)).toBeInTheDocument();
      expect(screen.queryByText('No active directives.')).toBeNull();
      cleanup();
    }
    vessel({ [at]: [() => directives(directive('r5-row', { priority: null, content: 7 }))] });
    render(<StandingOrders agentId="r5" tiers={[]} />);
    expect((await screen.findByTestId('so-directive-r5-row')).textContent).toContain('P5');
  });

  it('R-6 a confirmed Approve whose new read fails says that the read failed, and shows neither the old row nor "No active directives."', async () => {
    const calls = vessel({
      'GET /api/crew/r6/directives': [() => directives(directive('r6-row', PENDING)), () => json({ detail: 'down' }, 503)],
      'POST /api/crew/directives/r6-row/approve': [() => json({ approved: true })],
    });
    render(<StandingOrders agentId="r6" tiers={[]} />);
    fireEvent.click(await screen.findByTestId('so-approve-r6-row'));
    expect(sent(calls, 'POST /api/crew/directives/r6-row/approve')).toHaveLength(1);
    expect(await screen.findByText('Directives: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByTestId('so-directive-r6-row')).toBeNull();
    expect(screen.queryByText('No active directives.')).toBeNull();
  });

  it('R-7 two approvals: the answer of the older read does not replace the newer one', async () => {
    const list = 'GET /api/crew/r7/directives';
    const older = hold(directives(directive('r7-1'), directive('r7-2', PENDING)));
    const calls = vessel({
      [list]: [
        () => directives(directive('r7-1', PENDING), directive('r7-2', PENDING)), older.answer,
        () => directives(directive('r7-1'), directive('r7-2')),
      ],
      'POST /api/crew/directives/r7-1/approve': [() => json({ approved: true })],
      'POST /api/crew/directives/r7-2/approve': [() => json({ approved: true })],
    });
    render(<StandingOrders agentId="r7" tiers={[]} />);
    try {
      fireEvent.click(await screen.findByTestId('so-approve-r7-1'));
      await waitFor(() => expect(sent(calls, list)).toHaveLength(2));
      fireEvent.click(screen.getByTestId('so-approve-r7-2'));
      expect(await screen.findAllByText('ACTIVE')).toHaveLength(2);
    } finally {
      await older.release();
    }
    await settle();
    expect(screen.getAllByText('ACTIVE')).toHaveLength(2);
  });

  it("R-8 another crew member: the previous one's standing orders are gone from the first frame, and the read says Loading", async () => {
    const held = hold(json({ tiers: [tier('Order of b')] }));
    vessel({
      'GET /api/crew/r8-a/standing-orders': [() => json({ tiers: [tier('Order of a')] })],
      'GET /api/crew/r8-b/standing-orders': [held.answer],
    });
    const frames: boolean[] = [];
    const look = (): void => { frames.push(screen.queryByText('Order of a') !== null); };
    const page = (crew: string): React.JSX.Element => <Frame look={look}><ServiceRecord agentId={crew} summary={null} /></Frame>;
    const view = render(page('r8-a'));
    await screen.findByText('Order of a');
    frames.length = 0;
    try {
      view.rerender(page('r8-b'));
      expect(frames).toEqual([false]);
      expect(screen.getByText('Standing orders: Loading.')).toBeInTheDocument();
      expect(screen.queryByText('No standing orders.')).toBeNull();
    } finally {
      await held.release();
    }
    expect(await screen.findByText('Order of b')).toBeInTheDocument();
  });

  it('G-1 at idle nothing is added: no status, busy mark or tabindex in the orders section or in a skill row', async () => {
    vessel({
      'GET /api/crew/g1/standing-orders': [() => json({ tiers: [tier('Maintain readiness.')] })],
      'GET /api/crew/g1/directives': [() => directives(directive('g1-active'), directive('g1-pending', PENDING))],
      'GET /api/crew/g1/skills': [() => json({ skills: [skill('g1-skill')] })],
    });
    render(<ServiceRecord agentId="g1" summary={null} />);
    await screen.findByText('Maintain readiness.');
    await screen.findByTestId('so-directive-g1-pending');
    const row = await screen.findByTestId('skill-row-g1-skill');
    const added = '[role="status"], [aria-busy], [aria-disabled], [tabindex]';
    const section = screen.getByTestId('sr-section-orders');
    expect(section).not.toHaveAttribute('tabindex');
    expect(section.querySelectorAll(added)).toHaveLength(0);
    expect(row.querySelectorAll(added)).toHaveLength(0);
  });
});
```

## 5. Enumeration (for the reviewer)

- **Mounts:** `StandingOrders` and `SkillManagement` are mounted by `ServiceRecord.tsx` only (`:689`, `:580`). `ServiceRecord` is mounted by `CrewPersonnelConsole.tsx` only, in its Roster view. The console is always mounted (`App.tsx:139`) and hidden while closed, so closing Personnel unmounts nothing. Another Personnel tab unmounts the Service Record.
- **The seven writes and their routes in `src/probos/routers/crew.py`:** issue `:708`, approve `:761`, revoke `:781`, acquire `:862`, re-level and reinstate `:898`, suspend `:938`. The two reads: `:340`, `:672`.
- **What an OK answer says:**

| Write | Body | Checked |
|---|---|---|
| issue | the directive (`:659-669`) | `id` is a string |
| approve | `{approved: true, directive_id}` | `approved` |
| revoke | `{revoked: true, directive_id}` | `revoked` |
| acquire | the record (`skill_framework.py:646-658`) | `skill_id` |
| re-level | the record | `proficiency` |
| suspend | `{suspended: true, agent_id, skill_id}` | `suspended` |
| reinstate | the record | `suspended` is false |

- **Failure after the effect:** `DirectiveStore.add` commits (`directive_store.py:164-172`) before the route calls `clear_cache()` and answers. `update_proficiency` and `suspend_skill` save the record before the route builds its answer.
- **Module state:** `directiveWrites` and `skillWrites` live as long as the page. An entry is dropped only with the page. Entries are small and there is one for each row that was written.
- **A broadcast directive** (`*`) is listed for every crew member. Its write is keyed by its own id, so the write shows wherever the directive does. An armed Revoke is keyed by crew member and directive, so it shows only where it was armed.
- **Test files that press one of these controls:** `StandingOrders.test.tsx`, `SkillManagement.test.tsx` and `SkillManagement.reads.ad1312s4.test.tsx`. Vitest gives each file its own module state. Their stubs answer `{}` or `{ok: true}`, so a note can stay on a row between their cases, and none of them asserts that there is no note.
- **Test files that mount `ServiceRecord` without answering `/directives`** now render the directives status. The files are `ServiceRecord.test`, `.vision`, `.truth`, `.identity`, `.access`, `PersonnelLifecycle`, `CrewPersonnelConsole.test` and `.preselect`. Their role queries name another status or button.
- **Text readers:** `convertedAreas.guard.test.ts` reads the three changed components. `singleEntry.guard.ad1308.test.ts` reads every source. No Python test names these files (A4).
- **Browser specs:** `ad1312s1a-crew`, `ad1312s1b-records`, `ad1312s4-administration` and `bf1064-pending-focus` answer both reads with a healthy empty list.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** each `old` is one line and occurs once in its file at stage `final`, compared without its leading spaces. In this table, `\|` stands for `|`. The baseline passes first, and the file is restored after every row. Each row runs TP. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `cw` = `crewWrites.ts`; `so` = `StandingOrders.tsx`; `sm` = `SkillManagement.tsx`; `sr` = `ServiceRecord.tsx`. "(none)" means that the line is removed.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| C1 | cw | `` if (!answer.ok) return unconfirmedNote(answer, write.name, `The ${write.what} may still have been ${write.done}.`); `` | `if (!answer.ok) return null;` | W-1 |
| C2 | cw | `this.readers.forEach((read) => { void read(); });` | (none) | W-2 |
| C3 | cw | `if (typeof body === 'object' && body !== null && write.says(body as Record<string, unknown>)) {` | `if (answer.ok) {` | W-1 |
| C4 | cw | `write.whenDone?.();` | (none) | W-5, W-6 |
| C5 | cw | `return () => { this.readers.delete(read); };` | `return () => {};` | W-4 |
| C6 | cw | `useEffect(() => writes.addReader(read), [writes, read]);` | (none) | W-2 |
| C7 | cw | `useSyncExternalStore(writes.subscribe, writes.snapshot);` | (none) | W-2 |
| C8 | cw | `init.headers = { 'Content-Type': 'application/json' };` | (none) | W-2 (Level up, Level down, Reinstate) |
| S1 | so | `reading.current?.abort();` (4 leading spaces) | (none) | R-7 |
| S2 | so | `const view = directivesState.identity === agentId` | `const view = agentId === agentId` | R-4 |
| S3 | so | `return Array.isArray(directives) && directives.every(isDirective);` | `return Array.isArray(directives);` | R-5 |
| S4 | so | `const directives = view.data?.directives ?? null;` | `const directives = view.data?.directives ?? [];` | R-3, R-6 |
| S5 | so | `tabIndex={attempt > 0 \|\| view.retryable ? -1 : undefined}` | `tabIndex={-1}` | G-1 |
| S6 | so | as S5 | `tabIndex={view.retryable ? -1 : undefined}` | R-3 |
| S7 | so | as S5 | (none) | R-3 |
| S8 | so | `directivesRef.current?.focus();` | (none) | R-3 |
| S9 | so | `}, [agentId, attempt, readDirectives]);` | `}, [agentId, readDirectives]);` | R-3 |
| S10 | so | `whenDone: () => setDraft((current) => (current === draft ? '' : current)),` | `whenDone: () => setDraft(''),` | W-5 |
| S11 | so | `disabled={!draft.trim() && !issuing.busy}` | `disabled={!draft.trim()}` | W-5 |
| S12 | so | `setConfirmRevokeKey((current) => (current === key ? null : current));` | `setConfirmRevokeKey(null);` | W-7 (Revoke) |
| S13 | so | as S12 | (none) | W-1 (Revoke) |
| S14 | so | `says: (body) => body.approved === true,` | `says: () => true,` | W-1 (Approve) |
| S15 | so | `says: (body) => body.revoked === true,` | `says: () => true,` | W-1 (Revoke) |
| S16 | so | `says: (body) => typeof body.id === 'string',` | `says: () => true,` | W-5 |
| S17 | so | `const write = directiveWrites.get(d.id);` | `const write = { busy: false, text: directiveWrites.get(d.id).text };` | W-2 (Approve, Revoke) |
| S18 | so | `` const issueKey = `issue/${agentId}`; `` | `const issueKey = 'issue';` | W-5 |
| S19 | so | `` const confirmKey = (id: string): string => `${agentId}/${id}`; `` | `const confirmKey = (id: string): string => id;` | W-8 |
| K1 | sm | `` const rowKey = (skillId: string): string => `skill/${agentId}/${skillId}`; `` | `` const rowKey = (skillId: string): string => `skill/${skillId}`; `` | W-3 |
| K2 | sm | `` const acquireKey = `acquire/${agentId}`; `` | `const acquireKey = 'acquire';` | W-6 |
| K3 | sm | `setConfirmDownKey((current) => (current === key ? null : current));` | `setConfirmDownKey(null);` | W-7 (Level down) |
| K4 | sm | as K3 | (none) | W-1 (Level down) |
| K5 | sm | `setConfirmSuspendKey((current) => (current === key ? null : current));` | `setConfirmSuspendKey(null);` | W-7 (Suspend) |
| K6 | sm | as K5 | (none) | W-1 (Suspend) |
| K7 | sm | `says: (body) => body.proficiency === level,` | `says: () => true,` | W-1 (Level up, Level down) |
| K8 | sm | `says: (body) => body.suspended === true,` | `says: () => true,` | W-1 (Suspend) |
| K9 | sm | `says: (body) => body.suspended === false,` | `says: () => true,` | W-1 (Reinstate) |
| K10 | sm | `says: (body) => body.skill_id === pick,` | `says: () => true,` | W-6 |
| K11 | sm | `const write = skillWrites.get(key);` | `const write = { busy: false, text: skillWrites.get(key).text };` | W-2 (the four skill controls) |
| K12 | sm | `useCrewWrites(skillWrites, refresh);` | (none) | W-2 (the four skill controls) |
| K13 | sm | `` done: `set to ${PROFICIENCY_LABELS[level]}`, `` | `done: 'changed',` | W-1 (Level up, Level down) |
| K14 | sm | `disabled={!pick && !acquiring.busy}` | `disabled={!pick}` | W-6 |
| V1 | sr | `return isObject(payload) && Array.isArray(payload.tiers) && payload.tiers.every(isOrderTier);` | `return isObject(payload) && Array.isArray(payload.tiers);` | R-2 |
| V2 | sr | `const orders = ordersState.identity === agentId` | `const orders = agentId === agentId` | R-8 |
| V3 | sr | `<StandingOrders agentId={agentId} tiers={orders.data?.tiers ?? null} />` | `<StandingOrders agentId={agentId} tiers={orders.data?.tiers ?? []} />` | R-1 |
| V4 | sr | `tabIndex={ordersAttempt > 0 \|\| orders.retryable ? -1 : undefined}` | `tabIndex={-1}` | G-1 |
| V5 | sr | as V4 | `tabIndex={orders.retryable ? -1 : undefined}` | R-1 |
| V6 | sr | `onRetry={() => { ordersRef.current?.focus(); setOrdersAttempt((n) => n + 1); }}` | `onRetry={() => { setOrdersAttempt((n) => n + 1); }}` | R-1 |
| V7 | sr | `isOrdersPayload, () => false, controller.signal,` | `isOrdersPayload, (payload) => payload.tiers.length === 0, controller.signal,` | R-2 |
| V8 | sr | `}, [agentId, ordersAttempt]);` | `}, [agentId]);` | R-1 |

Rows: C 8, S 19, K 14, V 8: 49.

**No rows for:** imports, comments and styles; the directive id as the key of a write (`key: id,` stands twice; W-8 asserts it for Revoke); the abort at unmount in `StandingOrders` (a read that ends after it changes nothing on screen); the `current === pick` test of Acquire's `whenDone`.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (1 file):** TP.

**Run A (11 files):** TP, and
- `src/components/personnel/StandingOrders.test.tsx`
- `src/components/personnel/SkillManagement.test.tsx`
- `src/components/personnel/ServiceRecord.test.tsx`
- `src/components/personnel/ServiceRecord.vision.test.tsx`
- `src/components/personnel/__tests__/SkillManagement.reads.ad1312s4.test.tsx`
- `src/components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx`
- `src/components/personnel/__tests__/ServiceRecord.identity.ad1312s1b.test.tsx`
- `src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

**Run B (5 files):**
- `src/components/personnel/CrewPersonnelConsole.test.tsx`
- `src/components/personnel/__tests__/CrewPersonnelConsole.preselect.ad1312s1a.test.tsx`
- `src/components/personnel/__tests__/PersonnelLifecycle.ad1312s4.test.tsx`
- `src/components/__tests__/dockedPanels.ad1308s2b.test.tsx`
- `src/components/ui/__tests__/closedSurfaces.ad1202.test.tsx`

The peak memory of the runs is not measured. If one hits the cap, split it in two and report it.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files of stage `final` in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | TP | Run M1 on the base. §4's table must hold: 28 red at the named assertions, and G-1 green. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | CW, SO-E1 to SO-E15, SM-E1 to SM-E15, SR-E1 to SR-E6 | Runs A and B: all green. | the runs' counts; the five files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or the test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- The seven writes' URLs, methods and bodies, and the routes. No route is gated by this change.
- A confirmation still takes two presses and still closes when its write is answered, whatever the answer.
- A write has no time limit. If it is never answered, its row stays pending until the page is reloaded.
- Between an OK answer and the end of the new read, the row shows its old state with its controls ready, as on the base for Approve and Level up. In the same way, "No active directives." stays after a confirmed Issue Order until the new read ends, as on the base.
- `SkillManagement`'s two reads. Two reads started by two writes there can still land out of order, as on the base.
- The reads do not carry the crew-scope token.
- The order's text and the skill pick are still shared by all crew members (§9 row 5).
- The vessel's own empty answers: §9 row 1.
- The vision write, the capability rows and the other Personnel views.

## 9. Follow-ups

**Settled here:** F171, F174 and F299.

**New rows to file on #2034** (after a duplicate search; all found by reading, reach not measured):
1. `GET /api/crew/{id}/directives` and `GET /api/crew/{id}/skills` answer 200 with an empty list when their store is missing (`crew.py:691-693`, `:848-850`). After a failed `DirectiveStore` start (`structural_services.py:149-157`) the HXI says "No active directives." and cannot know better. It needs a vessel answer: for the main lane.
2. The write routes of `src/probos/routers/crew.py` declare no `require_crew_scope` (0 matches in the file). The class of F266, F277 and F301. The HXI step is done here for the six directive and skill routes that the HXI uses, so the main lane can gate those. Six other Personnel writes still send no token: `RolePicker.tsx:124`, `SkillLibrary.tsx:176` and `:202`, `ToolCertifications.tsx:268` and `:318`, `ServiceRecord.tsx:423`. So does `CapabilityPanel.tsx:113`. These are for a later HXI wave, before their routes are gated.
3. Failed reads that still read as empty: the Skill Library's definitions (`SkillLibrary.tsx:96-109`), the Role picker's roles and roster (`RolePicker.tsx:109-121`), and Tool Certifications' catalog and roster (`ToolCertifications.tsx:139-165`; its certifications are row X8). For a later HXI wave.
4. The confirm step of Revoke, Level down and Suspend reuses the button of the first step in place, so a double-click can arm and confirm in one gesture. To be verified in a browser.
5. An order typed for one crew member stays in the box when another is selected, and Issue Order then sends it to that one. The same holds for the skill pick.
6. The Service Record's Developmental skills count and average are read when the record opens, and do not change after Acquire or a re-level.
7. When a confirmed Approve or Revoke removes its own button, focus falls to the page. The same happens when the new read puts a skill at level 7 or 1 and so disables the pressed Level up or Level down. Related to F218, which covers Retry only.
8. A standing-orders tier named like a property of every object (`constructor`) throws while the page renders (`StandingOrders.tsx:156`, a plain-object label lookup). Reach: an injected body only. The vessel sends four fixed names (`src/probos/cognitive/standing_orders.py:187-192`).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1128 (#2034 F171, F174, F299), UI only. Contract: `prompts/bf-1128-personnel-panels-show-a-failed-read-and-an-unconfirmed-write.md`, section 2.
>
> **Verify these properties:**
> 1. "No standing orders." and "No active directives." show only for a list the vessel sent empty, never while the first read for a crew member or a Retry runs, and never for a failed read. During the read after a write, the last list stays by design (§2 rule 6, §8).
> 2. A body with a member whose values do not have the types that the page shows is a failed read (§9 row 8 is the recorded exception to "nothing throws"). A body the route sends today is accepted.
> 3. Each of the seven writes sends the same URL, method and body as before, once for a press, with the page's token when it has one.
> 4. Each text is true on every path that shows it. In particular, "may still have been" shows only where the answer gave no reason, and no text says that a write was refused after it may have taken effect.
> 5. While a write runs, every control of its row is pending, and other rows are not affected. Pending takes focus from no control. Level up at level 7 and Level down at level 1 stay natively disabled, as at idle.
> 6. A write's pending state and words show only at their own row, also after a change of crew member, a change of Personnel tab and back, and a late answer.
> 7. A confirmation armed for one crew member is never armed for another, and an answer for one row does not close another row's confirmation.
> 8. An OK answer reads the shown list again. Any other answer does not, and the row keeps its words.
> 9. Of two directives reads, the older never replaces the newer, and a read for another crew member never shows.
> 10. The order's text and the skill pick empty only when the vessel says that the write was done and they still hold what was sent.
> 11. At idle, with no Retry pressed, the rendered markup is the base's (G-1): no status, busy mark or `tabindex` is added.
> 12. Retry leaves focus in its section.
> 13. Each new case asserts its premise first, and every held request is released in a `finally`.
> 14. No file outside §0's list changes, apart from §11's tracking files.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1128 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's checks, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1128 (<date>), #2034 F171, F174 and F299 -- Personnel says when a read failed and when the vessel did not confirm a write.**` Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom and Chromium with stubs; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1128 -- a Personnel write is held by its row, outside its panel (`<date>`, #2034 F171, F174, F299)
   - **The rule.** The writes of Standing Orders and Skill records are held by row in `crewWrites.ts`, for the life of the page. While one runs its row is pending, and the row then says what the vessel did not confirm. An OK answer reads the list again; any other answer does not. A failed read shows its status, never an empty list.
   - **Why.** Five writes showed nothing when the vessel refused, two failed reads read as "none", and an armed confirmation or a late error could show under another crew member.
   - **Rejected.** State inside the panel, which a change of tab would lose; reading the list again after a refusal, which could remove the row that carries the words.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **#2034, after the merge:** tick F171, F174 and F299; file §9's rows after a duplicate search; comment with the pull request and the merge commit.

## 12. PR text rules and the live check

**Title:** `HXI: Personnel's Standing Orders and Skill records say when a read failed and when the vessel did not confirm a write`

**Body:** UI only; the Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart. The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the live check; the follow-ups. The last line is `Refs #2034`. No closing line. The title carries no `AD-` or `BF-` and none of close, fix or resolve.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain, optional).**
- **Prerequisites:** `ui/dist` rebuilt from this merge and the page reloaded with Ctrl+Shift+R (so the page runs this change); the vessel running (so the crew list loads). Steps 2 to 4 need the vessel stopped with the page left open, so do them only at a stop that is planned anyway.
- **Actions:**
  1. Vessel running: open Personnel and select a crew member. **Expected:** the standing orders, the directives and the skills look as before.
  2. Vessel stopped, same page: press Level up on one skill. **Expected:** under that skill, "Level up got no answer from the vessel. The skill may still have been set to …".
  3. Select another crew member. **Expected:** "Standing orders: Unavailable. Retry the request." and "Directives: Unavailable. Retry the request.", not "No standing orders.".
  4. Start the vessel, then press both Retry buttons. **Expected:** the lists show.
- **Not visible on demand:** a refusal with a reason, a refused token and a pending row, because a healthy vessel answers at once and accepts.
- **Not known:** how the rest of the page behaves while the vessel is stopped.

**Without the Captain (the orchestrator, Chromium, outside any gate window; the result goes in the Build notes).** Use BF-1116's harness: a dev `ui` server and every request answered inside the browser.
1. **Idle, base against candidate, at 390 px and 1440 px:** with four tiers, one active and one pending directive and two skills, the `outerHTML` and the boxes of the Service Record are equal after generated ids are normalized. Repeat with one Revoke and one Suspend confirmation armed.
2. **Each of the six row controls** answered 404 with a reason, 500 without one and not at all: the words show under their row, and the row's other content keeps its position.
3. **The longest words** at 390 px: Suspend answered 404 with `Agent <a long agent id> does not have skill <a long skill id>`. The record pane does not scroll sideways, or no more than the base does.
4. **Pending:** hold an Approve started from the keyboard. The button keeps focus and shows the wait cursor, and Enter sends nothing more.
5. **Tab away:** hold an Approve, press Tool Certs, then Roster. The row is pending. Answer 503: the words show. Repeat, and answer while Tool Certs shows.
6. **Another crew member:** arm Suspend on a skill two members hold and select the other one. It is not armed. The same for Revoke on a broadcast directive.
7. **Reads:** fail both reads. Press each Retry from the keyboard: focus is in its section, and Escape still closes Personnel. Record the focus ring as seen.
8. Run `ui/e2e/ad1312s1a-crew.spec.ts`, `ui/e2e/ad1312s1b-records.spec.ts`, `ui/e2e/ad1312s4-administration.spec.ts` and `ui/e2e/bf1064-pending-focus.spec.ts` on the candidate, and compare any failure with the base.
A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt and §11's tracking files.
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1128 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **Internal, absorbed:** AD-1312 S4's S4-D15 (reads through the resource model, a member-checking validator, focus before a Retry unmounts); BF-1116 and BF-1121 (`NotificationWrites`, `unconfirmedNote`); BF-1118 (the token first, then the gate); BF-1120 and BF-1126 (what was typed meanwhile stays); BF-1122 (a pending state outside a control that can unmount).
- **Internal, not used:** the access-draft strip of AD-1312 S4 (`crew/accessDraft.ts`). It reads before and after each write, which is more than a missing answer needs.
- **External:** not searched. This is a bug repair on patterns the repository already has.
- **Blind spots settled:** a list that says "none" while it loads; an armed confirmation under another crew member; a refusal that lands after a change of tab; an answer for one row closing another row's confirmation; an older read replacing a newer one; an OK answer whose body says nothing.
- **Considered, deferred:** §9.

## 15. Verified Against Codebase (2026-12-24 at `refs/review/w6-base` = `2ba8238437ec828774503ddd2971896e8aa822d3`)

```
git ls-tree -r refs/review/w6-base <files>
  2e77a7e22e30a6ef4a99aceb6816f6c8d1edd349 ui/src/components/personnel/StandingOrders.tsx
  450d873df9314a851ef96e00cf1362674a07976d ui/src/components/personnel/SkillManagement.tsx
  527011ae36821c745cb02d0abafc32ab389fe42b ui/src/components/personnel/ServiceRecord.tsx
  ccc5d64baa61940e86905489bbb297e149993563 ui/src/components/personnel/CrewPersonnelConsole.tsx
  d02e3500e0d16dcd5ac20560f0f8f02ac6bc2eca ui/src/components/bridge/bridgeWrites.ts
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
  9e0da392e888e3de727d263b246245b808202fbf ui/src/utils/resourceState.ts
  3c3f1acb59f99cd74bd57215b5c0fb911478a2aa ui/src/components/ui/ResourceStatus.tsx
  580243d04e9afc966b8cef378e44a3389b821c86 ui/src/components/ui/Button.tsx
  90614d553cf8f0f14c80a40309b21bd0a40a738d src/probos/routers/crew.py
  34bc7cb4bee82a812c8df4c18af76d0b1448d913 src/probos/directive_store.py
  9b6807b5e45a41fef1d0eec1496d206da8f6df99 src/probos/skill_framework.py
Read whole: StandingOrders.tsx, SkillManagement.tsx, ServiceRecord.tsx, CrewPersonnelConsole.tsx, bridgeWrites.ts, useThreadLocks.ts,
  BuildReviewButtons.tsx, crewScopeFetch.ts, resourceState.ts, ResourceStatus.tsx, Button.tsx, accessDraft.ts, directive_store.py,
  convertedAreas.guard.test.ts, StandingOrders.test.tsx, SkillManagement.test.tsx, SkillManagement.reads.ad1312s4.test.tsx,
  ServiceRecord.test.tsx, CrewPersonnelConsole.test.tsx
Read by range: crew.py 335-361, 644-949; skill_framework.py 633-658, 1330-1674; standing_orders.py 166-205; structural_services.py 143-164;
  ServiceRecord.truth 1-215, 505-574; ServiceRecord.identity 1-110; ServiceRecord.access 40-169; ServiceRecord.vision 10-123;
  PersonnelLifecycle 1-330; SkillLibrary.tsx 80-329; RolePicker.tsx 60-209; ToolCertifications.tsx 125-349
StandingOrders.tsx: 74-87 the read   100-125 issue   127-134 approve   136-145 revoke   150-151 "No standing orders."   175 "No active directives."
SkillManagement.tsx: 123-125 the confirmations and the error   169-194 acquire   196-210 re-level   212-221 suspend   223-234 reinstate
ServiceRecord.tsx: 300 tiers   347-362 the read   580 SkillManagement   689 StandingOrders
Review round 1 (HEAD a8c280b20): crew.py:695-698 lists "*" directives under every member; no `key` at CrewPersonnelConsole.tsx:503 or
  ServiceRecord.tsx:689; Button.tsx:61-75 keeps a caller's own `disabled`; cognitive/standing_orders.py:187-192 the four tier names
Newest changes: StandingOrders.tsx and SkillManagement.tsx d8cd2d380 (2026-12-14); ServiceRecord.tsx 7123ac7bf (2026-12-15)
git diff --name-only origin/main refs/review/w6-base -- ui   10 files, none of section 0's
```

### Absence Verified (2026-12-24)

A1 to A5 used the Grep tool in the clean worktree of the branch `fix/bf-1121-bf-1123-hxi-thread-lock-build-queue-and-communications-writes-20261223`. `git diff --stat HEAD refs/review/w6-base` prints 28 files there. None is under `ui/src/components/personnel`, `components/bridge`, `components/ui`, `components/crew`, `ui/src/utils` or `ui/e2e`, and none is `crew.py`, `directive_store.py` or `skill_framework.py`.

```
A1 CLAIM: no write under components/personnel swallows a failure except the five of F299
   RUN:   Grep "fetch\(|method: '|sendWrite|crewScopeFetch|requestResource|readResource|catch|honest-degrade" in ui/src/components/personnel/*.tsx
   FOUND: writes: RolePicker.tsx:124; ServiceRecord.tsx:423; SkillLibrary.tsx:176, :202; SkillManagement.tsx:173, :199, :214, :225;
          StandingOrders.tsx:104, :129, :138; ToolCertifications.tsx:268, :318. "honest-degrade" in a catch: StandingOrders.tsx:132, :141;
          SkillManagement.tsx:206, :217, :232
   HOLDS: yes. The other eight show a text for a failure (each handler read)
A2 CLAIM: no route of routers/crew.py is gated
   RUN:   grep -n -c "require_crew_scope" src/probos/routers/crew.py; Grep "include_router|dependencies=" in src/probos/api.py
   FOUND: 0; api.py:411 and :413 include the routers without dependencies
   HOLDS: yes
A3 CLAIM: StandingOrders and SkillManagement have no other mount in ui/src outside tests
   RUN:   Grep "StandingOrders\b|SkillManagement\b" in ui, without dist and node_modules
   FOUND: ServiceRecord.tsx:34-35, :580, :689; the rest are the files themselves, tests, the guard and comments of two specs
   HOLDS: yes
A4 CLAIM: no Python test reads a file of section 0
   RUN:   Grep "StandingOrders\.tsx|SkillManagement\.tsx|ServiceRecord\.tsx|components/personnel|import\.meta\.glob|rglob\(.*\.tsx" in tests/**/*.py,
          ui/src test files and ui/e2e
   FOUND: convertedAreas.guard.test.ts and singleEntry.guard.ad1308.test.ts:9 only
   HOLDS: yes
A5 CLAIM: importing bridgeWrites.ts from components/personnel makes no import cycle
   RUN:   read bridgeWrites.ts whole
   FOUND: its one import is ../../utils/crewScopeFetch, and that file has none
   HOLDS: yes
A6 CLAIM: BF-1128 is free
   RUN:   git log --all --format=%s | grep -c -E "BF-11(2[7-9]|[3-9][0-9])|BF-1[2-9][0-9][0-9]"; git log --all --diff-filter=A --name-only for
          prompts/bf-112*, bf-113* and bf-114*; Glob prompts/bf-11[2-9]*.md in D:/ProbOS-worktrees, D:/ProbOS-speech and D:/ProbOS;
          git branch --list -a "*bf-11*"; gh issue list --state all --search "BF-1127 in:title" and "BF-1128 in:title";
          Grep "BF-11[2-9][0-9]" in docs/development/roadmap.md
   FOUND: 0 subjects; prompts up to BF-1127 (and its S2) on refs and in worktrees; a branch for BF-1127; issue #2251 for BF-1127 and none
          for BF-1128; none in the roadmap
   HOLDS: on 2026-12-24. PENDING: run again before the commit
```

## Build notes

Written at M3 on 2026-12-24 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1128-personnel-panels-show-a-failed-read-and-an-unconfirmed-write-20261224` (the code is `265e23645`, three commits over the base `a8c280b20`, main after pull request #2253 (BF-1126) merged; `origin/main` was merged into it after the code: the last paragraph of What was built; the branch is not pushed), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (29 new test instances in 1 new test file, 28 red on the base and 1, G-1, the contract's green guard; 49 mutation rows: C 8, S 19, K 14, V 8); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-24 (wave 6 of the HXI queue, one contract for #2034 F171, the open half of F174 and F299; Opus 5.6; the consult `w19-w6` ran 07:36:07 to 07:50:37Z), written against `refs/review/w6-base` (`2ba823843`) and revised once by the Architect after a contract review (revision r1). The build took two review rounds of the contract and one review of the built candidate: round 0 returned `NOT READY` with six findings (four P2 and two P3; `Size findings: 0`), the delta round `READY` with no finding, and the candidate review `READY`, `Size findings: 0`, no finding.

### What was built

- `fe9c3ff65` BF-1128: the build prompt (Personnel's Standing Orders and Skill records say when a read failed and when the vessel did not confirm a write) (c0; 1,915 lines; revision r1)
- `bea218a8a` BF-1128: tests for the Personnel panels' failed reads and unconfirmed writes (red on the base; M1)
- `265e23645` BF-1128: Personnel's Standing Orders and Skill records say when a read failed and when the vessel did not confirm a write (M2)
- `e666ca6ea` Merge origin/main (`300395760`) into the BF-1128 branch (after the code; nothing under `ui/` changed with it)

The commit messages are `commit-bf1128-c0.msg.txt`, `commit-bf1128-m1.msg.txt`, `commit-bf1128-m2.msg.txt` and `commit-bf1128-merge1.msg.txt`. The candidate review read the staged change; M1 and M2 were committed after its report came in (10:31:36Z and 10:31:37Z by `git log`).

The base `a8c280b20` is the merge of pull request #2253 (BF-1126): its first parent is main `8ec495e93`, its second is `2ba823843` (the head the contract's anchors name, `refs/review/w6-base`), and its `ui/` tree, `29157b12c1c2e47b469ee48cfeb50188f317d204`, equals `2ba823843`'s (`git rev-parse a8c280b20:ui 2ba823843:ui`); the `ui/` tree at `265e23645` and at the merge `e666ca6ea` is `60cbe46ebcdc0ba8e4703f26f70e06a1f46be633`. The Builder worked in a scratch tree at the base (`speech-hxi-f129`, detached) and the orchestrator measured the base runs in another (`speech-hxi-f131`, clean); the five files were copied into the branch tree (`speech-hxi-f130`) after their sha256 equalled the oracle's stage final, and committed. The 12 blob ids of the contract's section 15 equal the blobs at `a8c280b20` and at `2ba823843` (`git rev-parse <commit>:<path>`, compared when these notes were drafted), so the contract needed no re-anchoring; the committed contract (blob `55a2be07e`) equals the saved revision r1 (`prompt-bf1128.md`) by `git hash-object --path=`. The c0 message records BF-1128 as free in every source of the numbering rule, the highest in any other source being the main lane's BF-1127.

The change's own files, `git diff --numstat a8c280b20 265e23645 -- ui` (the tests of M1 are 562 insertions in one file and the production files of M2 are 346 insertions and 173 deletions in four, `git show --numstat`; 908 insertions and 173 deletions in all, `git diff --shortstat`):

```
42	17	ui/src/components/personnel/ServiceRecord.tsx
97	77	ui/src/components/personnel/SkillManagement.tsx
143	79	ui/src/components/personnel/StandingOrders.tsx
562	0	ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx
64	0	ui/src/components/personnel/crewWrites.ts
```

`crewWrites.ts` (CW, new, 64 lines) holds the seven writes by row, outside the panels, for the life of the page. `CrewWrites` extends the Bridge's `NotificationWrites` (`bridgeWrites.ts`, imported and unchanged: blob `d02e3500e` at the base and at `e666ca6ea`), so each write goes through `sendWrite` and carries the page's crew-scope token when the page address has one. `send(write)` builds the request from the write's method, URL and optional JSON body and notes the answer: for an answer that is not OK, or none, `unconfirmedNote(answer, name, "The <what> may still have been <done>.")`; for an OK answer it calls every registered reader (each once per answer), then asks the write's `says(body)` whether the body says that the write was done, and if so calls its `whenDone` and notes nothing, and otherwise notes `The vessel's answer does not say that the <what> was <done>.`. `directiveWrites` (Standing Orders: a write is keyed by its directive id, a new order by `issue/<crew member>`) and `skillWrites` (Skill records: `skill/<crew member>/<skill>`, and `acquire/<crew member>`) live as long as the page, one entry for each row written. `useCrewWrites(writes, read)` renders its component again when an entry changes (`useSyncExternalStore`) and registers `read` as a reader while it is mounted.

`StandingOrders.tsx` (SO-E1 to SO-E15) takes its `tiers` as `OrderTier[] | null` (null while the Service Record shows its own read's status; SO-E3, SO-E6) and reads its directives through the resource model: `readDirectives` aborts the read before it, asks `requestResource` for `/api/crew/<id>/directives` with `isDirectivesPayload` as its validator (members need a string `id` and `status`, a string or number `content` and a `priority` that is absent, null, a string or a number; SO-E3, SO-E5) and sets the state only when it was not aborted. A state whose `identity` is not the selected crew member is never shown (`view` is then a loading state, so another member's list is gone from the first frame). A `ResourceStatus` labelled `Directives` shows Loading, Unavailable or Request failed, with Retry for the last two only (the resource model sets `retryable` for an unavailable or failed read, `resourceState.ts:46`, and not while the read loads, `:36`; SO-E8), no list shows while `directives` is null, and `No active directives.` shows only for a list the vessel sent empty. Retry focuses the `so-directives` section and then reads again; its `tabIndex` is -1 only while a Retry shows or after one was pressed, so the idle markup is the base's (SO-E7). Issue Order, Approve and Revoke go through `directiveWrites.send` (SO-E5; `says`: an `id` string, `approved === true`, `revoked === true`), and the order's `whenDone` empties the box only if it still holds what was sent. Each control of a row has `pending={write.busy}` (SO-E10 to SO-E12), Issue Order has `pending={issuing.busy}` and is natively disabled only when the box is empty and no order runs (SO-E14), and the words show under the row (`so-note-<id>`, `role="status"`; SO-E13) or under the box (`so-issue-error`, the base's test id, now `role="status"`; SO-E15). The Revoke confirmation is keyed by crew member and directive (`confirmRevokeKey`, `confirmKey(id)` = `<crew member>/<id>`), so a broadcast directive, which every member lists, is not armed under the others, and it closes when its own write is answered; the write itself stays keyed by the directive id, the same write wherever the directive is listed.

`SkillManagement.tsx` (SM-E1 to SM-E15) drops its `error` state and the `fetch` calls of its handlers: Acquire, the re-level (Level up and Level down), Suspend and Reinstate go through `skillWrites.send` (SM-E3), keyed `acquire/<crew member>` and `skill/<crew member>/<skill>`, with `says` `body.skill_id === pick`, `body.proficiency === level`, `body.suspended === true` and `body.suspended === false`; `useCrewWrites(skillWrites, refresh)` makes an OK answer read the skills again with the panel's own `refresh` (its two reads are unchanged). The two armed confirmations, Level down and Suspend, are keyed by crew member and skill (`confirmDownKey`, `confirmSuspendKey`, `rowKey`; SM-E2, SM-E3, SM-E6, SM-E10) and each closes when its own write is answered. Every control of a skill row has `pending={write.busy}` (SM-E5, SM-E7 to SM-E9, SM-E11, SM-E12); Level up and Level down keep their native `disabled={level >= 7}` and `disabled={level <= 1}`, so an unavailable control stays unavailable, as at idle; Acquire has `pending={acquiring.busy}` and `disabled={!pick && !acquiring.busy}` (SM-E14), and the pick empties only when the vessel says that the skill was acquired and only if it still holds what was sent. The words show under the row (`skill-note-<id>`; SM-E13) or under the Acquire row (`skill-acquire-error`, the base's test id; SM-E15), both with `role="status"`.

`ServiceRecord.tsx` (SR-E1 to SR-E6) reads the standing orders through the resource model as the directives are read: `OrdersPayload`, the validators `isOrderTier` (a string `tier`, a boolean `present` and a string `text`) and `isOrdersPayload`, a state `ordersState` with an `ordersAttempt` counter, and an effect on `[agentId, ordersAttempt]` that starts a loading state and reads `/api/crew/<id>/standing-orders` with the crew member's abort signal (SR-E1 to SR-E5; a state for another member is never shown). The section `sr-section-orders` has `tabIndex` -1 only while a Retry shows or after one was pressed and holds a `ResourceStatus` labelled `Standing orders` whose Retry focuses the section and reads again; `StandingOrders` gets `tiers={orders.data?.tiers ?? null}` (SR-E6), so `No standing orders.` shows only for a list the vessel sent empty. The old read, which turned an unreadable answer into no tiers, is gone.

Unchanged, as the contract's section 8 lists (repeated under Findings recorded): the seven writes' URLs, methods and bodies and the routes, the reads' lack of the token, the two reads of `SkillManagement`, the two presses of a confirmation, the vision write, the capability rows and the other Personnel views; no log line, setting or stored value changes. With both reads answered, no Retry pressed, no write running and no words, the markup is the base's by the contract (section 2 rule 12) and the candidate review's reading of the sources; G-1 pins the attributes it names and is not a complete DOM comparison, and the browser check measures the markup. A search of `ui/src` (`*.tsx`) at `e666ca6ea` (its `ui/` tree is M2's) for the tags `<ServiceRecord`, `<StandingOrders` and `<SkillManagement` finds, outside the test files, only `CrewPersonnelConsole.tsx:503`, `ServiceRecord.tsx:596` and `ServiceRecord.tsx:714`; `App.tsx:140` always mounts the console, so closing Personnel unmounts nothing (the contract's section 5, which gives `App.tsx:139`). The existing test files that mount `ServiceRecord` without answering `/directives` now render the directives status (the contract names eight, section 5; their queries name another status or button); the only test file in the change is the new one.

What each case proves (the contract's section 4 table; every case asserts its premise first, and every held request starts inside a `try` whose `finally` releases it). TP, `PersonnelPanels.bf1128.test.tsx` (new, 562 lines), mounts the real `StandingOrders`, `SkillManagement` and `ServiceRecord` with `fetch` stubbed (`vessel()` answers `METHOD url` from a list; `hold()` gives an answer by hand; `Frame` checks the first commit under a new crew member, before the effects); the writes live as long as the page, so each case and loop step uses ids of its own.
- **W-1** (6 instances, one for each control): a 404 with a reason, a 500 with none, no answer, a 401 `invalid_token` and an OK `{}`, each with one request sent, show their words under the row (`The vessel did not confirm <Control> (404: No such record).`, `... (500). The <thing> may still have been <done>.`, `<Control> got no answer from the vessel. ...`, `The token in this page's address was refused. Nothing was sent.`, `The vessel's answer does not say that the <thing> was <done>.`), the confirmation closes, and the list is read again only after the OK answer.
- **W-2** (6): while the answer is held every control of the row is `aria-busy="true"` and a press sends nothing more; the one request carries `Authorization: Bearer crew-token`, the base's method and body; after the answer the list is read again and no words show.
- **W-3**: a skill two crew members hold: a Suspend armed under the first is not armed under the second, and the held write's late 503 words show only under the first.
- **W-4**: an Approve that runs while the panel is unmounted is still `aria-busy` when it is mounted again, and its answer reads the list once.
- **W-5**: Issue Order sends one request for a press, stays `aria-busy` and natively enabled when the box is emptied meanwhile, and leaves what was typed meanwhile in the box; with no answer or an OK body with no `id` it keeps the box and shows its words (only under its own crew member); an OK answer with an `id` empties it.
- **W-6**: Acquire: a late 400 shows only under its own crew member; a pick emptied while it runs leaves the button `aria-busy` and natively enabled; the pick empties only for an OK answer that carries the picked `skill_id`.
- **W-7** (3: Revoke, Level down, Suspend): the 503 answer for the first row neither closes a confirmation armed on a second row nor shows words under it.
- **W-8**: a broadcast directive two crew members list: an armed Revoke stays with its crew member, and the running write and its words show under both, because the write is keyed by the directive id.
- **R-1** and **R-3**: a failed standing-orders read (503) and a failed directives read say `Unavailable. Retry the request.`, not "No standing orders." or "No active directives."; Retry (held) moves focus into the section (`tabindex="-1"`), the status reads `Loading.` meanwhile, the read is sent again, and the tiers or the rows show with focus kept.
- **R-2** and **R-5**: a body with no list, a null member or a member the page cannot show (`text` or `content` an object) says `Request failed. Retry the request.`; an empty standing-orders list says "No standing orders." with no status, and a directive with a null `priority` and a numeric `content` shows, with P5.
- **R-4** and **R-8**: another crew member: the previous member's directives (R-4) or standing orders (R-8) are gone from the first frame and the read says `Loading.`; in R-4 a late answer for the previous member changes nothing.
- **R-6**: a confirmed Approve whose new read fails (503) says `Directives: Unavailable. Retry the request.` and shows neither the old row nor "No active directives.".
- **R-7**: two approvals whose follow-up reads answer out of order: the older answer does not replace the newer one (both rows stay ACTIVE).
- **G-1** (the green guard): at idle no `role="status"`, `aria-busy`, `aria-disabled` or `tabindex` is in the orders section (which has no `tabindex` itself) or in a skill row; green on the base, and rows S5 and V4 kill it.

| File | At the base (`a8c280b20`: sha256 of the working-tree CRLF file, its bytes; the committed blob's bytes) | At `265e23645` (the oracle's stage final: sha256 of the working-tree CRLF file, its bytes; the committed blob's id and bytes) |
|---|---|---|
| `crewWrites.ts` (CW, new) | none | `E71993B2C8CC9F9100274AFE41750800379D1B857EB658F58B6C8D298C226612` (3,017 bytes; blob `552c96b68`, 2,953) |
| `StandingOrders.tsx` (SO) | `8F60DC9DBD77730488CDF0AB4BA216B7E39615AC80F6DB20B61D3C14A3F42B84` (10,530 bytes; blob 10,225) | `ACDA8C14589D8F370EC79274B1DE0FBD52A3314BF1D5B7DAA96C560329EEC818` (14,109 bytes; blob `1d7e2abc5`, 13,740) |
| `SkillManagement.tsx` (SM) | `CDEEF25B65E021C6C057A55D1EEDD114DE76E5D9AAFD62863C7B7778DDBCAF72` (15,092 bytes; blob 14,697) | `6314082B5F698D53F3C126BE198A07D5A40A4156EBA5A3DC908A57D285FACBF2` (16,192 bytes; blob `9d5079700`, 15,777) |
| `ServiceRecord.tsx` (SR) | `39402998853DCD520FA1CD4AFCD3AE1D0BDFAB2116CC55714B45D305D88EFDA2` (32,715 bytes; blob 32,011) | `906A343B72729B6160880044822669BCC99D3B28D0F6B66424B543A874FD245F` (33,812 bytes; blob `a2ea93036`, 33,083) |
| `PersonnelPanels.bf1128.test.tsx` (TP, new) | none | `20089DE13295FAAA90AC8CF0472257F4DA509EDEE731A613762FFA395B68F94A` (30,574 bytes; blob `6dacecb33`, 30,012) |

The five files equal the files the orchestrator's script emitted from the contract's blocks (`oracle-w6r1/hashes.json`, `stages.final`; `check_blocks_bf1128.py` over the base files: 36 production blocks and 2 new files, each SEARCH once, and the 49 mutation rows' `old` each once in its emitted file). They equal the oracle's stage final at the commit (`Get-FileHash` over the work tree, clean at `e666ca6ea`; the oracle's own files under `oracle-w6r1/final` hash the same) and the Builder's table of sha256 and git blob ids (`builder-bf1128-reports.md`, turn 2). TP hashes the same at stage `tests` and at stage `final`, and the Builder checked it against stage `tests` before it applied a production block. The base column is the oracle's `base` map (the three existing files as the Builder found them at its Step 0); each hash was also read from the same file in `speech-hxi-f131` (HEAD `a8c280b20`, clean), whose sizes are given. The working-tree files are CRLF and the committed blobs LF (`git ls-files --eol`: `i/lf w/crlf` for each of the five), so each blob is smaller by the file's line count. The scratch tree `speech-hxi-f129`, where the Builder's runs and the campaign ran, holds the same five files over the base (sha256 compared with the branch tree when these notes were drafted).

**The merge of `origin/main`** made so far, after the code: `e666ca6ea` (parents `265e23645` and `300395760`, the merge of pull request #2252, the main lane's slice of #1963). Main moved by 8 files (`git diff --shortstat 265e23645 e666ca6ea`: 1,150 insertions and 9 deletions): two under `src/probos/perception`, one test file, the main lane's build prompt, `DECISIONS.md`, `PROGRESS.md` and the ledger pair, and none under `ui/` (`git diff --name-only 265e23645 e666ca6ea -- ui` prints nothing), so the focused runs, the campaign and the review, all made at the five files, stand for it. The branch had touched none of those 8 files. The commit message is `commit-bf1128-merge1.msg.txt`.

**The second merge of `origin/main`**, made after the type check, both shards and the browser check: `70b790092` (parents `e666ca6ea` and `ecf7a2648`, the merge of pull request #2255, the main lane's slices of #2251; clean; the commit message is `commit-bf1128-merge2.msg.txt`). Main moved by 11 files since `300395760` (`git diff --shortstat 300395760 ecf7a2648`: 1,003 insertions and 40 deletions): `src/probos/cognitive/swe_harness/tools.py`, four existing test files, two build prompts, `DECISIONS.md`, `PROGRESS.md` and the ledger pair, and none under `ui/` (`git diff --name-only 300395760 ecf7a2648 -- ui` prints nothing; `git rev-parse ecf7a2648:ui` is `29157b12c1c2e47b469ee48cfeb50188f317d204`, the base's, and `git rev-parse 70b790092:ui` is `60cbe46ebcdc0ba8e4703f26f70e06a1f46be633`, M2's), so the type check, both shards, the campaign, the review and the browser check, all made at the five files, stand for it. The branch had touched none of those 11 files. These documents were applied on top of it.

### Red first (M1) and the focused set (M2)

The guarded runs (the Builder's through `vitest_beside.ps1`, the orchestrator's two base runs through `measure_base_runs.ps1` over it; one worker, a 1,024 MB tree cap and 290 s; each row is the run's `RESULT` line and `Tests` summary read from the saved logs in `%TEMP%\hxi-capped` and from the runner's `vitest-guarded.csv`, for the base runs also from `w6-prep/base-bf1128-summary.md`; the time in each row's first cell is the run's UTC end time from that CSV; the Builder's Run M1 ran with `--reporter=verbose` and its Runs A and B with `--reporter=default`). Run M1 is TP; Run A is TP and ten existing files, 11 in all, and Run B is five existing files (the contract's section 7). All five runs ran beside the main lane's broad gate `bf1127` (the guard's first line of each reads `gate running True`; the start charge read 76.8% to 79.6%, bound 85%), under the Architect's `vitest-beside` ruling of 2026-12-23; none was stopped (each `RESULT` line reads `killed=no`). The Builder's three ran in windows the orchestrator opened by a file (Departures).

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base (the Builder, `m1-bf1128-red`, 26.9 s, peak 416 MB; TP over the base's production files) (ended 09:49:43Z) | scratch tree `speech-hxi-f129` at `a8c280b20`, production files unmodified | 1 | 28 failed, 1 passed (29); 4 `not wrapped in act` lines (1 `StandingOrders`, 3 `SkillManagement`) |
| Run A on the base (the orchestrator, `runA-base-bf1128`, 30.1 s, peak 501 MB; Run A's 10 existing files) (ended 10:00:48Z) | work tree `speech-hxi-f131` at `a8c280b20`, clean | 10 | 124 passed; stderr empty |
| Run B on the base (`runB-base-bf1128`, 16.5 s, peak 462 MB; Run B's 5 files) (ended 10:01:13Z) | work tree `speech-hxi-f131` at `a8c280b20`, clean | 5 | 35 passed; 7 `not wrapped in act` lines (2 `StandingOrders`, 5 `CrewPersonnelConsole`) |
| Run A (the Builder, `m2-bf1128-runA`, 39.4 s, peak 495 MB; the five files at stage `final`) (ended 10:14:51Z) | scratch tree `speech-hxi-f129`, the five files over the base | 11 | 153 passed (the base's 124 and the 29); stderr empty |
| Run B (the Builder, `m2-bf1128-runB`, 16.8 s, peak 450 MB) (ended 10:15:32Z) | scratch tree `speech-hxi-f129`, the five files over the base | 5 | 35 passed; 5 `not wrapped in act` lines (all `CrewPersonnelConsole`) |

The 28 red cases of Run M1 are exactly W-1 x6, W-2 x6, W-3, W-4, W-5, W-6, W-7 x3, W-8 and R-1 to R-8 (28 `FAIL` lines in the stderr file, counted when these notes were drafted), and its one green case is G-1. The first failure of each is the assertion the contract's section 4 table names, after the premise the table names for it (the Builder's report gives its line in TP; 16 are a `findBy` query that finds no element, which is how the table's "not found" reads, and 12 are assertions): W-1 x6 at the words under the row after one request was sent (TP:139); W-2 x6 at `aria-busy` of every control of the row (TP:165, null where 'true' was expected); W-3 at the first-step button under the second member (TP:191; the confirmation is armed there too); W-4 and W-5 at `aria-busy` (TP:222 and 247); W-6 at `toBeEnabled()` (TP:302; natively disabled with the pick emptied); W-7 x3 at the second row's confirmation after the first row's answer (TP:341); W-8 at the first-step Revoke under the second member (TP:360); R-1, R-2, R-3, R-5 and R-6 at their status texts (TP:384, 407, 422, 477 and 494; R-2 and R-5 fail on their first body, `{}`, which the Builder read from their 1.0 s duration because the error does not name the iteration); R-4 and R-8 at `expect(frames).toEqual([false])` (TP:455 and 537; the first frame under the new member still holds the previous member's data); and R-7 at the final count of ACTIVE rows (TP:520; 1 where 2 were expected). No case failed at its premise. After the five files are in place all 29 instances are green in Run A (153).

Runs A and B print what the base prints. Run A's stderr is empty on both. Run B prints 5 `not wrapped in act` lines against the base's 7: the 5 are `CrewPersonnelConsole` updates, which the base prints too, and the base's 2 `StandingOrders` lines are gone (the Builder places them in the `preselect` file of `CrewPersonnelConsole`); the cause was not traced. A case-sensitive search of the stdout and stderr files of the Builder's Runs A and B, made when these notes were drafted, for `BF-1128`, `crewWrites`, `Cannot update a component`, `Unhandled`, `Warning:`, `Error:` and `FAIL` finds nothing, so no line is new in kind and no wait or `act` was added beyond the contract's blocks. The contract's section 7 left the peak memory unmeasured: Run A's is 501 MB on the base and 495 MB with the build, Run B's 462 MB and 450 MB, under the 1,024 MB cap. Neither merge of `origin/main` changes a file under `ui/`; the type check and the whole UI suite on the first merged tree are below.

### Campaign of record

The orchestrator's runner `run_rows_bf1128.py` (not in the repository; the BF-1128 copy of `run_rows_spec.py`: a row counts as killed only when each case its cell names fails (one failing instance of an id is enough unless the spec gives a count; the record's `failed_names` lists every instance that failed, so a complete count is read there, as below), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of TP per row through the watcher beside the main lane's broad gate (`vitest_beside.ps1`; the guard's first line of each of the 50 runs reads `gate running True`; the gate is `bf1127b`, the rerun of `bf1127`, which ended red on a timing test of the main lane), the file restored and hashed after each run, on the scratch tree `speech-hxi-f129` (the five files equal the committed candidate's, sha256) at `a8c280b20` (10:45:46 to 11:02:36Z on 2026-12-24: the first time is the watcher's first sample, `beside-b1128-base.csv`, and the second the time the record was saved; the guard's end lines read 10:46:09Z for the baseline and 11:02:34Z for V8; record `campaign-bf1128.json`, console `campaign-bf1128.run.log`, spec `rows-spec-bf1128.json`, generated from the contract's killer cells by `make_rows_spec_bf1128.py`, oracle `oracle-w6r1/hashes.json`). 50 runs: the BASE (TP, 29 instances) passed 29 of 29, and each of the 49 rows of section 6 was killed by every case its cell names; 0 restore failures, no run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 50 records, so the wrapper delayed none; every `exit` is 0 for the baseline and 1 for each row; and a case-sensitive search of the 150 `beside-b1128-*` run records for `WARNING`, `TRIPPED`, `REFUSED` and `killed=yes` found nothing), no run timed out, and the highest peak was 450 MB (C2; the lowest, 421 MB, is the baseline).

Five rows name an id that has several instances and fail all of them (C1 and C3 fail the 6 instances of W-1; C2, C6 and C7 the 6 of W-2); the other rows name single cases or single instances (C4 and S4 name two). The runner's own flag `expect_ok` is false for 16 rows (C8, S12 to S15, S17, K3 to K9 and K11 to K13; the console's last line lists them as `runs not as expected`) because Vitest prints the title of an instance of an `it.each` case with quotes (`W-2 'Level up': ...`) and the runner matched `W-2 Level up` against it (`named not failed: W-2 Level up (0 of 1 failed)`); the record's `failed_names` holds each named instance in all 16, and the verdict here is read with the quotes ignored, as `campaign_table_bf1128.py` does: each of the 62 case ids that the 49 cells name is among the failed cases of its row (checked when these notes were drafted by a loop over the record and the spec). Other cases fail beside the named ones where the mutant takes away something they read too: C1 (no words for an answer that is not OK) fails 13 cases; C2 and C6 (no reader called; no reader registered) fail 15 each, W-1 x6, W-2 x6, W-4, R-6 and R-7; C7 (no subscription) fails 13; K12 (no `useCrewWrites` in `SkillManagement`) fails 11; S4 (a list that is not there read as an empty one) fails R-3, R-4, R-5 and R-6; and S18 (one `issue` key for every crew member) fails G-1 as well as W-5. Rows S3 and V1 (the member checks removed) also print one unhandled error each, which the runner records and does not count against the row: `TypeError: Cannot read properties of null (reading 'status')` for S3 and `(reading 'tier')` for V1, raised by the page for the null member that the weakened check lets through (read in the saved stderr logs).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: TP (the new test file)) | none | 29 passed (29) | none |
| C1 | `crewWrites.ts` | W-1 | 13 failed, 16 passed (29) | **W-1 Approve**, **W-1 Level down**, **W-1 Level up**, **W-1 Reinstate**, **W-1 Revoke**, **W-1 Suspend**, W-3, W-5, W-6, W-7 Level down, W-7 Revoke, W-7 Suspend, W-8 |
| C2 | `crewWrites.ts` | W-2 | 15 failed, 14 passed (29) | R-6, R-7, W-1 Approve, W-1 Level down, W-1 Level up, W-1 Reinstate, W-1 Revoke, W-1 Suspend, **W-2 Approve**, **W-2 Level down**, **W-2 Level up**, **W-2 Reinstate**, **W-2 Revoke**, **W-2 Suspend**, W-4 |
| C3 | `crewWrites.ts` | W-1 | 8 failed, 21 passed (29) | **W-1 Approve**, **W-1 Level down**, **W-1 Level up**, **W-1 Reinstate**, **W-1 Revoke**, **W-1 Suspend**, W-5, W-6 |
| C4 | `crewWrites.ts` | W-5, W-6 | 2 failed, 27 passed (29) | **W-5**, **W-6** |
| C5 | `crewWrites.ts` | W-4 | 5 failed, 24 passed (29) | W-1 Approve, W-1 Revoke, W-2 Approve, W-2 Revoke, **W-4** |
| C6 | `crewWrites.ts` | W-2 | 15 failed, 14 passed (29) | R-6, R-7, W-1 Approve, W-1 Level down, W-1 Level up, W-1 Reinstate, W-1 Revoke, W-1 Suspend, **W-2 Approve**, **W-2 Level down**, **W-2 Level up**, **W-2 Reinstate**, **W-2 Revoke**, **W-2 Suspend**, W-4 |
| C7 | `crewWrites.ts` | W-2 | 13 failed, 16 passed (29) | W-1 Approve, W-1 Level up, W-1 Reinstate, **W-2 Approve**, **W-2 Level down**, **W-2 Level up**, **W-2 Reinstate**, **W-2 Revoke**, **W-2 Suspend**, W-5, W-7 Level down, W-7 Revoke, W-7 Suspend |
| C8 | `crewWrites.ts` | W-2 (Level up, Level down, Reinstate) | 3 failed, 26 passed (29) | **W-2 Level down**, **W-2 Level up**, **W-2 Reinstate** |
| S1 | `StandingOrders.tsx` | R-7 | 1 failed, 28 passed (29) | **R-7** |
| S2 | `StandingOrders.tsx` | R-4 | 1 failed, 28 passed (29) | **R-4** |
| S3 | `StandingOrders.tsx` | R-5 | 1 failed, 28 passed (29) | **R-5** |
| S4 | `StandingOrders.tsx` | R-3, R-6 | 4 failed, 25 passed (29) | **R-3**, R-4, R-5, **R-6** |
| S5 | `StandingOrders.tsx` | G-1 | 1 failed, 28 passed (29) | **G-1** |
| S6 | `StandingOrders.tsx` | R-3 | 1 failed, 28 passed (29) | **R-3** |
| S7 | `StandingOrders.tsx` | R-3 | 1 failed, 28 passed (29) | **R-3** |
| S8 | `StandingOrders.tsx` | R-3 | 1 failed, 28 passed (29) | **R-3** |
| S9 | `StandingOrders.tsx` | R-3 | 1 failed, 28 passed (29) | **R-3** |
| S10 | `StandingOrders.tsx` | W-5 | 1 failed, 28 passed (29) | **W-5** |
| S11 | `StandingOrders.tsx` | W-5 | 1 failed, 28 passed (29) | **W-5** |
| S12 | `StandingOrders.tsx` | W-7 (Revoke) | 1 failed, 28 passed (29) | **W-7 Revoke** |
| S13 | `StandingOrders.tsx` | W-1 (Revoke) | 2 failed, 27 passed (29) | **W-1 Revoke**, W-8 |
| S14 | `StandingOrders.tsx` | W-1 (Approve) | 1 failed, 28 passed (29) | **W-1 Approve** |
| S15 | `StandingOrders.tsx` | W-1 (Revoke) | 1 failed, 28 passed (29) | **W-1 Revoke** |
| S16 | `StandingOrders.tsx` | W-5 | 1 failed, 28 passed (29) | **W-5** |
| S17 | `StandingOrders.tsx` | W-2 (Approve, Revoke) | 4 failed, 25 passed (29) | **W-2 Approve**, **W-2 Revoke**, W-4, W-8 |
| S18 | `StandingOrders.tsx` | W-5 | 2 failed, 27 passed (29) | G-1, **W-5** |
| S19 | `StandingOrders.tsx` | W-8 | 1 failed, 28 passed (29) | **W-8** |
| K1 | `SkillManagement.tsx` | W-3 | 1 failed, 28 passed (29) | **W-3** |
| K2 | `SkillManagement.tsx` | W-6 | 1 failed, 28 passed (29) | **W-6** |
| K3 | `SkillManagement.tsx` | W-7 (Level down) | 1 failed, 28 passed (29) | **W-7 Level down** |
| K4 | `SkillManagement.tsx` | W-1 (Level down) | 1 failed, 28 passed (29) | **W-1 Level down** |
| K5 | `SkillManagement.tsx` | W-7 (Suspend) | 1 failed, 28 passed (29) | **W-7 Suspend** |
| K6 | `SkillManagement.tsx` | W-1 (Suspend) | 1 failed, 28 passed (29) | **W-1 Suspend** |
| K7 | `SkillManagement.tsx` | W-1 (Level up, Level down) | 2 failed, 27 passed (29) | **W-1 Level down**, **W-1 Level up** |
| K8 | `SkillManagement.tsx` | W-1 (Suspend) | 1 failed, 28 passed (29) | **W-1 Suspend** |
| K9 | `SkillManagement.tsx` | W-1 (Reinstate) | 1 failed, 28 passed (29) | **W-1 Reinstate** |
| K10 | `SkillManagement.tsx` | W-6 | 1 failed, 28 passed (29) | **W-6** |
| K11 | `SkillManagement.tsx` | W-2 (the four skill controls) | 4 failed, 25 passed (29) | **W-2 Level down**, **W-2 Level up**, **W-2 Reinstate**, **W-2 Suspend** |
| K12 | `SkillManagement.tsx` | W-2 (the four skill controls) | 11 failed, 18 passed (29) | W-1 Level down, W-1 Level up, W-1 Reinstate, W-1 Suspend, **W-2 Level down**, **W-2 Level up**, **W-2 Reinstate**, **W-2 Suspend**, W-6, W-7 Level down, W-7 Suspend |
| K13 | `SkillManagement.tsx` | W-1 (Level up, Level down) | 2 failed, 27 passed (29) | **W-1 Level down**, **W-1 Level up** |
| K14 | `SkillManagement.tsx` | W-6 | 1 failed, 28 passed (29) | **W-6** |
| V1 | `ServiceRecord.tsx` | R-2 | 1 failed, 28 passed (29) | **R-2** |
| V2 | `ServiceRecord.tsx` | R-8 | 1 failed, 28 passed (29) | **R-8** |
| V3 | `ServiceRecord.tsx` | R-1 | 3 failed, 26 passed (29) | **R-1**, R-2, R-8 |
| V4 | `ServiceRecord.tsx` | G-1 | 1 failed, 28 passed (29) | **G-1** |
| V5 | `ServiceRecord.tsx` | R-1 | 1 failed, 28 passed (29) | **R-1** |
| V6 | `ServiceRecord.tsx` | R-1 | 1 failed, 28 passed (29) | **R-1** |
| V7 | `ServiceRecord.tsx` | R-2 | 1 failed, 28 passed (29) | **R-2** |
| V8 | `ServiceRecord.tsx` | R-1 | 1 failed, 28 passed (29) | **R-1** |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the branch after its first merge of `origin/main` (`e666ca6ea`; the second merge, `70b790092`, changes no file under `ui/`, as What was built records, so both results stand for the final tree): `npx tsc -b`: exit 0 on `e666ca6ea` (the tree was clean afterwards) through `tsc_guarded.ps1` (milestone `w6-merged`; a 2,048 MB cap and 300 s) in 24.5 s, peak 1,422 MB, the start charge 77.6%, in the window announced on #2173 in `8030707156` and ended in `8030725826` (11:04Z), beside the main lane's broad gate `bf1127b` under the Architect's ruling of 2026-12-18 on #2173 (`tsc-w6-merged-20261224-040408.out.txt` and its `.err.txt` are empty, and `tsc-guarded.csv` holds the row). The whole UI suite: both shards passed, one worker each, through `suite_beside.ps1` and the runner `run_suite_bf1089.ps1` (`npx vitest run --maxWorkers=1 --cache=false --shard=n/2`, a 2,560 MB tree cap and 900 s; the runner also compares the live archive file before and after), on the merged tree `e666ca6ea` (clean): shard 1 of 2 290 files and 3,668 tests passed in 771 s (vitest's own 764.5 s; 11:09:04 to 11:22:01Z on 2026-12-24; peak private bytes of the process tree 1,556 MB by the watcher and 1,391 MB by the runner's own measure; log `w6-suite-s1-20261224-040907.out.txt`) and shard 2 of 2 289 files and 3,404 tests passed with 1 skipped in 632 s (vitest's 623.7 s; 11:39:13 to 11:49:50Z; peak 1,647 MB by the watcher and 1,470 MB by the runner; log `w6-suite-s2-20261224-043917.out.txt`); together they are all 579 test files under `ui/src` and 7,072 tests passed with 1 skipped, against the 578 files and the 7,043 tests passed with 1 skipped of BF-1126's merge (the same two shards: the one new file and its 29 instances are the difference). Both ran beside the main lane's broad gate `bf1127b` (shard 2 until the gate's end at 11:48:54Z, 56 s before its own), under the main lane's yes on #2173 (`8030813804`); the gate's guard log held no warning during either run, and the live archive was unchanged each time (`LIVE UNCHANGED: True`). The records are `beside-w6-suite-s1.out.txt` and `beside-w6-suite-s2.out.txt` with their `.csv` samples. The emitted files over the base type-checked at exit 0 before any build: `npx tsc -b` through `tsc_guarded.ps1` (milestone `w6-final`; the contract's five emitted files laid over the base in the scratch tree `speech-hxi-f132`; a 2,048 MB cap and 300 s) exited 0 in 24.3 s (peak 1,396 MB; the step's window opened at 09:52:35Z, the log is stamped 09:52:43Z and the guard's line reads 09:53:08Z; the start charge read 76.4%), beside the main lane's broad gate `bf1127` under the Architect's ruling of 2026-12-18 on #2173 (`tsc-w6-final-20261224-025243.out.txt` and its `.err.txt` are empty, and `tsc-guarded.csv` holds the row). CI's `ui-tests` job (`.github/workflows/ci.yml:232`) runs `npm run test` (`vitest run`) and then `npm run build` (`tsc -b && vite build`) in `ui/` on the pull request.
- **A real browser.** The orchestrator's Chromium check of the contract's section 12, "Without the Captain", covers: the idle `outerHTML` and boxes of the Service Record on the clean base and on the candidate at 390 px and 1440 px (four standing-order tiers, one active and one pending directive, two skills, also with a Revoke and a Suspend armed); each of the six row controls answered 404 with a reason, 500 without one and not at all; the longest words at 390 px (Suspend answered 404 with a long agent id and skill id); an Approve started from the keyboard and held (focus kept, the wait cursor, Enter sends nothing more); an Approve held while Tool Certs and then Roster are shown; an armed Suspend and an armed Revoke not armed under another crew member; both failed reads with each Retry pressed from the keyboard (focus in its section, Escape still closing Personnel); and the four Playwright specs `ad1312s1a-crew`, `ad1312s1b-records`, `ad1312s4-administration` and `bf1064-pending-focus` on the candidate (step 8). The probe is `bf1128-probe.spec.ts`, a Playwright spec of the lab tree that is not in the repository, run with `playwright.bf1128probe.config.ts` and `vite.bf1128probe.config.ts` (two projects, `w390` and `w1440`) against Vite dev servers on the base and on the candidate, every request answered inside the browser. Chromium 148.0.7778.96 through Playwright 1.60.0 in the lab tree (`speech-hxi-lab1312s3`, made equal to the base's `ui/` (the clean work tree `speech-hxi-f131` at `a8c280b20`) and then to the branch's (`speech-hxi-f130` at `e666ca6ea`) by `sync_lab_s4.ps1`, which compares `src` and `e2e` by SHA1 after each mirror; the probe spec is copied in after it), one Vite dev server at a time, in the window S7 announced on #2173 (`8031905362`; 11:50 to 11:57Z), the highest peak of a run's tree 2,344 MB (limit 3,800), no run stopped. The runs, by the start lines of `playwright_beside.ps1` (which runs `npx playwright test -c <config>` in the lab tree; the probe runs have `PROBE_LABEL` and `PROBE_OUT` set by `w6-prep/chromium-run.ps1`) and the samples in `pw-<label>.csv`: the base probe at 11:50:20Z (`pw-bf1128-base.out.txt`; peak 2,318 MB); a first candidate probe at 11:50:59Z (exit 1: 12 of its 14 tests passed and the two tests of the six row controls failed in the probe's own measurement, see the end of this bullet; the run's output file was overwritten by the second run, so these counts are from the console); the second candidate probe at 11:53:30Z (`pw-bf1128-cand.out.txt`; peak 2,032 MB); and the four existing specs one after the other, `ad1312s1a` at 11:54:55Z (`pw-bf1128-spec-ad1312s1a.out.txt`; peak 1,915 MB), `ad1312s1b` at 11:55:24Z (2,222 MB), `ad1312s4` at 11:55:53Z (2,344 MB) and `bf1064` at 11:56:33Z (2,183 MB), each with its own `pw-bf1128-spec-<name>.out.txt`. **Idle** (the probe's first test, which runs on both trees): the `outerHTML` of the Service Record pane, generated ids normalised, is equal on the base and on the candidate at 390 px (23,091 characters) and at 1440 px (23,091), and equal again with one Revoke and one Suspend armed (23,115 characters each), with equal boxes for the nine named elements and equal scroll widths (390 px: pane 388 of 388, document 390 of 390; 1440 px: pane 618 of 618, document 1440 of 1440); `compare_probe_w6.py` over `chromium-w6/` printed `RESULT: EQUAL everywhere` and exited 0 (`chromium-w6.compare.out.txt`), and over an altered copy of the records (`w6-prep/cmp-selftest/`: one character of the candidate's idle HTML and one box height of its armed capture) it printed `RESULT: 2 difference(s) or missing file(s)` and exited 1 (`w6-prep/cmp-selftest.out.txt`); both files were saved at 12:21Z by running the two commands again over the same records, because the first runs, made on the terminal right after the candidate probe, were not kept. **The six row controls**, each answered 404 with a reason, 500 without one and not at all (18 combinations at each width): the words show under their row and are the same at both widths (for instance `The vessel did not confirm Approve (404: No such record).`, `The vessel did not confirm Level up (500). The skill may still have been set to ADVISE.` and `Suspend got no answer from the vessel. The skill may still have been suspended.`), the row's first content keeps its offset inside the row, and the words sit inside their row; the candidate passes all 14 probe tests (two projects of seven, 41.8 s), and the base passes the idle test, the other tests skipping there by design. **The longest words** (Suspend answered 404 with an agent id and a skill id of 52 characters each): at 390 px the note is 334 px wide and 48 px high in a pane 388 px wide, and neither the pane nor the document scrolls sideways more than at idle (388 and 390 before and after); at 1440 px the note is 548 px by 24 px in a pane 618 px wide. **Pending:** an Approve started from the keyboard and held keeps focus on its button, which has `aria-busy` and the wait cursor, and Enter and Space send nothing more (one request in all). **Tab away:** a held Approve is still pending after Tool Certs and then Roster were shown, its 503 shows `The vessel did not confirm Approve (503: Directive store unavailable).`, and an answer that lands while Tool Certs shows is there on return. **Another crew member:** an armed Suspend and an armed Revoke are not armed under the other member. **Reads:** both failed reads (503) show `Standing orders: Unavailable. Retry the request.` and `Directives: Unavailable. Retry the request.`, never "No standing orders." or "No active directives."; each Retry pressed from the keyboard leaves focus inside its section, and Escape closes Personnel. **The four existing specs** on the candidate in the same lab tree: `ad1312s1a-crew` 8 passed, `ad1312s1b-records` 8, `ad1312s4-administration` 9 and `bf1064-pending-focus` 7 (its config pair is copied from the branch's `ui/` into the lab); none failed, so there was nothing to compare with the base. The probe's first run on the candidate failed in its own measurement (a position in the viewport, which moves when a focus scrolls the page); it was changed to measure the offset inside the row and run again, and the second run is the one recorded (`pw-bf1128-cand.out.txt`; the first run's output was overwritten). A routed stub cannot show a real vessel's answer, and the Captain's optional live check was not run.
- **Reach.** The validation is in jsdom (the focused runs) and, for the browser check above, in Chromium with every request answered inside the browser (stubs), which cannot show a real vessel's own answer; live reach was not measured, and the contract's optional live check, which is the Captain's (a Level up pressed with the vessel stopped and the page left open, another crew member selected, and both Retry buttons pressed after the vessel is started again; its steps 2 to 4 need a stop that is planned anyway; section 12), was not run.

### Review

Each review is a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder, `claude-sonnet-5.5`, and from the Architect, `claude-opus-5-6`), read-only, by reading and searches: two of the contract (the whole contract, then the delta of its repair) and one of the built candidate.

- **The design and draft** (the Architect, one read-only consult, call `w19-w6`: 07:36:07 to 07:50:37Z on 2026-12-24; request `architect-wave19-w6.req.md`, answer `architect-wave19-w6.out.txt`; the answer's header lists `claude-opus-5-6` and an exit code of 4, because three of its read commands were denied (two `git grep` commands and an `ls`), and the answer stands): one contract in two milestones, because the reads and the writes meet in `StandingOrders.tsx`. F171, the open half of F174 and the five sites of F299 still held at `2ba823843`. It found more defects in the same lines (no crew check on the directives read; skill confirmations keyed by skill id only; the errors of Issue Order and Acquire showing under whoever was selected when they arrived) and that a route can fail after its effect (`DirectiveStore.add` commits before `clear_cache()` and the reply, and the skill routes save before they build the answer), so the words for an ordinary error say "did not confirm" and not "refused" (the one refusal the page knows, a refused crew-scope token, keeps `crewScopeFetch`'s words: "The token in this page's address was refused. Nothing was sent."); `crew.py` holds no `require_crew_scope`, so this wave sends the token and the route gate is a row for the main lane. The rejected alternatives are in the contract's section 2.
- **The repair and the checks of the draft** (the orchestrator, by command; they are not a review): the first of the draft's two revisions is the one repair under Departures, saved as `prompt-bf1128.r0.md` (91,189 bytes, 1,857 lines); the 12 blob ids of section 15 equal the base's; each of the 38 blocks (36 SEARCH/REPLACE and the two new files) applies once and each of the 49 mutation rows' `old` occurs once (`check_blocks_bf1128.py`, as the c0 message records); the emitted files type-check over the base (exit 0, above); and the base runs (Red first).
- **Round 0** (the whole contract r0; brief `review-bf1128-contract-brief.md` of 11,671 bytes saved at 08:33:26Z, report `review-bf1128-contract-report.md` saved at 09:06:18Z; 1,835 s and 131 tool calls by the report): `NOT READY`, six findings, `Size findings: 0`. 1 (P2, ordinary reach; rule 1, SO-E5, R-7, section 8): the post-write read keeps the last list on screen without a status, which the governing rule 1 contradicted, so "No active directives." shows during the read after a confirmed Issue Order against an empty list. 2 (P2, ordinary; rule 7, SO-E5): the Revoke confirmation was keyed by directive id alone, so it stayed armed under another crew member that lists the same directive (a directive for `*` is listed under every member), where the contract had keyed only the skills. 3 (P2, ordinary; SM-E5, SM-E8, rule 4): the two boundary skill controls keep their native `disabled` beside `pending`, so a busy row can hold a control that is not focusable. 4 (P2, injected-only; SR-E2, rule 2): a tier named `constructor` passes the validator and throws while the page renders, a hazard of the base's plain-object label lookup. 5 (P3; rule 12): the idle-markup claim ignored the `tabindex` a Retry leaves. 6 (P3; W-5): `aria-busy` was asserted before the request, so its red could come from a press that sent nothing. The reviewer asked for the repair of 1, 2, 3, 5 and 6 and for 4 to be filed; six of its eleven properties held.
- **The Architect's revision** (a second read-only consult, `w19-w6-rev1`, 09:07:43 to 09:11:07Z on `claude-opus-5-6`, exit 0; request `architect-wave19-w6-rev1.req.md`, answer `architect-wave19-w6-rev1.out.txt`; the design held; none of it needed the Captain). 1: text only; section 8 governs, the last list stays on screen during the read after a write, because a loading state there would remove the pressed row and the focus in it after every OK answer (worse than the base), and a failed read replaces the list (R-6); rules 1 and 6 and property 1 were qualified. 2: repaired; the confirmation is keyed by crew member and directive and the write stays keyed by the directive id, with the new case W-8 and the new row S19 (S12's `old` changed with its line, and S13's anchor followed it). 3: text only; a control that was natively disabled before the write has no focus to lose, and `&& !write.busy` would make it focusable only while some other write runs; the related focus fall when a confirmed level change reaches 7 or 1 went to section 9 row 7. 4: recorded as row 8 (the vessel sends four fixed names, `standing_orders.py:187-192`, so only an injected body reaches it and the base throws the same way; a safe lookup would need a new block), with rule 2 qualified. 5: text only ("no Retry pressed"; rule 12 now says "succeeded", because a 503 is an answer). 6: repaired; the request and its body are asserted before `aria-busy` in W-5, and W-2, W-4 and R-6, which had the same weakness in a milder form, got a one-line premise assertion. The 42 exact-text patches were applied mechanically (`apply_patches.py`, each OLD text once), giving revision r1, the draft's second revision: 1,915 lines in place of 1,857 (88 insertions and 30 deletions by `git diff --no-index --numstat`; `prompt-bf1128.r0-r1.diff.txt`, 292 lines), 29 instances (28 red, 1 green) in place of 28 and 49 rows in place of 48.
- **Round 1, the delta** (r1 against r0; brief `review-bf1128-contract-r1-brief.md` of 9,091 bytes saved at 09:16:54Z, report `review-bf1128-contract-r1-report.md` saved at 09:29:10Z; 692 s and 102 tool calls): `READY`, `Size findings: 0`, no finding. The six findings are resolved as decided (no statement still says the opposite of rules 1 and 6; the confirmation key is used consistently and `revoke` captures it before its `await`; the boundary disables stay native; the tier-name hazard is recorded, not claimed fixed; "no Retry pressed" is in rule 12, G-1 and property 11; the premise assertions come first in W-2, W-4, W-5 and R-6, on the base and on the final chain), W-8 and the mutation rows hold (S19 killed by W-8, S12 by W-7 (Revoke), S13 by W-1 (Revoke)), the counts agree everywhere (36 blocks, 2 new files, 49 rows, 29 instances), and the consumers of the delta hold (the existing test files, the two raw-source guards, `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts`, which imports the three changed components as raw text, and `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`, which reads every source (the contract's section 5), and the four Playwright specs). It ran nothing.
- **The built candidate** (the staged change in `speech-hxi-f130` at c0 `fe9c3ff65`, the five files; brief `review-bf1128-candidate-brief.md` of 8,413 bytes saved at 10:17:24Z, report `review-bf1128-candidate-report.md` saved at 10:31:26Z; 808 s and 125 tool calls by the report): `READY`, `Size findings: 0`, no finding (its report: "Must fix before commit: none found. New findings to file and schedule: none."). The brief gave the contract's section 10 as fifteen properties with the seams named and said what the orchestrator had measured; the report holds all fifteen, by reading and searches, among them: the seven write contracts (URL, method and JSON body equal to the base's, compared with `git show a8c280b20:<path>`; each handler dispatches once through `CrewWrites.send`, `NotificationWrites.run`, `sendWrite` and `crewScopeFetch`, which merges the bearer token without replacing the JSON headers); the wording (recognized vessel reasons omit the uncertainty sentence, missing answers and reasonless errors keep it, all seven assembled phrases are grammatical); the pending controls (every action-button branch gets its row's `busy`; the level-limit disables stay native); the reread policy (a non-OK answer returns before the readers are told; each OK answer calls each registered reader once); the idle markup (equal by source comparison; G-1 is a bounded attribute guard, not a complete DOM comparison); the 29 cases (premises first, held requests released in `finally`; 28 discriminate the reverted change and G-1 stays green); the existing consumers (the 15 files of Runs A and B, the two raw-source guards and the four Playwright specs stay compatible); and the scope (`git diff --cached --name-only` lists exactly the five permitted files). It ran no test, build, script, server, live request or rendering probe, and did not verify browser focus, geometry, complete DOM equality, runtime costs, or the orchestrator's hashes, type check and recorded runs.

### Departures

None from the contract's blocks. The five files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, three turns, about 120 tool calls, 09:31Z to 10:17Z; the brief `builder-bf1128-m1m2-brief.md` of 18,633 bytes, and every report began `BRIEF READ: 18633`) applied the blocks and returned no finding against the contract or the tree, no departure and no comment of its own (the `BF-1128` lines in the five files come from the contract's blocks). Its reported details: it created TP with one `create` call (its sha256 equals stage `tests`) and applied the 36 production blocks as one `edit` each (SO-E5's REPLACE starts with an empty line and was applied as one); in its first turn the window file `w6-host-window.txt` printed `False` three times, so it ran nothing and ended the turn after the file work, and its Run M1 and its Runs A and B ran in the orchestrator's windows S1 (09:49:14 to 09:49:43Z) and S3 (10:14:06 to 10:15:34Z); it compared its Run M1 with the contract's table alone, because the saved base summary did not exist when it ran. No command of its failed with `Access is denied`, it ran nothing that starts Python and it edited no file other than its five allowed paths.

Two departures of the process, not of the contract's blocks. First, the orchestrator's one repair of the draft before any build: row S1's `old` cell read `(the whole line)` in the Architect's answer (`architect-wave19-w6.out.txt:1709`), and the text `reading.current?.abort();` also stands inside the cleanup line of the effect (`return () => reading.current?.abort();`), so the rule that each `old` occurs once in its file failed; the saved r0 reads `(4 leading spaces)` (`prompt-bf1128.r0.md:1596`), and the c0 message records the repair. Second, the Builder's runs beside the other lane's gate went through `vitest_beside.ps1` (the orchestrator's instruction when it opened the window); the brief it was given named `vitest_guarded.ps1`.

### Findings recorded

- **Nothing from the candidate review is left to file:** it returned no finding. Round 0's finding 4 is row 8 below, and its other five findings were repaired or decided in the contract (Review); the delta round returned none.
- **The contract's section 9 rows, to file on #2034 after a duplicate search** (all found by reading; reach not measured): 1. `GET /api/crew/{id}/directives` and `GET /api/crew/{id}/skills` answer 200 with an empty list when their store is missing (`src/probos/routers/crew.py:691-693` and `:848-850`); after a failed `DirectiveStore` start (`src/probos/startup/structural_services.py:149-157`, which logs the failure and goes on) the HXI says "No active directives." and cannot know better. It needs a vessel answer: for the main lane. 2. The write routes of `crew.py` declare no `require_crew_scope` (a search of the file at `e666ca6ea`, made when these notes were drafted, finds 0 matches), the class of F266, F277 and F301. The HXI step is done here for the six routes that the seven writes use (a re-level and a Reinstate share `PATCH /api/crew/{id}/skills/{skill_id}`), so the main lane can gate those. Six other Personnel writes still send no token: `RolePicker.tsx:124`, `SkillLibrary.tsx:176` and `:202`, `ToolCertifications.tsx:268` and `:318`, and the vision write in `ServiceRecord.tsx` (`:423` at the base, `:439` at `265e23645`); so does `ui/src/components/profile/CapabilityPanel.tsx:113`. These are for a later HXI wave, before their routes are gated. 3. Failed reads that still read as empty: the Skill Library's definitions (`SkillLibrary.tsx:96-109`), the Role picker's roles and roster (`RolePicker.tsx:109-121`), and Tool Certifications' catalog and roster (`ToolCertifications.tsx:139-165`; its certifications are row X8). For a later HXI wave. 4. The confirm step of Revoke, Level down and Suspend reuses the button of the first step in place, so a double-click can arm and confirm in one gesture. To be verified in a browser. 5. An order typed for one crew member stays in the box when another is selected, and Issue Order then sends it to that one. The same holds for the skill pick. 6. The Service Record's Developmental skills count and average are read when the record opens, and do not change after an Acquire or a re-level. 7. When a confirmed Approve or Revoke removes its own button, focus falls to the page. The same happens when the new read puts a skill at level 7 or 1 and so disables the pressed Level up or Level down. Related to F218, which covers Retry only. 8. A standing-orders tier named like a property of every object (`constructor`) throws while the page renders (`StandingOrders.tsx:156` at the base, a plain-object label lookup). Reach: an injected body only; the vessel sends four fixed names (`src/probos/cognitive/standing_orders.py:187-192`). This is round 0's finding 4.
- **Settled here, to tick on #2034:** F171, F174 and F299.
- **The number.** BF-1128 was claimed on #2173 in the merged note of 08:06Z on 2026-12-24 (comment `8025999366`; the text is in `note-merged-w4.md`) after an enumeration at 07:56Z, which showed BF-1127 (the main lane's, issue #2251) as the highest in the issue titles, the prompt files and the branch names. The Architect's enumeration in its consult (the subjects of `git log --all`, the prompts added on any ref, the issue titles in all states, the prompts in the work trees, `git branch --list -a "*bf-11*"` and the roadmap) agrees, and the c0 message records BF-1128 as free in every source of the numbering rule when it was committed (the contract's absence A6 had been left to be run again before the commit).
- **Stated limits** (the contract's sections 2, 8, 12 and 14): the seven writes keep their URLs, methods and bodies, and no route is gated by this change; a write has no time limit here, so a write that is never answered keeps its row pending until the page is reloaded; a confirmation still takes two presses and closes when its write is answered, whatever the answer; between an OK answer and the end of the new read the row shows its old state with its controls ready (as the base does for Approve and Level up), and "No active directives." stays after a confirmed Issue Order until the new read ends (as the base does); the two reads of `SkillManagement`, started by two writes there, can still land out of order (as on the base); the reads still carry no crew-scope token; the order's text and the skill pick are still shared by all crew members (row 5); a tier named `constructor` still throws (row 8, which qualifies section 2 rule 2); Level up at level 7 and Level down at level 1 stay natively disabled while their row's write runs, as at idle, and a control that a confirmed level change disables takes the focus with it (row 7); the Captain's live check can show only the "Unavailable" and "got no answer" texts, at a stop that is planned anyway (a refusal with a reason, a refused token and a pending row cannot be produced on demand, because a healthy vessel answers at once and accepts; how the rest of the page behaves while the vessel is stopped is not known); and external prior art was not searched, because this is a bug repair on patterns the repository already has (section 14).
