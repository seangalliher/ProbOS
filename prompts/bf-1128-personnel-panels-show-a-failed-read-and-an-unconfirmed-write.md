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
