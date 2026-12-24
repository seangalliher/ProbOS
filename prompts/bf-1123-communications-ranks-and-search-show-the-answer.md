# BF-1123 -- The two minimum-rank settings and the message search of the Bridge's Communications station show what the vessel answered, one request at a time, and send the page's crew-scope token (#2034 F39, F43)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready for review. Written against `refs/review/w5-docs` `714dd6b347fa6b7916c42de411a3380f8effa557` and BF-1121's stage `final`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** BF-1121 (`unconfirmedNote` in `bridgeWrites.ts`) and BF-1120 (`useStore.ts`), both merged first.
**Estimated tests:** §4. 27 new test instances (27 red, 0 green) in 1 new test file. No existing test file changes.
**Save as:** `prompts/bf-1123-communications-ranks-and-search-show-the-answer.md`

## 0. Scope

**In scope (UI only):** the station's two minimum-rank selects, the read of those settings, and Message History Search.

Files:
- production:
  - `ui/src/store/communicationsSettings.ts` (new)
  - `ui/src/store/useStore.ts`
  - `ui/src/components/bridge/BridgeCommunications.tsx`
- tests:
  - `ui/src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx` (new)

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `bridgeWrites.ts` and `utils/crewScopeFetch.ts` (imported only), and the shared controls in `components/ui/`;
- the station's DM channel list and its read (§9);
- every other test file, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `714dd6b34`)

1. **A rank change that fails says nothing.** `useStore.ts:2940-2952` sets the settings when the answer is OK, and drops every other answer and every rejection. The select (`BridgeCommunications.tsx:62-63`, `:80-81`) shows the store's rank, so it goes back at once and stays there.
2. **The last answer to arrive wins.** Two changes can run together. Each answer sets both settings, so an older answer can undo a newer change on screen. A settings read answered after a change does the same.
3. **A failed settings read says nothing** (`useStore.ts:2931-2939`). The selects then show the store's default, `Ensign (all crew)`, as if the vessel had said so.
4. **F43.** Enter (`BridgeCommunications.tsx:101`) starts a second search while one runs. The answer that arrives last shows, whichever query it was for.
5. **A failed search looks like one that found nothing.** A failure keeps the earlier results (`:32-36`), and an empty answer shows nothing (`:121`).
6. **The routes.** `GET` and `PATCH /api/system/communications/settings` (`src/probos/routers/system.py:465-488`) and `GET /api/wardroom/dms/archive` (`src/probos/routers/wardroom.py:218-241`) have no crew-scope check, and these sites send no token.
7. **What the `PATCH` can answer.** The HXI sends one setting. The route raises its 400 before it assigns the value, and afterwards only reads the two settings back. No step that fails after the assignment was found by reading. An answer can still be lost after the change was made.

## 2. Solution (where another section restates a rule, this section governs)

1. **A select shows the rank chosen last while its change runs, and otherwise the store's rank.** While a change runs the select has `aria-busy` and stays usable.
2. **One request at a time for each setting.** When the answer is in, the rank chosen last is sent, unless the answer was for that rank. Ranks chosen in between are not sent. The two settings do not wait for each other.
3. **A change is confirmed when the answer is OK, carries both settings, and gives that setting the rank sent.** The store then sets that setting only. Every other answer leaves the store's rank and gives a text under the row.
4. **The texts of a change.** `<Name>` is the row's label and the chosen option in double quotes, such as `"Minimum rank to DM: Commander"`:

   | Answer | Text |
   |---|---|
   | none | `<Name> got no answer from the vessel. The change may still have been made.` |
   | a refusal by the crew-scope check | the words of `crewScopeRefusal` |
   | another error with a reason | `The vessel did not confirm <Name> (<status>: <reason>).` |
   | another error with no reason | `The vessel did not confirm <Name> (<status>). The change may still have been made.` |
   | OK, not confirmed | `The vessel's answer does not confirm <Name>.` |

   When another rank is then sent (item 2), the text of the earlier answer is not shown: the later change decides.
5. **The settings read.** If the store's settings were set while a read ran (by a confirmed change or by another read), the read is made again and its answer is not applied. A read that fails leaves the ranks and shows, above the first section, why it failed, followed by `The ranks shown here may not be the vessel's.` The next read that succeeds takes the text away.
6. **The search.** A station starts a search only when none of its own runs. Starting one clears the earlier results and text. If the station closes first, the answer is not shown, and a station opened again can start another search before that answer arrives. For a query with an unpaired surrogate the base sends no request; this change sends U+FFFD in the surrogate's place. In the texts, `<query>` is the query as sent. The outcome is the vessel's rows, or one text:

   | Answer | Text |
   |---|---|
   | OK, no rows | `The vessel's search found nothing for "<query>".` |
   | OK, no list of rows | `The vessel's answer to the search for "<query>" could not be read.` |
   | none | `No answer from the vessel to the search for "<query>".` |
   | a refusal by the crew-scope check | the words of `crewScopeRefusal` without `Nothing was sent.` |
   | another error | `The vessel answered the search for "<query>" with an error (<status>).` |

7. **All three requests go through `sendWrite`,** so they carry the page's crew-scope token when the page address has one. URLs, methods and bodies are the base's.
8. **Where the states live.** A setting's running change and its text are in `useStore`, so they outlive the station, which unmounts when its section collapses. A change's text stays until the next change of that setting or a page reload. The search's state is the component's and goes with it.
9. **At idle (no text, nothing running)** the rendered markup is the base's, apart from generated ids. §12 measures it.

**Rejected:**
- Ignoring a rank chosen while a change runs: the choice would be dropped with no word.
- Sending a rank a second time because it was chosen again while its own change ran: after a failure, the second request would go out before the text of the failure shows.
- Native `disabled` while a change runs: focus drops to `body`.
- `NotificationWrites` for the two settings: it holds neither the chosen rank nor a rank that waits.
- Setting both settings from a change's answer: §1 item 2.
- "Refused" in the texts of a change, apart from the crew-scope words: §1 item 7.
- A second read after every failed change: the station reads the settings again on its next visit.
- A count above the results: the rows show that the search worked.

*Decided by the Architect within the delegated envelope:* UI wording, pending states and store state. No control is weakened.

## 3. The change

### 3.1 `ui/src/store/communicationsSettings.ts`

**CS (new file `ui/src/store/communicationsSettings.ts`):**
```ts
/* BF-1123 (#2034 F39): the two minimum-rank settings of the Communications station: their labels and ranks, the two
 * requests, and the text for a read or a change that failed. `useStore` holds the state, because the station unmounts when
 * its section collapses and a change can still be running then. */
import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';
import { crewScopeRefusal } from '../utils/crewScopeFetch';

export interface CommunicationsSettings {
  dm_min_rank: string;
  recreation_min_rank: string;
}

export type RankSetting = keyof CommunicationsSettings;

/** One setting's change. `asked` is the rank chosen last while a change runs (`null`: none runs); `note` is why the last
 *  change was not confirmed. */
export interface RankChange {
  asked: string | null;
  note: string | null;
}

export const NO_RANK_CHANGES: Record<RankSetting, RankChange> = {
  dm_min_rank: { asked: null, note: null },
  recreation_min_rank: { asked: null, note: null },
};

export const RANK_SETTING_LABELS: Record<RankSetting, string> = {
  dm_min_rank: 'Minimum rank to DM:',
  recreation_min_rank: 'Minimum rank to play:',
};

export const RANK_OPTIONS: ReadonlyArray<readonly [value: string, label: string]> = [
  ['ensign', 'Ensign (all crew)'],
  ['lieutenant', 'Lieutenant'],
  ['commander', 'Commander'],
  ['senior', 'Senior'],
];

/** What `sendWrite` resolves to. It sends a read as well as a write: one request, and it never rejects. */
export type VesselAnswer = Awaited<ReturnType<typeof sendWrite>>;

const SETTINGS_URL = '/api/system/communications/settings';

/** Both settings from an answer's body, or `null` when it does not carry them. */
function reportedSettings(body: unknown): CommunicationsSettings | null {
  const { dm_min_rank, recreation_min_rank } = (body ?? {}) as Partial<Record<RankSetting, unknown>>;
  if (typeof dm_min_rank !== 'string' || typeof recreation_min_rank !== 'string') return null;
  return { dm_min_rank, recreation_min_rank };
}

/** The text for a read, named `name`, that got no answer or an error answer. The crew-scope words end with a sentence
 *  about a write, which a read leaves out. */
export function failedReadNote(answer: VesselAnswer, name: string): string {
  if (answer.status === null) return `No answer from the vessel to ${name}.`;
  const refusal = crewScopeRefusal(answer.status, answer.body);
  if (refusal) return refusal.replace(' Nothing was sent.', '');
  return `The vessel answered ${name} with an error (${answer.status}).`;
}

/** Reads both settings. A string is the text for a read that failed. */
export async function readCommunicationsSettings(): Promise<CommunicationsSettings | string> {
  const answer = await sendWrite(SETTINGS_URL, {});
  const settings = answer.ok ? reportedSettings(answer.body) : null;
  if (settings) return settings;
  const why = answer.ok
    ? "The vessel's answer to the read of the minimum ranks could not be read."
    : failedReadNote(answer, 'the read of the minimum ranks');
  return `${why} The ranks shown here may not be the vessel's.`;
}

/** Asks the vessel to set `setting` to `rank` (`routers/system.py:474-488`). `null`: its answer carries both settings, this
 *  one as asked. A string is the text to show. An answer can be lost after the change was made, so the HXI's own words
 *  say "refused" only for a crew-scope refusal; a reason the vessel gives is quoted as it came. */
export async function sendRankChange(setting: RankSetting, rank: string): Promise<string | null> {
  const answer = await sendWrite(SETTINGS_URL, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ [setting]: rank }),
  });
  const chosen = RANK_OPTIONS.find(([value]) => value === rank)?.[1] ?? rank;
  const name = `"${RANK_SETTING_LABELS[setting]} ${chosen}"`;
  if (!answer.ok) return unconfirmedNote(answer, name, 'The change may still have been made.');
  return reportedSettings(answer.body)?.[setting] === rank ? null : `The vessel's answer does not confirm ${name}.`;
}
```

### 3.2 `ui/src/store/useStore.ts`

**US-E1**
SEARCH:
```ts
import { applyLessonEvent } from './useLessonsStore';
```
REPLACE:
```ts
import { applyLessonEvent } from './useLessonsStore';
import {
  NO_RANK_CHANGES, readCommunicationsSettings, sendRankChange,
  type CommunicationsSettings, type RankChange, type RankSetting,
} from './communicationsSettings';
```

**US-E2**
SEARCH:
```ts
  communicationsSettings: { dm_min_rank: string; recreation_min_rank: string };
  refreshCommunicationsSettings: () => void;
  updateCommunicationsSettings: (settings: Partial<{ dm_min_rank: string; recreation_min_rank: string }>) => void;
```
REPLACE:
```ts
  communicationsSettings: CommunicationsSettings;
  // BF-1123: why the last read of these settings failed, and each setting's running change and last failure.
  communicationsReadNote: string | null;
  communicationsRankChanges: Record<RankSetting, RankChange>;
  refreshCommunicationsSettings: () => Promise<void>;
  updateCommunicationsSettings: (setting: RankSetting, rank: string) => Promise<void>;
```

**US-E3**
SEARCH:
```ts
  communicationsSettings: { dm_min_rank: 'ensign', recreation_min_rank: 'ensign' },
```
REPLACE:
```ts
  communicationsSettings: { dm_min_rank: 'ensign', recreation_min_rank: 'ensign' },
  communicationsReadNote: null,
  communicationsRankChanges: NO_RANK_CHANGES,
```

**US-E4**
SEARCH:
```ts
  refreshCommunicationsSettings: async () => {
    try {
      const resp = await fetch('/api/system/communications/settings');
      if (resp.ok) {
        const data = await resp.json();
        set({ communicationsSettings: data });
      }
    } catch { /* swallow */ }
  },
  updateCommunicationsSettings: async (settings) => {
    try {
      const resp = await fetch('/api/system/communications/settings', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
      });
      if (resp.ok) {
        const data = await resp.json();
        set({ communicationsSettings: data });
      }
    } catch { /* swallow */ }
  },
```
REPLACE:
```ts
  refreshCommunicationsSettings: async () => {
    const before = get().communicationsSettings;
    const read = await readCommunicationsSettings();
    // BF-1123: the settings were set while this read ran, so its answer may be older than they are.
    if (get().communicationsSettings !== before) return get().refreshCommunicationsSettings();
    set(typeof read === 'string'
      ? { communicationsReadNote: read }
      : { communicationsSettings: read, communicationsReadNote: null });
  },
  // BF-1123 (#2034 F39): one request at a time for each setting. When it is answered, the rank chosen last is sent, unless
  // the answer was for that rank.
  updateCommunicationsSettings: async (setting, rank) => {
    const put = (change: RankChange) =>
      set({ communicationsRankChanges: { ...get().communicationsRankChanges, [setting]: change } });
    const running = get().communicationsRankChanges[setting].asked !== null;
    put({ asked: rank, note: null });
    if (running) return; // the running change's loop reads the rank chosen last
    let note: string | null = null;
    let next: string | null = rank;
    while (next !== null) {
      const sent: string = next;
      note = await sendRankChange(setting, sent);
      if (note === null) set({ communicationsSettings: { ...get().communicationsSettings, [setting]: sent } });
      const { asked } = get().communicationsRankChanges[setting];
      next = asked === sent ? null : asked;
    }
    put({ asked: null, note });
  },
