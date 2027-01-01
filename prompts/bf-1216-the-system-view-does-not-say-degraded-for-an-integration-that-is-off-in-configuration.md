# BF-1216 -- The System view does not say "degraded" for an integration that is off in configuration

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in two rounds of the contract review. Revision 1 (19 hunks) after round 1 (eight findings, two P2, two P3 and four P4, each verified against the code, and one injected-only item): the mutation row that names a file which no block changes (BridgeSystem) is explained, and the campaign's manifest lists it with equal hashes, which the orchestrator's tooling now writes; a deletion is spelled the way the campaign runner reads it; the vessel's rows without typed configuration are described as the route builds them (a present dependency other than NATS is `initialized`); the rule and its property carry their conditions (a successful read, six valid rows of strings), and a state that the parser does not know is named as refused there; the test header names the fetch double and the fake clock, and the timers of the new runs are listed; the two existing runs that draw a different line and do not check it are named; the count of production files of batch 15 is five; the scope sentences speak of production and test files; and a new follow-up row records the parser's acceptance of a value that is not a string (injected-only). Revision 2 (text only, by the orchestrator) after round 2 (two findings of ordinary reach, one P3 and one P4, and one injected-only item, each verified against the code): an unknown state string discards the integration cohort and not the services response; the no-press statement is about the nine new runs; and the new row's consequence of an object whose string conversion throws, with its priority P3; no round 3, under the lane's rule for text-only repairs. The production block and the cases of the new runs are as the Architect first wrote them, and so are the ten mutation rows, except that the orchestrator spelled row 8's deletion `(none)`, which the campaign runner reads; only the comment of TF-1 changed. After the code review of the built candidate (one P4 finding of ordinary reach, verified against the code), the orchestrator repaired one sentence of section 6: the mutation rows change no effect, dependency or public signature.

**Status:** revision 2, after round 2 of the contract review: final
**Issue:** #2034 (F509). It stays open.
**Depends on:** nothing that is not merged, apart from batch 15, which the batch is cut from.
**Tests:** 9 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `94ab162caa42830ff4288a648efa22d431a512b3` (read at `7a197de60f82c0379c8677339084c57bd2aa8887`). Blobs: HS `9350cac544294b886d7be4d726e6aade8db5af3f`, TF `67bd943a073a0fc3bdef15b9804b34efec8c2e1c`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of both files.

## 0. Scope

The summary line above the six integrations, in the Bridge's System section and in the System view. UI only.

**Short names:** **HS** `ui/src/hooks/useServiceStatus.ts`; **TF** `ui/src/components/bridge/FullSystem.test.tsx`. Read only: **BS** `ui/src/components/bridge/BridgeSystem.tsx`; **FS** `ui/src/components/bridge/FullSystem.tsx`; **RS** `ui/src/utils/resourceState.ts`; **RD** `src/probos/routers/readiness.py`; **SY** `src/probos/routers/system.py`.

- Only HS and TF change among the production and test files.
- BF-1214 (`ProfileServiceTab.tsx`) and BF-1215 (`useSourceBindingsStore.ts`) share no changed production or test file with this change. Batch 15 changed neither HS nor TF.
- Every change edits the trackers `DECISIONS.md` and `PROGRESS.md`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| HS-1, TF-1, TF-2 | 9 | 4 fail, 5 pass | 1 to 10 | 632 files, 7,925 passed, 1 skipped (predicted) |

## 1. Problem

After a successful read with six valid rows, the line says "Integration checks degraded." when any of the six integrations is in a state other than `initialized` and `ready` (HS:136-140). An integration that is off in configuration is `disabled`, so it counts. The list under the line says "Disabled. Review configuration with the operator." for the same integration (BS:71-77; RS:159).

**What the vessel sends for each row, by reading** (SY:332-358; RD:32-108):

| Row | `disabled` | `unavailable` | Good state | Shipped setting |
|---|---|---|---|---|
| Records access | its switch is off | on, but no store | `initialized` | on (`config/system.yaml:778-779`) |
| Knowledge Browser | its switch is off | on, but no service | `initialized` | **off** (`config/system.yaml:1739-1740`; `src/probos/config_models/experience.py:638`) |
| Skill requests | its switch is off | on, but no store | `initialized` | **off** (`src/probos/config_models/crew.py:252`; not set in `config/system.yaml`) |
| Ontology graph | never: it has no switch (RD:36-38) | no ontology | `initialized` | no switch |
| Spatial layout | its switch is off | on, but no layout | `initialized` | **off** (`src/probos/config_models/experience.py:857`; not set in `config/system.yaml`) |
| NATS | its switch is off | on, but not connected, or its connection is not known | `ready` | on (`config/system.yaml:2299-2300`; the default without that file is off, `src/probos/config.py:3725-3726`) |

- `disabled` comes only from the typed setting, and it wins over a service that is present (RD:39-45, 83). Without typed configuration no row is `disabled`: a dependency that is present, other than NATS, is `initialized`; an absent one, and NATS in every case, is `unavailable` (RD:47-54, 83-90).
- This route never answers `unauthorized` or `failed`. The page accepts both (HS:70).

**Reach.** Ordinary, by reading. With the shipped settings three rows are `disabled`, so the line says "degraded" even when everything that is switched on works. Neither surface is showing when the page opens:

- **The Bridge's System section** is the body of the Engineering station, which starts closed (`ui/src/components/bridge/stations.tsx:163-170`; `ui/src/components/BridgePanel.tsx:46, 132`).
- **The System view** opens from that station (`stations.tsx:168, 179`), from the SYSTEM tab (`ui/src/components/ViewSwitcher.tsx:37`) or by `#view=system` (`ui/src/deepLinkView.ts:71-72`). The page starts on the canvas (`ui/src/store/useStore.ts:1847`).

The live vessel's settings were not read.

## 2. Solution

**Rule.** An integration that is off in configuration does not make the line say "degraded". After a successful read with six valid rows, any other state but `initialized` and `ready` still does.

| Observations | On the base | After | Case |
|---|---|---|---|
| all `initialized`, NATS `ready` | available | available | V-2 [nothing off] |
| three `disabled`, the rest good (the shipped settings) | degraded | **available** | V-1 |
| five `disabled`, the ontology `initialized` (every switch off) | degraded | **available** | V-2 [five off] |
| six `disabled` (not an answer of the vessel) | degraded | **available** | V-2 [six off] |
| some `disabled` and one `unavailable` | degraded | degraded | V-2 [nats down], [no service] |
| some `disabled` and one `failed` or `unauthorized` (not answers of the vessel) | degraded | degraded | V-2 [failed], [refused] |
| missing, or not the six valid rows | "Integration readiness unknown." | the same | existing (TF:168-186) |
| the latest read failed | the words of that failure, and "Stale snapshot." if data is held | the same | existing (TF:240-260) |
| a read runs and no data is held | "Loading." | the same | existing (TF:146) |

"Available" stands for "Scoped integration observations available." and "degraded" for "Integration checks degraded."

- **No new text.** When some are off and none is degraded, the line says "Scoped integration observations available." That is still true: the vessel answered with its six observations. Each switched-off row says so itself, directly under the line, and the list is always drawn.
- **The count line stays** ("5 initialization checks, 1 current connection check.", BS:68-70). It counts the rows that the vessel reported, and a switched-off one is reported. An existing case pins that a `disabled` row counts (TF:407-413).
- **The condition still names the states that do not count, not the faults.** The parser accepts six states (HS:70; section 9 has its one gap). An answer with any other state string discards its integration cohort, not the services response (the population line and the components stay), and the line says "Integration readiness unknown.", as on the base. A state that someone first adds to the parser's list would count as degraded until this condition names it.
- **`ServiceStatusResult` keeps its type** (HS:35-43). `summary` has one production reader (BS:58).

