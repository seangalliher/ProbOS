# BF-1161 -- the mobile shell shows a live camera or screen in a strip, with REVOKE

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29 (revision 1)
**Revised by:** the orchestrator, 2026-12-29 (revision 1b, after contract review round 2: `localStorage.clear()` in TA-1's `reset()` and one bullet in section 4, the repair of the round's one finding)

**Status:** revision 1b, after contract review rounds 1 and 2 (round 1: ten findings and one note, all taken; round 2: one P4 finding, taken)
**Issue:** #2034 (F436). It stays open.
**Depends on:** the batch of BF-1154, BF-1155 and BF-1156 (this tree). BF-1157, BF-1160 and BF-1162 may merge before or after it.
**Tests:** 7 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `8965f66a480a1e7044154515d497766ca4eb7d33`, `HEAD:ui` = `752656cc3526e19e2a997d749846a3fd0e60062a`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

On a phone, a live camera or a continuous screen share shows in a strip under the header, in the chat and in the mesh, with a REVOKE that a finger can hit. UI only.

**Short names:** **MB** `ui/src/MobileShell.tsx`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **MM** `ui/src/components/mesh/MobileMesh.tsx`; **TA** `ui/src/__tests__/MobileShell.camera.bf1161.test.tsx` (new); **CA** `ui/src/CompactApp.tsx`; **FS** `ui/src/components/perception/flowStrip.ts`; **UC** `ui/src/hooks/useCameraStream.ts`; **PT** `ui/src/components/profile/ProfileChatTab.tsx`; **MV** `ui/src/components/profile/MeetingView.tsx`; **HP** `ui/e2e/_helpers.ts`.

| Part | Blocks | Runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|---|
| one part | CI-1 to CI-5, MB-1, MB-2, MM-1, TA-1 | 7 | 7 fail | 1 to 8 | 615 files, 7,586 passed |

**Exit rule.** The change lands whole or not at all. The strip without MM-1 can push a crew member of the mesh out of a low window.

The suite figure adds to 614 files and 7,579 passed on this tree. With BF-1157 merged (1 file and 11 runs by its own count) it is 616 files and 7,597. The orchestrator measures the base first.

## 1. Problem

| Premise | Evidence |
|---|---|
| The page has three shells, chosen once at load: full, Compact, Mobile | `ui/src/main.tsx:31-52` |
| Mobile is the only one without a camera indicator | `App.tsx:152`; CA:231; none in MB |
| Two controls start the camera on Mobile: a video call, and the camera button in the call view | PT:1566; MV:318 |
| The third start is in Settings, which Mobile does not mount | `PerceptionLivePanel.tsx:167`; MB:9-22 |
| Mobile has two views, and only one is mounted: the chat with the threads list, or the mesh | MB:244-279 |
| **Going to the mesh during a video call leaves the camera on.** The chat is unmounted, and the effect that stops the camera has no cleanup; it acts only when the call that is shown ends | PT:1488-1495, 1574-1586 |
| Opening another thread leaves it on too | PT:1488-1492 |
| In the mesh, and in a thread that is not in a call, no call view shows the camera, and its camera button is gone | PT:2876-2882; MV:249-270, 316-336 |
| An already-active share of the chat's live-screen effect is stopped when the chat unmounts | PT:930-955 |

**Reach.** Ordinary: a video call on a phone, then MESH or another thread that is not in a call. The frames go on, and nothing on the page says so.

## 2. Solution

### Rules

1. While a camera or a continuous screen share is live (`active` in the camera store or the screen store), a strip stands between Mobile's header and its body. It is the indicator that Compact has, with the same badges and REVOKE. It is there in the chat, in the mesh, and before Yeo is online. When nothing is live there is no strip.
2. The strip does not depend on the view. Going to the mesh and back keeps the same strip.
3. On Mobile each REVOKE is at least 24 px high and wide: `size.minTarget`, the lane's minimum (WCAG 2.2 SC 2.5.8), which `Button` guarantees for its users. REVOKE is not a `Button`, and in Compact it is about 16 px high.
4. REVOKE does what it does elsewhere. The camera's REVOKE stops the camera and not the call.
5. The strip takes its height from the body. In the chat the conversation gives it, and the composer stays where it is. The mesh is never taller than its box: it is drawn smaller, whole and centred.

### What stands where

| New | Also there | How they coexist |
|---|---|---|
| the strip | the header above, the body below | three rows of one column. The strip covers nothing, so it publishes no inset |
| the strip | the threads list's drawer and Crew's picker | both are placed inside the chat's row (MB:245, `NewChatModal.tsx:104`), under the strip |
| the strip | a swipe between the views | the swipe handlers are on the body (MB:238-242), so a press on the strip is not a swipe |

By calculation the strip is 47 px high with one line of badges: Compact's measured 39 px, and 8 px for the higher REVOKE. Section 12 measures it.

### Limits

