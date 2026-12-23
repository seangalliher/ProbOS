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