**Limit.** The line alone does not say that something is off. The list under it does.

**Rejected**
- **"... (3 off in configuration)".** It would stand on every vessel with the shipped settings and repeat what the rows say.
- **Leaving switched-off rows out of the count.** The count would then no longer match the six rows under it.

## 3. The change

**HS-1.** The SEARCH text occurs once in HS.

```
<<<<<<< SEARCH
  const successful = resource.status === 'ready' || resource.status === 'empty';
  const summary = !successful ? resourceMessage(resource.status)
    : !observations ? 'Integration readiness unknown.'
      : observations.some(entry => entry.state !== 'initialized' && entry.state !== 'ready')
        ? 'Integration checks degraded.' : 'Scoped integration observations available.';
=======
  const successful = resource.status === 'ready' || resource.status === 'empty';
  // BF-1216 (#2034 F509): an integration that is off in configuration is not degraded; its own row says "Disabled."
  const summary = !successful ? resourceMessage(resource.status)
    : !observations ? 'Integration readiness unknown.'
      : observations.some(entry => entry.state !== 'initialized' && entry.state !== 'ready' && entry.state !== 'disabled')
        ? 'Integration checks degraded.' : 'Scoped integration observations available.';
>>>>>>> REPLACE
```

## 4. Tests

Both blocks are in TF, which holds the cases that pin the line today. Each SEARCH occurs once.

**TF-1.**

```
<<<<<<< SEARCH
 * view (heading + ServicesGrid header) is unaffected, and that the System view
 * stays reachable via the engineering-system station launch.
 */
=======
 * view (heading + ServicesGrid header) is unaffected, and that the System view
 * stays reachable via the engineering-system station launch.
 *
 * BF-1216 (its own describe): what the line above the integrations says. Its
 * doubles are `fetch` and the fake clock. A request that it does not list fails
 * the case.
 */
>>>>>>> REPLACE
```

**TF-2.**

```
<<<<<<< SEARCH
describe('ServiceReadiness scope population', () => {
  afterEach(() => cleanup());
=======
/* BF-1216 (#2034 F509): an integration that is off in configuration does not make the line say "degraded". The rows have the shape
 * that `integration_availability` builds (src/probos/routers/readiness.py:67-108). That function never answers `unauthorized` or
 * `failed`, and never `disabled` for the ontology graph: [failed], [refused] and [six off] guard what the page does with them. */
describe('the integration summary (BF-1216)', () => {
  type State = 'initialized' | 'ready' | 'disabled' | 'unauthorized' | 'unavailable' | 'failed';
  const IDS = ['records', 'knowledge_browser', 'skill_requests', 'ontology_graph', 'spatial_layout', 'nats'];
  const SERVICES = 'GET /api/system/services';
  const STATUS = 'GET /api/desktop/status';
  const ACTIVITY = 'GET /api/wardroom/activity?limit=25&sort=recent';
  const AVAILABLE = 'Scoped integration observations available.';
  const DEGRADED = 'Integration checks degraded.';
  const DRAWN: Record<State, string> = {
    initialized: 'Initialized. Read operations have not been checked.',
    ready: 'Connected. JetStream operations have not been checked.',
    disabled: 'Disabled. Review configuration with the operator.',
    unauthorized: 'Access denied. Request appropriate access.',
    unavailable: 'Unavailable. Retry the request.',
    failed: 'Request failed. Retry the request.',
  };

  function observation(id: string, state: State) {
    const feature = id === 'spatial_layout' ? 'spatial_explorer' : id;
    const disconnected = id === 'nats' && state === 'unavailable';
    return {
      state,
      code: disconnected ? 'nats.disconnected' : state === 'ready' ? 'nats.connected' : `${feature}.${state}`,
      message: disconnected ? 'Connection unavailable. Retry the request.' : DRAWN[state],
      retryable: state === 'unavailable',
      id,
      scope: id === 'nats' ? 'connection' : 'initialization',
    };
  }

  let integrations: ReturnType<typeof observation>[] = [];
  let asked: string[] = [];
  let unexpected: string[] = [];

  const network = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`;
    asked.push(key);
    if (key === SERVICES) return res({ services: servicePayload().services, integrations });
    if (key === STATUS) return res(DESKTOP_OFF);
    if (key === ACTIVITY) return res({ threads: [] });
    unexpected.push(key);
    return res({ detail: 'Not Found' }, false, 404);
  };

  beforeEach(() => {
    asked = [];
    unexpected = [];
    vi.useFakeTimers();
    vi.stubGlobal('fetch', network);
  });

  afterEach(() => {
    cleanup();
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.unstubAllGlobals();
    expect(unexpected).toEqual([]);
  });

  /** Mounts the view over the six states, in the order of IDS, and checks the requests and the rows before a case reads the line. */
  async function open(View: typeof BridgeSystem, states: State[], requests: string[]): Promise<HTMLElement> {
    integrations = IDS.map((id, index) => observation(id, states[index]));
    render(<View />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect([...asked].sort(), 'premise: the requests that the view made').toEqual(requests);
    const region = screen.getByRole('region', { name: 'System services' });
    expect(
      within(region).getAllByRole('listitem').map(item => item.textContent?.split('): ')[1]),
      'premise: what each row says',
    ).toEqual(states.map(state => DRAWN[state]));
    return region;
  }

  const line = (region: HTMLElement): string | undefined => within(region).getByRole('status').textContent?.trim();

  it.each<[string, typeof BridgeSystem, string[]]>([
    ['BridgeSystem', BridgeSystem, [SERVICES]],
    ['FullSystem', FullSystem, [STATUS, SERVICES, ACTIVITY]],
  ])('V-1 [%s] with the shipped settings, three integrations off and the others good, the line does not say degraded', async (_name, View, requests) => {
    const region = await open(View, ['initialized', 'disabled', 'disabled', 'initialized', 'disabled', 'ready'], requests);
    expect(line(region)).toBe(AVAILABLE);
    expect(region).toHaveTextContent('Integration observations: 5 initialization checks, 1 current connection check.');
  });

  it.each<[string, State[], string]>([
    ['nothing off', ['initialized', 'initialized', 'initialized', 'initialized', 'initialized', 'ready'], AVAILABLE],
    ['five off', ['disabled', 'disabled', 'disabled', 'initialized', 'disabled', 'disabled'], AVAILABLE],
    ['six off', ['disabled', 'disabled', 'disabled', 'disabled', 'disabled', 'disabled'], AVAILABLE],
    ['nats down', ['initialized', 'disabled', 'disabled', 'initialized', 'disabled', 'unavailable'], DEGRADED],
    ['no service', ['initialized', 'unavailable', 'disabled', 'initialized', 'disabled', 'ready'], DEGRADED],
    ['failed', ['failed', 'disabled', 'disabled', 'initialized', 'disabled', 'ready'], DEGRADED],
    ['refused', ['unauthorized', 'disabled', 'disabled', 'initialized', 'disabled', 'ready'], DEGRADED],
  ])('V-2 [%s] the line follows the states', async (_label, states, expected) => {
    expect(line(await open(BridgeSystem, states, [SERVICES]))).toBe(expected);
  });
});