- While the strip appears or goes, the chat or the mesh changes its height.
- The strip shows a camera that runs. Between the press on Video call and the browser's permission there is nothing to show.
- The chat's one-shot screen share takes one picture (PT:2761, `useScreenShare.ts:73-122`). It holds its track until that picture is uploaded and never sets the screen store, so no strip shows it.
- The SPEECH badge (`SPK`) shows when `vad_engagement_enabled` is on. Only the always-on voice-activity capture (`startVoiceActivity`) lights it, and Mobile does not start that, so there it stays dim and says "no recent speech". That is part of F77. The composer's own voice input can still use the browser's speech recognition; it does not light the badge.
- If the vessel's per-member modes ever load (F435), their badges form one group that does not wrap, and many of them can reach past the edge of a phone. REVOKE is an item of its own in a row that wraps. Today nothing loads them.
- In an iPhone's installed app the page is drawn under the status bar (`ui/index.html:13`). The header stands there today, and the strip right below it. How much is covered was not measured (section 9).
- A phone or a tablet wider than 768 CSS px opens the full HXI (F90), with the indicator in its corner.
- A live screen share that still waits for the picker or for `play()` when the chat unmounts is not cancelled by the chat's cleanup (PT:946-954, `useScreenStream.ts:209-238`). If it then starts, the strip shows it.

### Rejected

- **The indicator in a corner.** It would cover the header, the threads list or the composer.
- **The strip inside the chat view.** The mesh is where the camera runs with no call view.
- **Stopping the camera when he leaves the call view.** It changes the call. BF-1153 set the same choice aside for Compact.
- **24 px in every `flow` strip.** One prop less, but it changes Compact, which this change leaves alone.
- **`Button` for REVOKE.** Its reset and its minimum would change the full HXI and Compact.
- **Measuring the body for the mesh.** A ref and an observer, where one CSS bound does it.
- **The hearing block as well.** It needs the hearing lifecycle and the always-on voice-activity capture, neither of which Mobile starts (F77).

## 3. The change

Blocks are applied in order. Each SEARCH occurs once in its file at the time it is applied.

**CI-1.** `ui/src/components/perception/CameraLiveIndicator.tsx`, the header:

```
<<<<<<< SEARCH
 * Compact mounts it in the `flow` placement (BF-1153): a strip in the page's column, with the same badges and REVOKE. There
 * it has no corner to move to, no preview panel to open, and publishes no rect, because it covers nothing.
=======
 * Compact and Mobile mount it in the `flow` placement (BF-1153, BF-1161): a strip in the page's column, with the same badges
 * and REVOKE. There it has no corner to move to, no preview panel to open, and publishes no rect, because it covers nothing.
>>>>>>> REPLACE
```

**CI-2.** The import:

```
<<<<<<< SEARCH
import { FLOW_STYLE } from './flowStrip';
=======
import { size } from '../ui/tokens';
import { FLOW_STYLE } from './flowStrip';
>>>>>>> REPLACE
```

**CI-3.** The prop:

```
<<<<<<< SEARCH
  placement?: 'corner' | 'flow';
}

export default function CameraLiveIndicator({ placement = 'corner' }: CameraLiveIndicatorProps) {
  const flow = placement === 'flow';
=======
  placement?: 'corner' | 'flow';
  /** BF-1161: each REVOKE is at least the lane's minimum target high and wide. For a shell that is used by touch. */
  touch?: boolean;
}

export default function CameraLiveIndicator({ placement = 'corner', touch = false }: CameraLiveIndicatorProps) {
  const flow = placement === 'flow';
  const target = touch ? { minWidth: size.minTarget, minHeight: size.minTarget } : undefined;
>>>>>>> REPLACE
```

**CI-4.** The camera's REVOKE:

```
<<<<<<< SEARCH
        data-testid="camera-live-revoke"
        onClick={() => { void stopCameraStream(); }}
        style={{
=======
        data-testid="camera-live-revoke"
        onClick={() => { void stopCameraStream(); }} style={{ ...target,
>>>>>>> REPLACE
```

**CI-5.** The screen's REVOKE:

```
<<<<<<< SEARCH
          data-testid="screen-live-revoke"
          onClick={() => { void stopScreenStream(); }}
          style={{
=======
          data-testid="screen-live-revoke"
          onClick={() => { void stopScreenStream(); }} style={{ ...target,
>>>>>>> REPLACE
```

**MB-1.** `ui/src/MobileShell.tsx`, the import:

```
<<<<<<< SEARCH
import { ProfileChatTab } from './components/profile/ProfileChatTab';
=======
import CameraLiveIndicator from './components/perception/CameraLiveIndicator';
import { ProfileChatTab } from './components/profile/ProfileChatTab';
>>>>>>> REPLACE
```

**MB-2.** The strip:

```
<<<<<<< SEARCH
      <div
        data-testid="mobile-shell-body"
=======
      {/* BF-1161 (#2034 F436): a live camera or continuous screen share, with REVOKE, above the chat and the mesh. A video call
          here starts the camera, and it stays on when he goes to the mesh or opens another thread. In the mesh, and in a thread
          that is not in a call, no call view shows it. */}
      <CameraLiveIndicator placement="flow" touch />
      <div
        data-testid="mobile-shell-body"
>>>>>>> REPLACE
```

**MM-1.** `ui/src/components/mesh/MobileMesh.tsx`:

