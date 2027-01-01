# BF-1216 -- The System view does not say "degraded" for an integration that is off in configuration

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in two rounds of the contract review. Revision 1 (19 hunks) after round 1 (eight findings, two P2, two P3 and four P4, each verified against the code, and one injected-only item): the mutation row that names a file which no block changes (BridgeSystem) is explained, and the campaign's manifest lists it with equal hashes, which the orchestrator's tooling now writes; a deletion is spelled the way the campaign runner reads it; the vessel's rows without typed configuration are described as the route builds them (a present dependency other than NATS is `initialized`); the rule and its property carry their conditions (a successful read, six valid rows of strings), and a state that the parser does not know is named as refused there; the test header names the fetch double and the fake clock, and the timers of the new runs are listed; the two existing runs that draw a different line and do not check it are named; the count of production files of batch 15 is five; the scope sentences speak of production and test files; and a new follow-up row records the parser's acceptance of a value that is not a string (injected-only). Revision 2 (text only, by the orchestrator) after round 2 (two findings of ordinary reach, one P3 and one P4, and one injected-only item, each verified against the code): an unknown state string discards the integration cohort and not the services response; the no-press statement is about the nine new runs; and the new row's consequence of an object whose string conversion throws, with its priority P3; no round 3, under the lane's rule for text-only repairs. The production block, the cases of the new runs and the mutation rows are as the Architect first wrote them; only the comment of TF-1 changed. After the code review of the built candidate (one P4 finding of ordinary reach, verified against the code), the orchestrator repaired one sentence of section 6: the mutation rows change no effect, dependency or public signature.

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