describe('ServiceReadiness scope population', () => {
  afterEach(() => cleanup());
>>>>>>> REPLACE
```

**On the base** both V-1 runs, V-2 [five off] and V-2 [six off] fail where the line is compared: it says "Integration checks degraded." The other five pass and guard what stays.

- **Why V-2 mounts one view.** Both views draw the same component from the same hook. V-1 mounts both.
- **Settled.** Every request is answered at once, so no answer is held. Two things start a timer in these runs, by reading:
  - the services poll, 10 s (HS:112), which the unmount clears (HS:124);
  - the request deadline, 15 s (RS:102), of the services read and of the System view's thread list (`ui/src/store/wardRoomLists.ts:55`), which the helper clears when the read ends (RS:115). The desktop status read has no deadline (`ui/src/components/desktop/DesktopConsole.tsx:119`).
  - The page's two interaction timers do not start: the Shutdown button's blur (FS:222) and the phone card's copy feedback (`ui/src/components/bridge/ConnectPhoneCard.tsx:62`). None of the nine new runs presses or focuses a control, and the phone card is hidden in them.
  - The teardown unmounts, then clears any timer that is left.

**Consumers.** `ServiceReadiness|BridgeSystem\b|FullSystem\b|system/services` over the `.ts` and `.tsx` files of `ui/src` and `ui/e2e`, and then `\bintegrations\b` over the same files: TF is the only test or spec that sends integrations. The others get the "unknown" line on both sides, or never draw it.

| File | What it does |
|---|---|
| TF | its three existing lines on "degraded" (232, 385, 390) have only NATS down or nothing down, so they hold. Its case at 196-212 with `disabled` (the Knowledge Browser off, the rest good) runs for both views: these two runs draw "available" where the base draws "degraded". They check the calls and the paused text, not the line, so no assertion changes |
| `BridgeSystemComms.ad1202.test.tsx`, `BridgeEnvironmentFeed.ad1202.test.tsx` | expand Engineering; their services answer has no integrations |
| `threadLists.readFailed.bf1151.test.tsx`, `DesktopConsole.reads.bf1176.test.tsx` | mount the System view over `{ services: [] }` |
| `App.unload.bf1126.test.tsx` | replaces the System view with nothing |
| `convertedAreas.guard.test.ts` | reads the source of BS, which does not change |
| `ui/e2e/ad1202-bridge-stations.spec.ts`, `ad1312s4-administration.spec.ts`, `bf1064-pending-focus.spec.ts` | answer `{ services: [] }` |

**No browser row.** The line is a text computed while rendering, and jsdom shows it. No focus, layout, remount or request changes. The three specs above see the same page on both sides, so this change does not ask for a run of them.

## 5. Enumeration

**The class:** a place that sums up several states and counts one that is off in configuration as a fault. BF-1209's section 5 enumerated it over `ui/src` and found two: the Knowledge Browser's line, which BF-1209 repaired, and this one. Batch 15 changed five production files (`BillDashboard.tsx`, `GroupChatHeader.tsx`, `ProfileChatTab.tsx`, `billActivation.ts` and `useStore.ts`, among nine `ui` paths), none of which sums up such states. A search for `[Dd]egraded` over `ui/src` on this tree finds no third summary line.

## 6. Mutation table

10 rows. Each `old` occurs once in the final file. Killers are by reading: each named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | HS | ` && entry.state !== 'disabled')` | `)` | V-1 [BridgeSystem], V-1 [FullSystem], V-2 [five off], V-2 [six off] |
| 2 | HS | `entry.state !== 'disabled')` | `entry.state !== 'disabled' && entry.state !== 'unavailable')` | V-2 [nats down], V-2 [no service] |
| 3 | HS | `entry.state !== 'disabled')` | `entry.state !== 'disabled' && entry.state !== 'failed')` | V-2 [failed] |
| 4 | HS | `entry.state !== 'disabled')` | `entry.state !== 'disabled' && entry.state !== 'unauthorized')` | V-2 [refused] |
| 5 | HS | `entry.state !== 'disabled')` | `entry.state !== 'disabled') && !observations.some(entry => entry.state === 'disabled')` | V-2 [nats down], V-2 [no service] |
| 6 | HS | `observations.some(entry => entry.state` | `observations.some(entry => entry.id === 'nats' && entry.state` | V-2 [no service] |
| 7 | HS | `entry => entry.state !== 'initialized' && ` | `entry => ` | V-2 [nothing off] |
| 8 | HS | ` && entry.state !== 'ready'` | (none) | V-2 [nothing off] |
| 9 | HS | `? 'Integration checks degraded.'` | `? 'Scoped integration observations available.'` | V-2 [nats down] |
| 10 | BS | `entry.scope === 'initialization').length` | `entry.scope === 'initialization' && entry.state !== 'disabled').length` | V-1 [BridgeSystem], V-1 [FullSystem] |

- **Row 1** is the base. **Rows 2 to 4** each forget one fault. **Row 5** hides every fault as soon as anything is off. **Row 6** looks at NATS only. **Row 9** never says degraded. **Row 10** counts only what is on.
- **Bounded.** Every row runs TF only and changes what one render computes. No row changes an effect, a dependency or a public signature.

The campaign runs once, on the reviewed tree. Its baseline is TF (83 runs). Record the base tree and the sha256 of HS, BS and TF. Row 10 names BS, which no block changes: the orchestrator's campaign manifest carries BS with equal base and final hashes.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 10. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in HS, BS or TF since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of HS, TF and BS (named by row 10 and changed by no block, so its base and final hashes in the campaign manifest are equal), and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TF (74 expected, by counting its cases) and of Run B.

| Run | Files |
|---|---|
| A (1) | TF |
| B (4) | `BridgeSystemComms.ad1202`, `BridgeEnvironmentFeed.ad1202`, `threadLists.readFailed.bf1151`, `DesktopConsole.reads.bf1176` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. The new cases are expected to add none. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TF-1 and TF-2 on the base; Run A | 83 run, 4 fail (the cases of section 4, where the line is compared) and 79 pass |
| M2 | HS-1; Runs A and B | A 83 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 10 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The read of `/api/system/services`, its schedule, its pause, its stale data and its Refresh.
- The line's other words, its place and its `role="status"`.
- The six rows, their messages and the count line.
- The services list and its own "degraded", which is the state of a service and not of an integration.
- BS, FS, RS, the shipped settings and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F509 on #2034.

**New row for #2034:**

- **(P3, injected-only: the vessel sends no such value; pre-existing; by reading; size: small, 2 lines.)** **The System view's parser accepts a `state` that is not a string.** HS:70 compares `String(entry.state)` with the six names and keeps the original value, so `"state": ["disabled"]` passes.
  - The line then says "Integration checks degraded.", because the array equals none of the names (HS:139-140, and the same after this change). The integration's row has no message (HS:79-84; RS:155-166).
  - A state that is an object whose string conversion throws (`{ "toString": null }`) makes `String(entry.state)` throw at HS:70, and that runs while the component renders (HS:131), so the summary does not render. By reading, not probed.
  - HS:61 does the same with a service's `status`: `["online"]` passes, is left out of the count (HS:143) and is listed as "degraded" (BS:40; FS:39).
  - The vessel builds both from string literals (RD:40-103; SY:309-330).
  - **Why P3, injected-only:** no producer. An array errs towards "degraded", never towards "available"; an object that cannot be converted breaks the render.
  - **A likely repair:** `typeof entry.state === 'string'` before the membership check, and the same for `service.status`.
  - **Owner:** the HXI lane.
  - **Searched in the dump, without case:** `integrationsOf`, `String(entry.state)`, `String(service.status)`, `state: [`: 0 each. `non-string`: 3 lines (708, 2425, 2429), none about this parser.

**F510** (what the Approvals count should say while skill requests are off) is not affected: that count reads its own resource, not this line. The row stays open as it is.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. When the latest read succeeded (the resource is `ready` or `empty`, HS:136) and its six rows are valid, with states that are strings, the line says "Integration checks degraded." exactly when some row is `unauthorized`, `unavailable` or `failed`, and "Scoped integration observations available." otherwise. Without one of these conditions the line is as on the base.
2. Section 1's table is right about what the vessel sends, and about the shipped settings.
3. The four named runs fail on the base where the line is compared, and the other five pass there. Each case checks its requests and its six rows before it reads the line.
4. The fixtures have the keys, codes and messages of RD, except the synthetic ones that the comment names.
5. No existing assertion changes, and no browser spec sees a different line. Two existing runs draw a different line and do not check it: TF:196-212 with `disabled`, once for each view.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
7. The comments, the Limit, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1216, the last of the lane's range BF-1211 to BF-1216 (claimed on #2173 in `8278480317`). On 2027-01-01 the Architect found it in this tree and in the commit messages of all refs only where that range is named. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1216 -- The System view does not say "degraded" for an integration that is off in configuration (<date>, #2034 F509)
- **The rule.** When the latest read succeeded and its six observations are valid, the line above the integrations, in the System view and in the Bridge's System section, says "Integration checks degraded." if an integration is in any state but initialized, ready or disabled. One that is off in configuration does not count. After a failed read, or when the observations are missing or not valid, the line says what it said before this change.
- **Why.** The Knowledge Browser, skill requests and the Spatial Explorer ship switched off, so the line named a fault even when everything that is switched on worked. BF-1209 settled the same question for the Knowledge Browser's own line.
- **No new text.** After such a read, with some integrations off and none at fault, the line says "Scoped integration observations available." The count still includes a switched-off integration, because the vessel reports it.
- **What it does not cover.** The line alone does not say that something is off. The list under it does, for each integration.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1216 (<date>), #2034 -- The System view does not say "degraded" for an integration that is off in configuration.**`
  - It states the rule with the conditions of the DECISIONS entry's first bullet (the latest read succeeded, the six observations are valid), and it keeps the last bullet of that entry whole.
  - Remaining: one new row for #2034 (P3, injected-only, pre-existing: the page's parser accepts a `state` or a service `status` that is not a string, and an object whose string conversion throws breaks the render; section 9); F510 stays an open question.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the System view does not say "degraded" for an integration that is off`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1216: the System view does not say "degraded" for an integration that is off (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1216 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - The System view and the Bridge's System section said "Integration checks degraded." when an integration was only switched off in configuration, which is how three of the six ship.
  - Now a switched-off integration does not count. One that is unavailable still does, also when others are off.
  - Each switched-off integration still says "Disabled. Review configuration with the operator." in the list under the line.
  - No request and no text changes.
  - The new cases were tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree: **632** files, **7,925** passed, 1 skipped (the measured base: 632 files, 7,916 passed, 1 skipped). On the batch tree, add 9 passed and no file to its own base, which the orchestrator measures again.

**The Captain,** optional, after rebuilding `ui/dist`; not measured. It only reads. Open the System view: the line above the integrations does not say "degraded" while every integration that is switched on is initialized or connected.

## 13. Acceptance criteria

1. Every case of section 4 behaves as it says, on the base and on the candidate.
2. All 10 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** #1368 separated off from unavailable for each integration. BF-1209 applied that to the Knowledge Browser's line; this change applies the same rule here. The form differs: BF-1209 lists the faults, and this line keeps its list of good states.

**External.** None searched: this is one condition in our own panel.

**Blind spots that the row does not name**

- The ontology graph has no switch, so "everything off" still has one row that is on.
- NATS counts as off as well when it is switched off. By reading, that is the same kind of setting, and its row says so.

## 15. Verified Against Codebase (2027-01-01, tree `7a197de60`)

| Claim | Line |
|---|---|
| the six rows, what the page accepts, each row's message | HS:45-50; 65-77; 79-84 |
| the line's conditions | HS:136-140 |
| the line, the count line and the list | BS:57-60; 68-70; 71-77 |
| the two hosts | BS:30-32, 209-217; FS:45-57, 264 |
| the vessel's six rows, and NATS's connection | SY:332-345; 346-357 |
| how a state is decided | RD:36-54, 81-108 |
| off wins over present, for the five features that have a switch | `tests/test_issue1368_readiness.py:355-360` |
| a failed read shows its own words and keeps its data, unless it was refused, or answered 404 or 410 | HS:137; RS:39-48, 68-69 |
| a `disabled` row counts as a check | TF:402, 407-413 |
| the three requests of the System view | `ui/src/components/desktop/DesktopConsole.reads.bf1176.test.tsx:11-13, 37-45, 65` |
| the phone card asks for nothing and is hidden by default | `ui/src/components/bridge/ConnectPhoneCard.tsx:53-69` |
| the measured base suite on this `ui` tree | `PROGRESS.md:14` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production place writes the line | `Integration checks degraded\|Scoped integration observations` over the tree without `ui/node_modules` | HS:140 (both texts); TF:232, 385, 390; the trackers and BF-1209's prompt |
| no browser spec reads the line | `[Dd]egraded\|Integration` over `ui/e2e` | 0 |
| only TF sends integrations | `\bintegrations\b` over the `.ts` and `.tsx` files of `ui/src` and `ui/e2e` | 3 files: HS, BS, TF |
| the two other switches are not in the shipped file | `skill_requests\|spatial_explorer\|knowledge_browser` in `config/system.yaml` | 1 line: 1739, the Knowledge Browser |
| #2034 has no other row on this line | `Integration checks\|useServiceStatus\|ServiceReadiness` in the dump of #2034 | 3 lines: 734 (F183, done), 3936 and 3939 (F509) |
| the anchors of the two trackers occur once | `^## \|^# ` in both | `DECISIONS.md:11`; `PROGRESS.md:1` |

(`\|` stands for the bar.)

Not run for this prompt: any test, type check or browser. The orchestrator's block checker was clean on revision 0 with its two mechanical repairs, and runs again on this revision. The red and green tables, the run counts of TF, the act lines and the mutation killers are by reading.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f232` on the branch `fix/bf-1216-the-system-view-does-not-say-degraded-for-an-integration-that-is-off-in-configuration-20270101`, cut from `2dde57967d8ae35a6a30fe2e7f42ecd10d3f14e3` (`2dde57967`: the merge of batch 15's pull request #2371 into `origin/main` at 18:49:02Z; its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the tree that the contract anchors on: the contract's "Tree of every anchor" line says it was read at `7a197de60f82c0379c8677339084c57bd2aa8887`, batch 15's gated head, whose `ui` tree is the same), and merged, with the batch's other two slices (BF-1214, BF-1215 and BF-1216 are its three), into the batch branch `fix/bf-1214-bf-1215-bf-1216-the-hxi-batch-16-20270101`, cut from `e11d2bb746aa697d598869aa718977ab29a7dc8c` (`origin/main` after the main lane's pull request #2373 merged on 2027-01-01 at 20:32:32Z; it changes 26 paths, none under `ui/`, so its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the same as the slices' base) by three merge commits (`f1634aedddde` for BF-1214, `d651e1234716` for BF-1215 and `7c1a3a087d4a` for BF-1216, in that order, made at 21:28:12Z to 21:28:13Z; the batch's `ui` tree is `43957eddb26603187062166d69c62d717779951c`, which differs from `94ab162caa42` only by the 6 `ui/` paths of the three items; no merge conflict arose). A fourth merge, `9f263c40c6bb992488a8da0c24312b27318f9657` (22:02:33Z), took BF-1215's branch again for the repair of its contract after the delta code review (the prompt only; the `ui` tree is the same), after the draft pull request's CI had run on the head of the three merges. One change for #2034 (F509): **BF-1216**: The System view does not say "degraded" for an integration that is off in configuration. UI and documents only; no new AD number, no vessel change. The number BF-1216 was claimed on #2173 (`8278480317`, 2027-01-01 10:00:41Z, which names the range BF-1211 to BF-1216), and the main lane confirmed the range (`8279204662` at 10:45:02Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 21:45Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b16-2145z.txt` in the lane's files, and `bf-enum-b16-2145z-commits.txt` and `bf-enum-b16-2145z-notes.txt` list the commits and the notes of #2173 that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1214, BF-1215 and BF-1216 only for this batch's own changes (twelve commits by their subjects: for BF-1214 the contract commit, the code commit and the merge commit; for BF-1215 the contract commit, two repairs of its contract, the code commit and the merge commit; for BF-1216 the contract commit, one repair, the code commit and the merge commit; and the three contracts; `bf-enum-b16-2145z-commits.txt` searches whole messages and lists three more, the contract commits of batch 15's three items, whose bodies, not their subjects, name the range), and the highest number in each of these two sources is BF-1216; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and twelve notes of #2173 name these numbers (six of this lane and six of the main lane: its confirmation `8279204662`, its START notes `8283786566`, `8288810302` and `8291025461`, and its MERGED notes `8285348840` and `8290370174`, which name them as this lane's), none giving one to another work item (the range BF-1211 to BF-1216 was claimed for the lane in `8278480317` and confirmed in `8279204662`; the highest number named on #2173 is BF-1224, in the main lane's note `8291025461`, which keeps BF-1203, BF-1210, BF-1217 and BF-1224 and higher for itself and names BF-1218 to BF-1223, claimed in `8290360931`, as this lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

Short names, as in the contract's section 0: **HS** `ui/src/hooks/useServiceStatus.ts` and **TF** `ui/src/components/bridge/FullSystem.test.tsx` (the two files that change), and, read only, **BS** `ui/src/components/bridge/BridgeSystem.tsx`, **FS** `ui/src/components/bridge/FullSystem.tsx`, **RS** `ui/src/utils/resourceState.ts`, **RD** `src/probos/routers/readiness.py` and **SY** `src/probos/routers/system.py`; a reference such as BS:58 is a line of that file.

- **The contract** `prompts/bf-1216-the-system-view-does-not-say-degraded-for-an-integration-that-is-off-in-configuration.md`: drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in two rounds of the contract review, as its provenance line counts them, and repaired once more, in one sentence, after the one round of the code review. Revision 1 (19 hunks by the Architect, after two mechanical edits by the orchestrator: row 8's deletion spelled `(none)`, which the campaign runner reads, and "five production files ... among nine `ui` paths" in section 5) followed round 1 (eight findings, two P2, two P3 and four P4, each verified against the code, and one injected-only item): row 10 of the mutation table names `BridgeSystem.tsx`, which no block changes, and the oracle's manifest listed three files, so the campaign could not have started with it (P2: the contract now says so in section 6 and in step 2 of section 7, and the orchestrator's block checker now also writes the campaign's manifest, `hashes-campaign.json`, with BridgeSystem at equal base and final hashes, which the campaign wrapper prefers); row 8's deletion was spelled `(nothing)`, which the runner does not read (P2); "a vessel without typed configuration answers `unavailable`" was false for a dependency that is present other than NATS, which is `initialized` (P3); the rule and its property omitted their conditions, a successful read and six valid rows of strings (P3: the problem statement, the rule, its property and the tracker texts now carry them, and the Architect added to section 2's table the row for a read that runs with no data held, which says "Loading." on both sides, and repaired the second sentence of property 1); the test header and the timer census left out the fake clock and the request deadlines (P4: TF-1's comment now names the fetch double and the fake clock, and section 4 lists the timers that the new runs start and those that they do not); the two existing runs that draw a different line and do not check it are named (P4: the case at TF:196-212 with `disabled`, once for each view); batch 15 changed five production files and not four (P4); the scope sentences now say "among the production and test files" and "changed" (P4); and a new follow-up row records that the page's parser accepts a `state` that is not a string (the injected-only item, which revision 1 filed at P4). Revision 2 (text only, by the orchestrator) followed round 2 (two findings of ordinary reach, one P3 and one P4, and one injected-only item, each verified against the code): an unknown state string discards the integration cohort and not the services response (P3: revision 1 had said "refused whole"); the no-press statement is about the nine new runs and not about the file (P4); and the follow-up row gained the consequence of an object whose string conversion throws, with its priority P3. There was no round 3, under the lane's rule for text-only repairs. The production block HS-1 and the cases of the new runs are as the Architect first wrote them, and so are the ten mutation rows, except that the orchestrator spelled row 8's deletion `(none)` (the mechanical edit named above); only the comment of TF-1 changed. After the code review (one P4 finding of ordinary reach about the contract's text, below) the orchestrator repaired one sentence of section 6, and the provenance line records it (its Status line still reads "revision 2, after round 2 of the contract review: final"): the mutation rows change no effect, dependency or public signature. The contract was committed before the code, as `31ec72f5b4b2ec4d411adfa8e09def8a4ca35895` at 19:49:41Z, and the repair of that sentence as `b386b2d434bfd72377427aac76b82b66bd889cbe` at 20:10:16Z (the prompt only: 2 insertions and 2 deletions). The DECISIONS entry is the contract's own (its section 11); the orchestrator pastes it with the build's date. The roadmap gets no row.
- **BF-1216: The System view does not say "degraded" for an integration that is off in configuration.** The line above the six integrations, in the Bridge's System section (the body of the Engineering station) and in the System view, is the `summary` of `useServiceStatus` (HS), which `ServiceReadiness` draws (BS:58); the Bridge's section calls the hook at BS:17 and draws `ServiceReadiness` at BS:32, and the System view does so at FS:46 and FS:57. After a successful read with six valid rows it said "Integration checks degraded." when any of the six integrations was in a state other than `initialized` and `ready` (HS:136-140 on the base). An integration that is off in configuration is `disabled`, so it counted, although the list under the line says "Disabled. Review configuration with the operator." for the same integration (BS:71-77; RS:159): with the shipped settings three of the six rows are `disabled` (the Knowledge Browser, skill requests and the Spatial layout ship switched off; by reading), so the line said "degraded" even when everything that is switched on worked. Now the condition also leaves `disabled` out (HS-1: one added condition and a one-line comment; HS:136-141 after): after a successful read with six valid rows, the line says "Integration checks degraded." when some row is `unauthorized`, `unavailable` or `failed`, and "Scoped integration observations available." otherwise, also when some are off and none is at fault (the route never answers `unauthorized` or `failed` for these rows; the page accepts both, HS:70). No text, request, type or element is added: `ServiceStatusResult` keeps its type, and `summary` has one production reader, BS:58; the count line ("5 initialization checks, 1 current connection check." with the shipped settings, BS:68-70) still counts a switched-off row, because the vessel reports it (an existing case pins that a `disabled` row counts); and each switched-off row still says "Disabled. Review configuration with the operator." itself, directly under the line, in the list that is always drawn. What keeps its line: a failed read (its own words, and "Stale snapshot." if data is held), a read that runs with no data held ("Loading."), missing rows or rows that are not the six valid ones ("Integration readiness unknown."), and an answer with a state string that the parser does not know, which discards the integration cohort and not the services response (the population line and the components stay) and says "Integration readiness unknown.". Reach: ordinary, by reading: neither surface is showing when the page opens (the Engineering station starts closed; the System view opens from that station, from the SYSTEM tab or by `#view=system`, and the page starts on the canvas); not measured in a browser, and the live vessel's settings were not read. Limits and blind spots, as the contract states them: the line alone does not say that something is off, the list under it does; the condition names the states that do not count and not the faults (BF-1209's condition for the Knowledge Browser's line lists the faults), so a state that someone first adds to the parser's list would count as degraded until this condition names it; the ontology graph has no switch, so with every switch off one row is still on; NATS counts as off as well when it is switched off (the same kind of setting, and its row says so); and the page's parser accepts a `state` that is not a string (an array passes and counts as degraded; an object whose string conversion throws breaks the render, by reading, not probed), which is the new row below, injected-only. Rejected, as the contract says: a suffix such as "(3 off in configuration)" (it would stand on every vessel with the shipped settings and repeat what the rows say) and leaving switched-off rows out of the count (it would no longer match the six rows under it).
- **The files.** Production (1): HS (`ui/src/hooks/useServiceStatus.ts`, 146 to 147 lines, +2 and -1: HS-1, one edit). Tests: 1 existing file changed, TF (`ui/src/components/bridge/FullSystem.test.tsx`, 613 to 717 lines, +104 and -0: TF-1 replaces 3 lines of the header comment by 7 (the new lines name the fetch double and the fake clock), and TF-2 adds, before the file's last describe, the describe "the integration summary (BF-1216)" of 9 runs with its helpers: V-1 is one run for each of the two views (`BridgeSystem` and `FullSystem`), with the shipped settings (three integrations off and the others good), and expects "Scoped integration observations available." and the count line "Integration observations: 5 initialization checks, 1 current connection check."; V-2 is a table of seven over `BridgeSystem` ([nothing off], [five off], [six off], [nats down], [no service], [failed] and [refused]) that expects the line for each list of states; the doubles are `fetch`, through a router that answers the view's requests and records any request that it does not list, which fails the case, and the fake clock; every run checks its requests and the six rows that the view draws before it reads the line; the rows have the keys, codes and messages that `integration_availability` builds, except the synthetic rows that the comment names: the route never answers `unauthorized` or `failed`, nor `disabled` for the ontology graph, so [failed], [refused] and [six off] guard what the page does with them): 83 runs in the file, from 74; no existing case changes its assertions and none is retired (by the contract's reading, the case at TF:196-212 on the base with `disabled`, once for each view, draws the changed line and does not check it: it checks the calls and the paused text). Two paths in all, 106 insertions and 1 deletion (the slice commit `049c62d08b1a16b46468bd396c10ff20428f5adb`, 20:23:59Z; its tree is `bbcbb5b6c10267e3f0572b464cc92698a00b2b43` and its `ui` tree `193621620e83c19592880d4becbcf2995a40f692`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief (its brief is `builder-apply-brief.md` in the lane's files): it applied TF-1, TF-2 and HS-1 by hash, in one delegation (M1, then M2). The orchestrator compared the hashes itself (status, digest, line endings and `git diff --cached --check`), staged by path, and ran the pre-commit check (`precommit_check_b12.py`: the staged files equal the oracle's `final`; RESULT OK): HS `884045A6B62FBA057700902E6AF16771803FB4D445A9AAC9C5CFCC761D629BBE` (the base's is `B253C0EF20780DC53D363BB57F133565B855EE0A0A11351326188A9130C7D5FD`) and TF `7F95DCEFE4118EDFBE29B102BBA56EFF1F93855C18F24E5A42C3A4BB97597305` (the base's is `D8E0661F624953F439C68D42CE943A14CD91E238CC1D1C103E262B4733363686`), both with CRLF line endings; `BridgeSystem.tsx` is unchanged (the same blob, `b70d5760593a4de1e950a5a5aa9cc391ac9a7395`, on the base and in the slice commit). The code review read the staged diff and accepted the hash equality from the evidence that it was given. The block checker read the committed contract CLEAN on this branch's tree (1 production block, 2 test blocks, 1 tracker block, 4 SEARCH/REPLACE pairs, 10 mutation rows), and read it clean again after the repair of the contract's sentence, with the oracle hashes unchanged. HS and TF are, on this branch's base, the two blobs that the contract's header names (`9350cac544294b886d7be4d726e6aade8db5af3f` and `67bd943a073a0fc3bdef15b9804b34efec8c2e1c`), and the base's `ui` tree is the tree of the contract's anchors (`94ab162caa42830ff4288a648efa22d431a512b3`, read at `7a197de60`), so no file of `ui` moved between the anchors and the build; the committed blobs are `d1dfc8c623b4512009ec885049dcea0870d1d590` (HS) and `e8fdfb4aa80ec34945ed0ff5abd6e359cb9d1c7a` (TF). The index tree at the pre-commit check was `a4fd05ac0a99fedd7693349c8d0e046816d9c5ff`, taken before the contract's repair commit: its `ui` tree is the slice commit's (`193621620e83c19592880d4becbcf2995a40f692`), so the two code files are the same, and it differs from the slice commit's tree `bbcbb5b6c10267e3f0572b464cc92698a00b2b43` only by the prompt, which the repair commit changed. `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the read of `/api/system/services`, its schedule, its pause, its stale data and its Refresh; the line's other words, its place and its `role="status"`; the six rows, their messages and the count line; the services list and its own "degraded", which is the state of a service and not of an integration; `BridgeSystem.tsx`, `FullSystem.tsx`, `resourceState.ts`, the shipped settings and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time). They ran after the main lane's END note on the coordination issue #2173 (comment `8289894855`, 20:11:02Z) and before the slice commit, each step preceded by a read of #2173, which showed no new comment since that note, and by a check of the commit charge. Run definitions: **A** = TF, `ui/src/components/bridge/FullSystem.test.tsx` (83 runs: the 74 that the file held and the 9 of V-1 and V-2); **B** = the four files of the contract's section 7, none of which sends integrations (`ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`, `BridgeEnvironmentFeed.ad1202.test.tsx` and `threadLists.readFailed.bf1151.test.tsx`, and `ui/src/components/desktop/DesktopConsole.reads.bf1176.test.tsx`; 107 runs). **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `2dde57967`, whose `ui` tree `94ab162caa42` is this branch's base; the candidate's TF was copied over its tracked file for the red table, and restored afterwards: `base tree restored: 0 entries left` in the chain log); the candidate's runs are in the slice tree `D:\ProbOS-worktrees\speech-hxi-f232`, at the contract's repair commit `b386b2d43` with the candidate's two files staged. The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1216` of the lane's files, and the chain's full log is `host-chain-b16-run1.log`; the raw logs are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** HS and TF equal the oracle's `final` by sha256 (the orchestrator compared both with the oracle, and every row of the campaign restored the file to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (20:14:32Z) | exit 0 (22.5 s, peak 1,504 MB) |
| The red table (TF over the base's code, 20:15:06Z) | **A: 83 runs, 4 failed and 79 passed**, exit 1 (6.5 s, peak 473 MB), not killed by the cap, with 1 `stderr \|` header (React's missing-`key` warning from `ThreadTable`, printed by the file's existing run BF-1121 L-S1) and no `not wrapped in act` line; the 4 that fail are V-1 (both runs) at TF:481 and V-2 [five off] and V-2 [six off] at TF:494, each where the line is compared, with `expected 'Integration checks degraded.' to be 'Scoped integration observations avail...'` (received "Integration checks degraded."), as the contract's section 4 says; the 79 that pass on the base are the 74 runs that the file held and the five other V-2 runs ([nothing off], [nats down], [no service], [failed] and [refused]), which guard what stays |
| Green on the candidate (20:15:27Z) | **A 83 passed**, the same 1 `stderr \|` header and 0 `not wrapped in act` lines (6.6 s, peak 464 MB) |
| B on the base (20:15:46Z) | **107 passed** (4 files; 30.7 s, peak 494 MB), 3 `stderr \|` headers and 2 `not wrapped in act` lines, both in `BridgeEnvironmentFeed.ad1202.test.tsx` (the third header is React's missing-`key` warning from `ThreadTable` in `threadLists.readFailed.bf1151.test.tsx`) |
| B on the candidate (20:16:30Z) | **107 passed** (4 files; 31.8 s, peak 493 MB), each file's passed, failed and skipped counts equal to the base's (`BridgeEnvironmentFeed.ad1202` 9, `BridgeSystemComms.ad1202` 41, `threadLists.readFailed.bf1151` 53 and `DesktopConsole.reads.bf1176` 4 passed; none failed or skipped), the same 3 headers and the same 2 act lines in the same file, so the candidate adds no act line (the contract expects the new cases to add none) |

### Campaign of record

The mutation campaign is the 10 rows of the contract's section 6 over a baseline of 83 runs (TF; every row runs that one file: `campaign-spec.json` holds 10 rows, 83 base runs, HS and BS as the files that the rows change and TF as the test, which is its default). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f232`, at the contract's repair commit `b386b2d43` with the candidate's two files staged; the files equal the oracle: the runner's dry pass, with nothing run, read the 10 rows, found every `old` once in its file and passed its hash checks, and every record shows the file restored to its hash), each row a one-line `old` to `new` change of HS (rows 1 to 9) or BS (row 10) that the cases its cell names are to kill, each row preceded by a read of the coordination issue. **It ran once, as 11 runs (the baseline and 10 rows), the wrapper's processes starting from 20:19:26Z (the baseline) to 20:22:34Z (row 10) by the stamps in the names of their logs (the host's local time, converted): the baseline passed 83 of 83, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1216.json` in the lane's files (the runner's log is `campaign-run.log`, and the campaign chain's is `campaign-chain-b16-run1.log`). **Row 10 names `BridgeSystem.tsx`, which no block of the contract changes** (the contract says so at the end of its section 6): the oracle's `hashes-campaign.json`, beside `hashes.json`, lists BS with equal `base` and `final` hashes (`5FEE4929938EAD5A89727DD244274A616619BF5B4C326FE8CB6E406918EEEC0F`, the hash of the file in the base's tree `red15` too), while `hashes.json` lists only DECISIONS.md, HS and TF; the record of row 10 shows BS restored to that hash. The last column of the table names cases, and a case can stand for several failed runs (V-1 is one run for each of the two views; `keeps` is the file's existing case "keeps the healthy cadence after a delayed successful degraded observation" and `uses` its existing case "uses current NATS connection with unchanged other rows and historical warnings", two runs each, one for each view; `derives` is its existing case "derives scope counts from supplied validated rows, including unavailable observations", one run). Row 1 takes the new condition out, which is the base: it fails the four runs of the red table; row 2 lets `unavailable` not count: V-2 [nats down] and V-2 [no service], and the existing `keeps` and `uses` (six runs in all); row 3 lets `failed` not count: V-2 [failed]; row 4 lets `unauthorized` not count: V-2 [refused]; row 5 hides every fault as soon as any integration is off: V-2 [nats down], [no service], [failed] and [refused]; row 6 looks at NATS only: V-2 [no service], [failed] and [refused]; rows 7 and 8 drop `initialized` and `ready` from the states that do not count, so that a healthy row counts as degraded: V-2 [nothing off], with V-1 in both views and `uses` for both rows, and V-2 [five off] for row 7; row 9 never says degraded: V-2 [nats down], [no service], [failed] and [refused], `keeps` and `uses` (eight runs); row 10 (in `BridgeSystem.tsx`) counts only the integrations that are on, so the count line says 2 initialization checks for the 5 that V-1 expects (the line itself stays right): V-1 in both views, and `derives`, the existing case that pins that a `disabled` row counts.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TF 83 runs | none (baseline) | none | 83 passed (83) | none |
| 1 | `ui/src/hooks/useServiceStatus.ts` | V-1 [BridgeSystem], V-1 [FullSystem], V-2 [five off], V-2 [six off] | 4 failed, 79 passed (83) | **V-1**, **V-2** |
| 2 | `ui/src/hooks/useServiceStatus.ts` | V-2 [nats down], V-2 [no service] | 6 failed, 77 passed (83) | **V-2**, keeps, uses |
| 3 | `ui/src/hooks/useServiceStatus.ts` | V-2 [failed] | 1 failed, 82 passed (83) | **V-2** |
| 4 | `ui/src/hooks/useServiceStatus.ts` | V-2 [refused] | 1 failed, 82 passed (83) | **V-2** |
| 5 | `ui/src/hooks/useServiceStatus.ts` | V-2 [nats down], V-2 [no service] | 4 failed, 79 passed (83) | **V-2** |
| 6 | `ui/src/hooks/useServiceStatus.ts` | V-2 [no service] | 3 failed, 80 passed (83) | **V-2** |
| 7 | `ui/src/hooks/useServiceStatus.ts` | V-2 [nothing off] | 6 failed, 77 passed (83) | V-1, **V-2**, uses |
| 8 | `ui/src/hooks/useServiceStatus.ts` | V-2 [nothing off] | 5 failed, 78 passed (83) | V-1, **V-2**, uses |
| 9 | `ui/src/hooks/useServiceStatus.ts` | V-2 [nats down] | 8 failed, 75 passed (83) | **V-2**, keeps, uses |
| 10 | `ui/src/components/bridge/BridgeSystem.tsx` | V-1 [BridgeSystem], V-1 [FullSystem] | 3 failed, 80 passed (83) | **V-1**, derives |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53202391008`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2374 (opened at 21:28:50Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1214-bf-1215-bf-1216-the-hxi-batch-16-20270101` at `7c1a3a087d4a47cea4b3ec2b77860e02ff4da938` (its `ui` subtree is `43957eddb26603187062166d69c62d717779951c`; against `origin/main` `e11d2bb746aa697d598869aa718977ab29a7dc8c` and its `ui` subtree `94ab162caa42830ff4288a648efa22d431a512b3`, six `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`e167a7fbe854bbc0348758bb1a7e8b4e14b8fa2d`, made at 21:28:51Z over `e11d2bb74`; its tree `1b22bb129c16876238f5d3ae4a85454772325f22` is the head's own). **`npm run test` read 632 test files passed and 7,944 tests passed with 1 skipped (7,945 in all) in 414.09 s (Vitest's `Start at` 21:29:58), and `npm run build` ran its type check and the Vite build to the end (`built in 33.83s`): the job's conclusion is success (21:29:04Z to 21:37:51Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`94ab162caa42`, the CI run of pull request #2371 at its final head: 632 files, 7,916 passed and 1 skipped); this batch adds 28 runs (BF-1214 7 runs, BF-1215 12 runs and BF-1216 9 runs, each in one existing file) and no file, and 632 files and 7,916 + 28 passed are the measured 632 and 7,944. No test failed. The retained record is `ci-ui-tests-b16.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the line is a text that is computed while rendering, and jsdom shows it; no focus, layout, remount or request changes. Three browser specs (`ui/e2e/ad1202-bridge-stations.spec.ts`, `ad1312s4-administration.spec.ts` and `bf1064-pending-focus.spec.ts`) answer `{ services: [] }`, so they see the same page on both sides, and by the contract they need no run of their own; no browser spec reads the line (`[Dd]egraded|Integration` over `ui/e2e` finds 0 lines, which the code review ran again). The new cases were tested in jsdom only, and the live vessel's settings were not read. The Captain's own check is optional and was not measured; it only reads: after he rebuilds `ui/dist`, the line above the integrations in the System view does not say "degraded" while every integration that is switched on is initialized or connected.

### Review

- **Contract:** two rounds and no third. Round 1 (eight findings, two P2, two P3 and four P4, and one injected-only item; NOT READY; `Size findings` 0; a read-only `Diff Reviewer` on `gpt-6.1-sol`, agent `4e6de02c-4de0-44a6-8631-248386e9b348`, brief `review-contract-r1-brief.md`, 12,619 bytes): each finding verified against the code and adopted as revision 1 (19 hunks, and the two mechanical edits; the first bullet above lists them). Round 2 (a delta review of revision 1 by the same reviewer, brief `review-contract-r2-brief.md`, 6,200 bytes: two findings of ordinary reach, one P3 and one P4, both on text that revision 1 had added, and one injected-only item; NOT READY; `Size findings` 0; it found the eight findings of round 1 resolved and the injected-only item recorded): all three verified and repaired as text by the orchestrator as revision 2, with no round 3 (the lane's rule for text-only repairs). The reviewer read files, searched and ran read-only git commands; no test, build, type check, browser or server was started by it. The drafting by `claude-architect`, revision 1 by the Architect, revision 2 by the orchestrator.
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `43217e00-b63b-4763-a185-0932df966916`, started about 19:58Z; brief `review-code1-brief.md`, 8,096 bytes), run on the staged diff (index tree `a4fd05ac0a99fedd7693349c8d0e046816d9c5ff`: 2 paths, +106 -1; no test, build, type check, browser or server was started by it): **NOT READY with one P4 finding, of ordinary reach, about the contract's text and not about the code, and `Size findings` 0** (no regression and no finding about the staged code). It held by reading and by read-only commands: the condition as built (HS:138-141: false for `initialized`, `ready` and `disabled` and true for `unauthorized`, `unavailable` and `failed`; a mixed cohort degrades exactly when some row does; a raw `undefined` would count, but the parser rejects it at HS:65-77 before the condition is reached, missing observations take the "unknown" branch, and an unsuccessful read takes `resourceMessage` first; the added comment says only what the code does); section 1's table against the vessel (RD:32-108 and SY:332-358: off wins over a present service, the ontology graph has no switch, NATS needs a current connection; the YAML values and the model defaults agree with the table, and `skill_requests|spatial_explorer|knowledge_browser` finds 1 line in `config/system.yaml`, the Knowledge Browser's; the live configuration was not checked); that each of the nine new runs calls `open`, which checks the requests and the six rows that the view draws before the line is read, that the first failing assertion on the base is the comparison of the line for the four red runs, and that the other five pass there; the run count by reading (29 staged `it` declarations, 27 on the base and two new tables; 74 runs on the base, 9 new, 83); the fixtures against RD (the keys, codes and messages, apart from the synthetic rows that the comment names); that no existing assertion changes (the two existing runs with `disabled` draw the changed line and assert the calls and the pause, not the line; the existing "degraded" assertions still tell NATS down from recovery) and that no browser spec sees a different line; the census (the brief's pattern for the two summary lines, the hook and `ServiceReadiness` finds 24 lines in 5 files, the wider consumer pattern 18 files, `\bintegrations\b` over the `.ts` and `.tsx` files 3 files, HS, BS and TF, and `[Dd]egraded|Integration` over `ui/e2e` 0 lines; Run B's four fixtures send no integrations, so their line stays "unknown"); the isolation of the new describe (its teardown unmounts, clears the timers and restores the clock and `fetch` before it checks the requests that the double did not list, and every listed answer is immediate; the timer enumeration finds 6 lines in 4 files, two declarations and four call sites, and the new runs reach the poll and the request deadlines, not the Shutdown blur and not the phone card's copy feedback); the ten `old` strings of the mutation table (each once) and their killers by reading (rows 1 to 9 reach the summary assertions; row 10 leaves the line right and cuts the initialization count from five to two, so V-1's count assertions discriminate it); no unused constant, type or helper in the new describe (`_name` and `_label` are the placeholders of the named tables); and the scope (exactly HS and TF staged, the DECISIONS block not applied, and the `ui` tree of the review's base tree and of this slice's HEAD the same: 0 changed paths). It verified no other finding, and the recorded section 9 follow-up stays as it is (pre-existing, not a new finding). It accepted the hash equality from the evidence that it was given. Its reading predicted the four failures on the base and the five green controls, which the red table above measured; it ran neither the type check nor any test. **The finding (P4, ordinary reach, documentary):** the "Bounded." bullet of section 6 said "No row changes an effect, a dependency or a function that another file reads.", which is false: rows 1 to 9 change the condition inside `useServiceStatus`, which BridgeSystem (BS:17) and FullSystem (FS:46) call, and row 10 changes `ServiceReadiness`, which FS:57 draws (its evidence: `rg` with `useServiceStatus\(\)|<ServiceReadiness|No row changes` over BS, FS and the contract returned both hook callers, both component uses and the sentence). The orchestrator verified it against the code and repaired the text in the repair commit `b386b2d434bfd72377427aac76b82b66bd889cbe` (20:10:16Z): the sentence now reads "No row changes an effect, a dependency or a public signature.", and the provenance line records the repair. The block checker still read the contract clean against the base's `ui` tree, with the oracle hashes unchanged; the repair changed the prompt only, so the two code files are the reviewed ones (the slice commit's tree `bbcbb5b6c10267e3f0572b464cc92698a00b2b43` differs from the reviewed index tree only by the prompt); and by the lane's rule for text-only repairs of a P4 finding the candidate was not reviewed again. In all: two rounds of the contract review and one round of the code review; the contract was repaired three times (revision 1, revision 2 and that one sentence) and the built code was never repaired.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates), as the contract's section 9 words them: **one new row** and no amendment of an existing row. **The System view's parser accepts a `state` that is not a string** (P3, injected-only: the vessel sends no such value; size small, 2 lines; owner the HXI lane): HS:70 compares `String(entry.state)` with the six names and keeps the original value, so `"state": ["disabled"]` passes, and the line then says "Integration checks degraded." because the array equals none of the names (the same after this change), with no message on the integration's row (HS:79-84; RS:155-166); a state that is an object whose string conversion throws (`{ "toString": null }`) makes `String(entry.state)` throw at HS:70, which runs while the component renders (HS:131), so the summary does not render (by reading, not probed); HS:61 does the same with a service's `status`: `["online"]` passes, is left out of the count (HS:143 on the base) and is listed as "degraded" (BS:40; FS:39); the vessel builds both from string literals (RD:40-103; SY:309-330); why P3, injected-only: no producer, an array errs towards "degraded" and never towards "available", and an object that cannot be converted breaks the render; a likely repair is `typeof entry.state === 'string'` before the membership check, and the same for `service.status`; searched in the dump, without case: `integrationsOf`, `String(entry.state)`, `String(service.status)` and `state: [` on 0 lines each, and `non-string` on 3 lines (708, 2425 and 2429 of the lane's dump `dump-2034-b14f.txt`, the one the contract's own citations (734, 3936, 3939) number; a later dump shifts them to 710, 2427, 2431), none about this parser. **F510** (what the Approvals count should say while skill requests are off) is not affected: that count reads its own resource, not this line, and the row stays as it is. Nothing for the main lane. Row F509 is repaired by this change, and it is ticked on #2034 after the merge. #2034 stays open.