```
<<<<<<< SEARCH
      style={{ background: BG, display: 'block' }}
=======
      // BF-1161: never taller than its box. With less room than `viewport` says, the whole mesh is drawn smaller, not cut.
      style={{ background: BG, display: 'block', maxHeight: '100%' }}
>>>>>>> REPLACE
```

## 4. Tests

**TA-1.** New file `ui/src/__tests__/MobileShell.camera.bf1161.test.tsx`:

```tsx
/** BF-1161 (#2034 F436): Mobile shows a live camera or screen as a strip, with REVOKE, in the chat and in the mesh. The shell, the
 * indicator, the threads list, the mesh, the two stream hooks and their stores are real. The socket, the settings (a null
 * snapshot, so no SPEECH or STT badge) and the chat are replaced. `uninstallRoutes` fails a case that asked for an unlisted
 * request. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { installRoutes, uninstallRoutes, type InstalledRoutes } from './helpers/ad1378Routes';
import { _testReset, startCameraStream } from '../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../store/useCameraMultiplexerStore';
import { useCameraStore } from '../store/useCameraStore';
import { useScreenStore } from '../store/useScreenStore';
import type { Agent } from '../store/types';
import { useStore } from '../store/useStore';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../store/useSettingsStore', () => {
  const state = () => ({ snapshot: null, loadSnapshot: async () => {} });
  return { useSettingsStore: Object.assign((select: (s: ReturnType<typeof state>) => unknown) => select(state()), { getState: state }) };
});
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => <div data-testid="chat-stub" /> }));

import CameraLiveIndicator from '../components/perception/CameraLiveIndicator';
import MobileShell from '../MobileShell';

type View = 'chat' | 'mesh';

const YEO: Agent = {
  id: 'yeo', agentType: 'crew', callsign: 'Yeo', displayName: '', pool: 'bridge', state: 'active',
  confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
};
const yeoOnline = (): void => { useStore.setState({ agents: new Map([['yeo', YEO]]) }); };

const stopTrack = vi.fn();
let routes: InstalledRoutes | undefined;

function reset(): void {
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function startCamera(): Promise<void> {
  await act(async () => { await startCameraStream(); });
  expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
}

function goTo(view: View): void {
  fireEvent.click(screen.getByTestId(`mobile-toggle-${view}`));
  expect(screen.getByTestId(`mobile-shell-${view}`), `premise: the ${view} is shown`).toBeInTheDocument();
  expect(screen.queryAllByTestId('chat-stub'), 'premise: only the chat view mounts the chat').toHaveLength(view === 'chat' ? 1 : 0);
}

const strip = (): HTMLElement => screen.getByTestId('camera-strip');
const revokes = (): HTMLElement[] => within(strip()).getAllByRole('button', { name: 'REVOKE' });

beforeEach(() => {
  reset();
  stopTrack.mockClear();
  const stream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => stream } });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  // A camera stream asks for the bindings at its first tick, one second after the start (BF-1154).
  // The threads list reads its two lists when it mounts.
  routes = installRoutes({
    'GET /api/perception/cameras': { body: { bindings: {} } },
    'GET /api/threads': { body: { threads: [] } },
    'GET /api/projects': { body: { projects: [] } },
  });
});

afterEach(() => {
  cleanup();
  _testReset();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  reset();
  const installed = routes;
  routes = undefined;
  uninstallRoutes(installed);
});

describe('BF-1161: Mobile shows a live camera', () => {
  it('S-1 a strip between the header and the body, with REVOKE only, also before Yeo is online', async () => {
    render(<MobileShell />);
    expect(screen.getByText(/Connecting to Yeo/)).toBeInTheDocument();
    expect(screen.queryByTestId('camera-strip')).toBeNull();
    await startCamera();

    const bar = within(strip()).getByRole('status', { name: 'camera live' });
    expect(bar).toHaveTextContent('CAMERA LIVE');
    expect(within(strip()).getAllByRole('button').map((button) => button.textContent)).toEqual(['REVOKE']);
    expect(strip().parentElement).toBe(screen.getByTestId('mobile-shell'));
    expect(strip().previousElementSibling).toContainElement(screen.getByRole('button', { name: 'FULL HXI' }));
    expect(strip().nextElementSibling).toBe(screen.getByTestId('mobile-shell-body'));
  });

  it('S-2 the same strip stays through the mesh and back', async () => {
    yeoOnline();
    render(<MobileShell />);
    await startCamera();
    const before = strip();

    goTo('mesh');
    expect(strip()).toBe(before);
    expect(strip().nextElementSibling).toBe(screen.getByTestId('mobile-shell-body'));
    goTo('chat');
    expect(strip()).toBe(before);
    expect(stopTrack).not.toHaveBeenCalled();
  });

  it.each(['chat', 'mesh'] as const)('S-3 [%s] REVOKE stops the camera and leaves the view', async (view) => {
    yeoOnline();
    render(<MobileShell />);
    goTo(view);
    await startCamera();

    await act(async () => { fireEvent.click(revokes()[0]); });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(useCameraStore.getState().active).toBe(false);
    expect(screen.queryByTestId('camera-strip')).toBeNull();
    expect(screen.getByTestId(`mobile-shell-${view}`)).toBeInTheDocument();
  });

  it('S-4 a live screen is in the strip, and its REVOKE ends it', async () => {
    render(<MobileShell />);
    act(() => { useScreenStore.setState({ active: true }); });
    expect(within(strip()).getByRole('status', { name: 'screen live' })).toHaveTextContent('SCREEN LIVE');

    await act(async () => { fireEvent.click(revokes()[0]); });
    expect(useScreenStore.getState().active).toBe(false);
    expect(screen.queryByTestId('camera-strip')).toBeNull();
  });

  it('S-5 each REVOKE is at least 24 px on Mobile, and has no minimum as Compact mounts the strip', () => {
    const minimums = (): string[][] => revokes().map((button) => [button.style.minWidth, button.style.minHeight]);
    useCameraStore.setState({ active: true });
    useScreenStore.setState({ active: true });
    render(<MobileShell />);
    expect(minimums()).toEqual([['24px', '24px'], ['24px', '24px']]);

    cleanup();
    render(<CameraLiveIndicator placement="flow" />);
    expect(minimums()).toEqual([['', ''], ['', '']]);
  });

  it('S-6 the mesh is never taller than its box', () => {
    render(<MobileShell />);
    goTo('mesh');
    expect(screen.getByTestId('mobile-mesh').style.maxHeight).toBe('100%');
  });
});
```

