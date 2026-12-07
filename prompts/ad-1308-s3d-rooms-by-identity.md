# AD-1308 slice 3d: rooms by identity (group-room links checked against the server; Copy link for every room; the Ward Room as a destination)

**One line.** Every open room gets a link. A room with a thread override, whether a group, a task room or a 1:1 opened from Conversations, is addressed by `#view=room&thread=<id>`. The reader asks the server whether the thread exists before it opens anything: found opens it, missing clears the link, unreachable leaves the link alone. The Ward Room becomes a `DestinationRef` kind, and the Bridge and `#view=wardroom` open it through `navigate`.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. Rows: #2034 F29, F63, F65; F66 (first extension only). The PR says `Refs #1363.` Whether it also closes #1363 is the orchestrator's call after the merge (3d is the last cut of slice 3; the issue's other slices decide). |
| Plan | `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md`: S3-D2, S3-D11, S3-D12, section 3 (3d), section 4.3 (binding), section 7. Where this contract departs from the plan, section 26 (drift) says why, with evidence. |
| Status | **Built** (2026-12-06): M0 to M4 are done; section 28 (the build notes) records where the build departed from this contract. Drafted as: ready to build; 3a, 3b and 3c are in `main` (#2085 merged 2026-12-06 14:30Z, `0fc70286`). |
| Verified against | `0fc70286176ffee54a09e2c63f58b09a7aba81f9` (merge of #2085), 2026-12-06, with Read, Grep, Glob and `git` only. No test, build or install was run. `gh` was not used (section 25). |
| Numbering | No new AD: the slice is AD-1308's. AD ceiling **AD-1431** (`scripts/ad_ceiling.py`, 2026-12-06, from GitHub issue titles: 1675 issues, not truncated; next AD-1432). No BF. New follow-ups start at **F130** (F118 to F129 are on #2034 comment 7459078034). |
| Estimated tests | **65 new Vitest cases** in 8 new files (section 6). **7 pin changes** (5.5): three Copy link expectations, one address-sync expectation, one test title, the single-entry guard's detector (strengthened) and the shared isolation helper (additive). **1 isolated Playwright spec**: 6 tests in 3 projects. |
| Scope | UI only, plus one additive change to the e2e isolation helper. No backend change (`GET /api/threads/{id}` exists). No store field, persisted key, dependency or CSS file. |

---

## 0. The slice (quotable)

> AD-1308 slice 3d: rooms by identity.
>
> **Every room has a link.** A group room, a task room, or a 1:1 opened from Conversations now has a Copy link in its title bar, like a crew member's 1:1 quarters. The address bar follows the open room, so a reload reopens it.
>
> **A link to a room that no longer exists opens nothing.** Before opening a room from a link, the HXI asks the server for that room. If the server says the room is gone, nothing opens and the room part of the address is cleared, instead of an empty room. If the server cannot be reached, nothing opens and the link stays, so a later reload can still open it.
>
> **The Ward Room is a destination.** The Bridge's Communications station and the `#view=wardroom` link open the Ward Room through the same address-by-identity path as quarters and rooms. On screen it opens exactly as before.
>
> **The tray app and the phone** open a room link in their conversation pane, after the same check.
>
> **Not in 3d:** a visible notice when a link cannot open (F130), the Ready Room, department spaces and the Holodeck (F66, F82), and links to Ward Room channels (F135).

---

## 1. Problem (anchors read at `0fc70286`)

1. **A room reference opens as given (F29).** `openDestination` opens any `room` reference (`destinations.ts:53-55`), and there is no link form for one. A stale thread id would open an empty room.
2. **Only a 1:1 without an override has a link (F63).** The Copy link control and the address sync share one gate, `crewRoomIdOf`, which is null for every room with a thread override (`roomUrl.ts:70-73`; `AgentProfilePanel.tsx:406-408`, `:543`). A group, a task room, and a 1:1 opened from Conversations (`ChatsPanel.tsx:384` opens every row with an override) have no link. The sync strips the crew link when a group room opens (`roomUrl.ts:106-110`; pinned by `roomUrl.ad1308s2.test.ts:215-229`).
3. **`''` and `null` are the same room key (F65).** `roomKeyOf(a, null)` and `roomKeyOf(a, '')` are both `a\n` (`host.ts:69-71`), while `crewRoomIdOf` tells them apart (`roomUrl.ts:72`). Nothing refuses an empty thread id where navigation state is admitted (`destinations.ts:53-55`). Injected-only: the single-entry guard proves `openDestination` is the only caller of `openGroupChatThread` outside the store (`singleEntry.guard.ad1308.test.ts:14-18,46-49`), and no producer is known to pass `''` (absence 2).
4. **The presence read cannot tell missing from unreachable.** `getThread` returns `null` for a 404, any other non-ok status, a network failure and a malformed body (`threadApi.ts:571-584`). The endpoint answers 404 for an unknown thread and 503 when the store is unavailable (`src/probos/routers/threads.py:363-369`, `:38-41`).
5. **The Ward Room is opened by three direct store calls (F66, S3-D12).** `stations.tsx:101` (Expand) and `:112` (the Ward Room action, which the command palette also runs through `paletteCommands.ts:23-26`) and `deepLinkView.ts:80` each call `openWardRoom()` themselves. No call passes a channel (absence 4).
6. **The isolated browser harness cannot answer a 404 or an explicit failure.** A fixture's answer is fulfilled with status 200 (JSON, or `text/plain` for a GET); any other answer falls through to the denial (`e2e/_helpers.ts:195-227`). The tri-state cannot be tested in a browser without a helper change.

---

## 2. Solution

- **`readThreadPresence(threadId, signal?)`** (new, `threadApi.ts`): one `GET /api/threads/{id}`, as `getThread` sends it. Answers `found` (with the thread), `missing` (404) or `unavailable` (anything else). Never throws. `getThread` is unchanged.
- **One room address.** `roomUrl.ts` gains `roomAddressOf(state)` (a 1:1 without an override is `crew`; any override is `room`; closed is null), `buildRoomLink`, `roomHash` and the link rule `isLinkableId`. The address sync and the Copy link control both use `roomAddressOf`. The room keys `view`, `agent` and `thread` are written and stripped together.
- **One room-link reader.** `destinations.ts` gains `parseRoomDeepLink` and `applyRoomDeepLink`, the twin of `applyCrewDeepLink`: it waits for the roster, reads presence once, then on `found` hydrates the thread and presents `{ kind: 'room', hostId, threadId }`, with the host chosen by the Conversations rule (`hostAgentId`, `chatFilters.ts:78-80`). The full App's readers run it with `openDestination`; Compact's and Mobile's run it with their `deferred()` presenter.
- **Admission (F65).** `openDestination` and `presentInConversationShell` refuse a `room` or `wardroom` reference whose ids are outside the id domain, with the new outcome `invalid`, and write nothing.
- **The `wardroom` kind.** `{ kind: 'wardroom'; channelId?: string }`, opened through `openWardRoom`. `stations.tsx` and `deepLinkView.ts` go through it; the single-entry guard covers `openWardRoom` too.
- **The harness** gains two fixture answers, a status and an abort, so the browser spec can serve found, missing and unreachable exactly.

Heavier designs rejected:

| Rejected | What it would add | Why 3d does not need it |
|---|---|---|
| A host id in the link (`#view=room&host=a&thread=t`) | The link would name who renders the room | The host is derived from the thread when it is read, as Conversations does (`ChatsPanel.tsx:379`). A host in the link goes stale when participants change. Identity only, as Matrix addresses a room by its id. |
| A backend existence or membership endpoint | A purpose-built route | `GET /api/threads/{id}` answers exactly found or 404 (S3-D11: no backend change). |
| A notice or toast for a link that cannot open | A new surface | No notice surface exists for crew links either (`onCrewLinkOutcome`, `roomUrl.ts:144-150`, writes the address only). Recorded as F130. |
| A retry when the read was `unavailable` | A timer or a reconnect hook | The link is kept, so a reload reapplies it. Recorded as F132. |
| Copy link on every row of the Conversations list | A second writer surface | One Copy link per open room is what S3-D11 asks; the list's rows open rooms, they do not share them (S3d-D6). |
| Changing `roomKeyOf` to keep `null` and `''` apart | A second fix for F65 | Admission at the only producer removes `''` from the state (S3d-D4); `roomKeyOf` keeps its meaning for the host (`host.ts:75`). |

---

## 3. Decisions (3d-specific; the slice-wide ones are S3-D1 to S3-D12 in the plan)

"Architect" marks a decision this contract makes that the plan did not.

| # | Decision | Reason |
|---|---|---|
| S3d-D1 | **No split (Architect).** The drafting count is 65 named cases (section 6), under the plan's threshold of 80. If a round-three brake splits the slice, the cut is 3d1 = M2 and M3's Copy link (rooms by identity, F29, F63, F65) and 3d2 = the `wardroom` kind (6.6, pin P5, P6, L4). | The two halves share only `destinations.ts`'s type and outcome. |
| S3d-D2 | **The presence reader (Architect, within S3-D11).** `readThreadPresence` is a new export beside `getThread`, with the same request (`/api/threads/${encodeURIComponent(id)}`, the signal passed only when given). 404 is `missing`. A 200 whose body is an object with `id === threadId` and `participants` an array of strings is `found`. Every other answer (another status, a rejection, an abort, unparsable JSON, another id) is `unavailable`. `getThread` and its consumers (`ChatsPanel.tsx:375`, `ProfileChatTab.tsx:793`, `LiveToolProgress.test.tsx:185-209`) do not change. | A new function keeps the AD-971 re-hydration path and the progress path exactly as they are. Checking the id and the participants keeps a malformed answer from reaching `hostAgentId`, which iterates `participants`. |
| S3d-D3 | **When the reader runs, and where each outcome goes (Architect).** A room link is applied at boot and on each `hashchange`, never on the sync's own `replaceState` writes (no event). It waits for the first non-empty roster (the host rule needs it, as the crew link does, `destinations.ts:145-159`), then reads once. **found:** the thread has a crew host in the roster (`hostAgentId`): `setChatThread(thread)`, then present `{ kind: 'room', hostId, threadId }`; outcome as the presenter answers. Found with no crew host (the main chat and the Ship's Computer thread have empty rosters, `threads/__init__.py:109-119`): `invalid`, nothing written. **missing:** `unknown_room`, nothing written. **unavailable:** `unavailable`, nothing written. The full App clears the room keys for `unknown_room` and `invalid` and keeps them for `unavailable`; Compact and Mobile write nothing for any outcome (S3b-D9). The cleanup (the next `hashchange`, the unmount) aborts the read and suppresses the outcome. | S3-D11's three outcomes, plus the case the endpoint cannot see: a thread that exists but has no one aboard to host it, which Conversations also refuses to open (`ChatsPanel.tsx:380`). |
| S3d-D4 | **Admission (F65; Architect on the bound).** A `room` reference is admitted when `hostId` and `threadId` each pass `validRoomId`: a string of 1 to 256 characters with no control character (U+0000 to U+001F, U+007F). A `wardroom` reference's `channelId`, when present, passes the same rule. A refused reference answers `invalid` and calls nothing, in both presenters. `crew` admission is unchanged (roster membership; `''` is already `unknown_agent`, `destinations.ad1308.test.ts:71-75`). | 256 is the widest bound any producer already checks (the notification reader, `threadApi.ts:54-57`); every other producer is narrower (WorkBoard 128, `WorkBoard.tsx:105-107`; server-minted ids are 32-hex uuids or the two sentinels, `threads/__init__.py:118-119,258`). So no producer's id is newly refused (absence 2). The link rule (S3d-D5) stays narrower: an id the address carries is at most 128 characters. |
| S3d-D5 | **The address follows every room (Architect).** `roomAddressOf` gives `{ kind: 'crew', agentId }` for a 1:1 without an override, `{ kind: 'room', threadId }` for any override, and null when closed. The sync writes the address's form when its id passes `isLinkableId` (`validCrewLinkId` and well-formed UTF-16: the rule `isLinkableCrewId` applies today, `roomUrl.ts:66-68`), and otherwise strips a room or crew link still there. Writing a form removes every `view`, `agent` and `thread` segment and appends the new pair; stripping removes them only when `view` is `crew` or `room`. A `#view=wardroom` hash is never touched. | The plan's live check ("copy a group room's link, reload, it opens") and the 1:1 rule since 2a (S2-D8): the address names the room on screen. Without it, a room link the Captain opened would stay in the address after the room closed. Pin P4 (`roomUrl.ad1308s2.test.ts` 6.2-11). |
| S3d-D6 | **Copy link lives in the quarters' title bar, for every open room (Architect: the surfaces).** The control at `AgentProfilePanel.tsx:543-555` renders when `roomAddressOf` gives an address whose link `buildRoomLink` can build; nothing else about it changes (name, title, position, status and the manual field). No Copy link is added to Conversations' rows, to Compact or to Mobile. | One writer per open room. Compact and Mobile are readers only (S3b-D9); the list opens rooms. |
| S3d-D7 | **A malformed room link is not a link.** `#view=room` with a `thread` that fails `isLinkableId`, or with no `thread`, parses to null: no request, no outcome, the address is left as it is (the crew reader does the same with a malformed `agent`, `destinations.ts:91-97`). The next room the Captain opens replaces those segments (S3d-D5). | The admission point for state is the presenter (S3d-D4); a reader that cannot parse a link has nothing to admit. |
| S3d-D8 | **A link read that settles after the open room changed opens nothing (Architect).** `applyRoomDeepLink` records the room identity (`activeProfileAgent`, `activeProfileThreadId`) when the read starts. If it differs when the read settles as `found`, the outcome is `unavailable` and nothing is written. In Compact and Mobile the `deferred()` presenter's epoch does the same job (3b section 28 item 1). | 3b's M2 review found that a late link replaced a newer pick. The guard covers rooms only (F136). |
| S3d-D9 | **The `wardroom` kind (S3-D12 as written).** `openDestination` calls `openWardRoom()` with **no argument** when `channelId` is absent and `openWardRoom(channelId)` when it is present, then returns `opened`. `presentInConversationShell` answers `unavailable` for it (Compact and Mobile have no Ward Room) and writes nothing. The Expand keeps setting the channel view first (`stations.tsx:100`). The single-entry guard adds `openWardRoom` (pin P6). | No argument keeps `stations.test.tsx:229` (`toHaveBeenCalledWith()`) true. `channelId` has no producer at `0fc70286` (absence 4); it is kept because S3-D12 binds the kind's shape, and is pinned by 6.6-2 and 6.6-3 (F135). |
| S3d-D10 | **Archived rooms open from their link (Architect).** The endpoint returns archived threads (`threads/__init__.py:342-347` has no archived filter), so they read `found`. | The room exists and its history is readable. Conversations hides archived rooms from its list, so a link is the only way back; F131 records it for the room-state model (F82). |
| S3d-D11 | **The harness answers a status and an abort (Architect).** `_helpers.ts` exports `fixtureStatus(status, json)` and `fixtureAbort(errorCode)`. A fixture that returns one is fulfilled with that status and JSON, or aborted with that Playwright error code, and recorded in `deliveries`. Every other answer behaves exactly as today. | The tri-state needs a 404 and a failure that are fixtured, not denied, so the spec can still require that every thread read is fixtured (section 9) and that `escapedHttp` is empty. |
| S3d-D12 | **The research study is committed (the plan, section 5).** `D:\ProbOS\reports\Rooms in agent frameworks.md` is copied verbatim to `docs/research/rooms-in-agent-frameworks.md` in M4, with a two-line header naming its source and the Captain's comment 7403559180. | The plan names 3d as the cut that cites and commits it. Only the one file was found under `D:\ProbOS\reports` (section 26, drift 11). |

**Captain conditions:** none. All of this is presentation and navigation inside #1360. No control is weakened, no authority is widened (the read is the one Conversations already makes), no backend contract is designed, and no recorded Captain decision is reversed. **The one he is most likely to overrule:** S3d-D5 (the address now names group and task rooms too, so a reload reopens them). Reverting it is one condition in the sync, plus pin P4.

---

## 4. Contracts

### 4.1 `ui/src/components/sidebar/threadApi.ts`

```ts
/** AD-1308 S3d (S3-D11): what the server says about one thread. */
export type ThreadPresence =
  | { kind: 'found'; thread: AD791aChatThreadView }
  | { kind: 'missing' }       // 404
  | { kind: 'unavailable' };  // any other status, a rejection, an abort, or a malformed answer
/** One GET /api/threads/{id}, as getThread sends it. Never throws. S3d-D2. */
export async function readThreadPresence(threadId: string, signal?: AbortSignal): Promise<ThreadPresence>;
```

It sits after `getThread` (`:571-584`). It reuses the module's `isRecord` and `isStringArray` (`:150-152`, `:169-171`). `getThread` is not touched.

### 4.2 `ui/src/navigation/destinations.ts`

```ts
export type DestinationRef =
  | { kind: 'crew'; agentId: string }
  | { kind: 'room'; hostId: string; threadId: string }
  | { kind: 'wardroom'; channelId?: string };

/** `unknown_room`: the server says the thread does not exist; nothing was opened, and a link naming it is cleared.
 *  `invalid`: the reference was refused (an id outside the domain) or names a thread with no crew host; nothing was opened, and a link naming it is cleared. */
export type DestinationOutcome = 'opened' | 'unknown_agent' | 'unknown_room' | 'unavailable' | 'invalid';

/** S3d-D4: 1 to 256 characters, no control character. */
export function validRoomId(id: unknown): id is string;

/** `#view=room&thread=<id>`: `view` case-insensitive, the id exact and passing isLinkableId (roomUrl.ts). PURE. */
export function parseRoomDeepLink(hash: string): { threadId: string } | null;

export interface RoomLinkDeps extends DestinationDeps {
  readThreadPresence: (threadId: string, signal?: AbortSignal) => Promise<ThreadPresence>;
}
/** S3d-D3, S3d-D8. The twin of applyCrewDeepLink: same waiting, same once-only decision, same cleanup. */
export function applyRoomDeepLink(
  hash: string, deps: RoomLinkDeps, onOutcome?: (outcome: DestinationOutcome) => void, present?: DestinationPresenter,
): () => void;
```

- `openDestination`: `room` checks `validRoomId(ref.hostId) && validRoomId(ref.threadId)` before `openGroupChatThread`, else `invalid`. New `case 'wardroom'`: `channelId !== undefined && !validRoomId(channelId)` gives `invalid`; otherwise `channelId === undefined ? void state.openWardRoom() : void state.openWardRoom(channelId)` and `opened`. The `never` branch stays (`:56-59`). The doc comment (`:40-45`) names the three kinds and admission.
- **The link rule moves here.** `roomUrl.ts` imports `destinations.ts`, so `parseRoomDeepLink` cannot import from `roomUrl.ts` without a cycle. `LONE_SURROGATE` (`roomUrl.ts:63`) and the rule move to `destinations.ts` as `export function isLinkableId(id: string): boolean` (`validCrewLinkId(id) && !LONE_SURROGATE.test(id)`). `roomUrl.ts` re-exports `isLinkableId` and keeps `isLinkableCrewId` as a one-line alias with its current doc, so its callers and tests do not change.
- `applyRoomDeepLink`:
  - `ref = parseRoomDeepLink(hash)`; null gives the shared `NO_CLEANUP` with no subscription and no read.
  - Roster waiting exactly as `applyCrewDeepLink` (`:145-159`, including the microtask after the roster fills).
  - `decide()`: record `identity = [activeProfileAgent, activeProfileThreadId]`; call `deps.readThreadPresence(ref.threadId, controller.signal)`. On settle, if cancelled, nothing. `missing` delivers `unknown_room`; `unavailable` or a rejection delivers `unavailable`. `found`: read the store again; if the identity differs, deliver `unavailable`; `host = hostAgentId(thread, agents)` (import from `../components/chats/chatFilters`, a pure module with type-only imports); null host delivers `invalid`; else `setChatThread(thread)`, then `(present ?? (r => openDestination(r, deps)))({ kind: 'room', hostId: host, threadId: ref.threadId }, controller.signal)`, whose string or promise result is delivered as `applyCrewDeepLink` delivers (`:131-138`).
  - The cleanup is `applyCrewDeepLink`'s.
- Imports: `type ThreadPresence` (type-only) from `../components/sidebar/threadApi`. The module still imports no store at run time.

### 4.3 `ui/src/navigation/roomUrl.ts`

```ts
export type RoomAddress = { kind: 'crew'; agentId: string } | { kind: 'room'; threadId: string };
/** S3d-D5. Closed: null. No override: crew. Any override (non-null): room. */
export function roomAddressOf(state: Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId'>): RoomAddress | null;
/** `<origin><pathname>#view=crew&agent=<id>` or `#view=room&thread=<id>`; null when the id fails isLinkableId. */
export function buildRoomLink(loc: { origin: string; pathname: string }, address: RoomAddress): string | null;
/** Set: drop every view/agent/thread segment, append the address's pair. Null: drop them only when view is crew or room. Other segments kept, as crewHash keeps them. */
export function roomHash(hash: string, address: RoomAddress | null): string;
export function hashHasRoomView(hash: string): boolean;          // view (case-insensitive) is `room`
export function onLinkOutcome(deps: UrlDeps): (outcome: DestinationOutcome) => void;
```

- `CREW_KEYS` (`:21`) becomes `ROOM_KEYS = new Set(['view', 'agent', 'thread'])`. `crewHash(hash, agentId)` becomes `roomHash(hash, agentId === null ? null : { kind: 'crew', agentId })` with its doc unchanged except "removes `view`, `agent` and `thread`". `buildCrewRoomLink(loc, id)` becomes `buildRoomLink(loc, { kind: 'crew', agentId: id })`. `crewRoomIdOf` stays (its comment at `:70` says the 1:1's id; a room with an override has a room address, S3d-D5). `isLinkableCrewId` is the re-exported `isLinkableId` (4.2).
- `installRoomUrlSync` (`:100-112`) compares `addressKey(roomAddressOf(state))` (`crew:<id>`, `room:<id>`, or null), writes `roomHash(location.hash, address)` when the address passes `isLinkableId`, else strips when `hashHasCrewView || hashHasRoomView`. It still does nothing at install.
- `onLinkOutcome` replaces `onCrewLinkOutcome` (keep the old name as an alias for its tests): `unknown_agent` strips when `hashHasCrewView` (today's rule); `unknown_room` and `invalid` strip when `hashHasRoomView`; `opened` and `unavailable` write nothing.
- `installAddressReaders` (`:153-167`): `initial` and each `apply` run **both** appliers and return one cleanup that runs both: `applyCrewDeepLink(hash, { store }, onLinkOutcome(deps))` and `applyRoomDeepLink(hash, { store, readThreadPresence }, onLinkOutcome(deps))` (`readThreadPresence` imported from `../components/sidebar/threadApi`). `applyDeepLinkView` stays where it is (`:163`).

### 4.4 `ui/src/navigation/conversationShell.ts`

- `presentInConversationShell` (`:32-69`): `room` refuses an id that fails `validRoomId` with `invalid` (no select); new `case 'wardroom'`: `return 'unavailable'` (comment: "this shell has no Ward Room"). The `never` branch stays.
- `installConversationShellReaders` (`:110-123`): `apply(hash)` runs `applyCrewDeepLink(..., presenter.deferred())` **and** `applyRoomDeepLink(hash, { store, readThreadPresence }, undefined, presenter.deferred())`, each with its own `deferred()` made at that application, and returns one cleanup for both. No outcome handler (no address write, S3b-D9). `CompactApp.tsx` and `MobileShell.tsx` do not change.

### 4.5 `ui/src/components/profile/AgentProfilePanel.tsx`

- `:24` imports `buildRoomLink, roomAddressOf` instead of `buildCrewRoomLink, crewRoomIdOf`.
- `:406-408` becomes: `const address = roomAddressOf({ activeProfileAgent, activeProfileThreadId }); const roomLink = address === null ? null : buildRoomLink(window.location, address);`, with the comment "every open room has a link: a 1:1 without an override by its agent, any other room by its thread (S3d-D6)".
- Nothing else changes: `roomKey`, `linkState`, the timers, the manual field, the control's markup, the size code (3c), the lifecycle and `onFocus` (3a).

### 4.6 The Ward Room's consumers

| File | Change |
|---|---|
| `components/bridge/stations.tsx` | `import { navigate } from '../../navigation/navigate';`. `:101` becomes `navigate({ kind: 'wardroom' });` after `setWardRoomView('channels')`. `:112` becomes `onInvoke: () => { navigate({ kind: 'wardroom' }); }`. The comment at `:95-98` says "through `navigate`, the Ward Room's one entry". |
| `deepLinkView.ts` | `import { openDestination } from './navigation/destinations';`. `:79-81` becomes `openDestination({ kind: 'wardroom' }, { store: deps.store }); return;`. The header (`:1-11`) adds that the Ward Room goes through the destination model (AD-1308 S3d). |
| `navigation/__tests__/singleEntry.guard.ad1308.test.ts` | Pin P6. |

### 4.7 `ui/e2e/_helpers.ts` (additive; S3d-D11)

```ts
const FIXTURE_OUTCOME: unique symbol;
export interface FixtureStatus { readonly [FIXTURE_OUTCOME]: 'status'; readonly status: number; readonly json: unknown }
export interface FixtureAbort { readonly [FIXTURE_OUTCOME]: 'abort'; readonly errorCode: 'connectionrefused' | 'failed' | 'timedout' }
export function fixtureStatus(status: number, json: unknown): FixtureStatus;
export function fixtureAbort(errorCode: FixtureAbort['errorCode']): FixtureAbort;
```

In the route handler, directly after `const response = await fixture(request);` (`:197`): a `FixtureStatus` adds the request to `allowedRequests`, `route.fulfill({ status, json })` and pushes `{ key, body, response: { status, json } }`; a `FixtureAbort` pushes `{ key, body, response: { aborted: errorCode } }` and `route.abort(errorCode)`; both `return`. Every other answer takes today's path unchanged. The file's header comment names the two answers.

### 4.8 What 3d consumes (M0 checks each; fail closed)

| Anchor (read at `0fc70286`) | Form |
|---|---|
| The destination model | `destinations.ts:20-22,26,30,46-61,77-80,91-97,118-161`; `navigate.ts:5-7`; `presenterContext.ts` |
| The address | `roomUrl.ts:21,46-57,59-61,66-68,70-73,76-80,100-112,144-150,153-167`; App wiring `App.tsx:94,101-103,109` |
| The shells | `conversationShell.ts:32-69,75-107,110-123`; `CompactApp.tsx:160,164`; `MobileShell.tsx:171,175` |
| Conversations' open path | `ChatsPanel.tsx:362-386` (`getThread` `:375`, `hostAgentId` `:379`, `setChatThread` `:383`, `navigate` `:384`); `chatFilters.ts:24-30,78-80` |
| The quarters' Copy link | `AgentProfilePanel.tsx:23-24,391-415,425-441,543-555` |
| Thread reads | `threadApi.ts:150-152,169-171,571-584`; `src/probos/routers/threads.py:38-41,363-369` |
| Ward Room | `useStore.ts:838,2510-2533`; `stations.tsx:95-115`; `deepLinkView.ts:64-86`; `paletteCommands.ts:20-37` |
| Room producers | `ChatsPanel.tsx:384`, `NewChatModal.tsx:81`, `BridgeNotifications.tsx:183,201`, `WorkBoard.tsx:105-114,865` |
| Harness | `e2e/_helpers.ts:102-108,188-228`; 3c's config pair and spec helpers (`ad1308s3c-layout.spec.ts:166,259,313,340,554,562`) |
| Ports | 5189, 5191, 5193, 5195, 5199, 5201, 5203, 5205, 5207 and 5209 are taken (`ui/*.config.ts`); 3d uses **5211** (plan `:103`). M0 re-greps. |

---

## 5. Implementation sections

### Section 1 (M1): the harness and the premise measure
Changed: `e2e/_helpers.ts` (4.7). New: `ui/playwright.ad1308s3d.config.ts`, `ui/vite.ad1308s3d.config.ts`, `ui/e2e/ad1308s3d-rooms.spec.ts` holding only test **L0** (section 9). No `ui/src` change. Run L0 at the base and post its report on #1363 before M2 is delegated. If L0 does not hold, stop: the tri-state mapping rests on it.

### Section 2 (M2): the model
Changed: `threadApi.ts` (4.1), `destinations.ts` (4.2), `roomUrl.ts` (4.3), `conversationShell.ts` (4.4). Pins P4, P5. Tests 6.1, 6.2, 6.3, 6.4-1 to 6.4-4, 6.4-6, 6.6-1 to 6.6-4, 6.6-8, 6.7-1 to 6.7-5.

### Section 3 (M3): the consumers
Changed: `AgentProfilePanel.tsx` (4.5), `stations.tsx`, `deepLinkView.ts`, `singleEntry.guard.ad1308.test.ts` (4.6). Pins P1, P2, P3, P6. Tests 6.4-5, 6.5, 6.6-5 to 6.6-7, 6.7-6, 6.7-7, 6.8.

### Section 4 (M4): the browser spec and the docs
Section 9 (L1 to L5 added to L0); the M4 runs of section 13; the research copy (S3d-D12).

### 5.5 Pin changes (update, never delete; record the reason inline as a comment on the case)

| # | File | Today | After | Reason |
|---|---|---|---|---|
| P1 | `components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx:272-288` (6.6-4) | title "a group room has no Copy link control"; `:286` `toBeNull()` | title "a group room has a Copy link control (S3d)"; `:286` `not.toBeNull()` | S3d-D6, F63: every open room has a link. 6.5-1 pins the link itself. |
| P2 | same, `:317` (6.6-6) | `expect(copyLinkButton()).toBeNull()` | `not.toBeNull()`; `:318` (`roomLinkField()` null) and `:320` (focus) unchanged | The field still belongs to the 1:1 and goes with it; the group now has its own control. If `:320` fails, stop and return it (a focus finding). |
| P3 | same, `:323-340` (6.6-8) | title "... has no Copy link"; `:335` `toBeNull()` | title "... has a Copy link to its thread"; `:335` `not.toBeNull()` | S3d-D6. 6.5-2 pins its form. |
| P4 | `navigation/__tests__/roomUrl.ad1308s2.test.ts:215-238` (6.2-11) | title "... switching to a group room strips them too"; `:228` `'#desktop'` | title "... switching to a group room writes its room link"; `:228` `'#desktop&view=room&thread=t1'`; `:229` (4 writes) and `:231-237` unchanged | S3d-D5: a write replaces the strip one for one. |
| P5 | `navigation/__tests__/destinations.ad1308.test.ts:90` | title "no destination calls openWardRoom or any other action" | "neither crew nor room calls openWardRoom or any other action"; assertions unchanged | S3d-D9: the `wardroom` kind calls it (6.6-1). |
| P6 | `navigation/__tests__/singleEntry.guard.ad1308.test.ts` | `MEMBER_READ` and `BARE_CALL` name two initializers (`:17-18`); header and title say two | both regexes add `openWardRoom`; header (`:1-4`) and title (`:34`) name three; the self-test (`:52-57`) adds `expect(offences('f.ts', 'void useStore.getState().openWardRoom();')).toHaveLength(1)` | S3d-D9: the Ward Room has one entry too. A strengthening: the allowlist does not change. |
| P7 | `e2e/_helpers.ts` | section 4.7 | section 4.7 | Additive; every existing fixture answer takes the old path. M4 reruns the nine other isolated configs. |
| P8 | none else | | | Any other failure is a finding: stop and return it. Expected unchanged and to be run: `stations.test.tsx:220-231`, `deepLinkView.test.ts:77-106`, `IntentSurface.commandPalette.test.tsx:70-83`, `WardRoomPanel.test.tsx:59-75`, every `roomUrl`, `destinations`, `conversationShell`, `host`, `MobileShell` and `CompactApp` suite. |

---

## 6. Vitest tests (named cases)

Each file restores what it touches: the store fields it sets (`activeProfileAgent`, `activeProfileThreadId`, `agents`, `chatThreads`, `threadIdByAgent`, `wardRoomOpen`, `wardRoomView`, any replaced action), `fetch` (`vi.unstubAllGlobals()`), `window.location.hash` and `history` (fakes as `roomUrl.ad1308s2.test.ts` uses them, `makeUrl`/`makeRoomStore`), and module mocks. Agents in fakes are crew (`isCrew: true`), because `hostAgentId` counts crew only.

### 6.1 `src/components/sidebar/__tests__/threadApi.presence.ad1308s3d.test.ts` (7)
1. `a 200 with the same id and a participant list is found, with the thread; one GET to /api/threads/<encoded id> (a/b is a%2Fb)`.
2. `a 404 is missing`.
3. `500, 503 and 401 are unavailable`.
4. `a rejected fetch is unavailable and never throws`.
5. `a 200 with another id, unparsable JSON, a non-object, or participants that are not a string array is unavailable`.
6. `the signal is passed to fetch only when given; an aborted read is unavailable`.
7. `getThread is unchanged: the same request, null for a 404 and for a rejection`.

### 6.2 `src/navigation/__tests__/roomUrl.roomLinks.ad1308s3d.test.ts` (14)
1. `roomAddressOf: closed is null, no override is crew, any override (a group, a task room, a 1:1 thread) is room`.
2. `buildRoomLink: the crew form equals buildCrewRoomLink's; the room form is origin + pathname + #view=room&thread=<encoded id>, encoding / # & and a space`.
3. `buildRoomLink is null for an id that fails the link rule ('' , 129 characters, padded, a control character, a lone surrogate) and never throws`.
4. `parseRoomDeepLink reads #view=room&thread=t1, a case-insensitive view, a decoded id, and links beside desktop or compact segments`.
5. `parseRoomDeepLink is null without a thread, with an id that fails the link rule, with view=crew&thread=t, and with view=room&agent=a`.
6. `parse(build(id)) is id for ASCII, reserved characters and non-BMP text`.
7. `roomHash sets a room: every view, agent and thread segment goes, other segments keep their order, the pair is appended`.
8. `roomHash(null) strips only a crew or room view; #view=wardroom and #desktop are returned as given`.
9. `crewHash over a room link leaves no thread segment`.
10. `sync: a group room writes its room link once; another room rewrites it once; closing strips it`.
11. `sync: a room and the same host's 1:1 swap forms in place, one write each way`.
12. `sync: a room whose thread id fails the link rule writes nothing and strips an earlier link`.
13. `sync: nothing at install with a room link in the hash, and the room that link opens writes nothing new`.
14. `onLinkOutcome: unknown_room and invalid strip a room link; unavailable and opened keep it; unknown_agent strips a crew link as before; nothing is written when the hash no longer names that kind`.

### 6.3 `src/navigation/__tests__/destinations.roomLink.ad1308s3d.test.ts` (10)
1. `a hash with no room link subscribes to nothing, reads nothing and returns a no-op cleanup`.
2. `with an empty roster it waits, reads nothing, and reads once after the first non-empty roster`.
3. `found: the thread is hydrated before openGroupChatThread(host, id), the host is the first crew participant (captain listed first), and the outcome is opened`.
4. `missing: unknown_room, and nothing is written`.
5. `unavailable: unavailable, and nothing is written`.
6. `found with no crew participant in the roster (system-main-chat, participants []): invalid, and nothing is written`.
7. `a cleanup before the read settles aborts its signal, delivers no outcome and opens nothing`.
8. `a read that settles after another room opened opens nothing and delivers unavailable (S3d-D8)`.
9. `an injected presenter receives { kind: 'room', hostId, threadId } and the signal after the hydration; a presenter answering unavailable delivers unavailable`.
10. `a readThreadPresence that rejects delivers unavailable`.

### 6.4 `src/navigation/__tests__/destinations.admission.ad1308s3d.test.ts` (6)
1. `F65: a room with threadId '' is invalid and calls nothing`.
2. `a room with hostId '' is invalid and calls nothing`.
3. `a control character or 257 characters in either id is invalid; exactly 256 opens`.
4. `every producer's ids are admitted: a 32-hex uuid, system-main-chat, a 128-character Work Board id and a 256-character notification id`.
5. `F65 in the quarters: with a manual Room link row in Alpha's 1:1, navigate to { room, alpha, '' } answers invalid, the store does not change, and the row and Copy link stay` (renders `AgentProfilePanel`; M3).
6. `presentInConversationShell refuses a room with threadId '' as invalid and selects nothing`.

### 6.5 `src/components/profile/__tests__/AgentProfilePanel.roomLink.ad1308s3d.test.tsx` (8)
1. `a group room has Copy link, and it writes origin + pathname + #view=room&thread=g1 and shows Link copied`.
2. `a task room (one crew participant, task_id) has Copy link to its thread`.
3. `F63: a 1:1 opened with its own thread as the override has the room form, naming that thread`.
4. `a 1:1 without an override keeps the crew form`.
5. `a room whose thread id has 129 characters has no Copy link`.
6. `moving from Alpha's 1:1 with a manual Room link row to a group on the same host removes the row and shows the group's control`.
7. `a refused write in a group room shows the Room link field holding the room form`.
8. `in a group room the control is first in the title bar's control group and is named Copy link to this room`.

### 6.6 `src/navigation/__tests__/wardroomDestination.ad1308s3d.test.ts` (8)
1. `wardroom without a channel calls openWardRoom with no argument, opens, and calls no other initializer`.
2. `wardroom with channelId ch2 calls openWardRoom('ch2')`.
3. `a channelId of '', with a control character, or of 257 characters is invalid and calls nothing`.
4. `the conversation shell answers unavailable for wardroom and selects or writes nothing`.
5. `the Communications Expand sets the channel view and then calls navigate({ kind: 'wardroom' }); the Ward Room action calls it once` (`vi.mock` of `navigation/navigate`; M3).
6. `#view=wardroom dispatches openDestination({ kind: 'wardroom' }, { store })` (`vi.mock` of `navigation/destinations` keeping the rest; M3).
7. `with the real store, a typed #view=wardroom through installAddressReaders opens the Ward Room, and the host minimizes an open room` (M3).
8. `both presenters throw "unknown destination" for a kind they do not know`.

### 6.7 `src/navigation/__tests__/conversationShell.roomLinks.ad1308s3d.test.tsx` (7)
1. `a boot room link waits for the roster, hydrates the found thread, selects it through deferred(), and writes no history`.
2. `missing: nothing is selected and nothing is written`.
3. `unavailable: nothing is selected and nothing is written`.
4. `a sidebar pick while the read is in flight wins: the link selects nothing`.
5. `a hashchange to another room link aborts the first read and applies the second`.
6. `Compact: #compact&view=room&thread=room-ab shows room-ab in compact-conversation, and activeProfileAgent and activeProfileThreadId stay null` (M3).
7. `Mobile: #view=room&thread=room-ab on a PADD shows room-ab in mobile-conversation under its title` (M3).

### 6.8 `src/__tests__/roomLink.crossing.ad1308s3d.test.tsx` (5)
The App's wiring without `App`: `installAddressReaders` and `installRoomUrlSync` on the real stores with a `window.location`/`history` fake, the real `AgentProfilePanel`, `fetch` stubbed per case.
1. `a boot #desktop&view=room&thread=g1 that reads found opens the group in the quarters and leaves the address as it was`.
2. `a boot stale link (404) opens nothing and the address becomes #desktop`.
3. `a boot link whose read rejects opens nothing and keeps the address`.
4. `the link Copy link writes for a group, read in a fresh store, opens the same room (writer to full-App reader)`.
5. `the same link read by Compact's readers selects the same thread (writer to shell reader)`.

**Count:** 7 + 14 + 10 + 6 + 8 + 8 + 7 + 5 = **65**.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| The tri-state mapping | stubbed `fetch` (6.1) | L0: a real fetch sees 200, 404 and a refused connection as the mapping assumes |
| The address follows a room; a reload reopens it | fakes (6.2, 6.8) | L1: real `replaceState`, a real reload, a real clipboard |
| Stale and unreachable links | stubbed presence (6.3, 6.8) | L2, L3 |
| The Ward Room through `navigate` | mocks (6.6) | L4: the station, the panel, 3a's focus return |
| Compact reads the same form | the shell fakes (6.7) | L5 |
| Mobile reads the same form | 6.7-7 | not run here (no touch project in this config; 3b's spec covers Mobile's crew links) |

---

## 8. Hazards

- **No import cycle.** `roomUrl.ts` imports `destinations.ts`; the link rule therefore lives in `destinations.ts` (4.2). `destinations.ts` imports `chatFilters.ts` (type-only imports inside) and only a type from `threadApi.ts`.
- **Two reads open a room.** Opening any room makes `ProfileChatTab` read `GET /api/threads/{id}` itself (`ProfileChatTab.tsx:793`). A spec that counts thread reads counts the link's read separately (L2 and L3 open nothing, so theirs is exactly one).
- **The roster gate.** `hostAgentId` counts crew agents only (`chatFilters.ts:27-30`). Fixtures and fakes mark crew `isCrew: true`.
- **Vitest shares one `localStorage` and the store per file.** The size key (3c P8) is untouched, but any file that renders `AgentProfilePanel` restores the store fields it sets.
- **`openWardRoom` is async.** Its first statement sets `wardRoomOpen` synchronously (`useStore.ts:2511`), so 3a's lifecycle still captures the opener in the same click.
- **The guard is a `?raw` scan.** P6 changes its regexes only. Grep the guard for the lines this slice edits before editing (the anti-pattern "a test that pins the defect").
- **F35a.** `issue1369`'s known failure at `conversation-viewport.spec.ts:387` is the denied-call list; 3d adds a thread read only when the address holds a room link, which no `issue1369` test loads.

---

## 9. The browser spec (`ui/e2e/ad1308s3d-rooms.spec.ts`)

**Config pair.** `ui/playwright.ad1308s3d.config.ts` and `ui/vite.ad1308s3d.config.ts`, cloned byte for byte from 3c's pair, except: env `PROBOS_AD1308S3D_PORT`, default **5211**, and its error text; `testMatch: 'ad1308s3d-rooms.spec.ts'`; `outputDir: './test-results/ad1308s3d'`; the vite config name in `webServer.command`. Kept: projects `w390` (390x844), `w768` (768x1024), `w1440` (1440x1000), `isMobile: false`, `hasTouch: false`; `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, `permissions: []`; `strictPort: true`, `proxy: {}`.

**Setup.** Copy 3c's built spec's warm-up `beforeAll`, `assetPaths()`, `fixtures()`, `reportOnly`, `openApp` (`/#desktop`), `openFromBand`. Room fixtures: `room-ab` (`mkThread('room-ab', 'Alpha, Beta', ['captain', 'alpha', 'beta'])`, as 3b's `:42`) in the thread list, with `GET /api/threads/room-ab` answering it, and the room's reads the page makes (its messages and summaries), each added only from `evidence.deniedHttp`, never a prefix. `gone-room` answers `fixtureStatus(404, { detail: 'Thread not found' })`; `far-room` answers `fixtureAbort('connectionrefused')`. Clipboard tests call `context.grantPermissions(['clipboard-read', 'clipboard-write'])` as 2a's spec does (`ad1308s2-host.spec.ts:333`).

**After every test:** `escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`; **no `deniedHttp` key starts with `GET /api/threads/`** (every thread read is fixtured, so a tri-state test cannot pass on an accidental denial); the whole denied list is attached report-only (3c's tolerated reads: `/api/system/extensions`, `/api/perception/budget`, `/api/config`, and the others its section 28 item 6 lists).

- **L0. `premise: the three fixture answers reach fetch as found, 404 and a refused connection`** (M1, at the base; kept unchanged). In the page: `fetch('/api/threads/room-ab')` is ok with status 200 and the fixture's id; `fetch('/api/threads/gone-room')` resolves with `ok === false` and status 404; `fetch('/api/threads/far-room')` rejects with a `TypeError`; `fetch('/api/threads/a%2Fb')` reaches the route key `GET /api/threads/a%2Fb` (a fixture for that exact key answers). Each delivery is recorded in `deliveries`; none is in `deniedHttp`. Report all four.
- **L1. `a group room's Copy link reopens it after a reload`.** `openApp`; open Conversations from the band; open `room-ab`. The address polls to `#desktop&view=room&thread=room-ab`. The Copy link control passes a centre hit test; click it; `Link copied` shows; the clipboard holds `<origin>/#view=room&thread=room-ab`. Close the room: the address polls to `#desktop`. Set a marker, `page.goto(<copied link>)`: the marker is gone (a fresh document), the room region shows the group title `Alpha, Beta`, `activeProfileThreadId` is `room-ab`, and the address is unchanged.
- **L2. `a stale room link clears itself and opens nothing`.** `page.goto('/#desktop&view=room&thread=gone-room')`. After the roster: the address polls to `#desktop`; no room region; `activeProfileAgent` and `activeProfileThreadId` are null; exactly one delivery for `GET /api/threads/gone-room`.
- **L3. `an unreachable thread read leaves the link in place`.** `page.goto('/#desktop&view=room&thread=far-room')`. After the roster and the one aborted delivery: wait 1 s, then the address is still `#desktop&view=room&thread=far-room`, no room region, and the store's room fields are null.
- **L4. `the Ward Room opens from the Communications station and gives focus back`.** Open BRIDGE; activate the Communications station's **Ward Room** action with the keyboard: `wardroom-panel` is visible and focus is inside it; Escape closes it and focus returns to the action (3a). Then type `#desktop&view=wardroom` into the address (`location.hash = ...`): the Ward Room opens.
- **L5. `Compact reads the same room link`.** `page.goto('/#compact&view=room&thread=room-ab')`: `compact-conversation` has `data-thread-id="room-ab"`; `activeProfileThreadId` stays null; the address is unchanged.

Expected: 6 tests in 3 projects, 18 runs pass. Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** a group, task or Conversations-opened room has Copy link; the address names the open room; a stale room link opens nothing and leaves the address; the Ward Room opens as before.

**Unchanged, and shown by:** every existing test except the pins of 5.5; 2a's to 3c's suites (`*.ad1308s2*.test.*`, `*.ad1308s3a.test.*`, `*.ad1308s3b.test.*`, `*.ad1308s3c.test.*`); the isolated configs `ad1308s3c`, `ad1308s3b`, `ad1308s3a`, `ad1308s2c`, `ad1308s2b`, `ad1308s2`, `ad1308`, `ad1202`, `ad1207` and `issue1369`, run in M4 (P7 touches their shared helper). `issue1369`'s only failure stays `:387` (F35a).

---

## 11. What does not change (do not build)

- `App.tsx`, `CompactApp.tsx`, `MobileShell.tsx`, `ChatsPanel.tsx`, `NewChatModal.tsx`, `ThreadSidebar.tsx`, `WardRoomPanel.tsx`, `IntentSurface.tsx`, `ShipNav.tsx`, `BridgeNotifications.tsx`, `WorkBoard.tsx`, `host.ts` (`roomKeyOf` keeps its meaning), `overlay.ts`, `useStore.ts`, `chatFilters.ts`, `ProfileChatTab.tsx`, `layout/presentationState.ts`, `indicatorInset.ts`, `roomPlacement.ts`.
- `getThread` and its two consumers. Every persisted key. 3a's ids, lifecycle, `onFocus` and `outline: 'none'`; 3c's size read and write and placement in `AgentProfilePanel.tsx`.
- `desktop/` and every backend file. No store field, dependency, CSS file or HTTP route.

---

## 12. Data honesty

A room opens from a link only after the server says it exists, with the server's copy of its participants. A link is cleared only on the server's 404, or when its thread has no crew host aboard. An unreachable server never clears a link. The address names only the room on screen.

---

## 13. Milestones (each a bounded Builder delegation)

Run everything from `ui/` in the build worktree. Never use `D:\ProbOS\ui`, never `--outDir`, never the default `playwright.config.ts` (#2034 F56). Run `npm ci` and Playwright only when the orchestrator says the host is free. Run `npx tsc -b` after every milestone.

| M | Builds | Focused gate (new + immediate consumers) |
|---|---|---|
| M0 | nothing | Re-run section 25's commands at the build base. Every row of 4.8, every anchor of section 1 and every "Today" cell of 5.5 must hold, or stop and return the drift. `git diff --stat 0fc70286 HEAD -- ui` may list only files outside 3d's footprint, or each moved anchor is re-read and reported. |
| M1 | Section 1 | `npx playwright test -c playwright.ad1308s3d.config.ts` (L0 only, three runs) at the base `ui/src`. Post the report on #1363 and state "premise holds" or the deviation. **M2 is built only on "holds".** |
| M2 | Section 2 | 6.1, 6.2, 6.3, 6.4-1 to 4 and 6, 6.6-1 to 4 and 8, 6.7-1 to 5; `roomUrl.ad1308s2.test.ts` (P4), `roomUrl.ad1308s3b.test.ts`, `destinations.ad1308.test.ts` (P5), `destinations.outcome.ad1308s2.test.ts`, `destinations.presenter.ad1308s3b.test.ts`, `conversationShell.*.ad1308s3b.test.ts`, `navigationPaths.ad1308.test.tsx`, `hostPaths.ad1308s2.test.tsx`, `LiveToolProgress.test.tsx`, `shellJourney.ad1308s3b.test.tsx`, `MobileShell.test.tsx`, `CompactApp*.test.tsx` |
| M3 | Section 3 | 6.4-5, 6.5, 6.6-5 to 7, 6.7-6, 6.7-7, 6.8; `AgentProfilePanel.copyLink.ad1308s2.test.tsx` (P1 to P3), `AgentProfilePanel.copyLink.ad1308s3b.test.tsx`, every other `AgentProfilePanel.*.test.tsx`, `singleEntry.guard.ad1308.test.ts` (P6), `stations.test.tsx`, `deepLinkView.test.ts`, `IntentSurface.commandPalette.test.tsx`, `WardRoomPanel.test.tsx`, `hostLifecycle.ad1308s3a.test.tsx`, `escapeLayers.ad1308s3a.test.tsx` |
| M4 | Section 4 | `npx playwright test -c playwright.ad1308s3d.config.ts` (18 runs). Then, on the final code, the ten configs of section 10. Then section 14's browser rows, `npm run build` into the build worktree's `ui/dist` only, and the research copy (S3d-D12). |

**Order:** M0, M1, M2, M3, M4. M1 first because the tri-state mapping and the spec both rest on its premise (3c's L0 is the model).

---

## 14. Mutation table (run once against the M4 tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `threadApi.ts` | a 404 answers `unavailable` | 6.1-2, 6.8-2 |
| 2 | same | every non-ok answer is `missing` | 6.1-3 |
| 3 | same | the body's id is not compared | 6.1-5 |
| 4 | same | a rejection answers `missing` | 6.1-4, 6.8-3 |
| 5 | `destinations.ts` | the room link is read before the roster | 6.3-2 |
| 6 | same | no `setChatThread` before presenting | 6.3-3, 6.7-1 |
| 7 | same | the host is `participants[0]` | 6.3-3 |
| 8 | same | a hostless thread opens with the requesting id | 6.3-6 |
| 9 | same | no identity guard | 6.3-8 |
| 10 | same | the cleanup does not abort | 6.3-7, 6.7-5 |
| 11 | same | room admission removed | 6.4-1, 6.4-2, 6.4-5 |
| 12 | same | `validRoomId` bound at 128 | 6.4-4 |
| 13 | same | `wardroom` passes `channelId` even when undefined | 6.6-1, `stations.test.tsx:229` |
| 14 | same | `wardroom` ignores `channelId` | 6.6-2 |
| 15 | same | `parseRoomDeepLink` ignores `view` | 6.2-5 |
| 16 | `roomUrl.ts` | `buildRoomLink` writes the crew form for a room | 6.2-2, 6.5-1 |
| 17 | same | ids not encoded | 6.2-2, 6.2-6 |
| 18 | same | `roomHash` keeps `thread` when setting | 6.2-7, 6.2-9 |
| 19 | same | `roomHash(null)` strips any view | 6.2-8 |
| 20 | same | the sync strips a room instead of writing it (2a's rule) | 6.2-10, P4 |
| 21 | same | `onLinkOutcome` keeps `unknown_room` | 6.2-14, 6.8-2 |
| 22 | same | `onLinkOutcome` strips on `unavailable` | 6.2-14, 6.8-3 |
| 23 | same | `installAddressReaders` without the room applier | 6.8-1 |
| 24 | `conversationShell.ts` | the readers without the room applier | 6.7-1, 6.7-6 |
| 25 | same | the room applier uses `present` instead of `deferred()` | 6.7-4 |
| 26 | same | room admission removed | 6.4-6 |
| 27 | `AgentProfilePanel.tsx` | the link gate back to `crewRoomIdOf` | 6.5-1 to 6.5-3, P1 |
| 28 | `stations.tsx` | the action calls `openWardRoom()` directly | 6.6-5, P6 |
| 29 | `deepLinkView.ts` | calls `openWardRoom()` directly | 6.6-6, P6 |
| B1 | `roomUrl.ts` | the sync strips a room instead of writing it | L1 (the address poll) |
| B2 | same | `onLinkOutcome` keeps `unknown_room` | L2 |
| B3 | `threadApi.ts` | a rejection answers `missing` | L3 |
| B4 | `AgentProfilePanel.tsx` | the link gate back to `crewRoomIdOf` | L1 (no control) |
| B5 | `conversationShell.ts` | the readers without the room applier | L5 |

Every browser row fails in all three projects. A row that survives is either explained as an equivalent (with the evidence) or becomes a pin.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 harness and premise | M1 | L0 report on #1363; P7 |
| 2 model | M2 | 6.1 (7), 6.2 (14), 6.3 (10), 6.4-1 to 4 and 6, 6.6-1 to 4 and 8, 6.7-1 to 5; P4, P5; rows 1 to 26 |
| 3 consumers | M3 | 6.4-5, 6.5 (8), 6.6-5 to 7, 6.7-6, 6.7-7, 6.8 (5); P1 to P3, P6; rows 27 to 29 |
| 4 browser and docs | M4 | 18 runs; ten other configs; B1 to B5; `docs/research/rooms-in-agent-frameworks.md` |

---

## 16. Dependencies

- 3a, 3b and 3c are merged (`0fc70286`). Nothing else must merge first. The main lane's BF-1015 and BF-1016 worktrees are not touched; if either changes a file in section 4 before this merges, M0 reports it.
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 3d (2026-MM-DD), #1363 -- rooms by identity; UI only.**
- Every open room has a Copy link and the address names it: a 1:1 by its agent, any room with a thread override by `#view=room&thread=<id>` (F29, F63).
- A room link opens only after `GET /api/threads/{id}`: found opens, 404 clears the link, unreachable keeps it; empty or out-of-domain ids are refused (F65).
- The Ward Room is a `DestinationRef` kind; the Bridge and `#view=wardroom` open it through `navigate` (F66, first extension).
- Not claimed: a visible notice for a link that cannot open (F130); Safari, Firefox, touch and screen readers were not run.
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1308 slice 3d" with S3d-D2 to D10, each one the Architect decided marked as such.

**#2034:** tick F29, F63, F65; note on F66 that the Ward Room kind is built and the Ready Room, departments and the Holodeck stay with F82; add F130 to F137 (section 22) in a new comment, with a duplicate search. **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing. **`docs/research/`:** the study copy (S3d-D12).

---

## 18. Acceptance criteria

0. M0 passes, and M1's premise verdict is posted before M2 starts.
1. Every milestone's focused list is green and `npx tsc -b` is clean.
2. Only the pins of 5.5 change, each with its inline reason.
3. The 3d config passes 18 runs with the escape arrays and browser errors empty and no denied thread read. The ten other configs pass, `issue1369` failing only at `:387` (F35a).
4. A group room's link, copied and loaded in a fresh document, reopens it (L1).
5. A stale link opens nothing and leaves the address without its room keys (L2); an unreachable read opens nothing and keeps them (L3).
6. The Ward Room opens from the station and gives focus back (L4); Compact reads the same room link (L5).
7. Every mutant of section 14 fails a named test, or its survival is explained.
8. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 3d, UI only. `threadApi.readThreadPresence` (found, missing, unavailable). `destinations.ts`: the `wardroom` kind, the outcomes `unknown_room` and `invalid`, id admission (F65), `parseRoomDeepLink` and `applyRoomDeepLink`. `roomUrl.ts`: one room address for the sync and Copy link (`#view=room&thread=<id>` for any thread override), and an outcome handler that clears a room link on 404 or refusal only. The conversation shells read room links through their deferred presenter. `stations.tsx` and `deepLinkView.ts` open the Ward Room through the destination model. The e2e isolation helper gains a status and an abort answer. Contract: `prompts/ad-1308-s3d-rooms-by-identity.md`.
>
> **Properties.**
> 1. `readThreadPresence` never throws; only a 404 is `missing`; only a 200 whose body has the requested id and a string participant list is `found`.
> 2. No room opens from a link before the server answers `found`, and none after the open room changed or the link was cleaned up. A link is cleared only for `unknown_room` or `invalid`; `unavailable` writes nothing.
> 3. `openDestination` and `presentInConversationShell` refuse a room or Ward Room reference with an empty, over-256 or control-character id and call nothing. Crew admission is unchanged.
> 4. The address and Copy link agree: both come from `roomAddressOf`; an id over 128 characters or ill-formed UTF-16 gets neither.
> 5. Compact and Mobile write nothing to the address and never set `activeProfileAgent` or `activeProfileThreadId`.
> 6. Outside `useStore.ts` and `destinations.ts`, no source names `openWardRoom`, `openAgentProfile` or `openGroupChatThread`.
> 7. The helper change is additive: every existing fixture answer is served exactly as before.
>
> **Consumers.** `AgentProfilePanel`; `App`'s address readers and sync; `CompactApp` and `MobileShell` through `installConversationShellReaders`; `stations.tsx` and the command palette; `deepLinkView`; every isolated spec through `_helpers.ts`; the 2a Copy link and address tests (P1 to P4).
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

1. Hard-refresh (Ctrl+F5).
2. Open **Conversations** and open a room with two crew members. The address bar now ends with `view=room&thread=…`. Click the link icon in the room's title bar: **Link copied**.
3. Close the room. Paste the link into the address bar and press Enter: the room opens.
4. Open the HXI's compact view in a second tab (the same address with `#compact`), find that room in the threads list and delete it. Back in the first tab, reload: nothing opens, and `view=room&thread=…` leaves the address.
5. Open a crew member's 1:1 from Conversations: it has a link icon too (F63).
6. Open **BRIDGE**, then Communications, then **Ward Room**: it opens as before; Escape closes it and the focus ring returns to **Ward Room** (in a window at least 800 px wide, where the Bridge stays open beside the Ward Room; in a narrower one the Bridge closes when the Ward Room opens, and the focus ring returns to **BRIDGE**).

---

## 21. PR text rules

Subject without `AD-`/`BF-` and without close, fix or resolve, for example: `HXI: rooms by identity (slice 3d)`. Body:
- UI only; rebuild `ui/dist`, no restart;
- the address now names group and task rooms too (S3d-D5);
- M1's premise verdict;
- review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate**;
- it ends with `Refs #1363.`

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups

3d closes F29, F63 and F65, and builds F66's first extension. New rows, to be filed on #2034 after the merge with a duplicate search:

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F130 | A link that cannot open (a crew member not aboard, a room that is gone, a hostless thread) shows no notice: only the address changes. The plan's Captain sentence "says so" is met by the address alone. | `roomUrl.ts` `onLinkOutcome`; F20 | a later AD-1308 cut (an HXI notice) |
| F131 | An archived room opens from its link, though Conversations hides archived rooms. | `threads/__init__.py:342-347`; S3d-D10 | with F82 |
| F132 | A room link that read `unavailable` is not retried when the server answers again; only a reload or a typed address reapplies it. | S3d-D3 | accepted |
| F133 | A thread with no crew host aboard (the main chat, the Ship's Computer thread) is refused as `invalid` and its link cleared; no HXI surface opens those threads by link. | `threads/__init__.py:109-119`; 6.3-6 | observation |
| F134 | Room links do not reach the tray app (as F88 for crew links). | `desktop/src/main/index.ts:111-117` | F88's owner |
| F135 | The Ward Room kind's `channelId` has no producer, and a Ward Room channel has no link form. | absence 4; S3d-D9 | a channel-link cut, when a consumer asks |
| F136 | A room-link read that settles after the Captain opened the Bridge or the Ward Room (not another room) still opens the room, and the host then closes the Ward Room (S3d-D8 watches rooms only). | 6.3-8 | accepted (one HTTP round trip) |
| F137 | A task room opened from its link shows no crew-session band until the panel's own read, as when it is opened from Conversations; a notification hydrates it first. | `BridgeNotifications.tsx:194-199`; `ChatsPanel.tsx:362-386` | observation |

Not worsened: F101 and F102 (3a; 3d does not touch Ship's Records or the panels' roots), F118 to F121 (3c; the Bridge, the size key and placement are untouched), and F122 to F129, whose sources are 3c section 28 item 10 (the Records header, the width-only resize, the Navigate list's scrollbar, `useInsetProducer`'s union, P10's locators, the Bridge footer's observer, a camera test's teardown, `measureCorner`): 3d edits none of those sites. Their numbering on #2034 comment 7459078034 was not read here (section 25).

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-06**.

| Source | Decision | Reason |
|---|---|---|
| Captain's rooms direction and the study (#1363 comments 7403115566, 7403559180; `D:\ProbOS\reports\Rooms in agent frameworks.md`, "Ranked recommendations" 1, 5, 7 and "What not to copy") | **Absorb** 5 (cheap, deterministic transitions with admission outcomes: `invalid`, `unknown_room`, `unavailable`; no model call). **Defer** 1 and 7 to the room-state read model (F82). | The HXI can present identity and admission; membership, join rules and modes are server state. "Rooms are destinations, not positions": nothing here uses coordinates. |
| [Matrix client-server API](https://spec.matrix.org/latest/client-server-api/): rooms addressed by a stable id, `M_NOT_FOUND` distinct from `M_FORBIDDEN`; [matrix-react-sdk #6048](https://github.com/matrix-org/matrix-react-sdk/pull/6048): an id-only link is unreliable when the client cannot reach the room's servers | **Adopt** the id-only link and the distinct not-found answer; **adapt** the reachability lesson | ProbOS has one server, so an id is enough; but "cannot reach" must never read as "does not exist" (S3d-D2: only a 404 is `missing`). |
| [Slack deep linking](https://docs.slack.dev/interactivity/deep-linking) and help pages on archived or deleted channels ([UMich KB](https://teamdynamix.umich.edu/TDClient/30/Portal/KB/Article/14699/Slack-For-some-reason-Slack-wasn-t-able-to-fetch-info-about-this-channel-Error)) | **Considered** | A link to a deleted or inaccessible channel fails with an error rather than opening an empty view, which is the behaviour S3-D11 wants; archived channels stay readable (S3d-D10). Slack's exact wording is not documented, so nothing more is taken. |
| [Playwright `route.fulfill` and `route.abort`](https://playwright.dev/docs/api/class-route) | **Adopt** | `fulfill({ status, json })` and `abort('connectionrefused')` are the two answers S3d-D11 adds; L0 measures that a page's `fetch` sees them as assumed. |
| `docs/research/` | **Considered** | No study covers navigation or links; the rooms study is committed by this slice (S3d-D12). |
| `docs/research/reference-projects.md`: MCP Apps (2026-04-08, overdue), AG-UI (never) | **Considered, deferred** | Neither is about addressing rooms or links. No row examined, none updated. |

**Blind spots named:** a reachable server that answers 503 (unavailable, not missing); a found thread with no crew host (S3d-D3, F133); a late read replacing a newer room (S3d-D8); archived rooms (S3d-D10); the second thread read `ProfileChatTab` makes (section 8); the import cycle (section 8); the harness's 200-only fixtures (S3d-D11); a link whose id is valid for state but too long for the address (256 vs 128, S3d-D4); `openWardRoom`'s argument count in an existing pin (S3d-D9).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | The thread read adds one round trip before a linked room opens. | Local server; measured in L1 (report-only timing). |
| R2 | Some other surface may assume the address never names a group room. | Every reader is enumerated (absence 3); 3d's spec and the ten configs run in M4. |
| R3 | Mobile's room link is proven in jsdom only (6.7-7). | 3b's PADD projects proved the same reader path for crew links; the Captain can open a room link on his phone. |
| R4 | Safari, Firefox, touch and screen readers were not run. | Not claimed. |

---

## 25. Verified Against Codebase (2026-12-06, `0fc70286176ffee54a09e2c63f58b09a7aba81f9`)

```text
git log --oneline -3
  0fc70286 Merge pull request #2085 from seangalliher/feat/ad-1308-s3c-20261206
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1431 (GitHub issue titles, 1675 issues, not truncated); NEXT: AD-1432
Read ui/src/navigation/destinations.ts (162 lines)
  20-22 DestinationRef crew|room; 26 outcomes opened|unknown_agent|unavailable; 46-61 openDestination; 53-55 room opens as given;
  56-59 the never branch; 77-80 validCrewLinkId (<=128, trimmed, no control); 91-97 parseCrewDeepLink; 118-161 applyCrewDeepLink
Read ui/src/navigation/roomUrl.ts (168 lines)
  21 CREW_KEYS view, agent; 46-57 crewHash; 59-61 hashHasCrewView; 66-68 isLinkableCrewId; 70-73 crewRoomIdOf (null for an override);
  76-80 buildCrewRoomLink; 100-112 installRoomUrlSync (strips on an override); 144-150 onCrewLinkOutcome; 153-167 installAddressReaders
Read ui/src/navigation/host.ts
  69-71 roomKeyOf: `${agentId}\n${threadId ?? ''}`
Read ui/src/navigation/conversationShell.ts (137 lines)
  32-69 presentInConversationShell (room selects as given; never branch 64-67); 75-107 createShellPresenter with deferred(); 110-123 readers (crew only)
Read ui/src/navigation/navigate.ts
  5-7 navigate = openDestination(ref, { store: useStore })
Read ui/src/deepLinkView.ts (100 lines)
  26-36 VIEW_TARGETS (no `room`); 79-81 wardroom -> openWardRoom()
Read ui/src/App.tsx:80-110
  94 applyDeepLinkView at boot; 101-103 installAddressReaders; 109 installRoomUrlSync
Read ui/src/components/sidebar/threadApi.ts:1-130, 500-640
  54-57 isContextIdentifier (<=256); 503-505 isBoundedLiveThreadId; 571-584 getThread (null for 404, !ok, rejection, bad body); 593-609 getOrCreateAgentThread
Grep "getThread\(" ui/src
  ChatsPanel.tsx:375; ProfileChatTab.tsx:793; threadApi.ts:571; LiveToolProgress.test.tsx:185,196,209
Read src/probos/routers/threads.py:355-370 ; Grep "_get_store|503"
  363-369 GET /{thread_id} -> 404 "Thread not found"; 38-41 503 "Chat thread store not available"
Read src/probos/threads/__init__.py:104-120, 342-347, 1047-1053, 1287-1299 ; Grep "uuid"
  118-119 system-main-chat, system-ships-computer (participants []); 342-347 get_thread, no archived filter; 1047-1053 delete; 258 uuid4().hex ids
Read src/probos/substrate/agent.py:41-42
  self.id = kwargs.pop("agent_id", None) or uuid.uuid4().hex
Read ui/src/components/chats/ChatsPanel.tsx:340-395
  362-386 handleOpen: getThread, hostAgentId, setChatThread, navigate({ kind: 'room' }), close
Read ui/src/components/chats/chatFilters.ts:12-30, 60-80
  type-only imports; 27-30 crewParticipantIds (isCrew); 78-80 hostAgentId = first crew participant
Grep "kind: 'room'" ui/src (tests excluded)
  BridgeNotifications.tsx:201; ChatsPanel.tsx:384; NewChatModal.tsx:81; WorkBoard.tsx:865; destinations.ts:22
Read ui/src/components/work/WorkBoard.tsx:98-115 ; Read ui/src/components/bridge/BridgeNotifications.tsx:165-200
  105-107 isBoundedId (<=128); 183 hostAgentId; 194-199 hydrateCrewSession before opening
Read ui/src/store/useStore.ts:1900-1930, 2505-2536 ; Grep "setChatThread: "
  1906-1913 openAgentProfile clears the override; 1917-1922 openGroupChatThread; 2510-2532 openWardRoom (2511 sets wardRoomOpen first); 760, 2319 setChatThread
Grep "openWardRoom" ui/src
  production: deepLinkView.ts:80; useStore.ts:838,2510; stations.tsx:101,112 (no argument at any call)
  tests: deepLinkView.test.ts:22-35,84,104; stations.test.tsx:214-229 (229 toHaveBeenCalledWith()); IntentSurface.commandPalette.test.tsx:71-79;
  WardRoomPanel.test.tsx:59-75; destinations.ad1308.test.ts:40,68,90-97; host.ad1308s2.test.ts:376-383; conversationShell.readers.ad1308s3b.test.ts:33
Read ui/src/components/bridge/stations.tsx:85-120 ; Grep "^import"
  99-102 Expand: setWardRoomView('channels'), openWardRoom(); 111-112 Ward Room action; no navigate import
Read ui/src/components/bridge/paletteCommands.ts
  20-37 the palette runs station actions' onInvoke
Read ui/src/components/profile/AgentProfilePanel.tsx:90-134, 385-455, 520-590
  23-24 imports roomKeyOf, buildCrewRoomLink, crewRoomIdOf; 103-119 group surface and host; 391-415 link state keyed by roomKey;
  406-408 the gate crewRoomIdOf; 425-441 copyRoomLink; 543-555 the Copy link IconButton
Read ui/src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx:60-491
  272-288 6.6-4; 300-321 6.6-6 (317); 323-340 6.6-8 (335); 342-490 6.6-7, 6.6-9, 6.6-10 (1:1 rooms; 6.6-9's group steps assert no status, not the control)
Read ui/src/navigation/__tests__/roomUrl.ad1308s2.test.ts:150-259
  215-238 6.2-11 (228 '#desktop', 229 four writes, 231-237 #view=wardroom untouched)
Read ui/src/navigation/__tests__/destinations.ad1308.test.ts:30-110 ; singleEntry.guard.ad1308.test.ts (79 lines)
  90-98 the openWardRoom title; guard 15 ALLOWLIST, 17-18 the two regexes, 52-57 self-test
Read ui/src/deepLinkView.test.ts:18-107 ; ui/src/components/bridge/__tests__/stations.test.tsx:205-233 ; ui/src/__tests__/IntentSurface.commandPalette.test.tsx:60-84
Read ui/e2e/_helpers.ts:100-270
  107 fixtures map; 195-211 a fixture answer is fulfilled 200 (json, or text/plain GET); 226-227 everything else denied, abort('blockedbyclient'); 260-262 escapedHttp
Grep "installIssue1369Isolation\(" ui/e2e
  11 specs + _helpers.ts
Grep "location\.hash|toHaveURL|page\.url\(\)" ui/e2e ; Read conversation-viewport.spec.ts:995-1015, 1100-1115, 1636-1649
  hash asserted only at entry ('' or the route's own); ad1308s2-host.spec.ts:287-330 crew links and #view=wardroom; 332-346 clipboard permissions
Grep "reload\(" ui/e2e
  ad1308s2-host:305, ad1308s2b-band:426, ad1308s3c-layout:322,677,736,744 (crew rooms only), approval-ui:246, capability-fulfilment-retry:158 (no room)
Read ui/e2e/ad1308s3b-shells.spec.ts:100-175 ; Grep 3c spec helpers
  42 roomAB fixture; 136-149 fixtures(); 3c spec 166, 259, 313-314 (openApp goes to /#desktop), 340, 554, 562
Grep "PORT ?? '" ui/*.config.ts ; Grep "5211"
  5189 5191 5193 5195 5199 5201 5203 5205 5207 5209 taken; 5211 only in the plan and the 3b/3c prompts
Grep "deleteThread\(" ui/src (tests excluded) ; Grep "<ThreadSidebar" ui/src (tests excluded)
  ThreadSidebar.tsx:765 only; mounted by CompactApp.tsx:232 and MobileShell.tsx:247 only
Glob D:\ProbOS\reports\**\*oom* ; Glob docs/research/*oom*
  "Rooms in agent frameworks.md" only; nothing in docs/research
```

`gh` was not run (the request reserved it): #2034's comment 7459078034 (F118 to F129) and #1363's comments were not read; the row texts used are the request's.

### Absence Verified (2026-12-06)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No test exercises the `never` branch | Grep `unknown destination\|kind: 'wardroom'` in `ui/` (node_modules excluded) | `destinations.ts:58`, `conversationShell.ts:66` only | yes: the plan's "exhaustive-kind cases" are the two production switches, and P5 is a title |
| 2 | No producer passes an empty or out-of-domain room id | Grep `kind: 'room'` and `openGroupChatThread` in `ui/src` (tests excluded); the guard test | producers `ChatsPanel.tsx:384` (server id), `NewChatModal.tsx:81` (server id), `BridgeNotifications.tsx:201` (<=256, `threadApi.ts:54-57`), `WorkBoard.tsx:865` (<=128); `openGroupChatThread` called only at `destinations.ts:54` | yes: F65 stays injected-only; admission refuses nothing a producer sends |
| 3 | Nothing but the 3d readers will act on `view=room` | Grep `view=room\|thread=` in `ui/src/navigation/__tests__`; Read `deepLinkView.ts:48-56`, `destinations.ts:91-97`, `entryRoute.ts` (keys only, S3b-D1) | no test uses either; `parseViewTarget` returns null for `room`; the crew parser needs `view=crew`; the entry reader routes on keys | yes |
| 4 | No call passes a Ward Room channel | Grep `openWardRoom` in `ui/src`, tests excluded | `deepLinkView.ts:80`, `stations.tsx:101,112`, all `()` | yes (F135) |
| 5 | Only Compact and Mobile can delete a thread | Grep `deleteThread\(` and `<ThreadSidebar` | `ThreadSidebar.tsx:765`; mounts `CompactApp.tsx:232`, `MobileShell.tsx:247` | yes (live check step 4 uses `#compact`) |
| 6 | The harness cannot serve a 404 | Read `_helpers.ts:195-227` | only 200 JSON or 200 `text/plain` GET are fulfilled | yes (S3d-D11) |
| 7 | No other spec reloads with a group room open | Grep `reload\(` in `ui/e2e` and read each site | crew rooms or no room | yes |

---

## 26. Drift against the plan (anchors read at `40fafc43`) and the request

| # | Plan or request | At `0fc70286` | Disposition |
|---|---|---|---|
| 1 | Request: "3b made `roomUrl.ts` the parsed reader" | The parsed entry reader is `entryRoute.ts` (S3b-D1); 3b changed only `keyOf` and `isLinkableCrewId` in `roomUrl.ts` (`:27-30`, `:66-68`) | noted; no effect on 3d |
| 2 | S3-D11: "the host rule of `ChatsPanel.tsx`'s open path, `:376`" | `handleOpen` is `:362-386`; the host at `:379`, `navigate` at `:384` | re-anchored; the rule is `hostAgentId` (`chatFilters.ts:78-80`) |
| 3 | 4.3: "`destinations.ad1308.test.ts`' exhaustive-kind cases (the `never` branch, `destinations.ts:51-54`)" | No test exercises the branch (absence 1); the branch is `:56-59`, and 3b added a second switch (`conversationShell.ts:39-68`) | P5 is a title; 6.6-8 pins both branches; 4.4 adds the shell's case |
| 4 | S3-D11: "`openDestination` refuses an empty or invalid id" | No producer sends one (absence 2); producers' bounds differ (128 and 256) | S3d-D4: 256, no control character |
| 5 | S3-D11 and the live check imply the address names a group room | The 2a sync strips on a group room (`roomUrl.ts:106-110`; 6.2-11) | S3d-D5; P4 |
| 6 | Outcomes `unknown_room`, `unavailable`, `invalid` | `unavailable` exists since 3b (`destinations.ts:24-26`) | 3d adds two; `invalid` also covers a hostless thread (S3d-D3) |
| 7 | S3-D12: `channelId?` | No producer passes one (absence 4) | kept as bound; F135 |
| 8 | 4.3's file list | It omits `e2e/_helpers.ts` (S3d-D11), `singleEntry.guard` (P6) and the copyLink and roomUrl pins; `CompactApp.tsx` and `MobileShell.tsx` need no change (their reader is in `conversationShell.ts`) | added; section 11 |
| 9 | 4.3's browser spec: four tests | A premise test (L0) and the Compact reader (L5) are added; Mobile is jsdom only (no touch project) | section 9, R3 |
| 10 | Live check: "delete that room in Conversations" | The full App's Conversations cannot delete; only `ThreadSidebar` can (absence 5) | step 4 uses `#compact` |
| 11 | Section 5: 3d commits the study "and its notes" | Only `Rooms in agent frameworks.md` exists under `D:\ProbOS\reports` matching the name; no notes file was found | S3d-D12 commits the one file; the orchestrator asks the Captain for the notes if they exist elsewhere |
| 12 | 4.3: about 50 tests | 65 named cases | S3d-D1: under 80, no split |
| 13 | The plan's F numbers F74 to F83 | #2034 holds F1 to F129 | new rows from F130 |

---

## 27. Execution instructions (the highest-risk constraints, restated)

- **M1 runs before any `ui/src` change**, and M2 is built only if L0 holds.
- `getThread` does not change. `roomKeyOf` does not change. `CompactApp.tsx`, `MobileShell.tsx` and every file of section 11 do not change.
- Compact and Mobile write nothing to the address; nothing in `conversationShell.ts` names `openAgentProfile`, `openGroupChatThread`, `openWardRoom`, `activeProfileAgent` or `activeProfileThreadId` as a write.
- The helper change is additive (4.7); rerun the ten configs in M4.
- Only the pins of 5.5 change, each with its inline reason. Stage explicit paths; never `git add -A`. `prompts/_hxi_*` and `prompts/_TEMPLATE.md` are never committed.
- Never build into `D:\ProbOS\ui\dist`, never restart the vessel, never touch `config/system.yaml`.

---

## 28. Build notes (2026-12-06, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M0 held; M1 measured the premise and it holds (S3d-D11).** M0's anchors held at the build base `0fc70286` with three differences that change nothing: `openFromBand` is defined at `ad1308s3a-lifecycle.spec.ts:429`; 3b's `room-ab` has two participants, 3d's L0 fixture three, as section 9 says; and the isolation helper has eleven importing specs, `ad738f-voice-picker.spec.ts` among them and no `ad1207` spec (see item 9). M1's premise test L0 (a real Chromium, 2026-12-06 15:13Z to 15:14Z, three projects, 3 passed in 14.7 s, #1363 comment 7459680168) confirmed what the thread read assumes: a fixture's JSON reaches `fetch` as `ok` with status 200 and the fixture's id (`room-ab`); `fixtureStatus(404, { detail: 'Thread not found' })` as `ok` false, status 404 and that detail; `fixtureAbort('connectionrefused')` as a rejection with a `TypeError` (one delivery, no retry); and the id `a/b`, read as `a%2Fb`, reaches the fixture of its own key. Twelve deliveries per project, none a denied read and no socket denied; the denied reads are only the three of every load, `GET /api/system/extensions`, `/api/perception/budget` and `/api/config`, tolerated and not fixtured, as in 3c.
2. **The harness repairs of M1 (S3d-D11).** M1's round 1 (reviewer, GPT-6.1 Sol) found three things; two were injected-only and not regressions, and all three were repaired anyway, because `_helpers.ts` is shared by eleven specs and a later fix would repeat every config's browser run: the status answer always carries the JSON content type (Playwright adds one only for a truthy body, `playwright-core/lib/coreBundle.js:54921,54955-54956`), the `afterEach` denied-thread assertion reads the live list instead of a copy taken before two awaits, and two ordering comments that overclaimed were corrected. The helper's diff is added lines only (41), so every existing fixture answer takes the old path (pin P7).
3. **S3d-D8 as built (changes S3d-D8, 4.2, 4.3, 4.4, 6.2, 6.3, 6.4, 6.7, section 14 and adds pin P9; the Architect decided O1, N4 and N5, the orchestrator A1).** The first form recorded the open-room pair when the read started and made a changed pair `unavailable`. Four changes followed, each from a defect the contract's form left reachable:
   - **O1 (M2a, ordinary reach; the Architect, #1363 comment 7461238270).** A Compact or Mobile sidebar pick made while a boot link read was in flight could still write the thread into `chatThreads`: the shell's epoch vetoed the selection but the reader hydrated first. `ShellPresenter` gains a required `current()` (a guard that is true until the next `present` or `cancel`; `deferred()` is built on it), `RoomLinkDeps` an optional `isCurrent`, and `applyRoomDeepLink` checks it before the thread is hydrated and again after. The shells' room readers capture `deferred()` and `current()` in the same step (`installConversationShellReaders` takes `Pick<ShellPresenter, 'deferred' | 'current'>`). New cases 6.3-11, 6.3-12 and 6.4-12 (in 3b's presenter test) and 6.7-8; pin P9: 3b's readers test, whose presenter stubs gain `current: () => () => true`.
   - **A1 (M2b round 1, ordinary reach; the orchestrator, without a consult; the Architect ratified it in comment 7463089742).** In the full App the sync writes with `replaceState`, which fires no `hashchange`, so a link read in flight is not cleaned up when the Captain opens another room, and a stale 404 was reported `unknown_room` and cleared the NEW room's address. A link superseded by the time its read settles is `unavailable`, whatever the server said; the check is the settle handler's first line, before `missing` and `unavailable` are mapped, and runs again after `setChatThread`. New case 6.3-13 and 6.2-15.
   - **N4 (M2b round 2; the Architect, comment 7463089742).** The open-room pair cannot see a path a click reaches: room A open, a typed link to a missing room T, then B and A opened before the answer, so the pair is A's again and T's 404 cleared A's address. `onLinkOutcome(deps, applied?)` clears the address only while it still names the outcome's own link (the same agent or the same thread); `onCrewLinkOutcome` stays as its alias. This also closed the microtask window the round's reviewer called N1. New cases 6.2-16 to 6.2-18.
   - **N5 (M2b round 3, ordinary reach; the Architect at the round-three brake, comment 7464801730).** In the full App `installAddressReaders` passed no `isCurrent`, so the open-room pair was the only token and cannot see A, B, A: a typed link to an existing room could still open that room over the one the Captain had last chosen. The room link now gets `isCurrent: () => parseRoomDeepLink(deps.location.hash)?.threadId === linkThread` (the link's hash parsed once, outside the closure; `deps.location`, never the global): the sync rewrites the address on every room change, so a navigation away supersedes the link for good and only a new `hashchange` can make the address name it again, and that first runs the cleanup that aborts the read. The pair stays a further check. A shell's `isCurrent` stays its epoch and the crew link is unchanged. Own commit `2cb44861`, reviewed beside M3 by two fresh reviewers, each with a separate verdict line for it (both READY). New cases 6.2-19 and 6.2-20 (the control).
4. **M2 was built as M2a and M2b (the orchestrator's decision, to keep each Builder delegation near its bound; 46 cases were too many for one).** M2a is `threadApi.ts` (`readThreadPresence`), `destinations.ts` (the `wardroom` kind, the outcomes, `validRoomId`, admission, `isLinkableId` moved in from `roomUrl.ts`, `parseRoomDeepLink`, `applyRoomDeepLink`, with one private mechanism, `decideOnceOnRoster`, for the crew and room appliers) and, in `conversationShell.ts`, `presentInConversationShell` (its `never` branch would not compile without the `wardroom` case) and, from the O1 repair, `ShellPresenter.current()` with `deferred()` built on it; M2b is `roomUrl.ts` (`RoomAddress`, `roomAddressOf`, `buildRoomLink`, `roomHash`, `hashHasRoomView`, `onLinkOutcome`, `installAddressReaders`, the sync) and the shells' readers. Two departures inside M2b: the shells' and the full App's wrappers look `readThreadPresence` up when a link is read, not when it is installed, because eighteen existing test files mock `threadApi` with factories that lack the new export; and the sync compares an address key, so a room and the same host's 1:1 swap forms in place, one write each way. `crewRoomIdOf`, `buildCrewRoomLink`, `crewHash`, `isLinkableCrewId` and `onCrewLinkOutcome` have no production caller now and stay (4.3; four test files import them).
5. **M3 (4.5, 4.6).** `AgentProfilePanel.tsx` builds the link from `roomAddressOf` and `buildRoomLink` instead of the crew-only gate; `stations.tsx` calls `navigate({ kind: 'wardroom' })` from the Communications Expand (after it sets the channel view) and from the Ward Room action; `deepLinkView.ts` dispatches `openDestination({ kind: 'wardroom' }, { store })` and stays dependency-injected. The single-entry guard names `openWardRoom` and its allowlist is unchanged (P6). Opening the Ward Room while a room is open minimizes the room (the host's slot rule, `host.ts:109-115`, S2-D2), which clears the open-room pair and so supersedes a pending link read; it does not when the open room has a call in progress, and opening the Bridge at 800 px and above closes nothing. Typing `#view=wardroom` instead runs the hash reader's cleanup first, which aborts the pending read (`roomUrl.ts:179-181`). F136's accepted window therefore is: the Bridge or the Ward Room is opened other than by typing its hash, the open room stays unchanged (no room open, a call in progress, or the Bridge beside the room) and the link is still current; the late-settling link then opens its room, and when that changes the open room's identity the host closes the Ward Room (and the Bridge below 800 px), as F136's text says (`host.ts:90-93,108`). If the resolved `hostId` and `threadId` equal the stored open-room pair, the host closes nothing; naming the same thread alone does not guarantee this, because its host is resolved afresh.
6. **Counts and pins.** Section 6's 65 new cases became 76, in ten files: nine new (the contract's eight, with 6.6 split into `wardroomDestination.ad1308s3d.test.ts`, node environment, 6.6-1 to 6.6-4 and 6.6-8, and `wardroomDestination.consumers.ad1308s3d.test.tsx`, jsdom, 6.6-5 to 6.6-7, because a module mock applies to a whole file and M2a's cases there test the real `openDestination`) and 6.4-12 in 3b's `conversationShell.presenter.ad1308s3b.test.ts`; by file 6.1 7, 6.2 20, 6.3 13, 6.4 6, 6.5 8, 6.6 8, 6.7 8, 6.8 5 and 6.4-12 1 (counted by script from the diff). The eleven the build added are 6.2-15 to 6.2-20, 6.3-11 to 6.3-13, 6.4-12 and 6.7-8. Seven pins changed as written, each with its reason inline: P1 to P3 (2a's copy-link cases that said a group room has no Copy link), P4 (`roomUrl.ad1308s2.test.ts`: a group room now writes its link), P5 (`destinations.ad1308.test.ts`: the title), P6 (the guard) and P9 (the readers test, item 3); P7 is the helper (item 2); P8 (any other failure is a finding) produced only P9.
7. **The browser spec.** `ui/e2e/ad1308s3d-rooms.spec.ts`, `playwright.ad1308s3d.config.ts` and `vite.ad1308s3d.config.ts` (port 5211, no proxy), cloned from 3c's pair as section 9 says and run through the isolation helper: six tests in three projects (`w390`, `w768`, `w1440`), 18 runs, all passing, 36.0 s and 38.1 s in two runs of the Builder's lab. Lines at the commit: L0 :267, L1 :352, L2 :405, L3 :417, L4 :431, L5 :476. Five fixture keys were added to the contract's list, each from the denied reads of a first run: `GET /api/threads?include_archived=false&limit=100` (the list: `[room-ab]` in L1 only, empty elsewhere so that L5 has no listed room to fall back on), `GET /api/threads/summaries`, `GET /api/threads/room-ab/messages?limit=200`, `GET /api/wardroom/channels` and `GET /api/wardroom/notifications?agent_id=captain`. What the final spec measured: L1's Copy link is 24 by 24 px, centre (247, 123) at 390 and (377, 123) at 768 and 1440; it copies `http://127.0.0.1:5211/#view=room&thread=room-ab`; L2 shows one 404 delivery and L3 one aborted delivery, each with the thread read once; L5 shows `data-thread-id="room-ab"`. **Two departures from section 9's wording, both judged justified by the spec's reviewer.** L1 writes the copied link into the address with `history.replaceState` and reloads, because `page.goto` of the link from `#desktop` is a same-document navigation (the marker stayed): it exercises the boot reader, and the `hashchange` reader of a typed link is Vitest cases 6.2-18 to 6.2-20. L4 expects focus back on the Ward Room action only where the host rule (S2-D2) keeps the Bridge beside the Ward Room, at 800 px and above; at 390 and 768 px the Bridge closes and focus goes to `#bridge-launcher`. L4 would stay green if the legacy direct `openWardRoom()` writers came back: it pins presentation and focus, and the single-entry routing is 6.6 and P6.
8. **The ten other isolated configs, on the commit before the spec's (`151a6b43`; only the spec differs at `1837a508`), through the host-check wrapper, one at a time.** `ad1308s3c` 20 passed and 1 skipped; `ad1308s3b` 16 and 9; `ad1308s3a` 24; `ad1308s2c` 11 and 5; `ad1308s2b` 18; `ad1308s2` 18; `ad1308` 15; `ad1202` 30; `ad738f` 2 (no baseline had been recorded; both tests pass); `issue1369` 70 passed and 1 failed, the known F35a failure only: `conversation-viewport.spec.ts:72:1` fails at its assertion on line 387 with the two extra denied reads `GET /api/hearing/state` and `GET /api/lessons/status`, an assertion block identical to 3c's run (only the worktree path in the stack line differs). `ad1207` ran for continuity: 4 passed. In all, across the eleven runs: 228 passed, 15 skipped, 1 failed (F35a).
9. **Drift against section 10.** The section lists `ad1207` among the helper's consumers; its spec (`fault-visibility.spec.ts`) routes by itself and does not import the helper, and `ad738f` does. The ten consumers that run through a config are `ad1308`, `ad1308s2`, `ad1308s2b`, `ad1308s2c`, `ad1308s3a`, `ad1308s3b`, `ad1308s3c`, `ad1202` (two specs), `ad738f` and `issue1369`.
10. **S3d-D12 and the research notes.** The contract's drift row 11 searched `reports/` and found only the study; the four notes the plan means are under `research_notes/Rooms in agent frameworks/` and are committed with it, byte for byte: `docs/research/rooms-in-agent-frameworks.md` is the report verbatim under a two-line header naming its source and the Captain's comment 7403559180 (25,841 bytes; the source's SHA-256 begins `9d3ad149`), and `docs/research/rooms-in-agent-frameworks-notes/` holds `agent_framework_rooms.md` (`d1a3497d`), `presence_oversight_perception.md` (`f451662f`), `protocol_and_world_rooms.md` (`7fb91a6e`) and `recent_agent_workspaces.md` (`73ef0030`), SHA-256 prefixes verified against the sources. A scan of the study for commercial terms (prices, revenue, competitors, go-to-market and similar) found nothing.
11. **Mutation (section 14): the campaign of record.** Each row is one or more exact-string edits of one root file, the baseline of each command runs first, and the edited file is compared with its blob after every row.
   - **Vitest, 37 rows, one worker, on a junction-based export of `151a6b43`: 37 killed, 0 survive, 0 restore failures, 0 inconclusive (209 s of rows).** The sixteen baselines passed first (243 tests in 16 commands). The rows are the 29 of section 14, seven for the amendments of item 3 (D8a to D8g) and one the build added, 28b (the Communications Expand calling `openWardRoom()` directly, the other form of row 28). Every case that section 14 names for rows 1 to 29 is among the cases that fail, and so is every case named for the D8 rows but one: D8f also names 6.2-18, which does not fail, because since N5 the address-bound `isCurrent` is that case's first defence and `applied` its second (a joint-defence case); D8f is killed by 6.2-16 and 6.2-17. 145 failing cases in all, read from the harness's output by a script. D8e (the first-line check moved below the `missing` and `unavailable` mappings, the pre-repair order) is killed only by 6.3-13; D8g (the full App's reader passes no `isCurrent`) only by 6.2-19; row 25 (the shell's room applier makes its presenter when it presents) only by the second pass of 6.7-4, which holds currentness neutral. D8a to D8g: D8a the settle handler's first `superseded()` check deleted (6.3-11, 6.3-13, 6.7-8), D8b the check after `setChatThread` deleted (6.3-12), D8c `current()` never turns false (6.4-12, 6.7-4, 6.7-8), D8d `current()` false from the start (6.4-12, 6.7-1), D8e as above, D8f `onLinkOutcome` ignores `applied`, D8g as above.
   - **The browser rows B1 to B5 and the helper rows H1 and H2 of section 14, on the committed bytes (a real-modules lab, the eleven files it holds for this slice compared one by one with `1837a508`'s blobs, 2026-12-06 22:20Z to 22:31Z): 9 harness runs, 9 killed, each in all three projects, 0 survive, 0 restore failures, 0 inconclusive.** The whole spec passed first (18 passed, 35.6 s). The baseline of each row's test (L0, L1, L2, L3 and L5) passed, and then the test ran alone in all three projects (a `:<line>` argument, `wall` 300 s) against one mutant; H1 and H2 each name two tests, so each ran as two rows. Each row is exact-string edits of one lab file (every `old` occurs once in its blob; B1 to B5 reuse the edits of Vitest rows 20, 21, 4, 27 and 24; the edits are in `mut-spec-3d-browser.json`); the harness compared the file with its blob after every row, the six files were hashed again afterwards by the Builder and by the orchestrator (all equal), and the whole spec ran once more on the restored lab (18 passed, 36.3 s). The assertion that fails first, in each of the three projects (`w390`, `w768`, `w1440`):

| Row | File | Mutation | Test | The assertion that fails first |
|---|---|---|---|---|
| B1 | `roomUrl.ts` | the sync writes only a crew address, so a room is stripped | L1 `:352` | "the address names the group room": expected `#desktop&view=room&thread=room-ab`, received `#desktop` |
| B2 | `roomUrl.ts` | `onLinkOutcome` keeps the link on `unknown_room` | L2 `:405` | "the stale link cleared itself": expected `#desktop`, received `#desktop&view=room&thread=gone-room` |
| B3 | `threadApi.ts` | a rejected read is answered `missing` | L3 `:417` | "the link is still in the address": expected the room link of `far-room`, received `#desktop` |
| B4 | `AgentProfilePanel.tsx` | the Copy link gate back to the 1:1 only | L1 `:352` | "the Copy link control is there": the `Copy link to this room` button is not visible (10 s timeout) |
| B5 | `conversationShell.ts` | the shell's readers without the room applier | L5 `:476` | "the conversation shows the linked room": the `data-thread-id` of `compact-conversation` is empty where `room-ab` is expected |
| H1 | `_helpers.ts` | `fixtureStatus` fulfils status 200 whatever it is asked | L0 `:267` and L2 `:405` | L0 `:277`: the 404 answer reads `ok` true and status 200; L2: the stale link does not clear itself |
| H2 | `_helpers.ts` | `fixtureAbort` fulfils 200 with a null body instead of aborting | L0 `:267` and L3 `:417` | L0 `:278`: the refused read resolves instead of rejecting with a `TypeError`; L3 (a weaker kill, by the isolation guard: the mutant's fulfilled answer is not recorded as allowed, so `escapedHttp` holds `http://127.0.0.1:5211/api/threads/far-room`, `:204`) |

   - **The files the rows edit, and the rows to rerun if one differs** (the blob and SHA-256 columns are prefixes, 12 and 16 hex digits; the SHA-256 is of `git cat-file blob`; the row ids are those of section 14 with 28b and D8a to D8g; the eight production and helper files have the same blobs at `151a6b43` and at `1837a508`, which changes only the spec, whose row is its blob at `1837a508`; paths are under `ui/src/` except the two `e2e/` paths, which are under `ui/`):

| File | Blob (first 12) | SHA-256 (first 16) | Vitest rows | Browser rows |
|---|---|---|---|---|
| `components/sidebar/threadApi.ts` | `4aa2116f981e` | `a44e6039870d1521` | 1 to 4 | B3 |
| `navigation/destinations.ts` | `606d64a3b059` | `f596449b725e17f1` | 5 to 15, D8a, D8b, D8e | |
| `navigation/roomUrl.ts` | `ebd1bd51a479` | `6e92ee9a0bdb9aee` | 16 to 23, D8f, D8g | B1, B2 |
| `navigation/conversationShell.ts` | `72a601302da2` | `6ee1cbb05c19faf6` | 24 to 26, D8c, D8d | B5 |
| `components/profile/AgentProfilePanel.tsx` | `ee198ed4e893` | `2ee6fb24b02d8aff` | 27 | B4 |
| `components/bridge/stations.tsx` | `8e12257b3a86` | `813c361f2c8df7d8` | 28, 28b | |
| `deepLinkView.ts` | `2be182584955` | `d689e0f8e7bbace3` | 29 | |
| `e2e/_helpers.ts` | `38ddfe19c39a` | `b94e9dbc353b7bf4` | | H1, H2 |
| `e2e/ad1308s3d-rooms.spec.ts` | `2d347c06844f` | `38122cfec3a61ad5` | | every browser row (the spec under test) |

12. **Reviews, and the amendments to the contract's text.** Reviewers were GPT-6.1 Sol, fresh per part. M1 took 2 rounds; M2a 2 (the tests reviewer's four findings were fixed; the production reviewer's F1 and F3 were fixed by O1, and its F2 and F4 are the follow-ups F138 and F139 below); M2b 3, then N5's repair (round one: both NOT READY, the production reviewer with A1; round two: both NOT READY (a test fixture that shared an object with the fake server's reply, comments that overclaimed, a roster fixture that was not a crew member), and the Architect's consult found N4; round three: the tests reviewer READY, a fresh production reviewer READY after eight minutes, and the original production reviewer, 93 minutes in, NOT READY with N5); M3 2 for the tests (production READY for both M3 and N5 in the first round, the tests reviewer NOT READY on two P3, the delta READY); the browser spec 2 (one P3, an overclaiming header comment). The lesson of M2b's round three is that the slow deep reviewer found the defect a fast fresh one had missed. **Size findings: 6** (M2a: an unused fixture parameter, deleted in round 1, and F140, filed; M2b: a one-caller helper and an inert probe, both deleted in round 1, and a comment parenthetical, recorded and deleted in M3; M3: a harness property nobody read, deleted in round 1). Four corrections of this contract's text: step 6 of section 20 holds at 800 px and above (below it the Bridge closes and focus returns to the BRIDGE launcher); section 22's F136 holds only when the Bridge or the Ward Room is opened other than by typing its hash and the open room stays unchanged, and its closes follow only when the late link changes the open room's identity (item 5); S3d-D5's last sentence ("a `#view=wardroom` hash is never touched") holds for stripping only, because writing a room's link replaces whatever `view` the address names (`roomHash`); and S3d-D4's "in both presenters" holds for the ids of a `room` reference, while a `wardroom` reference's `channelId` is checked in `openDestination` only (the shells answer `unavailable` for every Ward Room reference, 6.6-4). New rows for #2034 after the merge, after F130 to F137: **F138** (a presence body with no string `title` is accepted and `chatDisplayName`, `chatFilters.ts:97`, then throws; the real serializer includes `title`, and `getThread` is as loose: tighten both together), **F139** (pre-existing: `applyCrewDeepLink` delivers a synchronous outcome after its own cleanup if a presenter runs the cleanup before returning; `destinations.ts`, `decideOnceOnRoster`'s string branch) and **F140** (size: two redundant `mockClear()` and `mockReset()` calls at `conversationShell.presenter.ad1308s3b.test.ts:397-398`). Recorded and closed in the slice: N1, N4, N5.
