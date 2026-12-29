# BF-1153 -- the HXI says what it knows about a camera

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 -- revision 1, the repair of contract review round 1. The summary tells a forced frame that found the model busy by the score of its `busy` entry, not by the frame's id (CP-1, A-4). The preview holds the newest failure and the newest description, also when an older answer arrives late (CP-1, CP-3, A-6, A-7). Its default place stands above what is fixed at the bottom there (CP-6, A-8), and CP-5 replaces the old comment on the drag. TB-1 holds the assertion that kills row 12. Sections 1, 9, 14 and 15 name whom a frame can reach and whose modes exist. Section 0 counts each reduced variant. Section 12 says how the lab opens the browser's fake camera, which requests are answered and what each row proves first. The new runs went from 24 to 27, the mutation rows from 30 to 34 and the pairs from 30 to 32. Revision 2, the repair of contract review round 2. In its default place the preview's height is bounded, so its header stays in a low window too: the description area scrolls (CP-6, A-5, A-8, rows 35 to 37, a third run of P-1). The held reads of TA-1 are settled on every path, and A-6 and A-7 assert that the older read was held and then arrived. The variant table names its column "New test files". The runs stay 27, the mutation rows went from 34 to 37 and the pairs from 32 to 34.

**Status:** revision 2, after contract review round 2 (two P3, one P4; no size finding)
**Issue:** #2034 (F403, F404, F359). It stays open.
**Depends on:** the batch of BF-1149, BF-1150 and BF-1151. This change shares no source or test file with it. All four change `DECISIONS.md` and `PROGRESS.md` and regenerate the ledger files.
**Tests:** 27 new runs in 3 new files. No existing test is changed or retired.
**Tree of every anchor:** `c4fd2a73d5ce6235bbed2bed684c5efc070d60a9`, `HEAD:ui` = `55125cd55687b7fbce3356ff1a9f2822918bd9c0`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

Three places of the HXI are silent or wrong about a camera. UI only.

**Short names:** **CP** `ui/src/components/perception/CameraPreviewPanel.tsx`; **BN** `ui/src/components/settings/sections/cameraBindingNotes.ts` (new); **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **FS** `ui/src/components/perception/flowStrip.ts` (new); **HS** `ui/src/components/perception/HearingStatus.tsx`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **CA** `ui/src/CompactApp.tsx`; **UC** `ui/src/hooks/useCameraStream.ts`; **MS** `ui/src/store/useCameraMultiplexerStore.ts`; **CO** `src/probos/perception/consumer.py`; **RP** `src/probos/routers/perception.py`.

**Parts.** They are built together and share no file. If a review keeps one part from READY after round three, the others may land:

| | A: the preview (F403) | B: the bindings table (F404) | C: Compact (F359) |
|---|---|---|---|
| Blocks | CP-1 to CP-8, TA-1 | BN-1, PL-1 to PL-7, TB-1 | FS-1, HS-1, HS-2, CI-1 to CI-10, CA-1, CA-2, TC-1 |
| Runs | 11, all fail on the base | 12, 10 fail and 2 pass on the base | 4, all fail on the base |
| Mutation rows | 1 to 11, 31 to 37 | 12 to 24 | 25 to 30 |
| Page rows | P-1 | P-2 | P-3 |
| Stays unrepaired without it | F403 | F404 | F359 |

The counts of each variant. One test is skipped in each whole suite:

| Parts that land | New test files | Runs | On the base | Mutation rows | Page rows | Whole suite |
|---|---|---|---|---|---|---|
| A, B and C | 3 | 27 | 25 fail, 2 pass | 1 to 37: 37 | P-1, P-2, P-3 | 611 files, 7,525 passed |
| B and C | 2 (no TA-1) | 16 | 14 fail, 2 pass | 12 to 30: 19 | P-2, P-3 | 610 files, 7,514 passed |
| A and C | 2 (no TB-1) | 15 | 15 fail, 0 pass | 1 to 11, 25 to 37: 24 | P-1, P-3 | 610 files, 7,513 passed |
| A and B | 2 (no TC-1) | 23 | 21 fail, 2 pass | 1 to 24, 31 to 37: 31 | P-1, P-2 | 610 files, 7,521 passed |

The orchestrator asks the Architect for the reduced prompt before a Builder starts. In it these change to the parts that land: the case table of section 4, the rows, baseline and file list of section 6, the runs, counts and oracles of section 7, the texts of sections 11 and 12, and the criteria of section 13.

## 1. Problem

| Premise | Evidence |
|---|---|
| For one frame the vessel lists its admission and then, when the model's answer is no description, `unusable_description` with the same 8 characters of the frame's id | CO:776, 783-785, 821 |
| It uses that reason for any answer without a usable text, also for a model that did not answer or raised | CO:815-821, 1244-1245, 1263-1268 |
| The preview counts the first entry as described and the second as dropped, with the raw reason as "last drop" | CP:149-164, 319-324 |
| A forced frame that finds the model busy also gets two entries, `forced` and then `busy`, with nothing between them | CO:776, 801-808 |
| The score tells that `busy` entry from another frame's: 1.0 for a forced frame, 0.0 for any other. The id does not, because the same picture has the same id | CO:775, 780, 807; `src/probos/routers/chat.py:1178` |
| An admitted frame may still wait for its answer; the list has no entry for a description that came | CO:783-835 |
| The strategy `always` admits with a reason that the preview counts as a drop | `src/probos/perception/supervisor.py:339`; CP:149 |
| The description area keeps the last real text, or says "Waiting for first description" | CP:122, 294-305 |
| A frame goes to members who are observers, and for a bound frame only to those of them who are bound or, for a camera's frame, in a live call. The source filter can still take a member off | CO:871-889 |
| An observer is a member with ambient vision: set at the start and at each grant or revoke | `src/probos/startup/finalize.py:7027-7032`; `src/probos/routers/agents.py:1069-1084` |
| So a member without ambient vision gets no frame as it comes, whatever camera the member is bound to, and the HXI does not say so | CO:875-892; PL:400-528 |
| A bound camera that the browser does not list is shown as "(unbound)": the select has no option with its id | PL:431, 443-448 |
| No start of the camera names a device, so `_activeDeviceId` is null and each bound member's id goes with the frames of whatever camera is live | PL:152; `ui/src/components/profile/ProfileChatTab.tsx:1566`; `ui/src/components/profile/MeetingView.tsx:318`; UC:112, 240 |
| Compact mounts no camera indicator, and a video call there starts the camera | CA:226-232; `ProfileChatTab.tsx:1566` |
| When he picks another thread during that call, the camera is not stopped, and the call view with its own camera button is gone | `ProfileChatTab.tsx:1488-1495, 2876-2877` |

**Reach.** Ordinary: a vision model that fails; a member bound without ambient vision; a camera that is unplugged or was bound in another browser; a video call in Compact.

**One premise of the row F404 does not hold.** It says that no ids are sent when the bound device is not the one streaming. That branch (UC:112) needs a start with a device, and no caller gives one.

## 2. Solution

### Rules

**A. The preview**

1. While the newest `unusable_description` that the page has seen is newer than the last description, the description area starts with one line: `MODEL: NO USABLE DESCRIPTION · 12s ago`. The last real text stays below it with its own age, or the "Waiting" text when there is none. The line goes when a newer description arrives.
2. The page holds the newest such entry after it has left the list, because the list has 16 entries and a dropped frame takes one too. It also holds the newest description. An older answer that arrives late replaces neither, so it cannot bring back a line that a newer description ended.
3. The summary reads `supervisor: 2 admitted · 1 unusable · 0 dropped`. "Admitted" replaces "described", because the list does not say that a description came. The word `unusable` shows only when there is one. An unusable answer is no drop, so it is never the "last drop".
4. A forced frame that found the model busy counts as one drop and not as admitted. `always_strategy` counts as admitted.
5. In its default place the panel stands on its lower edge, 8 px from the bottom, so a longer text grows upward, above FORCE DESCRIBE. Where the indicators or the hearing block are fixed at the bottom over the panel's width, it stands 8 px above them. Its height is bounded there: it ends 8 px below the window's upper edge, or 8 px below what is fixed at the top over its width when at least 120 px are left for it. A text that does not fit scrolls in the description area, so the header and FORCE DESCRIBE stay in the window. Where the other parts do not fit either, the whole panel scrolls from its header, and FORCE DESCRIBE is reached by scrolling. Dragging starts where the browser put the panel. A place that he chose is kept as before, without the bound.

**B. The table SOURCE BINDINGS in Settings.** For a member who has a camera, up to two lines stand between the camera's select and the SOURCES buttons, and the select names the camera:

| What the page knows | From | Text |
|---|---|---|
| ambient vision is off | `vision_capable` in `GET /api/crew/roster` | `Ambient vision is off: frames are not delivered to this member as they come.` |
| the roster could not be read, or has no value for the member | the same | `Whether ambient vision is on could not be read.` |
| another camera is live | the live track's own settings | `Another camera is live (Front Cam). The binding applies to its frames too.` Without a name the brackets go |
| the bound camera is not among those that the browser names | the browser's list | an option `camera 1a2b3c4d (not in this browser's list)`, selected |
| the browser's list has no camera ids (it was not allowed yet, or could not be read) | the same | the option `camera 1a2b3c4d`, selected |

The roster is read when the table opens and with REFRESH DEVICES. Until an answer is there, no line about ambient vision stands. A new read ends the one before it, and what is shown stays until the new answer.

**C. Compact.** The camera indicator gets the placement `flow`, as the hearing block has: a strip in the column, between the title bar and the hearing strip, only while a camera or a screen is live. It has the same badges and REVOKE. It has no move button (there is no corner) and no preview button (Compact mounts no preview panel), and it publishes no inset. The strip's style moves to FS, which both blocks use.

### Where each new thing stands

| New | Also drawn there | How they coexist |
|---|---|---|
| the preview's line | the description area only | it is the area's first line, in the page flow |
| the preview's default place | the indicators and the hearing block in the corner `bl`, z-index 999 above the panel's 998 | the panel stands 8 px above them. In a place that he chose they can lie over it, as before |
| the bound of the preview's default place | the ship's navigation at the top left, z-index 25; the indicators and the hearing block in the corner `tl`, z-index 999 | the panel ends 8 px below them when at least 120 px are left for it |
| the lines of the bindings table | the indicator in its corner can lie over Settings, as before | they are in the table's flow, and P-2 checks them with a live camera |
| Compact's strip | the title bar above, the hearing strip below | all three are rows of one column; the chat gets less height while the strip shows |

### Limits

- **Preview.** The list covers camera and screen frames of every page. The line does not say whose frame it was, or why there was no description. Ages compare the vessel's clock with the browser's. The counts are those of the answer that arrived last, which can be an older one until the next answer. When the vessel's clock is set back, a newer entry replaces the held one only when its time has passed that one's. If a newer description was delivered to nobody, the list does not show it, and the line stays with its age.
- **Preview.** "Admitted" counts entries of the list, not frames since the start. The unusable entry of a frame can stand in the list after its admission has left it.
- **Bindings.** The line about ambient vision speaks of delivery as frames come. In a room, such a member can still be shown the latest frame (`src/probos/routers/thread_fanout.py:513-521`). No line is no promise: the page does not know whom a frame reached.
- **Bindings.** The lines tell what was read last. A grant made elsewhere shows after REFRESH DEVICES or when the table is opened again. A camera's id belongs to one browser and address, so a camera that was bound elsewhere reads as not listed here.
- **Compact.** While the strip appears or goes, the chat below moves by its height.

### Rejected

| Option | Why not |
|---|---|
| the lines of part B in the camera indicator | the bindings are not loaded there. Loading them would change who gets frames, because the upload reads the same store (UC:104) |
| replace the last real text by the failure | he would lose the last thing the model saw |
| "described" with the unusable frames taken off | a frame that still waits, or whose step ended in an error, would count as described |
| the counter of `GET /api/perception/budget` | it says how many since the start, not when |
| "camera not connected" | the page knows the browser's list, not the hardware |
| one read of `/api/crew/{id}/record` per member | one roster read has them all |
| the indicator in a corner of Compact | it would cover the FULL HXI button, the thread list or the composer |
| a larger `PANEL_HEIGHT_ESTIMATE` | a long description would still push the button out |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

### Part A

**CP-1.** `ui/src/components/perception/CameraPreviewPanel.tsx`, the counting:

```
<<<<<<< SEARCH
interface DecisionSummary {
  total: number;
  described: number;
  dropped: number;
  lastDropReason: string | null;
  lastDropNovelty: number | null;
}
=======
interface DecisionSummary {
  /** Entries that let a frame through to the model. The list does not say whether a description came back. */
  given: number;
  unusable: number;
  dropped: number;
  lastDropReason: string | null;
  lastDropNovelty: number | null;
}

const _GIVEN = new Set(['first_frame', 'novel', 'forced', 'baseline_refresh', 'always_strategy']);
/** BF-1153 (#2034 F403): follows the frame's own admission entry when the model's answer was no description. */
const UNUSABLE = 'unusable_description';

/** BF-306, BF-1153: what the vessel's list (newest first) says about its frames. */
function _summarize(decisions: Decision[]): DecisionSummary {
  const summary: DecisionSummary = { given: 0, unusable: 0, dropped: 0, lastDropReason: null, lastDropNovelty: null };
  decisions.forEach((d, index) => {
    if (d.reason === UNUSABLE) {
      summary.unusable += 1;
      return;
    }
    if (_GIVEN.has(d.reason)) {
      // A forced frame that finds the model busy is listed twice, `forced` and then `busy`: that is one drop. Only a forced
      // frame's `busy` entry has the score 1; the id would not do, because the same picture has the same id.
      const after = decisions[index - 1];
      const turnedAway = d.reason === 'forced' && after?.reason === 'busy' && after.novelty_score === 1;
      if (!turnedAway) summary.given += 1;
      return;
    }
    summary.dropped += 1;
    if (summary.lastDropReason === null) {
      summary.lastDropReason = d.reason;
      summary.lastDropNovelty = d.novelty_score;
    }
  });
  return summary;
}

/** BF-1153: answers can arrive out of order, so of two entries the newer one is held. */
function _newer<T extends { timestamp: number }>(held: T | null, next: T): T {
  return held !== null && held.timestamp > next.timestamp ? held : next;
}
>>>>>>> REPLACE
```

**CP-2.** The state:

```
<<<<<<< SEARCH
  const [decisions, setDecisions] = useState<Decision[]>([]);
=======
  const [decisions, setDecisions] = useState<Decision[]>([]);
  // BF-1153: the newest unusable answer seen. It is held, because the list is short and later drops push it out.
  const [unusable, setUnusable] = useState<Decision | null>(null);
>>>>>>> REPLACE
```

**CP-3.** The read:

```
<<<<<<< SEARCH
        if (obs && !cancelled) setLatest(obs);
        const dec: Decision[] | undefined = body?.recent_decisions;
        if (Array.isArray(dec) && !cancelled) setDecisions(dec);
=======
        if (obs && !cancelled) setLatest((held) => _newer(held, obs));
        const dec: Decision[] | undefined = body?.recent_decisions;
        if (Array.isArray(dec) && !cancelled) {
          setDecisions(dec);
          const failed = dec.find((d) => d.reason === UNUSABLE); // newest first
          if (failed) setUnusable((held) => _newer(held, failed));
        }
>>>>>>> REPLACE
```

**CP-4.** The old counting goes:

```
<<<<<<< SEARCH
  // BF-306: derive an at-a-glance summary of supervisor activity.
  // BF-309: baseline_refresh is a fresh describe path (LLM call + WM
  // write), counts toward "described".
  const _DESCRIBED = new Set(['first_frame', 'novel', 'forced', 'baseline_refresh']);
  let described = 0;
  let dropped = 0;
  let lastDropReason: string | null = null;
  let lastDropNovelty: number | null = null;
  for (const d of decisions) {
    if (_DESCRIBED.has(d.reason)) {
      described++;
    } else {
      dropped++;
      if (lastDropReason === null) {
        lastDropReason = d.reason;
        lastDropNovelty = d.novelty_score;
      }
    }
  }
  const summary: DecisionSummary = {
    total: decisions.length,
    described,
    dropped,
    lastDropReason,
    lastDropNovelty,
  };
=======
  const summary = _summarize(decisions);
  // BF-1153: said until a newer description is there.
  const note = unusable !== null && (latest === null || unusable.timestamp > latest.timestamp) ? unusable : null;
>>>>>>> REPLACE
```

**CP-5.** The start of a drag:

```
<<<<<<< SEARCH
    // BF-305: anchor the drag at the current rendered position (which is
    // exactly the store position). We use the store value directly rather
    // than getBoundingClientRect() so the math is deterministic regardless
    // of layout engine state (real browsers + jsdom in tests both work).
    dragStateRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      panelX: pos.x,
      panelY: pos.y,
    };
=======
    // BF-305, BF-1153: the drag starts where the panel stands. A place that he chose is the store's value. In the default place
    // the panel stands on its lower edge, so its top is measured; without a layout (jsdom) the estimate serves.
    const rect = panelRef.current?.getBoundingClientRect();
    dragStateRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      panelX: pos.x,
      panelY: previewPosition === null && rect && rect.height > 0 ? rect.top : pos.y,
    };
>>>>>>> REPLACE
```

**CP-6.** The place, five pairs:

```
<<<<<<< SEARCH
import { forceNextFrame, getCameraStream } from '../../hooks/useCameraStream';
=======
import { forceNextFrame, getCameraStream } from '../../hooks/useCameraStream';
import { clearanceAboveAll, clearanceBelowAll, edgeRects, INSET_PRODUCERS, useInsets } from '../ui/indicatorInset';
>>>>>>> REPLACE

<<<<<<< SEARCH
  const [now, setNow] = useState(() => Date.now() / 1000);
=======
  const [now, setNow] = useState(() => Date.now() / 1000);
  // BF-1153: in its default place the panel stands above what is fixed at the bottom there (the indicators, the hearing block)
  // and ends below what is fixed at the top (the ship's navigation too), unless less than MIN_CLEARED_HEIGHT would be left.
  const insets = useInsets();
  const span = { left: 8, right: 8 + PANEL_WIDTH };
  const lift = clearanceAboveAll(edgeRects(insets, 'bottom', INSET_PRODUCERS), span, window.innerHeight - 8);
  const drop = clearanceBelowAll(
    edgeRects(insets, 'top', INSET_PRODUCERS), { ...span, bottom: window.innerHeight - 8 - lift }, 8,
  );
>>>>>>> REPLACE

<<<<<<< SEARCH
        top: pos.y,
        left: pos.x,
=======
        // BF-1153: in the default place a longer text grows upward, above FORCE DESCRIBE. The height is bounded there, so that the
        // header stays in the window: the description area gives way first and scrolls, then the whole panel scrolls.
        ...(previewPosition === null ? { bottom: 8 + lift, left: 8 } : { top: pos.y, left: pos.x }),
        maxHeight: previewPosition === null ? `calc(100% - ${16 + lift + drop}px)` : undefined,
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
>>>>>>> REPLACE

<<<<<<< SEARCH
          objectFit: 'cover',
          transform: 'scaleX(-1)',
=======
          objectFit: 'cover',
          transform: 'scaleX(-1)',
          flexShrink: 0, // BF-1153: the description area gives way, not the picture.
>>>>>>> REPLACE

<<<<<<< SEARCH
          minHeight: 48,
          fontSize: 10,
=======
          minHeight: 48,
          overflowY: 'auto', // BF-1153
          fontSize: 10,