| Case | Shows | On the base |
|---|---|---|
| S-1 | the place, the content, nothing at rest, and no wait for Yeo | fails: no strip |
| S-2 | rule 2 | fails: no strip |
| S-3 [chat], S-3 [mesh] | REVOKE in each view | both fail: no strip |
| S-4 | the screen half | fails: no strip |
| S-5 | rule 3, and that Compact keeps its size | fails: no strip |
| S-6 | the mesh's bound | fails: no bound |

- In S-4 and S-5 the stores are set directly, without a stream.
- S-2 and S-3 run with Yeo online, so the shell mounts its conversation branch. The other cases run before Yeo.
- The real threads list stores two preferences in `localStorage` when it mounts (`probos.sidebar.collapsed` and `probos.sidebar.projects.expanded`), and the global setup (`ui/src/test/setup.ts`) does not clear them, so `reset()` does.
- The chat is a stub, as in five of the six files that mount Mobile. The threads list is real. That a real call starts the camera, and that the camera runs on after the real chat is unmounted, is shown by P-2 of section 12, through the real call button.
- jsdom has no layout. Every size and place in pixels belongs to section 12.
- The three routes are by reading. If the scratch run names another background GET, the orchestrator adds it with a body that the page accepts and notes it in the Build notes. That is the one change to a test that needs no Architect.

## 5. Enumeration

Searches over `ui/src` (614 test files) and `ui/e2e` (38 specs). Playwright does not run in CI.

| Changed | Consumers |
|---|---|
| `CameraLiveIndicator` | mounted at `App.tsx:152` and CA:231, neither with `touch`; new at MB. Without `touch` its output is that of the base |
| `MobileMesh` | mounted at MB:277 only. Its nine cases read the nodes, the edges and the source, not the style of the `svg` |
| `MobileShell` | mounted at `main.tsx:40` only |

- **Unit files that mount Mobile (6):** `MobileShell.test`, `MobileShell.conversation.ad1308s3b`, `ThreadSidebar.newChat.bf1156`, `liveToolProgress.shells`, `shellJourney.ad1308s3b`, `conversationShell.roomLinks.ad1308s3d`. In each no camera or screen is live, so the strip draws nothing. Where the camera hook is replaced (the last two) the double exports `stopCameraStream`, the one name that CI takes from it. Where the settings store is replaced, its state holds `snapshot`.
- **Assertions on the header's neighbours:** `MobileShell.conversation.ad1308s3b:147, 839` read inside the header. None reads what follows it.
- **The subscription count** of `MobileShell.test:404` is on `useStore`. CI does not use that store.
- **`?raw` guards:** `whisperStt.test.ts:169-170` looks in CI for `perception-stt-badge` and `'#f0b060'`; both stay. `MobileMesh.test:101-114, 147-152` reads MM without its comments for imports; none changes. `singleEntry.guard.ad1308` reads every production source for names that this change does not use.

**E2e specs that open Mobile (5).** In all of them the camera is off:

| Spec | What it reads near the change | State | Edit |
|---|---|---|---|
| `conversation-viewport:575-640, 1079` | the mesh is visible, its node is painted, and a screenshot of it is as wide as the window. MM-1 bounds the height only | at rest | none |
| `ad1308s3b-shells` (projects `padd390`, `padd768`) | the header's boxes and the sidebar's | at rest | none |
| `mobile-shell` | the shell and its chat are visible | at rest | none |
| `consulted-evidence`, `live-tool-progress` (project `mobile`) | the shell is visible; they need the Python backend (F361) | at rest | none |

`agent-telemetry` opens `#desktop` on its phone project. `ad1308s3c-layout` is the one spec that names the indicator, in the full HXI. No spec names `camera-strip`.