```

### 3.3 `ui/src/components/bridge/BridgeCommunications.tsx`

**BC-E1**
SEARCH:
```tsx
import { Select } from '../ui/Select';
import { useField } from '../ui/useField';

/** AD-485: Communications admin panel in Bridge System area */
export function BridgeCommunications() {
  const settings = useStore(s => s.communicationsSettings);
  const refreshSettings = useStore(s => s.refreshCommunicationsSettings);
  const updateSettings = useStore(s => s.updateCommunicationsSettings);
```
REPLACE:
```tsx
import { Select } from '../ui/Select';
import { useField } from '../ui/useField';
import {
  RANK_OPTIONS, RANK_SETTING_LABELS, failedReadNote, type RankSetting, type VesselAnswer,
} from '../../store/communicationsSettings';
import { sendWrite } from './bridgeWrites';

const NOTE_STYLE: React.CSSProperties = { margin: '6px 0', fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' };

/** One minimum-rank setting (BF-1123, #2034 F39). While a change runs the select shows the rank chosen last; a change the
 *  vessel did not confirm says so under the row. */
function RankRow({ setting }: { setting: RankSetting }): React.JSX.Element {
  const rank = useStore(s => s.communicationsSettings[setting]);
  const { asked, note } = useStore(s => s.communicationsRankChanges[setting]);
  const changeRank = useStore(s => s.updateCommunicationsSettings);
  const field = useField({ hasDescription: false, hasError: false });
  return (
    <>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span id={field.labelId} style={{ fontSize: 11, color: '#c0bab0' }}>{RANK_SETTING_LABELS[setting]}</span>
        <Select {...field.controlProps}
          value={asked ?? rank}
          aria-busy={asked !== null || undefined}
          onChange={e => changeRank(setting, e.target.value)}
          style={{ ...FIELD_SELECT_STYLE, cursor: asked !== null ? 'progress' : undefined }}
        >
          {RANK_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      </div>
      {note && <div role="status" data-testid={`comms-${setting}-status`} style={NOTE_STYLE}>{note}</div>}
    </>
  );
}

/** What the last search gave: the vessel's rows, or why there are none to show. */
interface SearchOutcome {
  results: any[];
  note: string | null;
}

const NO_SEARCH: SearchOutcome = { results: [], note: null };

/** BF-1123 (#2034 F43): the outcome of a search for `query` (`routers/wardroom.py:218-241` answers `{ results, count }`). */
function searchOutcome(answer: VesselAnswer, query: string): SearchOutcome {
  if (!answer.ok) return { results: [], note: failedReadNote(answer, `the search for "${query}"`) };
  const results = (answer.body as { results?: unknown } | null)?.results;
  if (!Array.isArray(results)) return { results: [], note: `The vessel's answer to the search for "${query}" could not be read.` };
  return { results, note: results.length === 0 ? `The vessel's search found nothing for "${query}".` : null };
}

/** AD-485: Communications admin panel in Bridge System area */
export function BridgeCommunications() {
  const readNote = useStore(s => s.communicationsReadNote);
  const refreshSettings = useStore(s => s.refreshCommunicationsSettings);
```

**BC-E2**
SEARCH:
```tsx
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [searching, setSearching] = useState(false);

  const dmRank = useField({ hasDescription: false, hasError: false });
  const playRank = useField({ hasDescription: false, hasError: false });
```
REPLACE:
```tsx
  const [found, setFound] = useState<SearchOutcome>(NO_SEARCH);
  const [searching, setSearching] = useState(false);

```

**BC-E3**
SEARCH:
```tsx
    if (!searchQuery.trim()) return;
    setSearching(true);
    try {
      const resp = await fetch(`/api/wardroom/dms/archive?q=${encodeURIComponent(searchQuery)}`);
      if (resp.ok) {
        const data = await resp.json();
        setSearchResults(data.results || []);
      }
    } catch { /* swallow */ }
    setSearching(false);
```
REPLACE:
```tsx
    if (searching || !searchQuery.trim()) return;
    // `encodeURIComponent` throws on an unpaired surrogate, so U+FFFD takes its place.
    const query = searchQuery.replace(/\p{Surrogate}/gu, '\ufffd');
    const url = `/api/wardroom/dms/archive?q=${encodeURIComponent(query)}`;
    setSearching(true);
    setFound(NO_SEARCH);
    setFound(searchOutcome(await sendWrite(url, {}), query));
    setSearching(false);
```

**BC-E4**
SEARCH:
```tsx
    <div style={{ padding: '8px 0' }}>
      {/* DM Settings */}
      <div style={sectionStyle}>
        <span style={labelStyle}>DM Settings</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span id={dmRank.labelId} style={{ fontSize: 11, color: '#c0bab0' }}>Minimum rank to DM:</span>
          <Select {...dmRank.controlProps}
            value={settings.dm_min_rank}
            onChange={e => updateSettings({ dm_min_rank: e.target.value })}
            style={{ ...FIELD_SELECT_STYLE }}
          >
            <option value="ensign">Ensign (all crew)</option>
            <option value="lieutenant">Lieutenant</option>
            <option value="commander">Commander</option>
            <option value="senior">Senior</option>
          </Select>
        </div>
      </div>
```
REPLACE:
```tsx
    <div style={{ padding: '8px 0' }}>
      {readNote && <div role="status" data-testid="comms-settings-status" style={NOTE_STYLE}>{readNote}</div>}

      {/* DM Settings */}
      <div style={sectionStyle}>
        <span style={labelStyle}>DM Settings</span>
        <RankRow setting="dm_min_rank" />
      </div>
```

**BC-E5**
SEARCH:
```tsx
        <span style={labelStyle}>Recreation Settings</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span id={playRank.labelId} style={{ fontSize: 11, color: '#c0bab0' }}>Minimum rank to play:</span>
          <Select {...playRank.controlProps}
            value={settings.recreation_min_rank}
            onChange={e => updateSettings({ recreation_min_rank: e.target.value })}
            style={{ ...FIELD_SELECT_STYLE }}
          >
            <option value="ensign">Ensign (all crew)</option>
            <option value="lieutenant">Lieutenant</option>
            <option value="commander">Commander</option>
            <option value="senior">Senior</option>
          </Select>
        </div>
```
REPLACE:
```tsx
        <span style={labelStyle}>Recreation Settings</span>
        <RankRow setting="recreation_min_rank" />
```

**BC-E6**
SEARCH:
```tsx
        {searchResults.length > 0 && (
          <div style={{ marginTop: 8, maxHeight: 200, overflowY: 'auto' }}>
            {searchResults.map((r, i) => (
```
REPLACE:
```tsx
        {found.note && <div role="status" data-testid="comms-search-status" style={NOTE_STYLE}>{found.note}</div>}
        {found.results.length > 0 && (
          <div style={{ marginTop: 8, maxHeight: 200, overflowY: 'auto' }}>
            {found.results.map((r, i) => (
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TP `ui/src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx` (new) |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = TP;
- stage `final` = every block (adding CS, US-E1 to US-E4, BC-E1 to BC-E6).

**Harness notes.**
- The cases mount `BridgeCommunications` alone. Its vessel holds `lieutenant` and `senior`, not the store's defaults, so `openStation` can wait until the ranks shown are the vessel's.
- An accepted change answers both settings with the asked one changed, as the route does. The other setting's value in it can be older than a later change of that setting: C-4 uses this.
- A 401 has FastAPI's `{"detail": "<code>"}`. The plain-text 500 is an unhandled error. `[]` and `ok` are bodies the routes do not send.
- C-2 to C-7, S-3 and S-4 hold a request. The action that starts it is inside the `try`, and the `finally` releases it.
- **Isolation:** the store outlives a mount. A case that changes a rank waits for its outcome before it ends, and `afterEach` puts the store's fields back.
- Stage `tests` is not type-checked alone: `afterEach` names two store fields that US-E2 adds. On the base they are `undefined`.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| C-1 (6 rows) | red | premise: one change with the chosen rank. `findByTestId('comms-<setting>-status')` rejects |
| C-2 | red | premise: one change, answered 500. `findByTestId('comms-dm_min_rank-status')` rejects |
| C-3 | red | premise: one change. After two more choices `toHaveLength(1)` fails: the base has sent 3 |
| C-4 | red | premise: two changes, and the second is answered first. After the first one's answer the play select's `toHaveValue('ensign')` fails: the base shows `senior` |
| C-5 | red | premise: one read, and the change is confirmed before it is answered. After the read's answer the DM select's `toHaveValue('commander')` fails: the base shows `lieutenant` |
| C-6 | red | premise: one change. In the station opened again `toHaveValue('commander')` fails: the base shows `lieutenant` |
| C-7 | red | premise: one change. After two more choices `toHaveLength(1)` fails: the base has sent 3 |
| L-1 (4 rows) | red | premise: one read, and the selects show the store's default. `findByTestId('comms-settings-status')` rejects |
| L-2 | red | as L-1's 500 |
| K-1 (2 pages) | red | premise: three requests. The comparison fails: the base's have no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=` |
| S-1 (4 rows) | red | premise: the first search shows its row with no text, and a second is sent. `findByTestId('comms-search-status')` rejects |
| S-2 | red | premise: one search. `findByTestId('comms-search-status')` rejects |
| S-3 | red | premise: one search. After a second Enter the list of searches has two entries |
| S-4 | red | premise: the first search shows its row, and a second is sent. While it runs the earlier row is still there |
| S-5 | red | premise: the search box holds the typed query. The list of searches is empty: the base sends no request |

Totals: 27 new instances, 27 red, 0 green.

**Green guards (existing, unchanged):** `BridgeSystemComms.ad1202.test.tsx` (the labels, the pending Search, the 24 px controls and the count of fields); `BridgeEnvironmentFeed.ad1202.test.tsx`; `convertedAreas.guard.test.ts` (no raw control in `BridgeCommunications.tsx`).

### 4.1 `ui/src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx`

**TP (new file `ui/src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx`):**
```tsx
/** BF-1123 (#2034 F39, F43): the Communications station's two minimum-rank settings and its message search show what the
 * vessel answered. The answers have the shapes of src/probos/routers/system.py:465-488 and
 * src/probos/routers/wardroom.py:218-241. The others do not come from those handlers: `[]` and `ok` are malformed, the
 * plain-text 500 is an unhandled error, and a 401 is a crew-scope refusal. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { BridgeCommunications } from '../BridgeCommunications';
import { useStore } from '../../../store/useStore';

type Answer = (init?: RequestInit) => Response | Promise<Response>;

const SETTINGS_URL = '/api/system/communications/settings';
const ARCHIVE_URL = '/api/wardroom/dms/archive';
/** The vessel's ranks. Neither is the store's default, `ensign`. */
const VESSEL = { dm_min_rank: 'lieutenant', recreation_min_rank: 'senior' };
const FOUND = {
  results: [{ channel: 'dm-captain-engineer', thread: { id: 'thread-1', title: 'Warp core status', body: 'Stable.', created_at: 1 } }],
  count: 1,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const serverError = (): Response => new Response('Internal Server Error', { status: 500 });
const noAnswer = (): Promise<Response> => Promise.reject(new TypeError('Failed to fetch'));
const refused = (): Response => json({ detail: 'missing_or_malformed_authorization' }, 401);
/** The route's answer to an accepted change: both settings, the asked one changed. */
const accepted: Answer = init => json({ ...VESSEL, ...JSON.parse(String(init?.body)) });

/** Answers the station's requests and lists what it sent to the settings and the archive. */
function vessel(answers: { read?: Answer; change?: Answer; search?: Answer } = {}) {
  const { read = () => json(VESSEL), change = accepted, search: find = () => json({ results: [], count: 0 }) } = answers;
  const mock = vi.fn<typeof fetch>().mockImplementation(async (input, init) => {
    const path = String(input).split('?')[0];
    if (path === ARCHIVE_URL) return find(init);
    if (path !== SETTINGS_URL) return json([]);
    return init?.method === 'PATCH' ? change(init) : read(init);
  });
  vi.stubGlobal('fetch', mock);
  const requests = () => mock.mock.calls.filter(([input]) => [SETTINGS_URL, ARCHIVE_URL].includes(String(input).split('?')[0]));
  return {
    requests,
    reads: () => requests().filter(([input, init]) => input === SETTINGS_URL && init?.method !== 'PATCH'),
    changes: () => requests().filter(([, init]) => init?.method === 'PATCH').map(([, init]) => JSON.parse(String(init?.body)) as unknown),
    searches: () => requests().map(([input]) => String(input)).filter(input => input !== SETTINGS_URL),
  };
}

/** Requests answered by `answer` once `release` is called. */
function hold(answer: Answer) {
  const waiting: Array<() => void> = [];
  return {
    answer: (init?: RequestInit): Promise<Response> =>
      new Promise<void>(resolve => { waiting.push(resolve); }).then(() => answer(init)),
    release: () => act(async () => { waiting.forEach(resume => { resume(); }); }),
  };
}

const rankSelect = (name: 'DM' | 'play'): HTMLElement => screen.getByRole('combobox', { name: `Minimum rank to ${name}:` });

function choose(name: 'DM' | 'play', rank: string): void {
  fireEvent.change(rankSelect(name), { target: { value: rank } });
}

/** Types `query` in the search box and presses Enter. */
function search(query: string): void {
  const box = screen.getByRole('textbox', { name: 'Message History Search' });
  fireEvent.change(box, { target: { value: query } });
  fireEvent.keyDown(box, { key: 'Enter' });
}

/** Mounts the station and waits until the ranks it shows are the vessel's. */
async function openStation(): Promise<void> {
  render(<BridgeCommunications />);
  await waitFor(() => expect(rankSelect('play')).toHaveValue(VESSEL.recreation_min_rank));
}

afterEach(() => {
  cleanup();
  const initial = useStore.getInitialState();
  useStore.setState({
    communicationsSettings: initial.communicationsSettings,
    communicationsReadNote: initial.communicationsReadNote,
    communicationsRankChanges: initial.communicationsRankChanges,
    wardRoomDmChannels: initial.wardRoomDmChannels,
  });
  window.history.replaceState({}, '', '/');
  vi.unstubAllGlobals();
});

describe('BF-1123 a change of a minimum rank', () => {
  const ROWS: Array<[string, 'DM' | 'play', keyof typeof VESSEL, Answer, string]> = [
    ['DM answered with a 500', 'DM', 'dm_min_rank', serverError, 'The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.'],
    ['DM with no answer', 'DM', 'dm_min_rank', noAnswer, '"Minimum rank to DM: Commander" got no answer from the vessel. The change may still have been made.'],
    ['DM refused by the crew-scope check', 'DM', 'dm_min_rank', refused, 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
    ['DM answered with another rank', 'DM', 'dm_min_rank', () => json(VESSEL), 'The vessel\'s answer does not confirm "Minimum rank to DM: Commander".'],
    ['DM answered OK with a body that is not settings', 'DM', 'dm_min_rank', () => new Response('ok'), 'The vessel\'s answer does not confirm "Minimum rank to DM: Commander".'],
    ['play answered with a 500', 'play', 'recreation_min_rank', serverError, 'The vessel did not confirm "Minimum rank to play: Commander" (500). The change may still have been made.'],
  ];

  it.each(ROWS)('C-1 %s: the select goes back and the text says why', async (_label, name, setting, answer, text) => {
    const { changes } = vessel({ change: answer });
    await openStation();
    choose(name, 'commander');
    expect(changes()).toEqual([{ [setting]: 'commander' }]);
    expect((await screen.findByTestId(`comms-${setting}-status`)).textContent).toBe(text);
    expect(rankSelect(name)).toHaveValue(VESSEL[setting]);
    expect(rankSelect(name)).not.toHaveAttribute('aria-busy');
    expect(screen.getAllByRole('status')).toHaveLength(1);
  });

  it('C-2 while a change runs the select shows the chosen rank and is busy, and the earlier text is gone; a confirmed change shows no text', async () => {
    const held = hold(accepted);
    let calls = 0;
    const { changes } = vessel({ change: init => {
      calls += 1;
      return calls === 1 ? serverError() : held.answer(init);
    } });
    await openStation();
    choose('DM', 'commander');
    expect(changes()).toHaveLength(1);
    expect(await screen.findByTestId('comms-dm_min_rank-status')).toBeInTheDocument();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(2);
      expect(rankSelect('DM')).toHaveValue('commander');
      expect(rankSelect('DM')).toHaveAttribute('aria-busy', 'true');
      expect(rankSelect('DM')).not.toHaveAttribute('disabled');
      expect(screen.queryByTestId('comms-dm_min_rank-status')).toBeNull();
    } finally {
      await held.release();
    }
    await waitFor(() => expect(rankSelect('DM')).not.toHaveAttribute('aria-busy'));
    expect(rankSelect('DM')).toHaveValue('commander');
    expect(screen.queryByTestId('comms-dm_min_rank-status')).toBeNull();
  });

  it('C-3 ranks chosen while a change runs wait for its answer, and then only the last is sent', async () => {
    const held = hold(accepted);
    let calls = 0;
    const { changes } = vessel({ change: init => {
      calls += 1;
      return calls === 1 ? held.answer(init) : accepted(init);
    } });
    await openStation();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      choose('DM', 'ensign');
      choose('DM', 'senior');
      expect(changes()).toHaveLength(1);
      expect(rankSelect('DM')).toHaveValue('senior');
    } finally {
      await held.release();
    }
    await waitFor(() => expect(rankSelect('DM')).not.toHaveAttribute('aria-busy'));
    expect(changes()).toEqual([{ dm_min_rank: 'commander' }, { dm_min_rank: 'senior' }]);
    expect(rankSelect('DM')).toHaveValue('senior');
  });

  it('C-4 the two settings change independently: an answer from before the other change does not undo it', async () => {
    const held = hold(accepted);
    const { changes } = vessel({ change: init => (String(init?.body).includes('dm_min_rank') ? held.answer(init) : accepted(init)) });
    await openStation();
    try {
      choose('DM', 'commander');
      choose('play', 'ensign');
      expect(changes()).toEqual([{ dm_min_rank: 'commander' }, { recreation_min_rank: 'ensign' }]);
      await waitFor(() => {
        expect(rankSelect('play')).toHaveValue('ensign');
        expect(rankSelect('play')).not.toHaveAttribute('aria-busy');
      });
    } finally {
      await held.release();
    }
    await waitFor(() => {
      expect(rankSelect('DM')).toHaveValue('commander');
      expect(rankSelect('DM')).not.toHaveAttribute('aria-busy');
    });
    expect(rankSelect('play')).toHaveValue('ensign');
  });

  it('C-5 a settings read that is answered after a confirmed change does not undo it, and the other setting is still read', async () => {
    const late = json(VESSEL);
    const held = hold(() => late);
    let calls = 0;
    const { reads, changes } = vessel({ read: init => {
      calls += 1;
      return calls === 1 ? held.answer(init) : json({ ...VESSEL, dm_min_rank: 'commander' });
    } });
    try {
      render(<BridgeCommunications />);
      expect(reads()).toHaveLength(1);
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      await waitFor(() => {
        expect(rankSelect('DM')).toHaveValue('commander');
        expect(rankSelect('DM')).not.toHaveAttribute('aria-busy');
      });
    } finally {
      await held.release();
    }
    await waitFor(() => expect(late.bodyUsed).toBe(true));
    await waitFor(() => expect(rankSelect('play')).toHaveValue('senior'));
    expect(rankSelect('DM')).toHaveValue('commander');
  });

  it('C-6 a station opened again while a change runs shows it running, and then why it failed', async () => {
    const held = hold(serverError);
    const { changes } = vessel({ change: held.answer });
    await openStation();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      cleanup();
      await openStation();
      expect(rankSelect('DM')).toHaveValue('commander');
      expect(rankSelect('DM')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('comms-dm_min_rank-status')).textContent)
      .toBe('The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.');
    expect(rankSelect('DM')).toHaveValue('lieutenant');
  });

  it('C-7 the rank being sent, chosen again after another one, is not sent a second time, and its failure shows', async () => {
    const held = hold(serverError);
    const { changes } = vessel({ change: held.answer });
    await openStation();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      choose('DM', 'ensign');
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      expect(rankSelect('DM')).toHaveValue('commander');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('comms-dm_min_rank-status')).textContent)
      .toBe('The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.');
    expect(changes()).toEqual([{ dm_min_rank: 'commander' }]);
    expect(rankSelect('DM')).toHaveValue('lieutenant');
  });
});

describe('BF-1123 the read of the minimum ranks', () => {
  const ROWS: Array<[string, Answer, string]> = [
    ['a 500', serverError, "The vessel answered the read of the minimum ranks with an error (500). The ranks shown here may not be the vessel's."],
    ['no answer', noAnswer, "No answer from the vessel to the read of the minimum ranks. The ranks shown here may not be the vessel's."],
    ['a crew-scope refusal', refused, "The vessel requires its crew-scope token: open the HXI with it. The ranks shown here may not be the vessel's."],
    ['a body that is not settings', () => json([]), "The vessel's answer to the read of the minimum ranks could not be read. The ranks shown here may not be the vessel's."],
  ];

  it.each(ROWS)('L-1 answered with %s: the text says so beside the ranks', async (_label, answer, text) => {
    const { reads } = vessel({ read: answer });
    render(<BridgeCommunications />);
    expect(reads()).toHaveLength(1);
    expect(rankSelect('DM')).toHaveValue('ensign');
    expect((await screen.findByTestId('comms-settings-status')).textContent).toBe(text);
    expect(rankSelect('DM')).toHaveValue('ensign');
  });

  it('L-2 the text goes with the next read that succeeds', async () => {
    let calls = 0;
    const { reads } = vessel({ read: () => {
      calls += 1;
      return calls === 1 ? serverError() : json(VESSEL);
    } });
    render(<BridgeCommunications />);
    expect(reads()).toHaveLength(1);
    expect(await screen.findByTestId('comms-settings-status')).toBeInTheDocument();
    cleanup();
    await openStation();
    expect(reads()).toHaveLength(2);
    expect(screen.queryByTestId('comms-settings-status')).toBeNull();
  });
});

describe("BF-1123 the page's crew-scope token", () => {
  it.each([
    ['opened with ?token=', '/?token=tok-bf1123', { authorization: 'Bearer tok-bf1123' }],
    ['opened without a token', '/', {}],
  ] as const)('K-1 a page %s sends the read, the change and the search as same-origin requests with exactly their headers', async (_page, address, authorization) => {
    window.history.replaceState({}, '', address);
    const { requests } = vessel({ search: () => json(FOUND) });
    await openStation();
    choose('DM', 'commander');
    search('warp core');
    expect(requests()).toHaveLength(3);
    const common = { mode: 'same-origin', redirect: 'error', cache: 'no-store' };
    expect(requests().map(([input, init]) => [input, { ...init, headers: Object.fromEntries(new Headers(init?.headers)) }])).toEqual([
      [SETTINGS_URL, { ...common, headers: authorization }],
      [SETTINGS_URL, {
        ...common, method: 'PATCH', body: JSON.stringify({ dm_min_rank: 'commander' }),
        headers: { 'content-type': 'application/json', ...authorization },
      }],
      [`${ARCHIVE_URL}?q=warp%20core`, { ...common, headers: authorization }],
    ]);
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
    await waitFor(() => expect(rankSelect('DM')).not.toHaveAttribute('aria-busy'));
  });
});

describe('BF-1123 the message search', () => {
  const ROWS: Array<[string, Answer, string]> = [
    ['a 500', serverError, 'The vessel answered the search for "antimatter" with an error (500).'],
    ['no answer', noAnswer, 'No answer from the vessel to the search for "antimatter".'],
    ['a crew-scope refusal', refused, 'The vessel requires its crew-scope token: open the HXI with it.'],
    ['a body with no list', () => json([]), 'The vessel\'s answer to the search for "antimatter" could not be read.'],
  ];

  it.each(ROWS)('S-1 a search answered with %s shows the text, not the earlier results', async (_label, answer, text) => {
    let calls = 0;
    const { searches } = vessel({ search: () => {
      calls += 1;
      return calls === 1 ? json(FOUND) : answer();
    } });
    await openStation();
    search('warp');
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
    expect(screen.queryByTestId('comms-search-status')).toBeNull();
    search('antimatter');
    expect(searches()).toHaveLength(2);
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe(text);
    expect(screen.queryByText('Warp core status')).toBeNull();
    expect(screen.getByRole('button', { name: 'Search' })).not.toHaveAttribute('aria-busy');
  });

  it('S-2 a search that finds nothing says so', async () => {
    const { searches } = vessel();
    await openStation();
    search('warp core');
    expect(searches()).toHaveLength(1);
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe('The vessel\'s search found nothing for "warp core".');
  });

  it('S-3 Enter while a search runs sends nothing, and the text names the query that was sent', async () => {
    const held = hold(() => json({ results: [], count: 0 }));
    const { searches } = vessel({ search: held.answer });
    await openStation();
    try {
      search('warp core');
      expect(searches()).toHaveLength(1);
      search('antimatter');
      expect(searches()).toEqual([`${ARCHIVE_URL}?q=warp%20core`]);
      expect(screen.getByRole('button')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe('The vessel\'s search found nothing for "warp core".');
    expect(screen.getByRole('textbox', { name: 'Message History Search' })).toHaveValue('antimatter');
  });

  it('S-4 a search that starts takes away the earlier results; its own then show', async () => {
    const held = hold(() => json(FOUND));
    let calls = 0;
    const { searches } = vessel({ search: init => {
      calls += 1;
      return calls === 1 ? json(FOUND) : held.answer(init);
    } });
    await openStation();
    search('warp');
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
    try {
      search('core');
      expect(searches()).toHaveLength(2);
      expect(screen.queryByText('Warp core status')).toBeNull();
    } finally {
      await held.release();
    }
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
  });

  it('S-5 an unpaired surrogate in a query is sent as U+FFFD, and the text names the query as sent', async () => {
    const typed = 'warp \ud83d\ude80 \ud800'; // a surrogate pair, then an unpaired surrogate
    const { searches } = vessel();
    await openStation();
    search(typed);
    expect(screen.getByRole('textbox', { name: 'Message History Search' })).toHaveValue(typed);
    expect(searches()).toEqual([`${ARCHIVE_URL}?q=warp%20%F0%9F%9A%80%20%EF%BF%BD`]);
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe('The vessel\'s search found nothing for "warp \ud83d\ude80 \ufffd".');
  });
});
```

## 5. Enumeration (for the reviewer)

- **Readers of `communicationsSettings` and callers of its two actions** (Absence A1): `BridgeCommunications.tsx`. Two test files put the field back between cases.
- **Mounts of `BridgeCommunications`:** `stations.tsx:119`, inside a Bridge section that renders its body only while it is open (`BridgePanel.tsx:132`).
- **Vitest files that open Communications on the real Bridge:** `BridgeSystemComms.ad1202.test.tsx`, `BridgeEnvironmentFeed.ad1202.test.tsx`, `BridgeShell.ad1202.test.tsx`, `stations.test.tsx`, `StationRowsKeyboard.bf725.test.tsx`. All are in Run A. `BridgeShell` and `stations` answer the settings read with `[]`, so the station now shows the read's text there.
- **Text readers:** `convertedAreas.guard.test.ts:18` (`BridgeCommunications.tsx?raw`) and `singleEntry.guard.ad1308.test.ts:9` (a glob). Both are in Run A.
- **Imports:** `useStore.ts` already imports from `components/knowledge` and `components/crew`. `bridgeWrites.ts` imports only `utils/crewScopeFetch.ts`, so there is no cycle.
- **BF-1120's regions of `useStore.ts`:** US-E1 inserts above BF-1120's import line. US-E2 to US-E4 do not meet its regions.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** each `old` is one line and occurs once in its file at stage `final`. In this table, `\|` stands for `|`. The baseline passes first, and the file is restored after every row. Each row runs TP. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `cs` = `communicationsSettings.ts`; `us` = `useStore.ts`; `bc` = `BridgeCommunications.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | cs | `` if (answer.status === null) return `No answer from the vessel to ${name}.`; `` (2 leading spaces) | (an empty line) | L-1, S-1 (no answer) |
| R2 | cs | `  if (refusal) return refusal.replace(' Nothing was sent.', '');` | `  if (refusal) return refusal;` | L-1, S-1 (crew-scope refusal) |
| R3 | cs | `  if (typeof dm_min_rank !== 'string' \|\| typeof recreation_min_rank !== 'string') return null;` | (an empty line) | L-1 (not settings) |
| R4 | cs | `  if (!answer.ok) return unconfirmedNote(answer, name, 'The change may still have been made.');` | (an empty line) | C-1 (500) |
| R5 | cs | `` return reportedSettings(answer.body)?.[setting] === rank ? null : `The vessel's answer does not confirm ${name}.`; `` (2 leading spaces) | `  return null;` | C-1 (another rank) |
| R6 | us | `    if (get().communicationsSettings !== before) return get().refreshCommunicationsSettings();` | (an empty line) | C-5 |
| R7 | us | `    if (get().communicationsSettings !== before) return get().refreshCommunicationsSettings();` | `    if (get().communicationsSettings !== before) return;` | C-5 |
| R8 | us | `      : { communicationsSettings: read, communicationsReadNote: null });` | `      : { communicationsSettings: read });` | L-2 |
| R9 | us | `    put({ asked: rank, note: null });` | `    put({ asked: rank, note: get().communicationsRankChanges[setting].note });` | C-2 |
| R10 | us | `    if (running) return; // the running change's loop reads the rank chosen last` | (an empty line) | C-3 |
| R11 | us | `      if (note === null) set({ communicationsSettings: { ...get().communicationsSettings, [setting]: sent } });` | `      set({ communicationsSettings: { ...get().communicationsSettings, [setting]: sent } });` | C-1 |
| R12 | us | `      if (note === null) set({ communicationsSettings: { ...get().communicationsSettings, [setting]: sent } });` | (an empty line) | C-2 |
| R13 | us | `      next = asked === sent ? null : asked;` | `      next = null;` | C-3 |
| R14 | bc | `          value={asked ?? rank}` | `          value={rank}` | C-2 |
| R15 | bc | `          aria-busy={asked !== null \|\| undefined}` | (an empty line) | C-2 |
| R16 | bc | `` {note && <div role="status" data-testid={`comms-${setting}-status`} style={NOTE_STYLE}>{note}</div>} `` (6 leading spaces) | (an empty line) | C-1 |
| R17 | bc | `      {readNote && <div role="status" data-testid="comms-settings-status" style={NOTE_STYLE}>{readNote}</div>}` | (an empty line) | L-1 |
| R18 | bc | `` if (!Array.isArray(results)) return { results: [], note: `The vessel's answer to the search for "${query}" could not be read.` }; `` (2 leading spaces) | (an empty line) | S-1 (no list) |
| R19 | bc | `` return { results, note: results.length === 0 ? `The vessel's search found nothing for "${query}".` : null }; `` (2 leading spaces) | `  return { results, note: null };` | S-2 |
| R20 | bc | `    if (searching \|\| !searchQuery.trim()) return;` | `    if (!searchQuery.trim()) return;` | S-3 |
| R21 | bc | `    setFound(NO_SEARCH);` | (an empty line) | S-4 |
| R22 | bc | `        {found.note && <div role="status" data-testid="comms-search-status" style={NOTE_STYLE}>{found.note}</div>}` | (an empty line) | S-1, S-2 |
| R23 | bc | `    const query = searchQuery.replace(/\p{Surrogate}/gu, '\ufffd');` | `    const query = searchQuery;` | S-5 |

**No rows** for imports, comments and styles. BF-1120's rows on `useStore.ts` are not rerun: no line they mutate changes.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (1 file):** TP.

**Run A (8 files):**
- `src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx`
- `src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx`
- `src/components/bridge/__tests__/stations.test.tsx`
- `src/components/__tests__/StationRowsKeyboard.bf725.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

The peak memory of Run A is not measured. If it hits the cap, split it in two and report it.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | On a tree that holds BF-1120 and BF-1121: apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files of stage `final` in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | TP | Run M1 on the base. §4's table must hold: 27 red at the named assertions. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | CS, US-E1 to US-E4, BC-E1 to BC-E6 | Run A: all green. | the run's counts; the four files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or the test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- The three requests' URLs, methods and bodies, and the routes.
- The station reads its settings each time it opens. A read is repeated only under §2 item 5's condition. Before the first read is answered the selects show the store's default.
- A search with a blank box does nothing.
- The results' look, and that they carry no count.
- Search shows `...` and is pending while the station's own search runs. Its look at idle.
- The DM channel list (§9).
- A request is not cancelled and has no time limit here. While a change does not end, its select stays busy, and no rank chosen after it is sent. A page reload clears that state.
- A second tab or device can still change the same setting. This page shows it when the station next reads the settings.

## 9. Follow-ups

**Settled here:** F39's rank changes, its last part, so F39 is done; F43.

**New rows to file on #2034** (after a duplicate search):
1. The DM channel list shows a failed read as an empty one: `refreshWardRoomDmChannels` (`useStore.ts:2721-2729`) drops a failure, and the station then says "No DM activity yet." `BridgePanel.tsx`, `ProfileInfoTab.tsx` and `WardRoomPanel.tsx` use the same action. The read also sends no token. For a later HXI wave.
2. A minimum rank changed on the Bridge is held in memory only: the handler assigns `runtime.config.communications` and writes nothing else (`routers/system.py:474-488`), so a restart goes back to the configured rank and the HXI does not say so. A vessel change, for the main lane.
3. The archive search is narrower than its name: it reads at most 200 threads of each DM channel and compares a thread's title and body, not its replies (`routers/wardroom.py:226-240`). With no Ward Room running it answers an empty list. The new text therefore says that the vessel's search found nothing, not that no message exists. A vessel change, for the main lane.

**For the main lane (security, the class of F277 and F301):** `GET` and `PATCH /api/system/communications/settings` and `GET /api/wardroom/dms/archive`, which returns the text of the crew's DMs, have no `Depends(require_crew_scope)`. They can take it once a `ui/dist` built from this change is in use. `GET /api/wardroom/dms` needs row 1's HXI step first.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1123 (#2034 F39, F43), UI only, on BF-1120 and BF-1121. Contract: `prompts/bf-1123-communications-ranks-and-search-show-the-answer.md`, section 2.
>
> **Verify these properties:**
> 1. A setting's rank in the store changes only from a confirmed change of that setting or from a settings read. If the store's settings were set while a read ran, that read is made again and its answer is not applied.
> 2. Each setting has at most one change request running on a page. When it is answered, the rank chosen last is sent, unless the answer was for that rank. Ranks chosen in between are not sent.
> 3. The loop in `updateCommunicationsSettings` ends when the rank chosen last has been answered. No path leaves `asked` set after the last answer.
> 4. Neither store action rejects.
> 5. Each text is true for every answer that shows it. In a change's text the HXI's own words say "refused" only for a crew-scope refusal; a reason the vessel gives is quoted as it came.
> 6. A mounted station starts a search only when none of its own runs, and the outcome it shows belongs to the last search it started.
> 7. The three requests are the base's URL, method and body, sent through `sendWrite`. For a search query with an unpaired surrogate the base sends no request, and this change sends one with U+FFFD in its place.
> 8. With no text and nothing running, the rendered markup is the base's, apart from generated ids.
> 9. In `useStore.ts` only the lines of US-E1 to US-E4 change.
> 10. Each new case asserts its premise first, and every held request is released in a `finally`.
> 11. No file outside §0's list changes, apart from §11's tracking files.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1123 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's checks, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1123 (<date>), #2034 F39 and F43 -- the Communications station's minimum ranks and message search show what the vessel answered.**` Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom and Chromium with stubs; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1123 -- a minimum rank is the vessel's answer, and another rank chosen meanwhile waits its turn (`<date>`, #2034 F39, F43)
   - **The rule.** While a change of a minimum rank runs, its select shows the rank chosen last. When the answer is in, the rank chosen last is sent, unless the answer was for that rank; ranks chosen in between are not sent. A confirmed change sets its own setting only. If the store's settings were set while a settings read ran, that read is made again. The Communications station shows a text when a setting's last change was not confirmed, when the last settings read failed, and when a search failed while the station that started it was still open. A station starts a search only when none of its own runs.
   - **Why.** A failed change put the old rank back with no word, an older answer could undo a newer change on screen, and a failed search looked like one that found nothing.
   - **Rejected.** Ignoring a rank chosen while a change runs; setting both ranks from one change's answer; native disabled, which drops focus.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **#2034, after the merge:** tick F39 and F43; file §9's rows after a duplicate search; comment with the pull request and the merge commit; tell the main lane which routes can be gated.

## 12. PR text rules and the live check

**Title:** `HXI: the Communications station's minimum ranks and message search show what the vessel answered, one request at a time, and carry the page's crew-scope token`

**Body:** UI only; the Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart. The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the live check; the follow-ups. The last line is `Refs #2034`. No closing line. The title carries no `AD-` or `BF-` and none of close, fix or resolve.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain, optional).**
- **Prerequisites:** `ui/dist` rebuilt from this merge and the page reloaded with Ctrl+Shift+R (so the page runs this change); the vessel running (so it answers); the Bridge open with Communications expanded (so the station is mounted).
- **Actions:**
  1. Type `zzqx` in Message History Search and press Enter. **Expected:** `The vessel's search found nothing for "zzqx".` If rows show, a DM holds that text: use another nonsense word.
  2. Only if the station lists a DM channel: search for a word you know is in a DM thread's title or first message. **Expected:** the matching rows, and no text. If nothing is found, §9 row 3 names the search's limits, so nothing is attributed.
  3. Optional, as the last thing before a restart you planned anyway. A rank the vessel accepts here is held in memory only (§9 row 2): it applies until that restart, and you do not put it back by hand.
     With the vessel running, choose another rank at "Minimum rank to play:". **Expected:** the select keeps it, and no text shows under it.
     Leave Communications expanded and stop the vessel. When its process has ended, choose another rank there. **Expected:** the select goes back to the earlier rank, and `"Minimum rank to play: <the rank>" got no answer from the vessel. The change may still have been made.` What the HXI shows after it loses its socket was not read here. If the station is gone, nothing is attributed.
     Start the vessel only after that text shows or after you close the page. Then open `/api/system/communications/settings` in a new tab, at the page's scheme, host and port. **The action is finished when** `recreation_min_rank` there is the rank in the vessel's config file (`communications.recreation_min_rank`; `ensign` when the file does not set it). If the tab shows another rank, or none (a tab sends no bearer token, should the route require one by then), the action is not finished: tell the main lane what the tab shows.
- **Not visible on demand:** an error answer, and a rank that waits its turn.

**Without the Captain (the orchestrator, Chromium, outside any gate window; the result goes in the Build notes).** Use BF-1116's harness: a dev `ui` server, every request answered inside the browser, `window.__store.setState({ bridgeOpen: true })`, then expand Communications. Stub `/api/system/communications/settings` with `{"dm_min_rank":"lieutenant","recreation_min_rank":"senior"}`.
1. **Idle, base against candidate, at 390 px and 1280 px:** the station's `outerHTML` is equal after generated ids are normalized (`id` and `aria-labelledby`), and so are the boxes of the two selects, the search box and Search. Repeat it with one search result shown.
2. **A failed change:** answer the `PATCH` with a 500. The text is one block under its row, the label and the select stay on one line, the panel does not scroll sideways, and the select keeps focus.
3. **A rank that waits:** answer the `PATCH` after 2 s with the asked rank. Choose Commander, then Senior. One request is sent before the first answer and one after it, the select shows Senior throughout, and `aria-busy` is gone at the end.
4. **The search:** answer it with `{"results":[],"count":0}` for an unbroken query of 300 characters. The text wraps and the panel does not scroll sideways.
5. **The settings read:** answer it with a 500. The text shows above DM Settings.
6. Run `ui/e2e/ad1202-bridge-stations.spec.ts` and `ui/e2e/ad1202-bridge-shell.spec.ts` on the candidate. The second does not answer the settings read, so the station shows the read's text there.
A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt and §11's tracking files.
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1123 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- Internal: BF-1116 (`sendWrite`, a text beside the control), BF-1118 (the token), BF-1120 (state in the store for a surface that unmounts), BF-1121 (`unconfirmedNote`; a value changes when the answer confirms it), BF-1122 (one write at a time across mounts). **Absorbed.** The rule that differs from BF-1121 and BF-1122: a select stays usable while its change runs, and another rank chosen meanwhile waits instead of being ignored.
- External: no search. This is ProbOS-specific plumbing over helpers that exist. `docs/research/reference-projects.md` was not examined for the same reason.
- Blind spots settled: an older answer that undoes the other setting; a slow first read that undoes a change; a station that closes while a change runs; a default rank shown as the vessel's after a failed read; an empty answer whose text must not claim that no message exists.
- Considered, deferred: a time limit for a request that never ends; a result count.

## 15. Verified Against Codebase (2026-12-23 at `refs/review/w5-docs` = `714dd6b347fa6b7916c42de411a3380f8effa557`)

```
git ls-tree -r refs/review/w5-docs <files>
  9bba6018807a35713162876819136fbf5f917b64 ui/src/store/useStore.ts
  b8e48e0c81c297af8bd94b5c85217d8f50c8194f ui/src/components/bridge/BridgeCommunications.tsx
  5fd5108d76a77838927a0f3a20d0d512af688e65 ui/src/components/bridge/bridgeWrites.ts   (BF-1121 changes it: unconfirmedNote)
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
  a2ccecc25451c4e58b51a3da35ff76e7a42fefce ui/src/components/ui/Select.tsx
  4e8fb4829832e09b9f761f6b975a1d80023eace8 ui/src/components/ui/useField.ts
  300721430222c625fc2626a1b3803613b5d45e78 ui/src/components/ui/Field.tsx
  8e12257b3a86646e04502b019f603bf7ffb14c98 ui/src/components/bridge/stations.tsx
  0349e7cddda862635abe1869f8aec3e59a865ba6 ui/src/components/BridgePanel.tsx
git ls-tree refs/review/w17-main <files>
  dc04dbd659163d342ff291b95702fb98b0ed2371 src/probos/routers/system.py
  77d368fe58e7cffd80e2ea7b85cf943adfec9691 src/probos/routers/wardroom.py
Read whole: BridgeCommunications.tsx, crewScopeFetch.ts, Select.tsx, Input.tsx, Button.tsx, Field.tsx, useField.ts, stations.tsx,
  BridgeSystemComms.ad1202.test.tsx, convertedAreas.guard.test.ts; bridgeWrites.ts at BF-1121's stage final
Read by range: useStore.ts 1-75, 1025-1036, 1895-1906, 2714-2735, 2916-2965; system.py 375-499; wardroom.py 1-275
git show refs/review/w5-docs:ui/src/components/bridge/BridgeCommunications.tsx | grep -n -E "<names>"
  18 searchResults   28-37 handleSearch   63 and 81 updateSettings   101 onKeyDown   111 pending   121 searchResults.length > 0
git show refs/review/w5-docs:ui/src/store/useStore.ts | grep -n -E "<names>"
  44 useLessonsStore   1031, 1032 the two action types   2931 refreshCommunicationsSettings   2940 updateCommunicationsSettings
Newest change: BridgeCommunications.tsx 3ffce327e (2026-12-13); useStore.ts 882af7728 (BF-1120, not these actions)
```

### Absence Verified (2026-12-23)

A1 to A4 used the Grep tool in a worktree at commit `d120cd4263ed393a33e3b90845ad87a316c73ec9`. `git diff --stat HEAD refs/review/w5-docs -- ui src` prints 20 files. Of the files cited in A1 to A4 those are `useStore.ts` and `BridgeSystemComms.ad1202.test.tsx`; their lines below are the worktree's.

```
A1 CLAIM: BridgeCommunications.tsx is the only production reader of the settings and caller of the two actions
   RUN:   Grep "BridgeCommunications|[cC]ommunicationsSettings|dm_min_rank|recreation_min_rank|dms/archive|communications/settings"
          over *.{ts,tsx,py,js,mjs,yaml,css,json}
   FOUND: in ui/src outside tests: BridgeCommunications.tsx, useStore.ts (the definitions), stations.tsx:14 and :119, and
          comments in Field.tsx:22 and tokens.ts:11. In tests: BridgeEnvironmentFeed.ad1202.test.tsx,
          BridgeSystemComms.ad1202.test.tsx, convertedAreas.guard.test.ts, tokens.test.ts:24 (a comment). In ui/e2e:
          ad1202-bridge-stations.spec.ts:101
   HOLDS: yes
A2 CLAIM: the three routes have no crew-scope check
   RUN:   Grep "require_crew_scope" in src/probos, count per file; then with line numbers in routers/system.py
   FOUND: 27 files, routers/wardroom.py not among them; system.py:25 (the import) and :500 (the notification context route)
   HOLDS: yes
A3 CLAIM: only the PATCH handler assigns a minimum rank
   RUN:   Grep "communications\.(dm_min_rank|recreation_min_rank)\s*=[^=]|config\.communications\s*=" in src
   FOUND: routers/system.py:482 and :487
   HOLDS: yes
A4 CLAIM: no other Vitest file opens the Communications station
   RUN:   Grep "Communications" in ui/{src,e2e} test and spec files
   FOUND: the five files of section 5 open it. The other hits are palette labels, microphone names, the guard's import, comments,
          wardroomDestination.consumers.ad1308s3d.test.tsx:45, which calls the station's onExpand and mounts nothing, and
          ad1202-bridge-shell.spec.ts and ad1308s3d-rooms.spec.ts, which open it in Playwright
   HOLDS: yes
A5 CLAIM: BF-1123 is free
   RUN:   git log --all subjects; prompts/bf-11*.md added on any ref and present in two worktrees; git branch --list -a "*bf-11*";
          gh issue list and gh search issues; roadmap.md
   FOUND: nothing above BF-1122
   HOLDS: on 2026-12-23. PENDING: run again before the commit
```

## Build notes

Written at M3 on 2026-12-23 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1121-bf-1123-hxi-thread-lock-build-queue-and-communications-writes-20261223` (BF-1123's code is `78ddc6839`, after BF-1121's code `a6b42fc54` and BF-1122's code `3568cfc14`, which these notes do not cover; the contract's four commits, the merge of `origin/main` and the code are the items of What was built), the Builder's reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (27 new test instances in 1 new test file, all 27 red on the base and none green by design; no existing test file changes in the code commit; 23 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-23 (wave 3 of the HXI queue, built on BF-1121's stage final; Opus 5.6), written against `714dd6b34` (the wave-5 documents commit) over the base `7d7d546a6`. The build took three review rounds of the contract, a candidate review of the built code and a repair after it: round 1 returned `NOT READY` with six findings (two P2, one P3, three P4; `Size findings: 0`), round 2 `NOT READY` with two findings (one P2, one P4), and round 3 `READY` with `Size findings: 0` and nothing to repair; the candidate review of the first emission returned `NOT READY` with one P3, the contract's last commit repaired it, and the delta review of the repair returned `READY` with no finding. The three changes of the branch then went to one more review together (the integrated review, Review below), which returned `NOT READY` with one P3 in two older test fixtures; the branch's last commit repairs it.

### What was built

- `9648865d6` BF-1123: the build prompt (the two minimum-rank settings and the message search of the Bridge's Communications station show what the vessel answered, one request at a time, and send the page's crew-scope token) (c0)
- `4a913a192` BF-1123: the build prompt after review round 1 (a rank chosen again while its own change runs is not sent twice, the live check reads the vessel's own value first, and the rule's words say what the code does) (c1, the candidate of round 2)
- `ccaee6604` BF-1123: the build prompt after review round 2 (the live check no longer puts a rank back by hand, and the "refused" claim names whose words it covers) (c2, the candidate of round 3 and the contract the first emission was built from)
- `c5b8a7d69` BF-1123: the build prompt after the review of its built candidate (an unpaired surrogate in a search query is sent as U+FFFD, so the encoding of the query cannot throw; case S-5 and row R23) (c3, the contract of the final emission)
- `852a0af26` Merge `origin/main` (`aa6cc8a6f`, the merge of pull request #2245) into the BF-1121, BF-1122 and BF-1123 branch (it came after c3 and before the code)
- `78ddc6839` BF-1123: the Bridge Communications station's two minimum ranks and its message search show what the vessel answered, one request at a time, and send the page's crew-scope token (M1 and M2 together)
- the branch's last commit, the one that carries these notes' final edit (its id is in the pull request; a commit cannot name itself): BF-1123: the integrated review's repair. The two older fixtures `BridgeSystemComms.ad1202.test.tsx` and `BridgeEnvironmentFeed.ad1202.test.tsx` reset `communicationsReadNote` and `communicationsRankChanges` as well as `communicationsSettings` in `resetBridge()` (two lines in each, four in all; no production file; Review below)

The four contract commits are cherry-picks of `e1bce5ba7`, `0ce72620a`, `2bef7d28e` and `af9251be0` in the contract's own work tree (`speech-hxi-f123`); the contract file's blob is the same in each original and its cherry-pick (`git rev-parse <commit>:<path>`, compared when these notes were drafted). The merged tree's `ui/` differs from the build's base only by BF-1122's eight files: `git diff --stat f0386233d 852a0af26 -- ui` lists only those eight (364 insertions and 111 deletions), where `f0386233d` is the build's base (BF-1121's final files over the wave-5 merge head `71f550a2b`, so it already holds wave 5; a scratch commit that was never pushed; its `ui/` tree is `f121413d36ce680ce0309ba1ce4c6b884fbb76de`). The merge itself brought wave 5's `ui/` files into the branch (`git diff --stat 852a0af26^1 852a0af26 -- ui` lists 10 files, 634 insertions and 99 deletions).

The change's own files, `git show --numstat 78ddc6839` (4 files; 566 insertions and 63 deletions in all; the branch's `ui/` tree at that commit is `435763c135d47183bf6f67e8adc164937b46e85f`):

```
62	41	ui/src/components/bridge/BridgeCommunications.tsx
384	0	ui/src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx
83	0	ui/src/store/communicationsSettings.ts
37	22	ui/src/store/useStore.ts
```

`communicationsSettings.ts` (CS, new) holds the pure parts: the rank options and labels, `readCommunicationsSettings` and `sendRankChange` (both go through `sendWrite`, so they carry the page's crew-scope token when the page address has one; the URLs, methods and bodies are the base's; neither rejects), `failedReadNote` (the text for a read that got no answer or an error answer) and the check that an answer confirms a change: it is OK, carries both settings as strings and gives that setting the rank sent. `useStore.ts` (blocks US-E1 to US-E4) holds each setting's running change and its last failure (`communicationsRankChanges`, one `{ asked, note }` for each setting) and the last settings read's failure (`communicationsReadNote`), so they outlive the station, which unmounts when its section collapses; `updateCommunicationsSettings(setting, rank)` and `refreshCommunicationsSettings()` return a promise and never reject. Each setting has at most one change request running: a choice made while it runs only records the rank chosen last, and when the answer is in that rank is sent, unless the answer was for that rank; ranks chosen in between are not sent; the two settings do not wait for each other. A confirmed change sets its own setting in the store and nothing else. Every other answer leaves the store's rank and shows one text under the row (`comms-dm_min_rank-status` or `comms-recreation_min_rank-status`, `role="status"`): `<Name> got no answer from the vessel. The change may still have been made.`; the words of `crewScopeRefusal` for a crew-scope refusal; `The vessel did not confirm <Name> (<status>: <reason>).` or `The vessel did not confirm <Name> (<status>). The change may still have been made.` for another error; and `The vessel's answer does not confirm <Name>.` for an OK answer that is not the change as asked, where `<Name>` is the row's label and the chosen option in double quotes (`"Minimum rank to DM: Commander"`). The HXI's own words say "refused" only in the crew-scope words, because an answer can be lost after the change was made (the vessel's own reason is quoted as it came); a text goes when the next change of that setting is chosen, and otherwise stays until a page reload. A settings read that is answered after the store's settings were set (by a confirmed change or by another read) is made again and its answer is not applied; a read that fails leaves the ranks and shows why above the first section (`comms-settings-status`), followed by `The ranks shown here may not be the vessel's.`, until a read succeeds. In `BridgeCommunications.tsx` (blocks BC-E1 to BC-E6) a `RankRow` shows the rank chosen last in the shared `Select` while a change runs (`aria-busy`, a `progress` cursor, and not `disabled`, which would drop focus), and the Message History Search goes through `sendWrite`: a station starts a search only when none of its own runs, starting one clears the earlier results and text, and the outcome is the vessel's rows or one text (`comms-search-status`): `The vessel's search found nothing for "<query>".`, `The vessel's answer to the search for "<query>" could not be read.`, `No answer from the vessel to the search for "<query>".`, the crew-scope words without `Nothing was sent.`, or `The vessel answered the search for "<query>" with an error (<status>).`; an answer that arrives after the station closed is not shown. An unpaired surrogate in the query is sent as U+FFFD (the repair below): the base sent no request for such a query, and the text names the query as sent. The markup at idle, the three URLs, methods and bodies, the Search button's look and the DM channel list are unchanged; no log line, setting or stored value changes.

The four files were built twice. The first emission (the contract at c2, oracle `oracle-bf1123-r2`) was the candidate of the candidate review; its staged diff was 554 insertions and 63 deletions (the review's brief). The repair is the contract's c3 (ten pairs, A1 to A10, oracle `oracle-bf1123-r3`), and it changes two files: `BridgeCommunications.tsx` by +4 and -2 lines in `handleSearch` (a comment line and `const query = searchQuery.replace(/\p{Surrogate}/gu, '\ufffd');` above the line that builds the URL, which now encodes `query`, and `query` in place of `searchQuery` in the call of `searchOutcome`) and the test file by +10 lines (case S-5, appended inside the last `describe`); `communicationsSettings.ts` and `useStore.ts` keep their hashes. The Builder applied the repair as three `edit` calls, the Architect's A1 to A3, each OLD once, and the working-tree diff over the staged candidate was exactly the two files, +14 and -2 lines.

| File | At the base (the working-tree CRLF form) | The first emission (oracle `r2`) | At `78ddc6839` (the oracle's `r3` stage final) |
|---|---|---|---|
| `communicationsSettings.ts` (CS, new) | none | as the final | `52409BDB2175F814C7B800ECA6DE09FC6D8120B103D8392F952BAC398E65255E` (4,156 bytes) |
| `useStore.ts` | `B8DAB1D1048DF3EEA4CBAF8F5A00BD66F73B4E8C0CA65BDB342347FDD4EE0EF6` (191,466 bytes) | as the final | `91A619FC3477618E540B10A8BCF6A9B2FD3E1232445BE234AD307A927181542C` (192,698 bytes) |
| `BridgeCommunications.tsx` | `10EE205D7EFC17FE94310122E7530C189C9EFDC03BC1EDB77EE36D13489DB342` (6,728 bytes) | `3E844EEAA16165023722F7D0D283C8099A592A2B520A5667065D6932802BFEC8` (7,867 bytes) | `2E4240013DDE882547A8F1C6049BC36E1158E7B62853B51E8D7B7CF179250415` (8,013 bytes) |
| `BridgeCommunications.bf1123.test.tsx` (TP, new) | none | `1783A0DFED652A2AB597B8DA05BC9D49C7EA297C6BD01D72EBBB9DB81006B94F` (18,276 bytes) | `CAC39F0683D9B2D82CF3082EBA5FA84E315DC324D22A4FF73D7E032DAD823661` (18,914 bytes) |

The base column is the oracle's `base` map (the base's two existing files in the working-tree CRLF form). Neither file is touched by BF-1121 or BF-1122: each blob is the same at `f0386233d`, `71f550a2b` and the merge `852a0af26` (`git rev-parse <commit>:<path>`), and each hash was also read from the same file in the wave-5 merge head's work tree (`71f550a2b`, `speech-hxi-f119`, clean), whose sizes are given. The four final files equal the oracle's stage final at the commit (`Get-FileHash` over the branch's work tree, clean at `78ddc6839`; each file has as many CR as LF, so CRLF) and the hashes the Builder reported after its edits. They equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1116.py` over the wave-5 tree, as the contract's first three commit messages record: 10 production edit blocks, US-E1 to US-E4 and BC-E1 to BC-E6, 0 test-file edit blocks and 2 new files, CS and TP, each SEARCH once; the mutation rows' `old` each once in its emitted file). The ten pairs of c3 change only block BC-E3, the TP block and prose; the delta review read the whole c3 contract (R23's `old` occurs once in `BridgeCommunications.tsx`), and the campaign's runner asserts before it runs (its docstring) that every row's `old` occurs once in its file and that the files start at the oracle's hashes. The type-check oracle (`tsc_oracle.ps1` through `tsc_guarded.ps1`, no gate running, a 2,048 MB cap, the oracle's stage final laid over the build's base in a scratch tree, 4 changed paths) exited 0 in 20.1 s (peak 1,392 MB) at 22:32Z for the first emission (`oracle-bf1123-r2`, scratch tree `speech-hxi-f125`) and exited 0 in 20.3 s (peak 1,383 MB) at 23:40Z for the final emission (`oracle-bf1123-r3`, scratch tree `speech-hxi-f127`); records `w3-prep/tsc-bf1123.txt` and `w3-prep/tsc-bf1123-r3.txt`. The delta review read that the regular expression with the `u` flag and a property escape is accepted by the type check (`ui/tsconfig.json` targets ES2020 and the installed compiler knows `Surrogate`).

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, or the base-measurement wrapper `measure_base_runs.ps1` over it, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's `RESULT` line and `Tests` summary read from the saved logs in `%TEMP%\hxi-capped` and the runner's `vitest-guarded.csv`). Every run but the last row ran beside another lane's broad gate (the guard's first line of each reads `gate running True`) through `vitest_beside.ps1`, under the Architect's `vitest-beside` ruling of 2026-12-23: one guarded run at a time, watched from outside and stopped at the gate guard's first new `WARNING` or `TRIPPED` line (or on its memory or time limit); no run was stopped (each `RESULT` line reads `killed=no`). The last row ran through `vitest_guarded.ps1` alone.

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base, first emission (the orchestrator, `m1-bf1123-base`, 22:03:57Z, 24.4 s, peak 410 MB; TP over the base) | scratch tree `speech-hxi-f116` at `f0386233d` | 1 | 26 failed (26); 6 `not wrapped in act` lines |
| Run A on the base (the orchestrator, `runA-bf1123-base`, 22:04:31Z, 49.2 s, peak 516 MB; Run A's 7 existing files) | the same | 7 | 148 passed; 8 `not wrapped in act` lines |
| Run M1 (the Builder, `m1-bf1123-red`, 22:12:12Z, 24.0 s, peak 414 MB; TP over the base's production files) | the same | 1 | 26 failed (26); the same 26 case ids and first-failure kinds as the orchestrator's run, its stderr file byte-identical to the orchestrator's (sha256 `DCB3D16CC0328C4C582FE8637E6AFEDE346928240D57035C4EE36B88654681E9`); 6 `not wrapped in act` lines |
| Run A (the Builder, `m2-bf1123-runA`, 22:18:01Z, 53.2 s, peak 544 MB; the first emission) | the same | 8 | 174 passed (the base's 148 and the 26); 7 `not wrapped in act` lines |
| Run A (the Builder, `m3-bf1123-runA`, 23:24:14Z, 52.0 s, peak 533 MB; the final emission) | the same | 8 | 175 passed (the base's 148 and the 27); 7 `not wrapped in act` lines, its stderr file byte-identical to the first Run A's (sha256 `7327B3C891DEC0B4719FDDD10DB549B2531B80F4C4AAD9054C373AFF167F2004`) |
| Run M1 on the base, final emission (the orchestrator, `m1-bf1123-base-r3`, 23:28:49Z, 30.6 s, peak 411 MB; the repaired TP over the base) | scratch tree `speech-hxi-f126` at `f0386233d` | 1 | 27 failed (27); 6 `not wrapped in act` lines |
| The test files that read or name `BridgeCommunications.tsx` (the orchestrator, `w3-seam-guards`, 23:38:38Z, 11.5 s, peak 413 MB) | scratch tree `speech-hxi-f126`, the final candidate | 3 | 75 passed |

The Builder's Run M1 on the first emission is exactly the 26 instances of that emission's TP (C-1 x6, C-2 to C-7, K-1 x2, L-1 x4, L-2, S-1 x4, S-2 to S-4), and the final emission's Run M1 adds the 27th, S-5; no case is green on the base. The first failure of each is the assertion the contract's section 4 table names (the Builder's turn 0 gives each case's line and column in TP, and the saved summaries of the orchestrator's two base runs give the same counts by message): 6 x `findByTestId('comms-dm_min_rank-status')` finds no element (C-1's five DM rows, after one request with the chosen rank, and C-2) and 1 x the same for `comms-recreation_min_rank-status` (C-1's play row); 5 x `comms-settings-status` (L-1 x4 and L-2, after the premise that the selects show the store's default); 5 x `comms-search-status` (S-1 x4, after the earlier row showed and a second search was sent, and S-2); 2 x `toHaveValue('commander')` (C-5: the base shows `lieutenant`, because its read answered after the change undoes it; C-6: the station opened again shows `lieutenant`); 1 x `toHaveValue('ensign')` (C-4: the base shows `senior`, because the older answer of the DM change sets both settings); 2 x `expected [ ... ] to have a length of 1 but got 3` (C-3 and C-7: the base sends each choice); 2 x the comparison of the requests (K-1: the base's have no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=`); S-3 at the list of searches (`expected [ ... ] to deeply equal [ Array(1) ]`: the base sends the second query too); S-4 at `expect(screen.queryByText('Warp core status')).toBeNull()` (the earlier row is still there while the second search runs); and, in the final emission only, S-5 at the list of searches (`expected [] to deeply equal [ Array(1) ]`: the base sends no request for a query with an unpaired surrogate) after its premise, that the box holds the typed query (TP line 381, the premise at line 380). The Builder read the premise assertions of every case of the first emission as passing first, and no case failed at its premise. After the four files are in place all 27 cases are green in Run A (175). The contract's section 7 left Run A's peak memory unmeasured: it is 516 MB on the base and 544 MB and 533 MB with the build, under the 1,024 MB cap.

The three test files of the last row are the ones that read `BridgeCommunications.tsx` or name it: `convertedAreas.guard.test.ts` reads it through `?raw`, `singleEntry.guard.ad1308.test.ts` scans every source through a `?raw` glob, and `tokens.test.ts` names `BridgeCommunications.tsx:41` in a comment of its colour table and reads no source (a search of that file for `?raw`, a glob, `readdir` and `readFile` found none). The repair's lines sit below that quoted line.

One difference the build produced: Run A prints 7 `not wrapped in act` lines against the base's 8, in both emissions, with the same stderr file. The AD-944 case of `stations.test.tsx` (`renders personnel/science/command stations, ...`) prints 2 `BridgeCommunications` lines where it printed 3, and the other lines are the base's (2 `BridgeEnvironment` in `BridgeEnvironmentFeed.ad1202.test.tsx`, 2 `ThreadManagement` and 1 `BridgePanel` in that case); the cause of the one fewer was not traced. No line is new in kind: the Builder found no `Unhandled`, `Cannot update a component`, `Warning:`, `Error:` or `communications*` line in the stdout or stderr files, TP's cases print nothing to stderr, and the repaired run has no `URIError` either (the Builder's turn 2). No wait or `act` was added beyond the contract's blocks.

### Campaign of record

The orchestrator's runner `run_rows_spec.py` (not in the repository; a row counts as killed only when each case its cell names fails (an id alone needs one failing instance unless the spec gives a count; the record's `failed_names` lists the instances that failed), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of the killer's test file per row through the watcher beside another lane's broad gate (`vitest_beside.ps1`; the guard's first line of each of the 24 runs reads `gate running True`), the file restored and hashed after each run, on a copy of the final tree in a scratch tree (23:29:58 to 23:36:01Z on 2026-12-23; the second time is when the record was saved; record `campaign-bf1123-r3.json`, console `campaign-bf1123-r3.console.txt`, spec `bf1123-rows-spec.json`). 24 runs: the BASE (TP) passed 27 of 27, and each of the 23 rows of section 6 was killed by every case its cell names; 0 restore failures, no run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 24 records), no run timed out and every run ended as expected; the highest peak was 438 MB (R8 and R19). A row whose killer is a case id alone names every instance of it. The runner needs one failing instance of an id unless the spec gives a count (R16 needs all 6 of C-1, R17 all 4 of L-1 and R22 all 4 of S-1), but the record's `failed_names` shows that every instance failed in each such row (C-1 has 6 instances, L-1 4 and S-1 4); a row whose cell gives a parenthetical (an answer) names the instance it describes (R4's two 500 rows, R5's row with another rank, R18's body with no list). Other cases fail beside the named ones where the mutant takes away something they read too: R16 (the change's status element) fails 9 cases, C-1 x6 and C-2, C-6 and C-7, and R19 (the "found nothing" text) fails S-2, S-3 and S-5. Rows R18 and R23 also print an unhandled error, which the runner records and does not count against the row: R18's mutant raises `TypeError: Cannot read properties of undefined (reading 'length')` for a body with no list, and R23's, which removes the replacement of an unpaired surrogate, raises the `URIError: URI malformed` of the reviewed defect (both read in the saved stderr logs).

The campaign of the first emission (record `campaign-bf1123.json`, 22:21 to 22:27Z, 22 rows and 23 runs, the baseline 26 of 26, every row killed, 0 restore failures, R18 also printing an unhandled error) is kept as history and is not the record: the contract's c3 added case S-5 and row R23, and every row runs the changed test file, so every row was run again.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: the new test file) | none | 27 passed (27) | none |
| R1 | `communicationsSettings.ts` | L-1, S-1 (no answer) | 2 failed, 25 passed (27) | **L-1**, **S-1** |
| R2 | `communicationsSettings.ts` | L-1, S-1 (crew-scope refusal) | 2 failed, 25 passed (27) | **L-1**, **S-1** |
| R3 | `communicationsSettings.ts` | L-1 (not settings) | 1 failed, 26 passed (27) | **L-1** |
| R4 | `communicationsSettings.ts` | C-1 (500) | 6 failed, 21 passed (27) | **C-1**, C-6, C-7 |
| R5 | `communicationsSettings.ts` | C-1 (another rank) | 2 failed, 25 passed (27) | **C-1** |
| R6 | `useStore.ts` | C-5 | 1 failed, 26 passed (27) | **C-5** |
| R7 | `useStore.ts` | C-5 | 1 failed, 26 passed (27) | **C-5** |
| R8 | `useStore.ts` | L-2 | 1 failed, 26 passed (27) | **L-2** |
| R9 | `useStore.ts` | C-2 | 1 failed, 26 passed (27) | **C-2** |
| R10 | `useStore.ts` | C-3 | 2 failed, 25 passed (27) | **C-3**, C-7 |
| R11 | `useStore.ts` | C-1 | 8 failed, 19 passed (27) | **C-1**, C-6, C-7 |
| R12 | `useStore.ts` | C-2 | 4 failed, 23 passed (27) | **C-2**, C-3, C-4, C-5 |
| R13 | `useStore.ts` | C-3 | 1 failed, 26 passed (27) | **C-3** |
| R14 | `BridgeCommunications.tsx` | C-2 | 4 failed, 23 passed (27) | **C-2**, C-3, C-6, C-7 |
| R15 | `BridgeCommunications.tsx` | C-2 | 2 failed, 25 passed (27) | **C-2**, C-6 |
| R16 | `BridgeCommunications.tsx` | C-1 | 9 failed, 18 passed (27) | **C-1**, C-2, C-6, C-7 |
| R17 | `BridgeCommunications.tsx` | L-1 | 5 failed, 22 passed (27) | **L-1**, L-2 |
| R18 | `BridgeCommunications.tsx` | S-1 (no list) | 1 failed, 26 passed (27) | **S-1** |
| R19 | `BridgeCommunications.tsx` | S-2 | 3 failed, 24 passed (27) | **S-2**, S-3, S-5 |
| R20 | `BridgeCommunications.tsx` | S-3 | 1 failed, 26 passed (27) | **S-3** |
| R21 | `BridgeCommunications.tsx` | S-4 | 1 failed, 26 passed (27) | **S-4** |
| R22 | `BridgeCommunications.tsx` | S-1, S-2 | 7 failed, 20 passed (27) | **S-1**, **S-2**, S-3, S-5 |
| R23 | `BridgeCommunications.tsx` | S-5 | 1 failed, 26 passed (27) | **S-5** |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the final merged tree of the branch (the tree at `78ddc6839`, after the first merge of `origin/main`; it holds BF-1121, BF-1122 and BF-1123; the later merge of the main lane's pull request is checked to change no file under `ui/`, so these figures stand for the tree the broad gate runs on, apart from the repair named below): `npx tsc -b` through `tsc_guarded.ps1` (milestone `w23-merged-78ddc6839`, 01:19:51Z on 2026-12-24) exited 0 in 23.1 s (peak 1,355 MB) on that tree, whose `ui/` tree is `435763c135d47183bf6f67e8adc164937b46e85f`. The whole UI suite: shard 1 of 2 passed on it (`run_suite_bf1089.ps1`, one worker, label `w2-suite-s1`, 23:58:31Z to 00:09:39Z on 2026-12-23 and 24: 288 files and 3,629 tests passed in 668.5 s, peak 1,425 MB, the live archive unchanged); shard 2 of 2 passed on it too (`run_suite_bf1089.ps1` through `suite_beside.ps1`, run beside the main lane's gate `bf1124` under their note of 01:59Z on #2173; one worker, label `w2-suite-s2`, 02:05:49Z to 02:16:15Z on 2026-12-24: 288 files passed, 3,402 tests passed and 1 skipped in 622.6 s, peak 1,471 MB, the live archive unchanged), and the two shards' 576 files are all the test files under `ui/src`. After the integrated review (Review, below) the branch's last commit adds two lines to each of two test fixtures and no production file, so its `ui/` tree is `bb7bf9acde3fe60673f6bfc27789c7cc9e2c67a9`, not the one above; on that tree `npx tsc -b` (milestone `w23-fixture-repair-staged`, 02:17:48Z) exited 0 in 22.1 s (peak 1,458 MB), and the two repaired files with this change's own test file passed (3 files, 77 tests, 30.3 s, `vitest_beside.ps1`, 02:16:50Z). CI's `ui-tests` job runs the whole suite on the pull request. The emitted files over the base type-checked at exit 0 for both emissions (What was built).
- **A real browser** (Chromium through Playwright against Vite dev servers on 127.0.0.1:5196, every request answered inside the browser: the settings read and `PATCH`, the DM archive search and the Ward Room reads are stubs, a request to another origin is aborted and the sockets are stubbed; the probe `live-bf1123-probe.tpl.js` at 1280 x 800 and 390 x 844 with reduced motion; the stub vessel holds `lieutenant` for the DM rank and `senior` for the recreation rank; the base is the wave-5 merge head `71f550a2b` in the work tree `speech-hxi-f119`, clean, and the candidate is the scratch tree `speech-hxi-f126`, commit `c75df3391` with `BridgeCommunications.tsx` and its test file replaced by the repaired emission, whose `ui/` shows no difference from the branch's at `78ddc6839` (`git diff 78ddc6839 -- ui` printed nothing there when these notes were drafted) and whose `ui` tree its result note records as `435763c135d47183bf6f67e8adc164937b46e85f`, the branch's; the same port for both; 2026-12-23, the base at about 23:55Z and the candidate at about 23:57Z, the result files saved at 23:56Z and 23:57Z: `live-bf1123-base.result.json` and `live-bf1123-cand.result.json`; screenshots in `chromium-w3`). **Idle** (the contract's section 12, step 1): the station's `outerHTML` (3,899 characters, SHA-1 `fbc656bdc5fa084a8d39d70eb63c7cf073af57e5`, generated ids replaced) and the boxes of the two selects, the search box and Search are equal on the base and the candidate at 1280 px and at 390 px, with one settings read on each: the DM select 141 x 24 at (1044.9, 433) at 1280 px and at (154.9, 433) at 390 px, the play select 141 x 24 at (1057, 519) and (167, 519), the search box 261 x 24 at (922, 605) and (32, 605) and Search 55 x 24 at (1189, 605) and (299, 605); both show `lieutenant` and `senior`. **A failed change** (step 2): with the `PATCH` answered 500 as plain text and Commander chosen at the DM select, the base sends one request, shows no text and goes back to `lieutenant`; the candidate sends one request, goes back to `lieutenant` and shows `The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.` in `comms-dm_min_rank-status`, which fits its element (`scrollWidth` 322 equal to `clientWidth` 322) at both widths with no sideways scroll of the document (1280 of 1280 and 390 of 390); the screenshots show the text as one block under its row with the label and the select on one line at 390 px and at 1280 px. **A rank that waits** (step 3): with each answer held 2 s, Commander and then Senior chosen, the base sends both requests at once (the select still shows `lieutenant` while they run and is not busy); the candidate sends `{"dm_min_rank":"commander"}` only, shows `senior` with `aria-busy="true"` and no `disabled` at about 0.4 s, has sent `{"dm_min_rank":"senior"}` after the first answer and still shows `senior` and busy at about 2.7 s, and shows `senior` with no `aria-busy` at about 5.0 s. **The settings read** (step 5): answered 500, the base shows no text and the candidate shows `The vessel answered the read of the minimum ranks with an error (500). The ranks shown here may not be the vessel's.` (`comms-settings-status`; the screenshot shows it above DM Settings), and both selects show the store's default, `ensign`, on both. **The search**: answered 500, the base shows no text and the candidate shows `The vessel answered the search for "antimatter" with an error (500).`; answered with `{"results":[],"count":0}`, the base shows no text and the candidate shows `The vessel's search found nothing for "warp core".`; with the answer held 2 s and Enter pressed for `warp core` and then for `antimatter`, the base sends both queries and the candidate sends only `warp core`, the Search button is busy on both, and one result row shows on both after the answer. No page error was raised in any run (every `pageErrors` list and `errors` are empty), and the probe's six verdict lines are all true on the candidate (on the base five are false; only `changeSelectBack` is true). **A second round** with the probe extended by three of the four items that the first round did not cover (2026-12-24, the base at about 01:05Z and the candidate at about 01:06Z, the same trees and port, after the main lane's gate had ended at 01:03:35Z; `live-bf1123-r2-base.result.json` and `live-bf1123-r2-cand.result.json`; screenshots `chromium-w3\live-bf1123-r2-*`) repeats the first round's results on the candidate (idle markup equal at 3,899 characters, the same texts, one request at a time, all six verdict lines true) and adds three things. **Idle with one search result shown** (step 1, second part; `warp core` answered with one thread): the station's `outerHTML` (4,301 characters, SHA-1 `e6b6d0aad20c54ad1f2e0808125e91b51b615132`) and the boxes of the search box and Search are equal on the base and the candidate at 1280 px and at 390 px, with no status text. **Focus** (step 2): after the `PATCH` answered 500 the DM select is still the focused element on the base and on the candidate, at both widths. **The unbroken query of 300 characters** (step 4), answered with `{"results":[],"count":0}`: the base shows no text and the candidate shows `The vessel's search found nothing for "xxx...".` with the whole query, which wraps (84 px high) and fits its element (`scrollWidth` 322 equal to `clientWidth` 322), with no sideways scroll of the document (390 of 390 and 1280 of 1280). **The two Playwright specs** (step 6, `ui/e2e/ad1202-bridge-stations.spec.ts` and `ui/e2e/ad1202-bridge-shell.spec.ts`, run with `playwright.ad1202.config.ts`, Playwright 1.60.0, one worker, its own dev server on port 5193) first gave no evidence and then passed. In the build's work tree (`speech-hxi-f126`, whose `ui/node_modules` is a junction to `speech-hxi-3b\ui\node_modules`) the 8 tests that ran in the first 6 minutes (the `w390` project, about 45 s each; 01:09:30Z on 2026-12-24, the run stopped at about 01:16Z) all failed at their first step, `openApp`, which waits 45 s for the store's `connected` flag (`ui/e2e/ad1202-bridge-stations.spec.ts:162`), and two of them (`Shutdown: Escape takes back an armed confirm; one confirmed request, busy while it runs` and `Communications Expand loads channels`) failed in the same way on the wave-5 merge head `71f550a2b` (01:16:08Z to 01:17:42Z), so the failure did not come from this change. The Architect (one read-only consult, `w23-e2e`, 01:21:42Z to 01:23:36Z, `architect-w23-e2e.out.txt`) ruled that this departure from step 6 was not acceptable and read the cause: with a junction the real path of Vite's client env module is served under `/@fs/`, and both specs allow only `/node_modules/vite/dist/client/env.mjs` (`ad1202-bridge-stations.spec.ts:26` and `ad1202-bridge-shell.spec.ts:41`), so the specs' isolation denies the read, the app never boots and `window.__store` is never set; the cause was not reproduced here, and #2034 F325 carries it. The specs were then run in the Playwright lab tree (`D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, a real install of Playwright 1.60.0) after `tools\sync_lab_s4.ps1` made its `ui/src` and `ui/e2e` identical, by SHA-1 of every file, to the branch's at `78ddc6839` (966 and 51 files; log `lab-sync-w23.log`): **40 passed** (the four viewport projects, 10 tests each), exit 0, 84 s, 01:24:07Z to 01:25:31Z. Screenshots of an earlier Chromium run over the first emission (22:37Z to 22:41Z, named like these) are in `chromium-w2`; the Architect's request of the repair records that run as showing the station's texts and one request at a time, and no result file of it is saved, so the record of the final emission is this run. A routed stub cannot show a real vessel's answer; what the HXI shows after it loses its socket was not read here, and the contract's optional live check, which is the Captain's (a search for a nonsense word, a search for a word in a DM, and a rank check before a restart that was planned anyway), was not run.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading, a candidate review of the built diff, and a delta review of the repair.

- **Round 1** (the whole contract, frozen at `e1bce5ba7`, about 21 minutes): `NOT READY`, six findings, `Size findings: 0`. R1 (P2): the queue's loop ends with `next = asked === sent ? null : asked`, so with Commander in flight a choice of Ensign and then Commander again leaves nothing to send, which the rule ("a rank chosen while a change runs is sent when the answer is in, and only the last") and one comment did not say; C-3 used three distinct ranks and missed it. R2 (P2): the live check noted the rank the select shows, but before the first settings read is answered the selects show the store's default and nothing on the page shows that the read is done, so a Captain could "restore" the default on a vessel that held Senior. R3 (P3, injected-only): a change is confirmed only when the answer carries both settings as strings, while section 2 item 3 said the requested setting alone. R4 (P4): "reads its settings once each time it opens" and "a read that overlapped a change is made again" did not match the code, which reads again when the store's settings were set while the read ran. R5 (P4): "one search runs at a time" and "a failed change, read or search says so" left out that the search state belongs to a mounted station and that an earlier queued change's text and an unmounted search's outcome are not shown. R6 (P4): the comment on `sendRankChange` said no text says "refused", but the crew-scope words do. The reviewer's disposition was to fix R1, R2, R4, R5 and R6 and to file R3. The Architect (one read-only consult on `claude-opus-5-6`, 3 minutes; design held) upheld all six and repaired the contract with 28 old-to-new pairs, `4a913a192`: for R1 it kept the code and corrected the rule, the comments and the DECISIONS text (its option (a); sending the rank chosen again a second time would put the second request out before the text of the failure shows) and added case C-7; for R2 the live check reads the vessel's own value from a second tab (the settings route has no crew-scope check) and skips the action when that value is not shown; for R3 the contract now says that a change is confirmed only when the answer carries both settings, which the route always answers (`routers/system.py:465-488`), with no code change and no row; R4 to R6 as the reviewer described.
- **Round 2** (the delta of the first repair, 17 hunks, 52 insertions and 26 deletions; 864 s): `NOT READY`, `Size findings: 0`, two findings. F1 (P2, ordinary reach): the live check's first action could end with the vessel on the other rank: with the noted rank Ensign (the store's default before any settings read is answered), a successful change to Commander and a failed restoring write leave the second tab on Commander, and the instruction to reload the page and choose Ensign again then picks an option the select already shows, which sends nothing, so the action finishes with no closing check. F2 (P4, injected-only, inherited): "no text says refused except the crew-scope words" while a reason the vessel names is quoted as it came (`unconfirmedNote` inserts the route's detail unchanged). Everything else the reviewer traced held: the queue rule in five hand-traced sequences (A-B-A confirmed, A-B-A failed or unanswered, never settled, A-B-C, and A-B with A answered and then A again), C-7 and the mutation rows, the confirmation rule, the 17 hunks mapped to the Architect's 28 pairs, and the counts and hashes. The Architect (one consult, 2 minutes) removed the restoring write instead of repairing it, because every path that ended wrong came from putting the rank back through the select under test: the rank check moves into the optional action around a planned restart, where the restart drops the change because the route holds a rank in memory only (`routers/system.py:483-488`, section 9 row 2), and the action ends in a condition the reader can verify (a new tab on `/api/system/communications/settings` shows the rank in the vessel's config file; otherwise the action is not finished and the main lane is told); and it qualified the "refused" claim in both places with no new row (the handler's own reasons are the two `Invalid rank. Must be one of: ...` strings, which do not contain the word). Five pairs, `ccaee6604`.
- **Round 3** (the delta of that repair, 3 hunks, 9 insertions and 9 deletions; 588 s): `READY`, `Size findings: 0`, no finding and no new follow-up. F1 is resolved: the new action 3 is true of the code (a rank the vessel accepts is held in memory only, a restarted process loads its config file, and the Bridge's shutdown answers before the process exits, which the instruction "when its process has ended" handles), every failure path of the action closes, and its finish condition does not depend on the route staying ungated. F2 is resolved: the "refused" claim is now limited to the HXI's own words (the crew-scope refusal's `CREW_SCOPE_TOKEN_REFUSED`; neither handler reason contains the word). Every hunk was paired with the Architect's A1 to A5, and only `communicationsSettings.ts` (the comment of A4) and `hashes.json` differ between the c1 and c2 emitted directories.
- **The built candidate** (the staged diff of the first emission in the Builder's scratch tree, tree `18d3a455197cf1b1ad4559b10c5b6515dfed107a`; 742 s): `NOT READY`, `Size findings: 0`, one P3. In block BC-E3 the search handler evaluated `encodeURIComponent(searchQuery)` outside any `try`; for a string with an unpaired UTF-16 surrogate it throws `URIError`, which rejects the async handler before the request, the clearing of the earlier results and the status text (so the earlier results stay, with no text), where the base had the whole handler inside a `try` that swallowed it. The reviewer classified it as an introduced regression reachable only by an injected malformed string (a paste or an input method; no ordinary-keyboard reproduction was claimed), found by reading and searching, and held that it needs repair because it regresses the base's exception handling. Its other properties held (the repeated read, the per-setting queue and its end, `sendWrite` and `readJson` not rejecting, the texts, the staged diff being exactly the four paths with the four sha256 equal to the stage final, the real-Bridge tests and both text readers, TP's reset of the three store fields); it did not execute any test, build or browser.
- **The Architect's ruling** (call `w3-r4`, one read-only consult on `claude-opus-5-6`; the request was saved at 22:48Z and the answer at 22:53Z): the orchestrator's own two lists (fix an ordinary-reach finding or a repair's regression; record an injected-only finding of P2 or lower that is not a regression) did not settle a regression of the base that no repair introduced and that only an injected input reaches, so it was asked. `Ruling: repair`, its option (b): each unpaired surrogate is replaced by U+FFFD before the query is encoded, and the same query goes to the text, so the text names the query as sent. Ranked below it: (a) a `try` around the URL with a sixth text, a branch and an early return; recording it, which leaves section 2 item 6 untrue for this input; (c) wrapping the whole handler, which hides later faults; and `URLSearchParams`, which encodes a space as `+` where K-1 and S-3 pin `warp%20core`. The rule it states: repair an injected-only P3 regression against the base when the fix stays inside a line the contract already rewrites and adds no new outcome; otherwise record it with its reach. Ten pairs (A1 to A10): the two lines of BC-E3, case S-5 and its row of the section 4 table, the counts (27 instances, M1's 27 red), row R23, and the wording of section 2 item 6 and section 10 property 7, `c5b8a7d69`. Before the delta review the orchestrator ran a Node probe over pure string expressions (23:31Z; eight inputs, listed in the delta review's brief): `encodeURIComponent` throws `URIError` for every input that holds an unpaired surrogate and for neither of the two valid ones, and the replaced string never throws, keeps each valid pair and has U+FFFD in place of each unpaired surrogate.
- **The delta review** (the repair: the unstaged working-tree diff of the Builder's scratch tree, +14 and -2 in two paths, and the contract's c3 over c2, 1 file, +21 and -7; 564 s): `READY`, `Size findings: 0`, no finding ("Must fix before commit: none found"). Its ten properties held: the pattern replaces unpaired high and low surrogates (reversed and doubled ones included) and keeps valid pairs (one permitted pure-expression `node -e` printed `/api/wardroom/dms/archive?q=warp%20%F0%9F%9A%80%20%EF%BF%BD`); a query with no unpaired surrogate gives the same URL, request and texts; the same `query` reaches the URL and every text, and the box keeps what was typed; S-5 asserts the typed value first and leaves no held request, timer or listener; the c3 contract's BC-E3 and S-5 equal the working files, R23's `old` occurs once and its killer is S-5, there are 23 rows and no stale `26`, `22 rows` or `174`; the toolchain accepts the expression (`ui/tsconfig.json` targets ES2020, and it found no lint configuration under `ui/`); the added lines match none of the scans of `convertedAreas.guard.test.ts` or `singleEntry.guard.ad1308.test.ts`, which a repository-wide search found to be the only readers of the file as text; the working-tree diff is exactly the two paths and the four files equal the stage final; the repair adds one binding (`query`, used twice) and no import, state, branch, log, timer or listener; and the station has no other user-text encoding path. It did not run a test, a build, a server, a browser or the campaign.
- **The integrated review** (the three changes together at `4049b97e4`; each of them had been reviewed only over its own staged diff, never together; one read-only `Diff Reviewer` on `gpt-6.1-sol`, 573 s, by reading and searching; its brief named seven properties about how the three changes accept each other): `NOT READY`, `Size findings: 0`, one P3 in this tree and one inherited P3 that BF-1122's notes already record. **The P3:** `BridgeSystemComms.ad1202.test.tsx` and `BridgeEnvironmentFeed.ad1202.test.tsx` mount the Communications station and put `communicationsSettings` back between cases in their `resetBridge()` helpers (lines 36 and 115), but not the two fields this change adds, `communicationsReadNote` and `communicationsRankChanges`, which the station reads (`BridgeCommunications.tsx:19` and `:58`). The reviewer found that the current cases return valid settings and do not change either rank, so it found no existing case demonstrating contamination or failure, and held that the reset contract omitted state that the mounted consumer reads. The contract's section 5 had noted that two test files put the field back between cases, and its tests did not carry that to the new fields. The orchestrator confirmed the finding by reading both helpers and by a search of the three field names in the `*.test.tsx` files under `ui/src` (five lines in three files, and only `BridgeCommunications.bf1123.test.tsx` resets all three). The repair is the branch's last commit: two lines in each helper, the same two lines as `BridgeCommunications.bf1123.test.tsx:82-83`. The inherited P3 (an HTTP-OK Approve answer with no readable message still reads `no answer from the vessel`; `buildQueueApprove.ts`, pinned by `BuildQueueApprove.bf937.test.tsx`) is BF-1122's recorded finding. **Properties 1, 3, 5, 6 and 7 held:** the shared names and signatures (`sendWrite`, `unconfirmedNote`, `threadLockNote`, `crewScopeRefusal`, `VesselAnswer`, `copyText`) are used as defined and no import cycle exists; the three code commits' file sets are disjoint, so no two changes edit the same line, and the mounts in `App.tsx` and `stations.tsx` are unchanged; the five real-Bridge test files' `fetch` stubs accept the shared helper's request init and none of their queries can match a new status element; every added export has a consumer, with no new log line, listener or timer beyond the contracts'; the diff against `origin/main` is the 27 files and nothing under `src/`, `tests/`, `scripts/`, `config/` or `.github/`. Property 2 (the store) is the P3: otherwise the store carries BF-1120's regions and BF-1123's four blocks and no other change edits `useStore.ts`. **Property 4 (the text readers) held for the production files only:** the converted-areas guard scans `BridgeSystem.tsx`, `BridgeCommunications.tsx` and `BridgeCards.tsx`, and the single-entry guard's glob covers all 13 changed production files, but the seven changed test files are outside both scans by design. The reviewer ran no test, build, server or browser and did not check shard 2 or CI. The delta review of the repair and the checks of the final tree (`npx tsc -b`, the two repaired files) are recorded in the pull request.

### Departures

None from the contract's blocks. The four files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, three turns: the first build in about 12 minutes, the repair and the repair run) applied the blocks and returned no finding against the contract or the tree, no departure and no comment of its own. Its readings: BC-E2's REPLACE ends with an empty line, so it passed a `new_str` that ends with a line ending (the sha256 matched); Run A's `-Files` are the contract's eight files, relative to `ui` and comma-joined; and, in the repair, the one comment line is the Architect's text. The browser check follows the contract's section 12 in full: steps 1 to 5 in the orchestrator's own Chromium probe (two rounds) and step 6, the two Playwright specs, in the Playwright lab after a first attempt in the build's work tree failed on the base as well. That first attempt was a departure from step 6; the contract says that a departure goes to the Architect before the merge, and the Architect ruled that it was not acceptable and named the cause (the browser item above); it is carried as #2034 F325 (found by this change's live check; the specs cannot boot the app in a work tree whose `ui/node_modules` is a junction).

### Findings recorded

- **Nothing from the reviews is left to file.** Every finding of the six reviews was repaired, in the contract or in the code: round 1's R3 (injected-only, P3) in the contract's words with no row, round 2's F2 with no row, the candidate review's P3 in the code, and the integrated review's P3 in the two older fixtures; round 3 and the delta review returned none, and the integrated review's other P3 is BF-1122's recorded finding (inherited, in its notes). (Read in the round 1 report, the four summaries and the integrated review's report.) The one finding of the build itself comes from its live check (the next item).
- **The contract's section 9 rows, to file on #2034 after a duplicate search:** 1. The DM channel list shows a failed read as an empty one: `refreshWardRoomDmChannels` (`useStore.ts:2730-2738`; `:2721-2729` in the contract's anchors) drops a non-OK answer and a rejection, and the station then says "No DM activity yet."; `BridgePanel.tsx`, `ProfileInfoTab.tsx` and `WardRoomPanel.tsx` use the same action (the round 1 report adds two more consumers of the read, `IntentSurface`'s count and `WardRoomThreadDetail`); the read also sends no token. For a later HXI wave. 2. A minimum rank changed on the Bridge is held in memory only: the handler assigns `runtime.config.communications` and writes nothing else (`routers/system.py:474-488`; the assignments are at `:482` and `:487`), so a restart goes back to the configured rank and the HXI does not say so. A vessel change, for the main lane. 3. The archive search is narrower than its name: it reads at most 200 threads of each DM channel (`routers/wardroom.py:228`) and compares a thread's title and body, not its replies (`:226-240`); with no Ward Room running it answers an empty list, so the new text says that the vessel's search found nothing and not that no message exists. A vessel change, for the main lane.
- **From the live check, to file on #2034 after a duplicate search (the Architect's ruling `w23-e2e`, `architect-w23-e2e.out.txt`): isolated browser specs cannot boot the app in a work tree whose `ui/node_modules` is a junction** (P3, test hygiene, pre-existing): Vite serves its client env module from the package's real location under `/@fs/`, the specs' `assetPaths()` allows only `/node_modules/vite/dist/client/env.mjs`, so the isolation denies the read and every test times out before any assertion (in the `ad1202` pair at the 45 s wait for `connected`, `ui/e2e/ad1202-bridge-stations.spec.ts:162`); the failure looks like a socket fault and says nothing about the change under test. The Architect counted seventeen specs with the same allow-list and five that already allow the real path (`ad1312s4-administration`, `bf1010s2-fault-close-focus`, `bf1027-one-call-speaker`, `bf1029-speech-model-status`, `bf1064-pending-focus`); CI runs no Playwright. Found here: 8 of 8 tests failed on the candidate and 2 of 2 on its base `71f550a2b`; in the lab tree (a real install) 40 of 40 pass. Until it is repaired, run these specs in a tree with a real `node_modules`. Owner: the HXI test-hygiene change that takes F293 to F296, with F35c (the same allow-list): one shared `assetPaths` in `ui/e2e/_helpers.ts`.
- **For the main lane (security, the class of F277 and F301):** `GET` and `PATCH /api/system/communications/settings` and `GET /api/wardroom/dms/archive`, which returns the text of the crew's DMs, declare no `Depends(require_crew_scope)` (`require_crew_scope` is used in `routers/system.py` only at `:500`, the notification context route, and not at all in `routers/wardroom.py`, by a search of both files when these notes were drafted); the HXI now sends the token for all three, so they can take it once a `ui/dist` built from this change is in use. `GET /api/wardroom/dms` needs row 1's HXI step first.
- **Settled here, to tick on #2034:** F39's rank changes, its last part, so F39 is done; and F43.
- **Stated limits** (the contract's sections 2, 8, 12 and 14): a request is not cancelled and has no time limit here, so while a change does not end its select stays busy, no rank chosen after it is sent, and a page reload clears that state; a second tab or device can still change the same setting, and this page shows it when the station next reads the settings; the station reads its settings each time it opens (before the first read is answered the selects show the store's default, `Ensign (all crew)`) and repeats a read only when the store's settings were set while it ran; a change's text stays until the next change of that setting or a page reload, and the text of an earlier answer is not shown when another rank is then sent; a station's search state goes with it, so when the station closes first the answer is not shown and a station opened again can start another search before that answer arrives; a search with a blank box does nothing, and the results keep their look and carry no count (a result count and a time limit for a request that never ends were considered and deferred); and an error answer and a rank that waits its turn cannot be shown on demand on a live vessel.