>>>>>>> REPLACE
```

**CP-7.** The line:

```
<<<<<<< SEARCH
        {latest ? (
          <>
=======
        {note && (
          <div
            data-testid="camera-preview-unusable"
            style={{ fontSize: 8, color: '#e08040', marginBottom: 3, letterSpacing: 1 }}
          >
            MODEL: NO USABLE DESCRIPTION · {_formatAge(Math.max(0, now - note.timestamp))}
          </div>
        )}
        {latest ? (
          <>
>>>>>>> REPLACE
```

**CP-8.** The summary:

```
<<<<<<< SEARCH
          supervisor: {summary.described} described · {summary.dropped} dropped
=======
          supervisor: {summary.given} admitted{summary.unusable > 0 ? ` · ${summary.unusable} unusable` : ''} · {summary.dropped} dropped
>>>>>>> REPLACE
```

### Part B

**BN-1.** New file `ui/src/components/settings/sections/cameraBindingNotes.ts`:

```ts
/* BF-1153 (#2034 F404): what the source-bindings table says about a member who has a camera. Each text holds only what the
 * page was told: the vessel's roster (ambient vision), the browser's list of cameras, and the live camera's own settings.
 * Whom a frame reached is not among them. */
import { readResource } from '../../../utils/resourceState';
import { isRosterPayload, ROSTER_URL } from '../../personnel/crewReads';

/** Ambient vision by member. `undefined`: no answer yet. `null`: the roster could not be read. */
export type AmbientVision = Record<string, boolean> | null | undefined;

export interface LiveCamera { deviceId: string; label: string }

/** Reads the roster. A failed or ended read gives `null`; it never rejects. */
export async function readAmbientVision(signal: AbortSignal): Promise<Record<string, boolean> | null> {
  try {
    const { crew } = await readResource(ROSTER_URL, isRosterPayload, signal);
    const seen: Record<string, boolean> = {};
    for (const member of crew) {
      const { agent_id, vision_capable } = member as { agent_id: string; vision_capable?: unknown };
      if (typeof vision_capable === 'boolean') seen[agent_id] = vision_capable;
    }
    return seen;
  } catch {
    return null;
  }
}

/** The camera that is live, when the browser names its device. */
export function liveCamera(stream: MediaStream | null): LiveCamera | null {
  const track = stream?.getVideoTracks()[0];
  const deviceId = track?.getSettings().deviceId;
  return track && deviceId ? { deviceId, label: track.label } : null;
}

/** The option for a bound camera that is not in the browser's list, or `null`. Before the browser may use a camera it lists
 *  its cameras without ids, and then nothing is known about this one. */
export function missingCameraOption(deviceId: string, devices: readonly MediaDeviceInfo[]): string | null {
  if (devices.some((d) => d.deviceId === deviceId)) return null;
  const name = `camera ${deviceId.slice(0, 8)}`;
  return devices.some((d) => d.deviceId !== '') ? `${name} (not in this browser's list)` : name;
}

/** The lines under a member who has a camera. */
export function bindingNotes(agentId: string, deviceId: string, vision: AmbientVision, live: LiveCamera | null): string[] {
  const notes: string[] = [];
  if (vision !== undefined) {
    const on: boolean | undefined = vision?.[agentId];
    if (on === undefined) notes.push('Whether ambient vision is on could not be read.');
    else if (!on) notes.push('Ambient vision is off: frames are not delivered to this member as they come.');
  }
  // No start of the camera names a device, so the upload carries every bound member's id (useCameraStream.ts).
  if (live !== null && live.deviceId !== deviceId) {
    notes.push(`Another camera is live${live.label === '' ? '' : ` (${live.label})`}. The binding applies to its frames too.`);
  }
  return notes;
}
```

**PL-1.** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`, the imports:

```
<<<<<<< SEARCH
import { startCameraStream, stopCameraStream } from '../../../hooks/useCameraStream';
=======
import { getCameraStream, startCameraStream, stopCameraStream } from '../../../hooks/useCameraStream';
import { bindingNotes, liveCamera, missingCameraOption, readAmbientVision, type AmbientVision } from './cameraBindingNotes';
>>>>>>> REPLACE
```

**PL-2.** The read:

```
<<<<<<< SEARCH
  }, [bindingsExpanded, refreshBindings, refreshSourceBindings]);
=======
  }, [bindingsExpanded, refreshBindings, refreshSourceBindings]);
  // BF-1153 (#2034 F404): who has ambient vision, for the lines under a bound member. A new read ends the one before it.
  const [vision, setVision] = useState<AmbientVision>(undefined);
  const [visionReads, setVisionReads] = useState(0);
  useEffect(() => {
    if (!bindingsExpanded) return;
    const controller = new AbortController();
    void readAmbientVision(controller.signal).then((answer) => {
      if (!controller.signal.aborted) setVision(answer);
    });
    return () => controller.abort();
  }, [bindingsExpanded, visionReads]);
>>>>>>> REPLACE
```

**PL-3.** The live camera:

```
<<<<<<< SEARCH
  // BF-298: status badge — compute from live snapshot + camera-store state.
=======
  const live = cameraActive ? liveCamera(getCameraStream()) : null; // BF-1153

  // BF-298: status badge — compute from live snapshot + camera-store state.
>>>>>>> REPLACE
```

**PL-4.** REFRESH DEVICES:

```
<<<<<<< SEARCH
              onClick={() => { void refreshBindings(); }}
=======
              onClick={() => { void refreshBindings(); setVisionReads((n) => n + 1); }}
>>>>>>> REPLACE
```

**PL-5.** The texts of a row:

```
<<<<<<< SEARCH
              const agentSources = sourceBindings[agentId] ?? [...ALL_SOURCES];
=======
              const agentSources = sourceBindings[agentId] ?? [...ALL_SOURCES];
              const missing = bound ? missingCameraOption(deviceId, devices) : null;
              const notes = bound ? bindingNotes(agentId, deviceId, vision, live) : [];
>>>>>>> REPLACE
```

**PL-6.** The option:

```
<<<<<<< SEARCH
                    ))}
                  </Select>
=======
                    ))}
                    {/* BF-1153: without it the select shows "(unbound)" for a camera that is bound. */}
                    {missing !== null && <option value={deviceId}>{missing}</option>}
                  </Select>
>>>>>>> REPLACE
```

**PL-7.** The lines:

```
<<<<<<< SEARCH
                  {/* AD-746 Layer 2: SOURCE BINDINGS pills (camera/screen). */}
=======
                  {notes.map((note) => (
                    <div
                      key={note}
                      data-testid={`perception-binding-note-${agentId}`}
                      style={{ color: STROKE_ENGINEERING, lineHeight: 1.4 }}
                    >
                      {note}
                    </div>
                  ))}
                  {/* AD-746 Layer 2: SOURCE BINDINGS pills (camera/screen). */}
>>>>>>> REPLACE
```

### Part C

**FS-1.** New file `ui/src/components/perception/flowStrip.ts`:

```ts
import type { CSSProperties } from 'react';

/** BF-1133, BF-1153: the `flow` placement of a perception block: a strip in the page's column. No scroll box: an indicator
 *  that is scrolled away is hidden. */
export const FLOW_STYLE: CSSProperties = {
  flex: '0 0 auto',
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-start',
  gap: 6,
  padding: '6px 12px',
  borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
};
```

**HS-1.** `ui/src/components/perception/HearingStatus.tsx`, the import:

```
<<<<<<< SEARCH
import { HearingMuteButton } from './HearingMuteButton';
=======
import { FLOW_STYLE } from './flowStrip';
import { HearingMuteButton } from './HearingMuteButton';
>>>>>>> REPLACE
```

**HS-2.** The style that moved:

```
<<<<<<< SEARCH
/** BF-1133: the `flow` placement. No scroll box: an indicator that is scrolled away is hidden. */
const FLOW_STYLE: CSSProperties = {
  flex: '0 0 auto',
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-start',
  gap: 6,
  padding: '6px 12px',
  borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
};

interface HearingStatusProps {
=======
interface HearingStatusProps {
>>>>>>> REPLACE
```

**CI-1.** `ui/src/components/perception/CameraLiveIndicator.tsx`, the header:

```
<<<<<<< SEARCH
 * is currently active. Position persists in localStorage.
=======
 * is currently active. Position persists in localStorage.
 *
 * Compact mounts it in the `flow` placement (BF-1153): a strip in the page's column, with the same badges and REVOKE. There
 * it has no corner to move to, no preview panel to open, and publishes no rect, because it covers nothing.
>>>>>>> REPLACE
```

**CI-2.** The import:

```
<<<<<<< SEARCH
import { useInsetProducer } from '../ui/indicatorInset';
=======
import { useInsetProducer } from '../ui/indicatorInset';
import { FLOW_STYLE } from './flowStrip';
>>>>>>> REPLACE
```

**CI-3.** The prop:

```
<<<<<<< SEARCH
export default function CameraLiveIndicator() {
=======
interface CameraLiveIndicatorProps {
  /** `corner` (the default): fixed in the chosen corner. `flow`: a strip where it is mounted. */
  placement?: 'corner' | 'flow';
}

export default function CameraLiveIndicator({ placement = 'corner' }: CameraLiveIndicatorProps) {
  const flow = placement === 'flow';
>>>>>>> REPLACE
```

**CI-4.** The inset:

```
<<<<<<< SEARCH
  useInsetProducer('camera', corner === 'tl' || corner === 'tr' ? 'top' : 'bottom', () => [cameraRef.current, screenRef.current]);
=======
  useInsetProducer('camera', corner === 'tl' || corner === 'tr' ? 'top' : 'bottom', () => (flow ? [] : [cameraRef.current, screenRef.current]));
>>>>>>> REPLACE
```

**CI-5.** The two bars:

```
<<<<<<< SEARCH
  return (
    <>
    {active && (
=======
  const place = (at: CSSProperties): CSSProperties => (flow ? { flexWrap: 'wrap' } : { position: 'fixed', ...at, zIndex: 999 });
  const bars = (
    <>
    {active && (
>>>>>>> REPLACE
```

**CI-6.** The camera's place:

```
<<<<<<< SEARCH
      data-corner={corner}
      style={{
        position: 'fixed',
        ...CORNER_STYLES[corner],
        zIndex: 999,
=======
      data-corner={flow ? undefined : corner}
      style={{
        ...place(CORNER_STYLES[corner]),
>>>>>>> REPLACE
```

**CI-7.** The two buttons that a strip does not have, their start:

```
<<<<<<< SEARCH
      <button
        data-testid="camera-live-move"
=======
      {!flow && <>
      <button
        data-testid="camera-live-move"
>>>>>>> REPLACE
```

**CI-8.** Their end:

```
<<<<<<< SEARCH
      <button
        data-testid="camera-live-revoke"
=======
      </>}
      <button
        data-testid="camera-live-revoke"
>>>>>>> REPLACE
```

**CI-9.** The screen's place:

```
<<<<<<< SEARCH
          position: 'fixed',
          ...screenCornerStyle,
          zIndex: 999,
=======
          ...place(screenCornerStyle),
>>>>>>> REPLACE
```

**CI-10.** The strip:

```
<<<<<<< SEARCH
    </>
  );
}
=======
    </>
  );
  return flow ? <div data-testid="camera-strip" style={FLOW_STYLE}>{bars}</div> : bars;
}
>>>>>>> REPLACE
```

**CA-1.** `ui/src/CompactApp.tsx`, the import:

```
<<<<<<< SEARCH
import HearingStatus from './components/perception/HearingStatus';
=======
import CameraLiveIndicator from './components/perception/CameraLiveIndicator';
import HearingStatus from './components/perception/HearingStatus';
>>>>>>> REPLACE
```

**CA-2.** The mount:

```
<<<<<<< SEARCH
      {/* BF-1133 (#1990): the hearing block, as a strip above the chat. It has no condition here, so it shows before
=======
      {/* BF-1153 (#2034 F359): a live camera or screen, with REVOKE. A video call here starts the camera, and it stays on
          when he opens another thread, where no call view shows it. */}
      <CameraLiveIndicator placement="flow" />

      {/* BF-1133 (#1990): the hearing block, as a strip above the chat. It has no condition here, so it shows before
>>>>>>> REPLACE
```

## 4. Tests

Three new files. They mount the real component on the real stores. The first two double only the network and the browser's camera. The third also replaces the heavy parts of Compact, as `CompactApp.hearing.test.tsx` does, but not the camera hook or the two strips. Each file lists its routes, and a case fails when another request was made.

| Case | What it asserts | On the tree before this change |
|---|---|---|
| A-1 | an unusable answer after a description: the line comes first with its age, the old text stays, the counts, and no "last drop" | fails: no line |
| A-2 | without any description: the line, and the "Waiting" text | fails: no line |
| A-3 | the line stays after its entry left the list, and goes with a newer description | fails: no line |
| A-4 (4) | the summary: a forced frame that found the model busy; a forced frame, and then an ordinary capture of the same picture that found the model busy; the strategy that admits all; a drop after an unusable answer | fails: "described" |
| A-5 | the default place is 8 px from the bottom and its height is bounded; a drag starts at the measured top, and the chosen place has no bound | fails: `bottom` is empty |
| A-6 | an older list that was held and then arrives late does not replace a newer failure; its counts show that it arrived | fails: no line |
| A-7 | an older list that was held and then arrives late does not bring back a line that a newer description ended; its counts show that it arrived | fails: no line |
| A-8 | the default place stands 8 px above an indicator that is fixed below it, and not above one that is beside it; the bound follows what is fixed below it and above it | fails: `bottom` is empty |
| B-1 | the line for a bound member without ambient vision, between the select and the SOURCES buttons; none for a bound member with it, none for an unbound member | fails: no line |
| B-2 (2) | the roster fails; the roster has no value for the member: nothing before the answer, then "could not be read" | fails: no line |
| B-3 | REFRESH DEVICES reads again; the old line stays until the answer | fails: no line |
| B-4 | a second read while the first runs: the first says nothing | fails: no line |
| B-5 (4) | the select's text for a camera that is listed, not listed, and with a list without ids or without cameras; the bound id has one option | [listed] passes; the others show "(unbound)" |
| B-6 (2) | a real camera start: the frame carries both members, the line names the live camera, only under the member bound to another one, and goes with the stop; without a label | fails: no line |
| B-7 (guard) | the browser does not name the live device: no line | passes |
| C-1 | a camera that starts in Compact: the strip between the title bar and the hearing strip, in the flow, with REVOKE only | fails: no strip |
| C-2 | REVOKE stops the camera, and the strip goes | fails: no strip |
| C-3 | a live screen shows in the strip | fails: no strip |
| C-4 | the strip publishes no inset | fails: no strip |

27 runs. On the base 25 fail and 2 pass (B-5 [listed] and B-7).

**TA-1.** New file `ui/src/components/perception/__tests__/CameraPreviewPanel.unusable.bf1153.test.tsx`:

```tsx
/** BF-1153 (#2034 F403): the camera preview says that the model gave no usable description, and counts only what the
 * vessel's list says. The component and the store are real; `fetch` answers one route, and any other request fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import CameraPreviewPanel from '../CameraPreviewPanel';
import { publishInset } from '../../ui/indicatorInset';
import { useCameraStore } from '../../../store/useCameraStore';

interface Entry { timestamp: number; reason: string; sha: string; novelty_score: number }
interface Recent { observations: unknown[]; recent_decisions: Entry[] }

const RECENT = 'GET /api/perception/recent?limit=16';
/** The time at which each case starts, in seconds. */
const NOW = 1_900_000_000;

let answer: Recent = { observations: [], recent_decisions: [] };
/** A read whose answer waits until `settle` is called. */
interface HeldRead {
  state: 'planned' | 'held' | 'answered';
  reply: Promise<Recent>;
  settle: (reply: Recent) => void;
}
/** The next read takes this one, when there is one. */
let nextHeld: HeldRead | null = null;
/** Every such read of the case. The teardown settles them all. */
let heldReads: HeldRead[] = [];
let unexpected: string[] = [];

const entry = (reason: string, sha: string, age: number, novelty_score = 0): Entry => (
  { timestamp: NOW - age, reason, sha, novelty_score }
);
const described = (description: string, age: number): unknown => ({
  agent_id: 'ezri-1', timestamp: NOW - age, attachment_ref: 'aaaa1111ffff', description, novelty_score: 0.3,
  subject_identity: 'unknown', session_id: 'cam-1',
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === RECENT) {
    const read = nextHeld;
    nextHeld = null;
    if (read === null) return new Response(JSON.stringify(answer), { status: 200 });
    read.state = 'held';
    const reply = await read.reply;
    read.state = 'answered';
    return new Response(JSON.stringify(reply), { status: 200 });
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

async function pass(ms: number): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function mount(first: Recent): Promise<void> {
  answer = first;
  render(<CameraPreviewPanel />);
  await pass(0);
}

/** The panel reads every two seconds. */
async function nextRead(next: Recent): Promise<void> {
  answer = next;
  await pass(2000);
}

/** The next read gets its answer only when the case, or the teardown, settles it. */
function holdNextRead(): HeldRead {
  let settle: (reply: Recent) => void = () => {};
  const reply = new Promise<Recent>((resolve) => { settle = resolve; });
  const read: HeldRead = { state: 'planned', reply, settle };
  nextHeld = read;
  heldReads.push(read);
  return read;
}

const line = (): string | null => screen.queryByTestId('camera-preview-unusable')?.textContent ?? null;
const area = (): HTMLElement => screen.getByTestId('camera-preview-description');
const summary = (): Array<string | null> => (
  Array.from(screen.getByTestId('camera-preview-supervisor').children).map((part) => part.textContent)
);

const FAILED: Recent = {
  observations: [described('A person in a blue shirt.', 58)],
  recent_decisions: [
    entry('unusable_description', 'bbbb2222', 12, 0.42), entry('novel', 'bbbb2222', 14, 0.42), entry('first_frame', 'aaaa1111', 60, 1),
  ],
};

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW * 1000);
  nextHeld = null;
  heldReads = [];
  unexpected = [];
  useCameraStore.setState({ ...useCameraStore.getInitialState(), active: true, previewEnabled: true, previewPosition: null }, true);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held read stays open. The panel is gone, so the answer changes nothing.
  for (const read of heldReads) read.settle({ observations: [], recent_decisions: [] });
  await pass(0);
  publishInset('camera', null);
  publishInset('band', null);
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
  expect(heldReads.map((read) => read.state)).not.toContain('held');
});

describe('BF-1153: the camera preview and an answer that is no description', () => {
  it('A-1 the line stands above the last real text, and the frame is no drop', async () => {
    await mount(FAILED);

    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    expect(area().firstElementChild).toBe(screen.getByTestId('camera-preview-unusable'));
    expect(area()).toHaveTextContent('LAST DESCRIBED · 58s ago');
    expect(area()).toHaveTextContent('A person in a blue shirt.');
    expect(summary()).toEqual(['supervisor: 2 admitted · 1 unusable · 0 dropped', 'no drops yet']);
  });

  it('A-2 without any description the line is there too', async () => {
    await mount({ ...FAILED, observations: [] });

    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    expect(area()).toHaveTextContent('Waiting for first description');
  });

  it('A-3 the line outlives its entry in the list and goes with a newer description', async () => {
    await mount(FAILED);

    await nextRead({ ...FAILED, recent_decisions: [entry('throttled', 'cccc3333', 0)] });
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 14s ago');
    expect(summary()).toEqual(['supervisor: 0 admitted · 1 dropped', 'last drop: throttled 0.00']);

    await nextRead({ observations: [described('A mug.', -3)], recent_decisions: [entry('novel', 'dddd4444', -2, 0.5)] });
    expect(line()).toBeNull();
    expect(area()).toHaveTextContent('A mug.');
  });

  it.each([
    {
      name: 'forced, found busy', list: [entry('busy', 'cccc3333', 1, 1), entry('forced', 'cccc3333', 1, 1), entry('novel', 'aaaa1111', 9, 0.5)],
      left: 'supervisor: 1 admitted · 1 dropped', right: 'last drop: busy 1.00',
    },
    {
      name: 'the same picture again, not forced', list: [entry('busy', 'cccc3333', 1), entry('forced', 'cccc3333', 2, 1)],
      left: 'supervisor: 1 admitted · 1 dropped', right: 'last drop: busy 0.00',
    },
    {
      name: 'admit all', list: [entry('always_strategy', 'aaaa1111', 1, 1)],
      left: 'supervisor: 1 admitted · 0 dropped', right: 'no drops yet',
    },
    {
      name: 'a drop after an unusable answer',
      list: [entry('low_novelty', 'cccc3333', 1, 0.04), entry('unusable_description', 'bbbb2222', 5, 0.42), entry('novel', 'bbbb2222', 7, 0.42)],
      left: 'supervisor: 1 admitted · 1 unusable · 1 dropped', right: 'last drop: low_novelty 0.04',
    },
  ])('A-4 [$name] the summary', async ({ list, left, right }) => {
    await mount({ observations: [], recent_decisions: list });
    expect(summary()).toEqual([left, right]);
  });

  it('A-5 the default place is the lower edge, and a drag starts where the panel stands', async () => {
    await mount({ observations: [], recent_decisions: [] });
    const panel = screen.getByTestId('camera-preview-panel');
    expect([panel.style.bottom, panel.style.left, panel.style.top]).toEqual(['8px', '8px', '']);
    expect(panel.style.maxHeight).toBe('calc(100% - 16px)');

    vi.spyOn(panel, 'getBoundingClientRect').mockReturnValue({ top: 300, left: 8, width: 300, height: 460 } as DOMRect);
    fireEvent.pointerDown(screen.getByTestId('camera-preview-header'), { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(window, { clientX: 10, clientY: -20 });
    fireEvent.pointerUp(window, { clientX: 10, clientY: -20 });

    expect(useCameraStore.getState().previewPosition).toEqual({ x: 18, y: 280 });
    expect([panel.style.bottom, panel.style.left, panel.style.top]).toEqual(['', '18px', '280px']);
    expect(panel.style.maxHeight).toBe('');
  });

  it('A-6 an older list that arrives late does not replace a newer failure', async () => {
    await mount({ observations: [], recent_decisions: [] });
    const older = holdNextRead();
    await pass(2000);
    expect(older.state).toBe('held');
    await nextRead({ ...FAILED, recent_decisions: [entry('unusable_description', 'dddd4444', -3, 0.5)] });
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 1s ago');
    expect(summary()[0]).toBe('supervisor: 0 admitted · 1 unusable · 0 dropped');

    older.settle(FAILED);
    await pass(0);
    expect(older.state).toBe('answered');
    expect(summary()[0], 'the older list arrived').toBe('supervisor: 2 admitted · 1 unusable · 0 dropped');
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 1s ago');
  });

  it('A-7 an older list that arrives late does not bring back a line that a newer description ended', async () => {
    await mount(FAILED);
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    const older = holdNextRead();
    await pass(2000);
    expect(older.state).toBe('held');
    await nextRead({ observations: [described('A mug.', -3)], recent_decisions: [entry('novel', 'dddd4444', -2, 0.5)] });
    expect(line()).toBeNull();
    expect(summary()[0]).toBe('supervisor: 1 admitted · 0 dropped');

    older.settle(FAILED);
    await pass(0);
    expect(older.state).toBe('answered');
    expect(summary()[0], 'the older list arrived').toBe('supervisor: 2 admitted · 1 unusable · 0 dropped');
    expect(line()).toBeNull();
    expect(area()).toHaveTextContent('A mug.');
  });

  it('A-8 the default place stands above an indicator that is fixed below it, and ends below what is fixed above it', async () => {
    await mount({ observations: [], recent_decisions: [] });
    const panel = screen.getByTestId('camera-preview-panel');
    const indicatorAt = (left: number): void => {
      act(() => {
        publishInset('camera', {
          edge: 'bottom', rect: { top: window.innerHeight - 34, bottom: window.innerHeight - 8, left, right: left + 240 },
        });
      });
    };

    indicatorAt(8);
    expect(panel.style.bottom).toBe('42px');
    expect(panel.style.maxHeight).toBe('calc(100% - 50px)');
    indicatorAt(700);
    expect(panel.style.bottom).toBe('8px');
    expect(panel.style.maxHeight).toBe('calc(100% - 16px)');

    act(() => { publishInset('band', { edge: 'top', rect: { top: 12, bottom: 40, left: 12, right: 700 } }); });
    expect(panel.style.bottom).toBe('8px');
    expect(panel.style.maxHeight).toBe('calc(100% - 56px)');
  });
});
```

**TB-1.** New file `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.bindingNotes.bf1153.test.tsx`:

```tsx
/** BF-1153 (#2034 F404): the source-bindings table says what the page knows about a member's camera. The panel, the stores and
 * the camera hook are real. `fetch` answers the routes below, and a request for anything else fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import PerceptionLivePanel from '../PerceptionLivePanel';
import { _testReset, startCameraStream, stopCameraStream } from '../../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';

type Reply = () => Response | Promise<Response>;

const CAMERAS = 'GET /api/perception/cameras';
const SOURCES = 'GET /api/perception/sources';
const ROSTER = 'GET /api/crew/roster';
const FRAME = 'POST /api/perception/camera/frame';

const OFF = 'Ambient vision is off: frames are not delivered to this member as they come.';
const UNREAD = 'Whether ambient vision is on could not be read.';

const camera = (deviceId: string, label: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label, toJSON: () => ({}) }
);
const FRONT = camera('front-cam-0001', 'Front Cam');
const SIDE = camera('side-cam-0002', 'Side Cam');

let bindings: Record<string, string> = {};
let devices: MediaDeviceInfo[] = [];
let roster: Reply[] = [];
let frames: FormData[] = [];
let unexpected: string[] = [];

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const crew = (vision: Record<string, boolean | undefined>): Response => json({
  crew: Object.entries(vision).map(([agent_id, vision_capable]) => ({ agent_id, callsign: agent_id, post: null, vision_capable })),
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === CAMERAS) return json({ bindings });
  if (key === SOURCES) return json({ bindings: {} });
  if (key === FRAME) {
    frames.push(init?.body as FormData);
    return json({ ok: true });
  }
  if (key === ROSTER) {
    const reply = roster.shift();
    if (reply) return reply();
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

function hold(): { reply: Reply; settle: (response: Response) => void } {
  let settle: (response: Response) => void = () => {};
  const held = new Promise<Response>((resolve) => { settle = resolve; });
  return { reply: () => held, settle: (response) => settle(response) };
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  fireEvent.click(screen.getByTestId('perception-camera-bindings-toggle'));
  await pass();
}

async function refreshDevices(): Promise<void> {
  fireEvent.click(screen.getByTestId('perception-camera-bindings-refresh'));
  await pass();
}

const notes = (id: string): Array<string | null> => (
  screen.queryAllByTestId(`perception-binding-note-${id}`).map((note) => note.textContent)
);
const select = (id: string): HTMLSelectElement => screen.getByTestId<HTMLSelectElement>(`perception-camera-binding-select-${id}`);
const chosen = (id: string): string | null | undefined => select(id).selectedOptions[0]?.textContent;

/** A camera that the browser opens at once, with a video and a canvas that deliver a frame. */
function installCamera(label: string, settings: MediaTrackSettings): void {
  const track = { label, stop: () => {}, getSettings: () => settings };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.assign(navigator.mediaDevices, { getUserMedia: async () => stream });
  const real = document.createElement.bind(document);
  vi.spyOn(document, 'createElement').mockImplementation(((tag: string, options?: ElementCreationOptions) => {
    if (tag === 'video') return { videoWidth: 640, videoHeight: 480, play: async () => undefined } as unknown as HTMLVideoElement;
    if (tag === 'canvas') {
      return {
        getContext: () => ({ drawImage: () => undefined }),
        toBlob: (done: BlobCallback) => done(new Blob(['frame'], { type: 'image/jpeg' })),
      } as unknown as HTMLCanvasElement;
    }
    return real(tag, options);
  }) as typeof document.createElement);
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
}

beforeEach(() => {
  vi.useFakeTimers();
  bindings = { 'yeo-1': SIDE.deviceId };
  devices = [FRONT, SIDE];
  roster = [];
  frames = [];
  unexpected = [];
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { enumerateDevices: async () => devices } });
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(() => {
  cleanup();
  _testReset();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useSourceBindingsStore.setState(useSourceBindingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

describe('BF-1153: what the bindings table says about a bound member', () => {
  it('B-1 ambient vision is off', async () => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': SIDE.deviceId, 'reed-1': '' };
    roster = [() => crew({ 'yeo-1': false, 'ezri-1': true, 'reed-1': false })];
    await openTable();

    expect([notes('yeo-1'), notes('ezri-1'), notes('reed-1')]).toEqual([[OFF], [], []]);
    const place = screen.getByTestId('perception-binding-note-yeo-1');
    expect(place.previousElementSibling).toContainElement(select('yeo-1'));
    expect(place.nextElementSibling).toBe(screen.getByTestId('perception-source-bindings-row-yeo-1'));
  });

  it.each([
    { name: 'the read fails', response: () => json({ detail: 'x' }, 500) },
    { name: 'no value for the member', response: () => crew({ 'yeo-1': undefined }) },
  ])('B-2 [$name] nothing before the answer, then that it could not be read', async ({ response }) => {
    const held = hold();
    roster = [held.reply];
    await openTable();
    expect(notes('yeo-1')).toEqual([]);

    held.settle(response());
    await pass();
    expect(notes('yeo-1')).toEqual([UNREAD]);
  });

  it('B-3 REFRESH DEVICES reads it again, and the old line stays until the answer', async () => {
    const held = hold();
    roster = [() => crew({ 'yeo-1': false }), held.reply];
    await openTable();
    expect(notes('yeo-1')).toEqual([OFF]);

    await refreshDevices();
    expect(notes('yeo-1')).toEqual([OFF]);
    held.settle(crew({ 'yeo-1': true }));
    await pass();
    expect(notes('yeo-1')).toEqual([]);
    expect(roster).toEqual([]);
  });

  it('B-4 a read that a newer one ended says nothing', async () => {
    const first = hold();
    const second = hold();
    roster = [first.reply, second.reply];
    await openTable();
    await refreshDevices();
    expect(notes('yeo-1')).toEqual([]);

    second.settle(crew({ 'yeo-1': false }));
    await pass();
    expect(notes('yeo-1')).toEqual([OFF]);
  });

  it.each([
    { name: 'listed', list: [FRONT, SIDE], text: 'Side Cam', options: 3 },
    { name: 'not listed', list: [FRONT], text: "camera side-cam (not in this browser's list)", options: 2 },
    { name: 'a list without ids', list: [camera('', '')], text: 'camera side-cam', options: 2 },
    { name: 'no camera', list: [], text: 'camera side-cam', options: 1 },
  ])('B-5 [$name] the select names the bound camera', async ({ list, text, options }) => {
    bindings = { 'yeo-1': SIDE.deviceId, 'reed-1': '' };
    devices = list;
    roster = [() => crew({ 'yeo-1': true, 'reed-1': true })];
    await openTable();

    expect(chosen('yeo-1')).toBe(text);
    expect(chosen('reed-1')).toBe('(unbound)');
    expect(select('reed-1').options).toHaveLength(options);
    expect(Array.from(select('yeo-1').options).filter((option) => option.value === SIDE.deviceId)).toHaveLength(1);
  });

  it.each([
    { name: 'with a name', label: 'Front Cam', text: 'Another camera is live (Front Cam). The binding applies to its frames too.' },
    { name: 'without a name', label: '', text: 'Another camera is live. The binding applies to its frames too.' },
  ])('B-6 [$name] another camera is live, and its frames carry the binding', async ({ label, text }) => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': FRONT.deviceId, 'reed-1': '' };
    roster = [() => crew({ 'yeo-1': true, 'ezri-1': true, 'reed-1': true })];
    installCamera(label, { deviceId: FRONT.deviceId });
    await openTable();
    expect(notes('yeo-1')).toEqual([]);

    await act(async () => { await startCameraStream(); });
    await pass(1000);
    expect(frames.map((form) => form.get('agent_ids'))).toEqual(['yeo-1,ezri-1']);
    expect([notes('yeo-1'), notes('ezri-1'), notes('reed-1')]).toEqual([[text], [], []]);

    await act(async () => { await stopCameraStream(); });
    expect(notes('yeo-1')).toEqual([]);
  });

  it('B-7 a live camera whose device the browser does not name is not compared', async () => {
    roster = [() => crew({ 'yeo-1': true })];
    installCamera('Front Cam', {});
    await openTable();

    await act(async () => { await startCameraStream(); });
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect(notes('yeo-1')).toEqual([]);
  });
});
```

On the base B-7 plans a roster answer that nobody asks for; that is no failure. In B-5 [a list without ids] the browser's own entry has no text and no id, as before (section 9).

**TC-1.** New file `ui/src/__tests__/CompactApp.camera.bf1153.test.tsx`:

```tsx
/** BF-1153 (#2034 F359): Compact shows a live camera or screen as a strip, with REVOKE. The two strips, the camera hook and the
 * stores they read are real; the chat, the thread list and the audio modules are replaced, as in CompactApp.hearing.test.tsx.
 * `installRoutes` lists the routes, and `uninstallRoutes` fails a case that asked for another. */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from './helpers/ad1378Routes';
import { getInsets } from '../components/ui/indicatorInset';
import { _testReset, startCameraStream } from '../hooks/useCameraStream';
import { useCameraStore } from '../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../store/useHearingStore';
import { useScreenStore } from '../store/useScreenStore';
import { useStore } from '../store/useStore';

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(), getServerVoiceCatalogue: vi.fn(async () => null), setSpeechPlaybackHold: vi.fn(),
  speakResponse: vi.fn(), stripMarkdownForSpeech: (text: string) => text, onSpeechEvent: () => () => {},
}));
vi.mock('../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false, startListening: vi.fn() }));
vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../audio/voiceActivity', () => ({
  startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn(), subscribePcm: vi.fn(() => () => {}),
}));
vi.mock('../store/useSettingsStore', () => {
  const state = () => ({ snapshot: null, loadSnapshot: async () => {} });
  return { useSettingsStore: Object.assign((select: (s: ReturnType<typeof state>) => unknown) => select(state()), { getState: state }) };
});
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => null }));
vi.mock('../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));
vi.mock('../components/sidebar/ThreadSidebar', () => ({ ThreadSidebar: () => null, loadSidebarCollapsed: () => false }));
vi.mock('../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));

import CompactApp from '../CompactApp';

const stopTrack = vi.fn();
let routes: InstalledRoutes | undefined;

function reset(): void {
  resetHearingStoreForTests();
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0, agents: new Map() });
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function mount(): Promise<void> {
  render(<CompactApp />);
  await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
}

async function startCamera(): Promise<void> {
  await act(async () => { await startCameraStream(); });
  expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
}

const strip = (): HTMLElement => screen.getByTestId('camera-strip');

beforeEach(() => {
  reset();
  stopTrack.mockClear();
  const stream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => stream } });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  routes = installRoutes({ 'GET /api/hearing/state': { body: fixtures.hearingState } });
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

describe('BF-1153: Compact shows a live camera', () => {
  it('C-1 a strip between the title bar and the hearing strip, with REVOKE only', async () => {
    await mount();
    expect(screen.queryByTestId('camera-strip')).toBeNull();
    await startCamera();

    const bar = within(strip()).getByRole('status', { name: 'camera live' });
    expect(bar).toHaveTextContent('CAMERA LIVE');
    expect(within(strip()).getAllByRole('button').map((button) => button.textContent)).toEqual(['REVOKE']);
    expect([bar.style.position, bar.style.top, bar.style.right, bar.style.zIndex]).toEqual(['', '', '', '']);
    expect(bar).not.toHaveAttribute('data-corner');
    expect(strip().previousElementSibling).toContainElement(screen.getByRole('button', { name: 'FULL HXI' }));
    expect(strip().nextElementSibling).toBe(screen.getByRole('region', { name: 'Hearing' }));
  });

  it('C-2 REVOKE stops the camera', async () => {
    await mount();
    await startCamera();

    await act(async () => { fireEvent.click(within(strip()).getByRole('button', { name: 'REVOKE' })); });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('camera-strip')).toBeNull();
  });

  it('C-3 a live screen is in the strip', async () => {
    await mount();
    act(() => { useScreenStore.setState({ active: true }); });

    const bar = within(strip()).getByRole('status', { name: 'screen live' });
    expect(bar).toHaveTextContent('SCREEN LIVE');
    expect([bar.style.position, bar.style.top, bar.style.zIndex]).toEqual(['', '', '']);
  });

  it('C-4 the strip publishes no inset', async () => {
    await mount();
    await startCamera();

    expect(strip()).toBeInTheDocument();
    expect(getInsets().camera).toBeUndefined();
  });
});
```

The routes of TC-1 are by reading. If the scratch run of section 7 names another background GET, the orchestrator adds it with a body that the page accepts and notes it in the Build notes. That is the one change to a test that needs no Architect.

## 5. Enumeration

Searches over `ui/src` and `ui/e2e`:

| Changed | Consumers |
|---|---|
| `CameraLiveIndicator` | mounted at `App.tsx:152` with no prop, so in the corner as before; new at CA. Its six test files and `layoutCrossing.ad1308s3c` render it without a prop |
| `CameraPreviewPanel` | mounted at `App.tsx:155` only. `CameraPreviewPanel.test.tsx` reads no summary text and no default place |
| the words "described", "last drop" and "no drops yet" of the preview | no test and no e2e spec reads them |
| `PerceptionLivePanel` | `SettingsMain.tsx:305`, and six test files (search `<PerceptionLivePanel` over `ui/src`): the five of Run B3 and `CameraLiveIndicator.perAgent.test.tsx:121`. Three of them press the table's toggle (search `perception-camera-bindings-toggle`): `cameraBindings`, `sourceBindings` and `SettingsFields` |
| `FLOW_STYLE` | HS only; now also CI |
| `useInsets`, `edgeRects`, `clearanceAboveAll`, `clearanceBelowAll` and `INSET_PRODUCERS` of `ui/src/components/ui/indicatorInset.ts` | not changed; CP is a new reader and publishes nothing. No test replaces that module |
| `getCameraStream` | not changed; PL is a new caller. No test that replaces the hook opens the table: `App.unload.bf1126` replaces it, and there the camera is not live |
| `isRosterPayload`, `ROSTER_URL` of `crewReads.ts`, `readResource` | not changed; BN is a new caller |

- **Files that mount Compact:** `CompactApp.hearing`, `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `liveToolProgress.shells`, `shellJourney.ad1308s3b` and `conversationShell.roomLinks.ad1308s3d`. In each the camera is off, so the strip draws nothing. Where they replace the camera hook, they export `stopCameraStream`, the one name that CI takes from it. Where they replace the settings store, its state holds `snapshot`.
- **e2e.** No spec names `/api/perception/recent`, `/api/perception/cameras`, `/api/perception/sources`, the bindings table or the preview panel. `ad1308s3c-layout.spec.ts` measures the indicator in its corner, which stays. Four specs load `#compact`: `ad1308s3b-shells`, `consulted-evidence`, `conversation-viewport` and `live-tool-progress`; a fifth, `ad1308s3d-rooms`, does so for a room link. None starts a camera, and the strip makes no request.
- **`?raw` guards.** `convertedAreas.guard` lists its sources by name; CP, PL, CI, HS and CA are not among them. `singleEntry.guard.ad1308` reads every production source and looks for navigation initialisers; the new files have none.
- **The batch in flight** touches none of these files.
- **Reads and the crew-scope token.** The new read (`GET /api/crew/roster`) asks for no scope (`src/probos/routers/crew.py:39`), so it needs no token. The reads of `/api/perception/*` do ask for one (RP:280, 663, 742) and send none, as before; that decision is not part of this change.

## 6. Mutation table

37 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CP | `'baseline_refresh', 'always_strategy'` | `'baseline_refresh'` | A-4 [admit all] |
| 2 | CP | `if (d.reason === UNUSABLE) {` | `if (false) {` | A-1 |
| 3 | CP | ` && after.novelty_score === 1` | (none) | A-4 [the same picture again, not forced] |
| 4 | CP | `after?.reason === 'busy'` | `after?.reason === 'throttled'` | A-4 [forced, found busy] |
| 5 | CP | `if (failed) setUnusable((held) => _newer(held, failed));` | `setUnusable(failed ?? null);` | A-3 |
| 6 | CP | `latest === null \|\| unusable.timestamp > latest.timestamp` | `true` | A-3 |
| 7 | CP | the same as row 6 | `latest === null` | A-1 |
| 8 | CP | `now - note.timestamp` | `0` | A-1, A-2 |
| 9 | CP | `summary.unusable > 0` | `summary.unusable >= 0` | A-4 [admit all] |
| 10 | CP | `previewPosition === null ? { bottom: 8 + lift, left: 8 }` | `false ? { bottom: 8 + lift, left: 8 }` | A-5 |
| 11 | CP | `rect.height > 0` | `rect.height < 0` | A-5 |
| 12 | BN | `if (devices.some((d) => d.deviceId === deviceId)) return null;` | (none) | B-5 [listed] |
| 13 | BN | `devices.some((d) => d.deviceId !== '')` | `devices.length > 0` | B-5 [a list without ids] |
| 14 | BN | `if (vision !== undefined) {` | `if (true) {` | B-2, B-4 |
| 15 | BN | `if (on === undefined)` | `if (vision === null)` | B-2 [no value for the member] |
| 16 | BN | `else if (!on)` | `else if (on)` | B-1 |
| 17 | BN | `live.deviceId !== deviceId` | `true` | B-6 |
| 18 | BN | `live.label === ''` | `false` | B-6 [without a name] |
| 19 | BN | `return track && deviceId ? { deviceId, label: track.label } : null;` | `return track ? { deviceId: deviceId ?? '', label: track.label } : null;` | B-7 |
| 20 | BN | `if (typeof vision_capable === 'boolean') seen[agent_id] = vision_capable;` | `seen[agent_id] = vision_capable === true;` | B-2 [no value for the member] |
| 21 | PL | `if (!controller.signal.aborted) setVision(answer);` | `setVision(answer);` | B-4 |
| 22 | PL | ` setVisionReads((n) => n + 1);` | (none) | B-3, B-4 |
| 23 | PL | `bound ? missingCameraOption(` | `true ? missingCameraOption(` | B-5 [listed] |
| 24 | PL | `bound ? bindingNotes(` | `true ? bindingNotes(` | B-1 |
| 25 | CI | `flow ? [] : ` | (none) | C-4 |
| 26 | CI | `!flow && ` | (none) | C-1 |
| 27 | CI | `flow ? { flexWrap: 'wrap' }` | `false ? { flexWrap: 'wrap' }` | C-1, C-3 |
| 28 | CI | `return flow ?` | `return false ?` | C-1, C-3 |
| 29 | CI | `flow ? undefined : corner` | `corner` | C-1 |
| 30 | CA | `<CameraLiveIndicator placement="flow" />` | `<CameraLiveIndicator />` | C-1 |
| 31 | CP | `setUnusable((held) => _newer(held, failed))` | `setUnusable(failed)` | A-6 |
| 32 | CP | `setLatest((held) => _newer(held, obs))` | `setLatest(obs)` | A-7 |
| 33 | CP | `8 + lift` | `8` | A-8 |
| 34 | CP | `{ left: 8, right: 8 + PANEL_WIDTH }` | `{ left: 8, right: 100_000 }` | A-8 |
| 35 | CP | `${16 + lift + drop}` | `${16 + drop}` | A-8 |
| 36 | CP | the same as row 35 | `${16 + lift}` | A-8 |
| 37 | CP | `maxHeight: previewPosition === null` | `maxHeight: true` | A-5 |

- In rows 6 and 7 the two characters `\|\|` stand for the operator "or"; the backslashes belong to this table.
- Row 12: with the line gone, the listed camera gets a second option while the select still shows "Side Cam". The last assertion of B-5, which counts the options with the bound id, kills it.
- That the camera is asked only while it is live (`cameraActive ? liveCamera(...)`, PL) has no row: after a stop the hook has no stream, so the result is the same.
- The colours and the wrap of the strip have no row. The page of section 12 looks at the layout.
- That the description area scrolls before the panel does (CP-6) has no row, because jsdom has no layout. The third run of P-1 looks at it.

The campaign runs once, on the reviewed tree. Its baseline is TA-1, TB-1 and TC-1, 27 runs. Record the base tree and the sha256 of CP, BN, PL, FS, HS, CI and CA.

## 7. Milestones

One Builder delegation, about 25 tool calls; stop and report at 60. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main` after the batch has merged, with `HEAD:ui` = `55125cd55687`. Run `git diff --stat c4fd2a73d origin/main --` over CP, PL, HS, CI, CA, UC, MS, CO, RP, `src/probos/routers/crew.py`, `src/probos/routers/agents.py`, `src/probos/perception/supervisor.py`, `ui/src/components/personnel/crewReads.ts`, `ui/src/utils/resourceState.ts`, `ui/src/components/ui/indicatorInset.ts` and the files of Run B. Empty: repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect. Not empty: the hunks go to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base.**
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B.

| Run | Files |
|---|---|
| A (3) | the three new files |
| B1 (7) | in `ui/src/components/perception/__tests__/`: `CameraPreviewPanel`, `CameraLiveIndicator`, `CameraLiveIndicator.bf1011`, `CameraLiveIndicator.inset.ad1308s3c`, `CameraLiveIndicator.modeBadge`, `CameraLiveIndicator.perAgent`, `CameraLiveIndicator.speech` |
| B2 (4) | in the same place: `HearingStatus`, `HearingStatus.placement.bf1133`, `HearingStatus.edges.ad1308s3c`, `HearingStatus.inset.ad1308s2b` |
| B3 (5) | `PerceptionLivePanel.cameraBindings` and `PerceptionLivePanel.modeSection` in `ui/src/components/settings/sections/__tests__/`; `SettingsFields.ad1312s3` and `PerceptionParentChild` in `ui/src/components/settings/__tests__/`; `ui/src/__tests__/PerceptionLivePanel.sourceBindings` |
| B4 (8) | in `ui/src/__tests__/`: `CompactApp.hearing`, `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `liveToolProgress.shells`, `shellJourney.ad1308s3b`, `layoutCrossing.ad1308s3c`, `App.unload.bf1126`; and `ui/src/navigation/__tests__/conversationShell.roomLinks.ad1308s3d` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** I read only the lines that begin an `it` in each file. A table case counts once there, so these are lower bounds:

| Run | `it` lines on the base | After M2 |
|---|---|---|
| A | new files | 27 (11, 12, 4) |
| B1 | 8, 7, 3, 5, 3, 3, 1 | as measured on the base |
| B2 | 64, 2, 4, 4 | as measured on the base |
| B3 | 4, 3, 10, 6, 4 | as measured on the base |
| B4 | 8, 12, 3, 9, 2, 4, not read, 8 | as measured on the base |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. The new files are expected to read 0. Each file of B1, B2 and B4 must equal its measured base count. In B3, `cameraBindings`, `sourceBindings` and `SettingsFields` open the table without waiting for its reads, and there is one more read now: each may read at most one line more for each time a case opens the table. Record the counts; a larger rise goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1, TB-1, TC-1 on the base; Run A | 27 run, 25 fail, 2 pass: B-5 [listed] and B-7 |
| M2 | all other blocks; Runs A and B1 to B4 | A 27, B1 to B4 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page's rows on the candidate | exit 0; section 12's counts; 37 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel: its decisions, its routes, its modes and whom a frame reaches.
- The camera and screen streams, the rate of frames, and the ids that go with a frame (UC, MS).
- The indicator in the full HXI: its corner, its buttons, its badges with `CAMS:N`, its inset.
- The hearing block, in both shells.
- The preview's reads, its place when he has moved it, and FORCE DESCRIBE.
- The bindings themselves, and what the source buttons do.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F403, F404 and F359 on #2034.

**New rows for #2034:**

- **A camera binding does nothing until SOURCE BINDINGS was opened** (P2, ordinary reach). The page loads the bindings only when that table is expanded or refreshed (PL:67-72, 375), and the vessel itself only stores them (RP:684, 713). After a reload the frames carry no ids, so every member with ambient vision is a candidate for them, also those that he had left out; only the source filter still takes a member off (CO:878-889). A failed read has the same effect: it empties the bindings (MS:38, 55), and the table then says "No crew agents configured for camera binding." The repair loads them when the camera starts and decides what is sent while they are unread. Recommended as the next contract.
- **The bound camera is never opened** (P3, ordinary reach). No start of the camera names a device (section 1), so the choice in the select changes only whose ids are sent. Part B says so beside the binding; whether the choice should open that camera is open.
- **The MODE badge and the per-member modes never load** (P3, ordinary reach). Nothing calls `refresh` of `usePerceptionModeStore`, so the badge, the per-member badges and table and the transitions stay empty; only a press on a mode button shows a mode.
- **The mobile shell shows no live camera** (P3, ordinary reach). It mounts the same chat (`ui/src/MobileShell.tsx:261`), where a video call starts the camera, and mounts neither the indicator nor the hearing block.
- **Before the browser allows the camera, the select has blank entries** (P4, ordinary reach). Such a list has no names and no ids, and choosing a blank entry clears the binding (PL:443-448).

**For the main lane (a vessel change, P3):** `recent_decisions` does not say that a frame was described or whom it reached. Wanted: when a description was delivered, one more entry with the frame's `sha`, `reason: "described"` and `delivered_to`, the list of agent ids after both filters (CO:887-892); an empty list means nobody. With it the preview can count descriptions, and the HXI can say that a camera reaches nobody. The preview must be changed in the same step, because it counts an unknown reason as a drop.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The preview's line stands exactly while the newest unusable answer that the page has seen is newer than the newest description that it has seen, in whatever order the answers arrive.
2. For every list that the vessel can send (CO:776-821, `supervisor.py`), each entry counts once, as admitted, unusable or dropped, except a `forced` entry whose own `busy` entry follows, which is not counted beside it.
3. Every text of section 2 claims only what its source says, and each restatement keeps the qualification.
4. The read of ambient vision ends with a new read, with the table's close and with the panel; it never rejects, and an ended read changes nothing.
5. The bindings store and the ids that go with a frame are the same as before for every sequence of presses. The new read does not touch them.
6. The option for an unlisted camera has the bound id as its value, so the select shows the binding, and leaving it alone sends nothing.
7. In the full HXI the indicator's position, buttons and inset are those of the base.
8. In Compact the strip is there whenever a camera or a screen is live, also before a crew member is online, and it covers nothing.
9. The comments, section 2's Limits and the texts of sections 11 and 12 say what the code does.

## 11. Tracking

- **Number:** BF-1153, claimed on #2173 (`8166464228`). The Architect found no other use in the commit subjects of all refs, `prompts/`, `src/`, `docs/` and `ui/` on 2026-12-28. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1153 -- the HXI says what it knows about a camera (<date>, #2034 F403, F404, F359)
- **The preview.** The vessel's list says which frames were admitted, which were dropped and which got no usable description. It does not say that a description came, so the preview counts "admitted" and no longer "described". An unusable answer is no drop. A line gives the age of the newest such answer that the page has seen, until a newer description arrives; the last real text stays.
- **The bindings table.** Under a member who has a camera it says that ambient vision is off (from the vessel's roster) or could not be read, and that another camera is live (from the browser). A camera that the browser does not list keeps its place in the select. The page does not know whom a frame reached and does not claim it.
- **Compact.** The camera indicator has the placement `flow`, as the hearing block has: a strip in the column while a camera or a screen is live, with REVOKE. It publishes no inset, because it covers nothing.
- **Rejected.** The bindings' lines in the camera indicator: the bindings are not loaded there, and loading them would change who gets frames.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1153 (<date>), #2034 -- the HXI says what it knows about a camera.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Remaining: the five new rows of section 9 and the row for the main lane.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the camera's preview, its bindings and Compact say what the page knows`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1153: the HXI says what it knows about a camera (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1153 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the vision model gives no usable description, the camera preview says so, with the age of the newest such answer that the page has seen, until a newer description arrives. The last real description stays. The summary counts admitted, unusable and dropped entries of the vessel's list; it no longer says "described".
  - In Settings, the table SOURCE BINDINGS says under a member who has a camera when ambient vision is off or could not be read, and when another camera is live. A bound camera that this browser does not list is named instead of shown as "(unbound)".
  - Compact shows a live camera or screen in a strip above the chat, with REVOKE.
  - The change does not alter which frames are sent or whom they reach.
- `npx tsc -b`, and the whole UI suite on the candidate. The base is 608 files, 7,498 passed, 1 skipped, on `ui` tree `55125cd55687`:

  | Parts that land | Files | Passed | Skipped |
  |---|---|---|---|
  | A, B and C | **611** | **7,525** | 1 |
  | A and B | 610 | 7,521 | 1 |
  | A and C | 610 | 7,513 | 1 |
  | B and C | 610 | 7,514 | 1 |

  If the merged main's `ui/` tree is not `55125cd55687`, measure the base again first.

**The page.** A lab file outside the repository, on the harness of the BF-1150 and BF-1151 probes: the app from the Vite dev server, a real mouse, every request listed, an unlisted one denied and reported. Chromium runs with `--use-fake-device-for-media-stream` and `--use-fake-ui-for-media-stream`, and the context gets the permission `camera` and no other.

**The camera in the lab.** The isolation helper of those probes refuses `getUserMedia`, empties `enumerateDevices` and refuses `play` (`ui/e2e/_helpers.ts:185-189, 216-218`), so no camera can start under it. The rows use a copy of that file in the lab tree. Three things change inside its one init script; there is no second script that undoes them, because Playwright does not define the order of two:

- `navigator.mediaDevices.getUserMedia` gives a request without `audio` to the browser's own function. It hands over a stream only when the label of its video track names the fake device (`/fake/i`), and stops any other. A request with `audio` is refused as before.
- `navigator.mediaDevices.enumerateDevices` stays the browser's own.
- `HTMLMediaElement.prototype.play` runs the browser's own function when the element's `srcObject` is a `MediaStream`, and is refused as before otherwise.

Everything else of the helper stays: the refusal of `getDisplayMedia`, of the old `navigator.getUserMedia` names, of `Worker`, `SharedWorker`, `AudioContext` and `RTCPeerConnection`, of speech and of the service worker, and its rules for requests and sockets.

- **GETs to answer, every row:** those of the BF-1150 probe with their bodies, and `/api/perception/recent?limit=16`, `/api/perception/cameras`, `/api/perception/sources` and `/api/crew/roster`. `/api/config` holds a `perception` section, so that Settings lists it. In P-1 and P-3 `/api/hearing/state` answers with the body of `ui/src/__tests__/fixtures/ad1378/hearing-state.json` (one member, hearing on), so that the hearing block is drawn.
- **GETs of Compact (P-3):** its thread list asks for both of these when it mounts (`ThreadSidebar.tsx:584-587`, `threadApi.ts:126`, `projectApi.ts:28`):
  - `GET /api/threads?include_archived=false&limit=100`, answered with `{"threads": [<Yeo's chat>]}`;
  - `GET /api/projects?include_archived=false&limit=100`, answered with `{"projects": []}`.

  The full App mounts no `ThreadSidebar` (search `<ThreadSidebar` over `ui/src`: Compact and the mobile shell only), so P-1 and P-2 are not expected to ask for them. The same two answers are listed there too. The open chat reads the other routes that the BF-1133 probe answers in Compact; P-3 takes that probe's list and bodies for them. The first run on the base names any request that is still missing.
- **P-3's crew and chat:** the isolation's agents are `[YEO, EZRI, KIRA]` of `_helpers.ts`. One saved thread has the participant `yeo`, and the row selects it through the store's `setActiveThread`, as the BF-1133 probe does.
- **POST to answer:** `/api/perception/camera/frame` with `{"ok": true}`.
- **The camera** starts through `startCameraStream` of `/src/hooks/useCameraStream.ts`, the module that the page itself runs.
- **"In view"** means that the element's box lies inside the window, and that `document.elementFromPoint` at its centre gives the element or a child of it.
- **Premises of every row, asserted before its verdict:** the browser's list has a camera with an id and a label that names the fake device; the live track's own settings name that id; the camera store is active; at least one `POST /api/perception/camera/frame` reached its stub; and the row's GETs were answered.
- **Premises of one row:**
  - P-1: `/api/perception/recent` was answered; the preview's video is not paused and its `videoWidth` is above 0; the indicator's `data-corner` is the corner of the run; the hearing block is drawn. In the third run, on the candidate, the description area's `scrollHeight` is above its `clientHeight`.
  - P-2: `/api/perception/cameras` and `/api/perception/sources` were answered, and on the candidate `/api/crew/roster` too; the bound id is not in the browser's list.
  - P-3: `/api/hearing/state`, the thread list and the projects were answered; the composer (`input[placeholder="Message..."]`) and the region "Hearing" each have a box of some size inside the window.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | 1280 x 800, the preview in its default place, a description of 400 characters and a newer unusable answer. Three runs: the indicator in its first corner `tr`; in `bl` (`probos.camera.indicator_corner` is set before the page loads); and in `bl` with a window of 1280 x 600 | in all three runs: the lower edge of FORCE DESCRIBE is below the window; no line | in all three runs: the header, the line and FORCE DESCRIBE are in view; the panel's box meets neither the indicator's, the hearing block's nor the ship navigation's. In the first two: a drag of 40 px up moves the panel by 40 px, within 1 px. In the third: a real wheel over the description area scrolls it to the end of the text |
| P-2 | 1280 x 800, Settings, Perception, open SOURCE BINDINGS with the camera live. One member is bound to an id that the browser does not list and has no ambient vision | the select shows "(unbound)"; no line | after scrolling to the row: the option for the unlisted camera is shown; the line about ambient vision and the line about the other camera are in view |
| P-3 | 480 x 800, `#compact`, Yeo's chat open and one member in the hearing strip, the camera started | nothing on the page says that it is live | the strip is in view; its box meets neither the title bar, the hearing strip nor the composer; FULL HXI is in view; a real press on REVOKE stops the camera, and the strip goes |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | P-1 on the base: FORCE DESCRIBE is in view | the premise of rule 5 goes back to the Architect |
| 3 | another row on the base differs from its column | stop. The premise goes back to the Architect |
| 4 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. In Settings, Perception, open SOURCE BINDINGS and give a camera to a member whose ambient vision is off: a line under the member says so.
2. Start a video call in Compact and open another thread: the strip CAMERA LIVE stays above the chat, and REVOKE stops the camera.
3. With the camera preview shown, the summary reads "admitted". Once the preview has read that the vision model gave no usable description, the line MODEL: NO USABLE DESCRIPTION stands above the last text until a newer description arrives.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 37 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page's rows end on "go on" in section 12's result table.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- BF-1133 gave the hearing block its `flow` placement for the same shell. Part C follows it and shares its style.
- BF-1028 (#1963) added the reason `unusable_description` and a Bridge alert for a run of such answers. The preview now shows the single answer.
- BF-1026 S2 (#1960) decides whom a bound frame reaches in a call; the texts of part B hold in a call too, because a call adds only members who are observers.
- `BridgeEnvironment.tsx:80-82` keeps a missing microphone in its select. Part B does the same for a camera, with words that name the browser's list.
- BF-1132 gave the roster's validator, which BN uses.

**External.** Not searched: the three rows are about ProbOS's own messages.

**Blind spots that the rows do not name**

- A forced frame that finds the model busy was counted twice as well, and a direct message during a video call forces frames.
- A longer description already pushed FORCE DESCRIBE out of the window in the default place; one more line would have made that ordinary.
- After a reload a binding goes with the frames only once its table was opened, and the bound camera is never opened. The first is the most important follow-up (section 9). A binding names candidates: ambient vision and the source filter still decide.
- Considered, deferred: whether the camera should stop when he leaves the call's thread. The strip makes it visible; stopping it changes the call.

## 15. Verified Against Codebase (2026-12-28, tree `c4fd2a73d`)

| Claim | Line |
|---|---|
| `self._recent_decisions.append((time.time(), "forced", sha[:8], 1.0))` | CO:776 |
| the admission entry, then `if not decision.allow` | CO:782-793 |
| `... "busy", sha[:8], novelty_score))` | CO:807 |
| the score of a `busy` entry is 1.0 for a forced frame and 0.0 for any other; there is no `await` between the two entries of a forced frame | CO:772-780, 801-808 |
| the indicator's first corner is `tr`, stored as `probos.camera.indicator_corner` | `ui/src/store/useCameraStore.ts:7, 21` |
| the indicators and the hearing block publish their rects, in a bottom corner under the edge `bottom` | CI:110; `ui/src/components/ui/indicatorInset.ts:53, 58, 103` |
| the ship's navigation is fixed 12 px from the top and the left, publishes its rect under the edge `top`, and has the z-index 25 while its list is closed | `ui/src/components/shell/ShipNav.tsx:57, 155-157`; `ui/src/components/ui/tokens.ts:30` |
| what is at the top is cleared only when at least 120 px are left | `ui/src/components/ui/indicatorInset.ts:11, 68-78, 94-101` |
| `... "unusable_description", sha[:8], novelty_score))` | CO:821 |
| the list is newest first, at most 32 | CO:305, 409-422 |
| `/recent` gives `observations` and `recent_decisions` with the same limit | RP:280-319 |
| who gets a frame | CO:871-892 |
| `call_members` are added to the binding, then checked against the observers | CO:873-877 |
| `/cameras` gives every crew member with a profile, `''` when unbound | RP:671-689 |
| `entry["vision_capable"]` in the roster, left out on an error | `src/probos/routers/crew.py:152-161` |
| an observer is registered for `vision_capable` | `src/probos/startup/finalize.py:7031-7032` |
| a grant or a revoke reaches the running consumer | `src/probos/routers/agents.py:1124, 1196` |
| the per-member modes are of the crew members whose `engagement_enabled` is not off, whatever their `vision_capable`, so they are not the observers | `finalize.py:7163-7197` |
| `if (_activeDeviceId === null \|\| deviceId === _activeDeviceId)` | UC:112 |
| the three starts of the camera, none with a device | PL:152; `ProfileChatTab.tsx:1566`; `MeetingView.tsx:318` |
| the call's camera is stopped by End, or when the call that is shown ends | `ProfileChatTab.tsx:1489-1494, 1580` |
| `readResource` rejects after an abort | `ui/src/utils/resourceState.ts:141-153` |
| `* { ... box-sizing: border-box; }` | `ui/index.html:16` |
| `strict`, tests included | `ui/tsconfig.json:14, 21` |

**The rows' premises.** F403 and F359 hold; the lines have moved (`ProfileChatTab.tsx:1542` is now `:1566`). F404 holds in its first half; its second half does not (section 1).

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| the bindings are loaded only by the Settings table | `useCameraMultiplexerStore`, `refreshBindings` over `ui/src` | PL:54, 69, 375; CI and UC only read; the rest are tests |
| no start of the camera names a device | `startCameraStream\(`, `deviceId` over `ui/src` | the three starts above; `deviceId` for a camera only in UC, MS and PL |
| the vessel does not act on a stored binding | `camera_device_id` over `src/probos` | `crew_profile.py` (the field), RP:684, 713, 725, 731 |
| nothing else writes to the list of decisions | `_recent_decisions` over `src/probos` | CO:305 (made), 416 (read), 776, 783, 807, 821 (the four entries) |
| nothing calls `refresh` of the mode store | `usePerceptionModeStore` over `ui/src` | `voiceActivity.ts:306` (another function), CI, PL (state and `setMode`), tests |
| Compact mounts no camera indicator | `<CameraLiveIndicator` over `ui/src` | `App.tsx:152` and tests |
| no test reads the preview's old words | `last drop`, `LAST DESCRIBED`, `no drops yet`, `recent_decisions` over `ui/src`, `ui/e2e` | CP only |
| the new names are free | `cameraBindingNotes`, `bindingNotes`, `readAmbientVision`, `liveCamera`, `missingCamera` over `ui/src`, `ui/e2e`, `src`, `prompts`, `docs` | 0 |
| the anchor of the DECISIONS block occurs once | `grep -c` for the heading | 1 |

Not run for this prompt: any test, build, type check, block checker or page. The counts of Run B, the background GETs, the red and green tables, the layout figures and the mutation killers are by reading.