## 6. Mutation table

8 rows. Each `old` is a part of one line. It occurs once in its file on the final tree, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | MB | `<CameraLiveIndicator placement="flow" touch />` | `{view === 'chat' && <CameraLiveIndicator placement="flow" touch />}` | S-2, S-3 [mesh] |
| 2 | MB | `<CameraLiveIndicator placement="flow" touch />` | `<CameraLiveIndicator touch />` | S-1 |
| 3 | MB | `<CameraLiveIndicator placement="flow" touch />` | `<CameraLiveIndicator placement="flow" />` | S-5 |
| 4 | CI | `const target = touch ?` | `const target = flow ?` | S-5 |
| 5 | CI | `, minHeight: size.minTarget }` | ` }` | S-5 |
| 6 | CI | `stopCameraStream(); }} style={{ ...target,` | `stopCameraStream(); }} style={{` | S-5 |
| 7 | CI | `stopScreenStream(); }} style={{ ...target,` | `stopScreenStream(); }} style={{` | S-5 |
| 8 | MM | `, maxHeight: '100%'` | (none) | S-6 |

The strip's place above the body has no row; S-1 asserts it.

The campaign runs once, on the reviewed tree. Its baseline is TA, 7 runs, and every row runs TA. Record the base tree and the sha256 of MB, CI and MM.

## 7. Milestones

One Builder delegation, about 12 tool calls; stop and report at 30. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat 8965f66a4 origin/main --` over every file of the short names. Empty: go on. BF-1157, BF-1160 and BF-1162 are not expected here. If one of them did change CI, run the block checker on the new tree: CI-1 to CI-5 touch the header comment, the import of FS, the props and the two REVOKE buttons. Every SEARCH once: go on. Any other hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base,** and `conversation-viewport`, `ad1308s3b-shells` and `mobile-shell` on the base, each with its own configuration (`playwright.issue1369.config.ts`, `playwright.ad1308s3b.config.ts`, and the default `playwright.config.ts`, for which port 5173 must be free, because it reuses a server that runs there).
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Runs B1 and B2, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B1 (6) | the six unit files of section 5 that mount Mobile |
| B2 (11) | `CameraLiveIndicator`, `CameraLiveIndicator.bf1011`, `.inset.ad1308s3c`, `.modeBadge`, `.perAgent`, `.speech`; `cameraBindings.bf1154`; `CompactApp.camera.bf1153`; `layoutCrossing.ad1308s3c`; `MobileMesh`; `whisperStt` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** I counted only the lines that begin a case in each file (`it(`, `test(`, `it.each`, `test.each`). An `.each` line counts once, so these are lower bounds, in the order of the table above:

| Run | On the base | After M2 |
|---|---|---|
| A | new file | 7 |
| B1 | 27, 19, 9 (19 runs), 9, 2, 8 | as measured on the base |
| B2 | 7, 3, 5, 3, 3, 1, 17, 4, 4, 9, 8 | as measured on the base |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. TA is expected to read 0. A rise in B1 or B2 goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 7 run, 7 fail |
| M2 | CI-1 to CI-5, MB-1, MB-2, MM-1; Runs A, B1 and B2 | A 7; B1 and B2 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the three browser specs and the page on the candidate | exit 0; section 12's counts; 8 rows killed; each spec test by test as on the base; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

**The three browser specs.** A test that fails on the base and fails the same way on the candidate counts as not run, and the Build notes name it. BF-1156's Build notes record one such test in `conversation-viewport`, its first. A test that passes on the base and fails on the candidate stops the build and goes to the Architect.

## 8. What does not change

- The vessel, the camera and screen streams, the frames, their rate and whom they reach.
- What REVOKE, the call button, End call and the call view's camera button do. Whether the camera stops when he leaves the call: it does not, as before.
- Compact's strip and the full HXI's indicator, their sizes included.
- Mobile's header, its two views, its swipes, its threads list and its claim on the shown thread.
- The mesh's layout, colours and nodes. Only its height is bounded: without a strip it is drawn a few pixels smaller than today, because the header is higher than the 34 px that the shell reckons with (F117).
- Mobile shows no hearing block and does not start the always-on voice-activity capture (F77). The composer's voice input works as before.
- The files of BF-1157.

## 9. Follow-ups (not here)

All by reading unless it says otherwise. Search for duplicates before filing.

**Closed by this change,** after the merge: F436 on #2034.

**F117 there** (the mesh is sized 5 px taller than the space under the header) is addressed by MM-1. Tick it only if P-3 reads as its columns say, on the base and on the candidate. Otherwise leave it open and leave its sentence out of DECISIONS, PROGRESS and the pull request's text.

**New rows for #2034:**

- **FULL HXI on Mobile does not load the full HXI** (P2, ordinary reach, pre-existing). The button replaces the address with the same one and `#desktop` (MB:35-39). A change of the fragment alone does not load the page again, the entry is chosen once at load (`main.tsx:31`), and nothing answers the new hash by loading. `MobileShell.test.tsx:81-99` asserts only that `replace` was called. After a manual reload the full HXI comes. The same function of Compact clears the hash, which does load the page. Not measured in a browser: measure it before the repair.
- **The installed app on an iPhone draws Mobile's header under the status bar** (P3, not measured). `ui/index.html:13` asks for `black-translucent`, and no style reads a safe area.
- **The upload of a one-shot screen share has no deadline** (P4, pre-existing). `useScreenShare.ts:103` posts without an abort signal, and the track is stopped only after the answer (`:117-120`). A vessel that never answers leaves the screen track live, and no indicator shows it. The two streams bound their uploads at 10 s (BF-933, BF-973).

**Amendments, evidence only:**

- **F77:** the camera half of its Mobile observation is repaired here. Mobile still shows no hearing block and does not start the always-on voice-activity capture, so the strip's SPEECH badge there never lights.
- **F435:** once the per-member modes load, their badges stand in one group that does not wrap (CI:195-226). On a phone enough of them reach past the edge. The row around the group wraps, and REVOKE is an item of its own there. That repair must let the group wrap in the strip.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The strip is mounted exactly while the page's camera store or screen store is active, in either view of Mobile, with or without Yeo.
2. No change of view, thread or agent on Mobile remounts the strip or stops the camera because of this change.
3. Without `touch` the indicator renders what it rendered on the base, in the corner and in the strip.
4. With `touch` both REVOKE buttons get the minimum, and nothing else changes.
5. The bound of the mesh resolves: every box between the shell and the `svg` has a definite height. P-3 measures it.
6. The enumeration names every place that mounts Mobile, the mesh or the indicator, and section 15 every start of a camera, a screen capture and a speech listener.
7. Each `old` of section 6 occurs once in its file, and each `new` compiles under `strict`.
8. The Limits, the comments, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1161, claimed on #2173 (`8192157250`). The Architect found no other use in the commit subjects of all refs or in the tree on 2026-12-29. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree. Give the Chromium version and the boxes of P-1 and P-3.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1161 -- the mobile shell shows a live camera or screen in a strip, with REVOKE (<date>, #2034 F436)
- **The rule.** While a camera or a continuous screen share is live, Mobile has the strip of Compact between its header and its body, in the chat and in the mesh alike. A one-shot share of one picture shows no strip. A video call starts the camera, and it runs on when the Captain goes to the mesh or opens another thread. In the mesh, and in a thread that is not in a call, no call view shows it. REVOKE stops the camera, not the call.
- **Touch.** On Mobile each REVOKE is at least 24 px, the lane's minimum target. Compact and the full HXI keep their sizes.
- **The mesh.** It is never taller than its box. With less room it is drawn smaller and whole. That also ends the 5 px by which it was higher than the space under the header (#2034 F117).
- **What Mobile still lacks.** The hearing block and the always-on voice-activity capture (#2034 F77). The strip's SPEECH badge therefore never lights there. The composer's own voice input is separate and unchanged.
- **Rejected.** Stopping the camera when the Captain leaves the call view, the indicator in a corner, and a strip in the chat view only.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1161 (<date>), #2034 -- the mobile shell shows a live camera or screen in a strip, with REVOKE.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Its text keeps the qualifications of the DECISIONS entry: a continuous screen share, a thread that is not in a call, the always-on voice-activity capture. F117 stands in it only under the condition of section 9.
  - Remaining: the three new rows and the two amendments of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: on a phone, a live camera or screen shows in a strip under the header, with REVOKE`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1161: the mobile shell shows a live camera or screen in a strip, with REVOKE (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1161 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then reload the page on the phone). No vessel restart.
  - On a phone, a video call's camera runs on when he goes to the mesh or opens another thread. Before, nothing on the page said so in the mesh or in a thread that is not in a call. Now a strip under the header shows it in every view, and REVOKE stops the camera. The call goes on.
  - The strip shows a continuous screen share too. A one-shot share of one picture shows no strip.
  - REVOKE is at least 24 px there. Compact and the full HXI are unchanged.
  - While the strip shows, the chat or the mesh has less height. The mesh is drawn smaller and is not cut. That also ends the 5 px by which it was too high (F117).
  - Not in this change: the hearing block on a phone. The strip's SPEECH badge does not light there, because the mobile shell does not start the always-on voice-activity capture. The composer's voice input is unchanged.
  - The measurement: the Chromium version, the strip's and REVOKE's boxes at 390 x 844, and the mesh at 667 x 375, on the base and on the candidate.
- `npx tsc -b`, and the whole UI suite on the candidate:

  | Base | Files | Passed | Skipped |
  |---|---|---|---|
  | this tree | **615** | **7,586** | 1 |
  | with BF-1157 (calculated) | 616 | 7,597 | 1 |

  If the measured base differs, add 1 file and 7 passed to it.

**The page.** A lab file outside the repository, made from two finished probes: BF-1156's (its `m390` project, its answers and its Mobile row) and BF-1153's (the camera). Port 5261. Two projects, both with `isMobile`, `hasTouch` and the address `/`: `m390` at 390 x 844 and `m667` at 667 x 375. Every press is a real tap. Every request is listed, and an unlisted one is denied and reported.

- **The camera.** Chromium runs with `--use-fake-device-for-media-stream` and `--use-fake-ui-for-media-stream` and the permission `camera` only. The isolation helper is a lab copy of HP as this tree has it, with the three camera changes of BF-1153's section 12 and no other; compare the two files before the first run.
- **Requests to answer:** those of BF-1156's Mobile row, `GET /api/build/queue` included, and `GET /api/perception/cameras` with `{"bindings": {"yeo": "cam-a", "ezri": "cam-b"}}`, `POST /api/perception/camera/frame` with `{"ok": true}`, and `/api/config` with `perception.vad_engagement_enabled` true and `cognitive.offline_stt_enabled` false. For P-2 also `PATCH /api/threads/<Yeo's thread>`: it answers the thread with `metadata.meeting_active` as the request asks, and every later read of that thread or of the list gives the same state; and `POST /api/agent/yeo/chat` with `{"response": "", "system": true}`, a greeting that says nothing. The first run on the base names any request that is still missing.
- **Agents:** YEO and EZRI of HP, no third. Both belong to the outer ring, so one stands at its top and one at its bottom.
- **Every row starts on a fresh page,** in a new browser context.
- **Premises of every row, asserted before its verdict:** the pointer is coarse and the shell is Mobile; the snapshot was sent; the live track names the fake device; the camera store is active; at least one frame reached its stub.
- **In view** means that the box lies inside the window and that `document.elementFromPoint` at its centre gives the element or a child of it.

| Row | Do | Expected on the base | Expected on the candidate |
|---|---|---|---|
| P-1 @m390 | the chat at rest. Record the boxes of the header and the composer. Start the camera through `startCameraStream` of `/src/hooks/useCameraStream.ts`, and wait for the first frame. On the candidate only, tap REVOKE | no strip; no text CAMERA LIVE | the strip is in view, with `SPK` and `CAMS:2`. Its top is the header's bottom and its bottom is the body's top, each within 1 px. Its `scrollWidth` is not above its `clientWidth`. REVOKE is in view and at least 24 x 24 px. The composer's box is the one recorded, within 1 px. After the tap the track has ended, the strip is gone and the body starts under the header again |
| P-2 @m390 | with real taps: Call, Video call. Then MESH, and wait for one more frame. On the candidate, tap REVOKE in the mesh, wait 2.5 s, and tap CHAT | premise: in the call the composer is in view and the call view reads "Camera on". In the mesh the frames go on and nothing on the page says so | the strip and the composer are in view in the call; the strip is in view in the mesh while the frames go on. After REVOKE the track has ended, no further frame comes, the strip is gone and the mesh stays. Back in the chat the call is still live ("End call") and its camera button reads "Camera off" |
| P-3 @m667 | MESH, then start the camera as in P-1, up to the first frame; no tap on REVOKE | both nodes lie inside the window. The mesh's box ends about 5 px below the window (F117) | the strip is in view. The mesh's box ends inside the window, within 1 px of its bottom. Both nodes lie below the strip and inside the window |

Record in every row, without judging it: the strip's height, the number of lines of its badges, and the screenshots. In P-3 also record whether the composer is in view after a tap on CHAT, on both sides.

By calculation, without MM-1 the lower node of P-3 would have its centre at about 393 px in a window of 375 px.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, a page error, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | P-3 on the base: the mesh does not end below the window, and the rest is as its column says | go on. F117 stays as it is, and its sentences go out (section 9) |
| 3 | another row on the base differs from its column | stop. The premise goes back to the Architect |
| 4 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel or a real phone. From a hostname that is not loopback, the phone's browser gives the camera only over HTTPS. Start a video call on the phone and tap MESH: CAMERA LIVE stands under the header, and REVOKE stops the camera while the call goes on.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 8 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The three browser specs show no new failure against the base, by section 7's rule.
5. The page's rows end on "go on" in section 12's result table.
6. No file changes but those of sections 3, 4 and 11.
7. The ledger check exits 0.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- BF-1153 made the `flow` placement for Compact and found this row. BF-1133 did the same for the hearing block. This change mounts the same component a third time.
- AD-1202 1a set the 24 px minimum and its token.
- AD-708c-3 sized the mesh from the window and a constant on purpose, because jsdom has no layout. The CSS bound keeps that.
- HXI principle 9, alert-driven layout: the strip is there only while something is live.

**External.** Not searched: the change mounts an existing component. The size of a target is WCAG 2.2 SC 2.5.8, already in the repository's tokens.

**Blind spots that the row does not name**

- The mesh is the worst case: there the chat is unmounted, and with it the only control that could stop the camera.
- A strip takes height that the mesh does not know of. On a low phone window its lowest crew member would leave the window.
- A call that ends in another tab while he is in the mesh leaves the camera on: the effect that would stop it (PT:1488-1495) is not mounted, and a new mount does not know of the ended call. The strip now shows that camera.
- REVOKE in Compact is about 16 px high, too small for a finger.
- FULL HXI on Mobile (section 9).
- Considered, deferred: a camera that stops when he leaves the call, and the hearing block on Mobile.

## 15. Verified Against Codebase (2026-12-29, tree `8965f66a4`)

| Claim | Line |
|---|---|
| Mobile's column: the header, then the body, with `overflow: hidden` | MB:205-243 |
| the two views, one mounted at a time | MB:113, 244-279 |
| the mesh's height is the window's less 34 px | MB:28-31, 191-201, 277; MM:53-59 |
| the indicator: nothing when neither is live; the strip, its bars and the two REVOKE buttons | CI:59-61, 121, 139, 387-402, 448-463, 468 |
| in the strip it publishes no rect | CI:120 |
| the strip's padding and border; no scroll box | FS:5-13 |
| a stop ends the track, the loop and the store's `active` | UC:75-98, 323-326; `useCameraStore.ts:145` |
| the first tick comes one second after the start at the callers' 1 fps; an upload then needs the bindings read, a video with a size and a visible tab | UC:153-170, 261, 317-320 |
| the call: `meeting_active`, then the camera, then the greeting | PT:1545-1573; `threadApi.ts:573-589, 673-689` |
| the camera stops with End, or when the call that is shown ends | PT:1494, 1580 |
| in a call the gallery gives the height, and the composer stays at the bottom | MV:411-416 |
| the 24 px minimum | `ui/src/components/ui/tokens.ts:27`; `Button.tsx:62, 80-81` |
| `box-sizing: border-box` on everything; no `viewport-fit` | `ui/index.html:5, 16` |
| Mobile's width is at most 768 px, with a coarse pointer, asked once at load | `useBreakpoint.ts:7-14`; `usePadDevice.ts:43-45`; `main.tsx:31` |
| the nodes' place and size | `ui/src/mesh2d/meshProjection.ts:73-77, 146-150, 181-222` |
| the SPEECH badge's time is written only by the always-on voice-activity capture, which the full HXI and Compact start | `voiceActivity.ts:306`; `usePerceptionModeStore.ts:115-116`; `App.tsx:123`; CA:141 |
| the composer's voice input can run the browser's speech recognition, which does not write that time | PT:3336; `ui/src/audio/speechInput.ts:198-203, 249` |
| HP refuses the camera and `play`, and knows the avatar stream's socket | HP:185-193, 216-218, 309-311 |
| Mobile's header is 39 px high | measured in Chromium by the AD-1308 S3b spec, F117 on #2034 |
| Compact's strip is 39 px high | `prompts/bf-1153-the-hxi-says-what-it-knows-about-a-camera.md`, Build notes, P-3 |
| `strict`, tests included | `ui/tsconfig.json:14, 21` |

**The row's premises.** F436 holds. Its lines have not moved but for those of the call view.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no indicator on Mobile, and no other mount | `<CameraLiveIndicator`, `<HearingStatus` over `ui/src` without tests | `App.tsx:152, 154`; CA:231, 235 |
| no other start of the camera | `startCameraStream` over `ui/src` without tests | PT:1566, MV:318, `PerceptionLivePanel.tsx:167`; the rest are imports, comments and the hook |
| no other video from a camera | `getUserMedia` over the same | UC:277; `voiceActivity.ts:684, 688` ask for audio only |
| no other start of a continuous screen share | `startScreenStream` over the same | PT:936, `PerceptionLivePanel.tsx:679` |
| the one other screen capture is one-shot, with two callers | `getDisplayMedia` (6 lines) and `captureScreenShareFrame` (5 lines) over the same | 2 calls of the API: `useScreenStream.ts:200`, `useScreenShare.ts:81`. Callers of the one-shot: PT:2761 and `WardRoomThreadDetail.tsx:271`, which Mobile does not mount |
| Mobile starts no always-on listener; the composer's voice input is the one speech listener it can start | `startVoiceActivity(`, `startWakeWordLoop(`, `startListening(` over the same | `App.tsx:123`, CA:141; `IntentSurface.tsx:304` (mounted at `App.tsx:131` only); `wakeWord.ts:372`, `IntentSurface.tsx:2452`, PT:3336 |
| nothing else sets a stream live | `.setActive(` over the same | UC:315, `useScreenStream.ts:238` |
| Settings is not on Mobile | `<PerceptionLivePanel` over the same; MB's imports | `SettingsMain.tsx:305`; none in MB |
| no other mount of the mesh or of Mobile | `<MobileMesh`, `<MobileShell` over the same | MB:277; `main.tsx:40` |
| nothing loads the page again for `#desktop` | `hashchange`, `location.reload`, `'desktop'` over the same | the crew-link readers (`roomUrl.ts:162-186`), `entryRoute.ts`, `main.tsx`; no reload |
| no e2e spec starts a camera or names the strip | `getUserMedia`, `camera-strip`, `camera-live` over `ui/e2e` (38 specs) | refusals of the media calls, one wrapper of the microphone in `meeting-avatars:107`, and the indicator in `ad1308s3c-layout:295, 373` |
| the new names are free | `BF-1161`, `bf1161` over the repository | 0 |
| the anchor of the DECISIONS block occurs once | the heading in `DECISIONS.md` | line 11 only |

Not run for this prompt: any test, build, type check, block checker or browser. The counts of Runs B1 and B2, the red and green tables, the act lines, the calculated pixels, the browser columns and the mutation killers are by reading.
