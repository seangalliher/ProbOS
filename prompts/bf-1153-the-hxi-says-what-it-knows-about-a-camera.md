# BF-1153 -- the HXI says what it knows about a camera

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 -- revision 1, the repair of contract review round 1. The summary tells a forced frame that found the model busy by the score of its `busy` entry, not by the frame's id (CP-1, A-4). The preview holds the newest failure and the newest description, also when an older answer arrives late (CP-1, CP-3, A-6, A-7). Its default place stands above what is fixed at the bottom there (CP-6, A-8), and CP-5 replaces the old comment on the drag. TB-1 holds the assertion that kills row 12. Sections 1, 9, 14 and 15 name whom a frame can reach and whose modes exist. Section 0 counts each reduced variant. Section 12 says how the lab opens the browser's fake camera, which requests are answered and what each row proves first. The new runs went from 24 to 27, the mutation rows from 30 to 34 and the pairs from 30 to 32. Revision 2, the repair of contract review round 2. In its default place the preview's height is bounded, so its header stays in a low window too: the description area scrolls (CP-6, A-5, A-8, rows 35 to 37, a third run of P-1). The held reads of TA-1 are settled on every path, and A-6 and A-7 assert that the older read was held and then arrived. The variant table names its column "New test files". The runs stay 27, the mutation rows went from 34 to 37 and the pairs from 32 to 34. Revision 3, the redesign of rule 5 after contract review round 3 and the round-three brake. The new line takes no height: it stands over the lower edge of the picture, so the panel keeps the base's default place and drag. The new place of revision 1, its bound of revision 2 and the measured start of a drag are gone (the old CP-5 and CP-6, A-5, A-8 and the old rows 10, 11 and 33 to 37). CP-7 and CP-8 became CP-5 and CP-6, and the rows 31 and 32 became 11 and 31; the sentences on revisions 1 and 2 keep the old numbers. TB-1 settles its held answers in the teardown, as TA-1 does, and A-2 and B-4 end with one still held. P-1 is one run. The new runs went from 27 to 25, the mutation rows from 37 to 31 and the pairs from 34 to 29. Revision 4, the repair of code review round 1 (one P3, one P4), changes two test files and no production block. TB-1 records the signal of each roster request, and B-4 asserts that REFRESH DEVICES aborts the first and not the second; row 32 removes that abort. The header of TC-1 and section 4 say that the settings store is a stub there. The new runs stay 25, and the mutation rows went from 31 to 32.

**Status:** revision 4, after code review round 1: repair of the test blocks TB-1 and TC-1 (one P3, one P4)
**Issue:** #2034 (F403, F404, F359). It stays open.
**Depends on:** the batch of BF-1149, BF-1150 and BF-1151. This change shares no source or test file with it. All four change `DECISIONS.md` and `PROGRESS.md` and regenerate the ledger files.
**Tests:** 25 new runs in 3 new files. No existing test is changed or retired.
**Tree of every anchor:** `c4fd2a73d5ce6235bbed2bed684c5efc070d60a9`, `HEAD:ui` = `55125cd55687b7fbce3356ff1a9f2822918bd9c0`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

Three places of the HXI are silent or wrong about a camera. UI only.

**Short names:** **CP** `ui/src/components/perception/CameraPreviewPanel.tsx`; **BN** `ui/src/components/settings/sections/cameraBindingNotes.ts` (new); **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **FS** `ui/src/components/perception/flowStrip.ts` (new); **HS** `ui/src/components/perception/HearingStatus.tsx`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **CA** `ui/src/CompactApp.tsx`; **UC** `ui/src/hooks/useCameraStream.ts`; **MS** `ui/src/store/useCameraMultiplexerStore.ts`; **CO** `src/probos/perception/consumer.py`; **RP** `src/probos/routers/perception.py`.

**Parts.** They are built together and share no file. If a review keeps one part from READY after round three, the others may land:

| | A: the preview (F403) | B: the bindings table (F404) | C: Compact (F359) |
|---|---|---|---|
| Blocks | CP-1 to CP-6, TA-1 | BN-1, PL-1 to PL-7, TB-1 | FS-1, HS-1, HS-2, CI-1 to CI-10, CA-1, CA-2, TC-1 |
| Runs | 9, all fail on the base | 12, 10 fail and 2 pass on the base | 4, all fail on the base |
| Mutation rows | 1 to 11, 31 | 12 to 24, 32 | 25 to 30 |
| Page rows | P-1 | P-2 | P-3 |
| Stays unrepaired without it | F403 | F404 | F359 |

The counts of each variant. One test is skipped in each whole suite:

| Parts that land | New test files | Runs | On the base | Mutation rows | Page rows | Whole suite |
|---|---|---|---|---|---|---|
| A, B and C | 3 | 25 | 23 fail, 2 pass | 1 to 32: 32 | P-1, P-2, P-3 | 611 files, 7,523 passed |
| B and C | 2 (no TA-1) | 16 | 14 fail, 2 pass | 12 to 30, 32: 20 | P-2, P-3 | 610 files, 7,514 passed |
| A and C | 2 (no TB-1) | 13 | 13 fail, 0 pass | 1 to 11, 25 to 31: 18 | P-1, P-3 | 610 files, 7,511 passed |
| A and B | 2 (no TC-1) | 21 | 19 fail, 2 pass | 1 to 24, 31, 32: 26 | P-1, P-2 | 610 files, 7,519 passed |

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

1. While the newest `unusable_description` that the page has seen is newer than the last description, one line stands over the lower edge of the picture, directly above the description area: `MODEL: NO USABLE DESCRIPTION · 12s ago`. It takes no height. The last real text stays in the area with its own age, or the "Waiting" text when there is none. The line goes when a newer description arrives.
2. The page holds the newest such entry after it has left the list, because the list has 16 entries and a dropped frame takes one too. It also holds the newest description. An older answer that arrives late replaces neither, so it cannot bring back a line that a newer description ended.
3. The summary reads `supervisor: 2 admitted · 1 unusable · 0 dropped`. "Admitted" replaces "described", because the list does not say that a description came. The word `unusable` shows only when there is one. An unusable answer is no drop, so it is never the "last drop".
4. A forced frame that found the model busy counts as one drop and not as admitted. `always_strategy` counts as admitted.
5. The panel's default place, its drag and a place that he chose are those of the base.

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
| the preview's line | the picture | it lies over the picture's lower edge, inside the panel, and covers no text. It moves with the description area |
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
| a new default place for the panel | the line takes no height, so none is needed |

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

**CP-5.** The line, two pairs:

```
<<<<<<< SEARCH
          minHeight: 48,
          fontSize: 10,
=======
          minHeight: 48,
          position: 'relative', // BF-1153: the line stands on its upper edge
          fontSize: 10,
>>>>>>> REPLACE

<<<<<<< SEARCH
        {latest ? (
          <>
=======
        {note && (
          <div
            data-testid="camera-preview-unusable"
            style={{
              position: 'absolute', left: 0, right: 0, bottom: '100%', padding: '2px 8px', background: 'rgba(10,10,18,0.92)',
              fontSize: 8, color: '#e08040', letterSpacing: 1,
            }}
          >
            MODEL: NO USABLE DESCRIPTION · {_formatAge(Math.max(0, now - note.timestamp))}
          </div>
        )}
        {latest ? (
          <>
>>>>>>> REPLACE
```

**CP-6.** The summary:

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

Three new files. They mount the real component on the real stores. The first two double only the network and the browser's camera. The third also replaces the heavy parts of Compact and the settings store (a stub whose snapshot is null), as `CompactApp.hearing.test.tsx` does, but not the camera hook or the two strips. Each file lists its routes, and a case fails when another request was made.

| Case | What it asserts | On the tree before this change |
|---|---|---|
| A-1 | an unusable answer after a description: the line with its age, positioned on the description area and out of its flow, the old text stays, the counts, and no "last drop" | fails: no line |
| A-2 | without any description: the line, and the "Waiting" text; it ends with a read still held, for the teardown | fails: no line |
| A-3 | the line stays after its entry left the list, and goes with a newer description | fails: no line |
| A-4 (4) | the summary: a forced frame that found the model busy; a forced frame, and then an ordinary capture of the same picture that found the model busy; the strategy that admits all; a drop after an unusable answer | fails: "described" |
| A-6 | an older list that was held and then arrives late does not replace a newer failure; its counts show that it arrived | fails: no line |
| A-7 | an older list that was held and then arrives late does not bring back a line that a newer description ended; its counts show that it arrived | fails: no line |
| B-1 | the line for a bound member without ambient vision, between the select and the SOURCES buttons; none for a bound member with it, none for an unbound member | fails: no line |
| B-2 (2) | the roster fails; the roster has no value for the member: nothing before the answer, then "could not be read" | fails: no line |
| B-3 | REFRESH DEVICES reads again; the old line stays until the answer | fails: no line |
| B-4 | a second read while the first runs: the first request's signal is aborted and the second's is not, and the first says nothing; its answer is still held at the end, for the teardown | fails: the roster is not asked |
| B-5 (4) | the select's text for a camera that is listed, not listed, and with a list without ids or without cameras; the bound id has one option | [listed] passes; the others show "(unbound)" |
| B-6 (2) | a real camera start: the frame carries both members, the line names the live camera, only under the member bound to another one, and goes with the stop; without a label | fails: no line |
| B-7 (guard) | the browser does not name the live device: no line | passes |
| C-1 | a camera that starts in Compact: the strip between the title bar and the hearing strip, in the flow, with REVOKE only | fails: no strip |
| C-2 | REVOKE stops the camera, and the strip goes | fails: no strip |
| C-3 | a live screen shows in the strip | fails: no strip |
| C-4 | the strip publishes no inset | fails: no strip |

25 runs. On the base 23 fail and 2 pass (B-5 [listed] and B-7). There is no A-5: the other cases keep the names of revision 2.

**Held reads in TA-1 and TB-1.** Each is `planned` until the component asks for it, then `held`, then `answered`. The teardown unmounts first, settles every one, also after a failed assertion or after the component ended the read, and then asserts that none is `held`. A read that the component never asked for stays `planned`, and a second settle does nothing.

**TA-1.** New file `ui/src/components/perception/__tests__/CameraPreviewPanel.unusable.bf1153.test.tsx`:

```tsx
/** BF-1153 (#2034 F403): the camera preview says that the model gave no usable description, and counts only what the
 * vessel's list says. The component and the store are real; `fetch` answers one route, and any other request fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen } from '@testing-library/react';
import CameraPreviewPanel from '../CameraPreviewPanel';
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
    const note = screen.getByTestId('camera-preview-unusable');
    expect(area().firstElementChild).toBe(note);
    expect([area().style.position, note.style.position], 'the line takes no height').toEqual(['relative', 'absolute']);
    expect(area()).toHaveTextContent('LAST DESCRIBED · 58s ago');
    expect(area()).toHaveTextContent('A person in a blue shirt.');
    expect(summary()).toEqual(['supervisor: 2 admitted · 1 unusable · 0 dropped', 'no drops yet']);
  });

  it('A-2 without any description the line is there too', async () => {
    await mount({ ...FAILED, observations: [] });

    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    expect(area()).toHaveTextContent('Waiting for first description');

    // Left to the teardown, which must settle it.
    const last = holdNextRead();
    await pass(2000);
    expect(last.state).toBe('held');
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
/** The signal of each roster request, in the order of the requests. */
let rosterSignals: Array<AbortSignal | null | undefined> = [];
/** A roster answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}
/** Every such answer of the case. The teardown settles them all. */
let heldReplies: HeldReply[] = [];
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
    rosterSignals.push(init?.signal);
    const reply = roster.shift();
    if (reply) return reply();
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const answer = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const response = await answer;
      held.state = 'answered';
      return response;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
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
  rosterSignals = [];
  heldReplies = [];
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

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open. The panel is gone, so the answer changes nothing.
  for (const held of heldReplies) held.settle(crew({}));
  await pass();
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
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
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
    expect(first.state).toBe('held');
    await refreshDevices();
    expect(rosterSignals.map((signal) => signal?.aborted)).toEqual([true, false]);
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
 * stores they read are real, except the settings store: its stub has a null snapshot, so the badges that the configuration
 * turns on (SPEECH and STT) are never drawn here. The chat, the thread list and the other modules of the `vi.mock` calls below
 * are replaced, as in CompactApp.hearing.test.tsx.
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
| `getCameraStream` | not changed; PL is a new caller. No test that replaces the hook opens the table: `App.unload.bf1126` replaces it, and there the camera is not live |
| `isRosterPayload`, `ROSTER_URL` of `crewReads.ts`, `readResource` | not changed; BN is a new caller |

- **Files that mount Compact:** `CompactApp.hearing`, `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `liveToolProgress.shells`, `shellJourney.ad1308s3b` and `conversationShell.roomLinks.ad1308s3d`. In each the camera is off, so the strip draws nothing. Where they replace the camera hook, they export `stopCameraStream`, the one name that CI takes from it. Where they replace the settings store, its state holds `snapshot`.
- **e2e.** No spec names `/api/perception/recent`, `/api/perception/cameras`, `/api/perception/sources`, the bindings table or the preview panel. `ad1308s3c-layout.spec.ts` measures the indicator in its corner, which stays. Four specs load `#compact`: `ad1308s3b-shells`, `consulted-evidence`, `conversation-viewport` and `live-tool-progress`; a fifth, `ad1308s3d-rooms`, does so for a room link. None starts a camera, and the strip makes no request.
- **`?raw` guards.** `convertedAreas.guard` lists its sources by name; CP, PL, CI, HS and CA are not among them. `singleEntry.guard.ad1308` reads every production source and looks for navigation initialisers; the new files have none.
- **The batch in flight** touches none of these files.
- **Reads and the crew-scope token.** The new read (`GET /api/crew/roster`) asks for no scope (`src/probos/routers/crew.py:39`), so it needs no token. The reads of `/api/perception/*` do ask for one (RP:280, 663, 742) and send none, as before; that decision is not part of this change.

## 6. Mutation table

32 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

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
| 10 | CP | `position: 'absolute'` | `position: 'static'` | A-1 |
| 11 | CP | `setUnusable((held) => _newer(held, failed))` | `setUnusable(failed)` | A-6 |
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
| 31 | CP | `setLatest((held) => _newer(held, obs))` | `setLatest(obs)` | A-7 |
| 32 | PL | `return () => controller.abort();` | `return () => {};` | B-4 |

- In rows 6 and 7 the two characters `\|\|` stand for the operator "or"; the backslashes belong to this table.
- Row 12: with the line gone, the listed camera gets a second option while the select still shows "Side Cam". The last assertion of B-5, which counts the options with the bound id, kills it.
- That the camera is asked only while it is live (`cameraActive ? liveCamera(...)`, PL) has no row: after a stop the hook has no stream, so the result is the same.
- The colours and the wrap of the strip have no row. The page of section 12 looks at the layout.

The campaign runs once, on the reviewed tree. Its baseline is TA-1, TB-1 and TC-1, 25 runs. Record the base tree and the sha256 of CP, BN, PL, FS, HS, CI and CA.

## 7. Milestones

One Builder delegation, about 25 tool calls; stop and report at 60. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main` after the batch has merged, with `HEAD:ui` = `55125cd55687`. Run `git diff --stat c4fd2a73d origin/main --` over CP, PL, HS, CI, CA, UC, MS, CO, RP, `src/probos/routers/crew.py`, `src/probos/routers/agents.py`, `src/probos/perception/supervisor.py`, `ui/src/components/personnel/crewReads.ts`, `ui/src/utils/resourceState.ts` and the files of Run B. Empty: repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect. Not empty: the hunks go to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base.**
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). On the green tree it also runs A-2 and B-4 once each with the `for` line of the teardown removed: both must fail. A type message or a count that differs goes to the Architect before the Builder starts.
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
| A | new files | 25 (9, 12, 4) |
| B1 | 8, 7, 3, 5, 3, 3, 1 | as measured on the base |
| B2 | 64, 2, 4, 4 | as measured on the base |
| B3 | 4, 3, 10, 6, 4 | as measured on the base |
| B4 | 8, 12, 3, 9, 2, 4, not read, 8 | as measured on the base |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. The new files are expected to read 0. Each file of B1, B2 and B4 must equal its measured base count. In B3, `cameraBindings`, `sourceBindings` and `SettingsFields` open the table without waiting for its reads, and there is one more read now: each may read at most one line more for each time a case opens the table. Record the counts; a larger rise goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1, TB-1, TC-1 on the base; Run A | 25 run, 23 fail, 2 pass: B-5 [listed] and B-7 |
| M2 | all other blocks; Runs A and B1 to B4 | A 25, B1 to B4 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page's rows on the candidate | exit 0; section 12's counts; 32 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel: its decisions, its routes, its modes and whom a frame reaches.
- The camera and screen streams, the rate of frames, and the ids that go with a frame (UC, MS).
- The indicator in the full HXI: its corner, its buttons, its badges with `CAMS:N`, its inset.
- The hearing block, in both shells.
- The preview's reads, its place and its drag, in the default place and in one that he chose, and FORCE DESCRIBE.
- The bindings themselves, and what the source buttons do.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F403, F404 and F359 on #2034.

**Already filed on #2034, as F432:**

- **A camera binding does nothing until SOURCE BINDINGS was opened** (P2, ordinary reach). The page loads the bindings only when that table is expanded or refreshed (PL:67-72, 375), and the vessel itself only stores them (RP:684, 713). After a reload the frames carry no ids, so every member with ambient vision is a candidate for them, also those that he had left out; only the source filter still takes a member off (CO:878-889). A failed read has the same effect: it empties the bindings (MS:38, 55), and the table then says "No crew agents configured for camera binding." The repair loads them when the camera starts and decides what is sent while they are unread. Recommended as the next contract.

**New rows for #2034:**

- **In the preview's default place a longer description pushes FORCE DESCRIBE below the window** (P3, ordinary reach; not a regression). The place assumes a height of 360 px (CP:21, 64), and the description area has no bound (CP:280-293). The repair bounds the description area; it does not anchor the panel to the indicators.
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
10. The preview's line takes no height and lies inside the panel. With identical rendered description-area content, the panel's height differs from the base's only as far as the text of the summary does.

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
  - Remaining: F432, the five new rows of section 9 and the row for the main lane.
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
  | A, B and C | **611** | **7,523** | 1 |
  | A and B | 610 | 7,519 | 1 |
  | A and C | 610 | 7,511 | 1 |
  | B and C | 610 | 7,514 | 1 |

  If the merged main's `ui/` tree is not `55125cd55687`, measure the base again first.

**The page.** A lab file outside the repository, on the harness of the BF-1150 and BF-1151 probes: the app from the Vite dev server, a real mouse, every request listed, an unlisted one denied and reported. Chromium runs with `--use-fake-device-for-media-stream` and `--use-fake-ui-for-media-stream`, and the context gets the permission `camera` and no other.

**The camera in the lab.** The isolation helper of those probes refuses `getUserMedia`, empties `enumerateDevices` and refuses `play` (`ui/e2e/_helpers.ts:185-189, 216-218`), so no camera can start under it. The rows use a copy of that file in the lab tree. Three things change inside its one init script; there is no second script that undoes them, because Playwright does not define the order of two:

- `navigator.mediaDevices.getUserMedia` gives a request without `audio` to the browser's own function. It hands over a stream only when the label of its video track names the fake device (`/fake/i`), and stops any other. A request with `audio` is refused as before.
- `navigator.mediaDevices.enumerateDevices` stays the browser's own.
- `HTMLMediaElement.prototype.play` runs the browser's own function when the element's `srcObject` is a `MediaStream`, and is refused as before otherwise.

Everything else of the helper stays: the refusal of `getDisplayMedia`, of the old `navigator.getUserMedia` names, of `Worker`, `SharedWorker`, `AudioContext` and `RTCPeerConnection`, of speech and of the service worker, and its rules for requests and sockets.

- **GETs to answer, every row:** those of the BF-1150 probe with their bodies, and `/api/perception/recent?limit=16`, `/api/perception/cameras`, `/api/perception/sources` and `/api/crew/roster`. `/api/config` holds a `perception` section, so that Settings lists it. In P-3 `/api/hearing/state` answers with the body of `ui/src/__tests__/fixtures/ad1378/hearing-state.json` (one member, hearing on), so that the hearing block is drawn.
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
  - P-1: `/api/perception/recent` was answered; the preview's video is not paused and its `videoWidth` is above 0; the indicator's `data-corner` is `tr`; no place is stored for the preview. The answer is the same on the base and on the candidate.
  - P-2: `/api/perception/cameras` and `/api/perception/sources` were answered, and on the candidate `/api/crew/roster` too; the bound id is not in the browser's list.
  - P-3: `/api/hearing/state`, the thread list and the projects were answered; the composer (`input[placeholder="Message..."]`) and the region "Hearing" each have a box of some size inside the window.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | 1280 x 800, the indicator in its first corner `tr`, the preview in its default place, the description `A person in a blue shirt.` and a newer unusable answer | FORCE DESCRIBE is in view; no line. Record the panel's top and that of FORCE DESCRIBE | the header, the line and FORCE DESCRIBE are in view. The line lies inside the panel's box, and its lower edge is within 2 px of the description area's upper edge. The panel's top is that of the base within 1 px, and FORCE DESCRIBE is at most 1 px lower than on the base |
| P-2 | 1280 x 800, Settings, Perception, open SOURCE BINDINGS with the camera live. One member is bound to an id that the browser does not list and has no ambient vision | the select shows "(unbound)"; no line | after scrolling to the row: the option for the unlisted camera is shown; the line about ambient vision and the line about the other camera are in view |
| P-3 | 480 x 800, `#compact`, Yeo's chat open and one member in the hearing strip, the camera started | nothing on the page says that it is live | the strip is in view; its box meets neither the title bar, the hearing strip nor the composer; FULL HXI is in view; a real press on REVOKE stops the camera, and the strip goes |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | P-1 on the base: FORCE DESCRIBE is not in view | the premise goes back to the Architect |
| 3 | another row on the base differs from its column | stop. The premise goes back to the Architect |
| 4 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. In Settings, Perception, open SOURCE BINDINGS and give a camera to a member whose ambient vision is off: a line under the member says so.
2. Start a video call in Compact and open another thread: the strip CAMERA LIVE stays above the chat, and REVOKE stops the camera.
3. With the camera preview shown, the summary reads "admitted". Once the preview has read that the vision model gave no usable description, the line MODEL: NO USABLE DESCRIPTION stands above the last text until a newer description arrives.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 32 mutation rows are killed.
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
- A longer description already pushes FORCE DESCRIBE below the window in the default place (the first new row of section 9). The new line takes no height, so it does not add to that.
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
| the default place assumes a height of 360 px and is at least 8 px from the top (read again on 2026-12-28 for revision 3) | CP:21, 60-65 |
| neither the panel nor the description area sets an `overflow`, the area sets no `position`, and the video before it has a `transform`; so the line is not cut off, and it is painted above the picture (read again on 2026-12-28 for revision 3; P-1 looks at it) | CP:229-241, 271-278, 282-292 |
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
| while its request runs, an abort of the signal that `readResource` was given also aborts the signal that `fetch` got | `ui/src/utils/resourceState.ts:96-101, 109, 147` |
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

## Build notes

Built on 2026-12-29 (clock times below are UTC, written with `Z`), from the branch `fix/bf-1153-the-hxi-says-what-it-knows-about-a-camera-20261228` in the work tree `D:\ProbOS-worktrees\speech-hxi-f167`, cut from `c4fd2a73d` (the head of the batch of BF-1149, BF-1150 and BF-1151 that was merged as #2300, merge commit `407cbafaf`, 2026-12-28 23:50:11Z; its `ui` tree is `55125cd55687b7fbce3356ff1a9f2822918bd9c0`, which no merge of `origin/main` since has changed). One change for #2034 (F403, F404 and F359): **BF-1153**: the HXI says what it knows about a camera. UI and documents only; no new AD number. The number BF-1153 was claimed on #2173 (`8166464228`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1153-the-hxi-says-what-it-knows-about-a-camera.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-28 (22:36Z to 22:48Z) and revised four times by him, as its own header counts them: revisions 1 and 2 after contract review rounds 1 and 2, revision 3 (the redesign at the round-three brake) and revision 4 after code review round 1; between the last two the orchestrator applied the reviewer's own wording for the one finding of contract review round 4, which the header does not number. The lane's retained snapshots of the text are named r0 to r5 (r4 is that wording and r5 is the header's revision 4), and the pull request holds r5. It was committed in four steps before the code: `3ebbd6919` (2026-12-29 00:57Z, revision 2), `0a2fd8d51` (01:26Z, revision 3, the redesign), `49af64a77` (01:55Z, the round-4 wording, r4) and `85cc0486a` (02:50Z, revision 4, r5); the code is `e5e6c69a4` (03:23Z). Its review is in Review. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1153: the HXI says what it knows about a camera.** Three places of the HXI were silent or wrong about a camera. **The preview** (`CameraPreviewPanel.tsx`, CP): it counted a frame whose description was unusable as "described" and printed it as a drop. It now counts admitted, unusable and dropped entries of the vessel's list apart (a `forced` entry whose own `busy` entry follows is not counted beside it), draws the line MODEL: NO USABLE DESCRIPTION with the age of the newest such answer that the page has seen until a newer description arrives, keeps the last real text, and no longer says "described". The line stands over the lower edge of the picture, on the upper edge of the description area, and takes no height, so the panel keeps its default place, its drag and a place the Captain chose (the redesign at the round-three brake: the first design moved the default place to make room for the line, and four findings came from that move). **The bindings table** (`PerceptionLivePanel.tsx`, PL, and the new `cameraBindingNotes.ts`, BN): under a member who has a camera, the table SOURCE BINDINGS now says that ambient vision is off (from the vessel's roster, which is read when the table opens and again by REFRESH DEVICES; a read that a newer one ended changes nothing, and a read ends with its panel) or could not be read, and that another camera is live (from the browser); a bound camera that this browser does not list is named by an option that carries the bound id, instead of being shown as "(unbound)", and leaving it alone sends nothing. **Compact** (`CompactApp.tsx`, CA, and `CameraLiveIndicator.tsx`, CI): the indicator has the placement `flow`, as the hearing block has: a strip in the page's column, above the chat, while a camera or a screen is live, with the same badges and REVOKE; it has no corner and no preview panel and publishes no inset, because it covers nothing. The strip's style, which the hearing block used, moved to the new `flowStrip.ts`, which both share (`HearingStatus.tsx`, HS). Which frames are sent and whom they reach did not change.
- **The files.** Production (7): `CameraPreviewPanel.tsx` (61 insertions and 31 deletions), `CameraLiveIndicator.tsx` (20 and 10), `HearingStatus.tsx` (1 and 11), `PerceptionLivePanel.tsx` (29 and 2), `CompactApp.tsx` (5 and 0), and two new files, `flowStrip.ts` (13 lines) and `cameraBindingNotes.ts` (55 lines); all but `CompactApp.tsx` are in `ui/src/components/`. Tests: 3 new files, `ui/src/components/perception/__tests__/CameraPreviewPanel.unusable.bf1153.test.tsx` (TA-1, 210 lines, 9 runs), `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.bindingNotes.bf1153.test.tsx` (TB-1, 264 lines, 12 runs) and `ui/src/__tests__/CompactApp.camera.bf1153.test.tsx` (TC-1, 119 lines, 4 runs); no existing test file changes and none is retired. Ten paths in all, 777 insertions and 54 deletions (the commit `e5e6c69a4`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/` or `ui/dist` changes.
- **Commits** on the branch: the contract at revision 2 `3ebbd6919de22f73405ed05f405fe2b60ceed715` (00:57Z); revision 3, the redesign, `0a2fd8d514af3a2a658c183532cb351da22b8bb3` (01:26Z); the round-4 wording (r4) `49af64a775c69c386ca2f59a3f309af491e70909` (01:55Z); revision 4 (r5) `85cc0486a4816defe5e1040b958d8ee6923c48e7` (02:50Z, after code review round 1); commit 1, the code, `e5e6c69a471d378499e5f561b78b177c653f4026` (03:23Z; the ten `ui/` paths; tree `07ef8eadc448f1862974340dc892e7688dc1a2ba`, `ui` tree `2ba22b04ccdc695fe53fb34c51858d3b36f9ba0d`); then the merge of `origin/main` `1cbadde5566b2e46ef5369c6d7a8daf987d0c672` (`6584d3e26d4876c858d3e973002c6f1b9b8238eb`, 04:38Z; 27 paths (9 under `docs/`, 6 under `src/`, 6 under `tests/`, 2 under `prompts/`, and the root files `DECISIONS.md`, `PROGRESS.md`, `README.md` and `mkdocs.yml`), none under `ui/`; no conflict, and the `ui` tree is unchanged). The documents are committed later, on this branch.
- **Tests.** **25 new test runs** in 3 new files (TA-1 9, TB-1 12, TC-1 4); none retired. The mutation campaign has 32 rows over a baseline of 25 runs.
- **The files equal the Architect's emitted files by sha256.** Each Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly: one for M1 and M2 (33 minutes, 68 tool calls, no test run in its brief), one delta Builder for the repair of code review round 1 (193 seconds, six edits), and two for the probe (one wrote the spec and one made the four repairs of its review; below). The facts record these equalities: after the first Builder the ten files equalled the block checker's `oracle-r4` (the orchestrator's check: 10 of 10 SHA-256, +769 and -54 staged); after the delta Builder all ten equal `oracle-r5` (10 of 10, checked again by the orchestrator and by the second code reviewer), and commit 1 is that tree.
- Not changed, as the contract's section 8 lists: the vessel, its decisions, routes and modes and whom a frame reaches; the camera and screen streams, the rate of frames and the ids that go with a frame; the indicator in the full HXI (its corner, buttons, badges and inset); the hearing block in both shells; the preview's reads, its place and its drag, and FORCE DESCRIBE; the bindings themselves and what the source buttons do.

### Red first and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap). Run definitions: **A** = the three new files; **B1** = 7 files of `ui/src/components/perception/__tests__/` (`CameraPreviewPanel`, `CameraLiveIndicator` and its `bf1011`, `inset.ad1308s3c`, `modeBadge`, `perAgent` and `speech` files); **B2** = the 4 `HearingStatus` files there (`HearingStatus` and its `placement.bf1133`, `edges.ad1308s3c` and `inset.ad1308s2b` files); **B3** = `PerceptionLivePanel.cameraBindings` and `PerceptionLivePanel.modeSection`, `SettingsFields.ad1312s3`, `PerceptionParentChild` and `PerceptionLivePanel.sourceBindings`; **B4** = `CompactApp.hearing`, `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `liveToolProgress.shells`, `shellJourney.ad1308s3b`, `layoutCrossing.ad1308s3c`, `App.unload.bf1126` and `conversationShell.roomLinks.ad1308s3d`. **The base** (a scratch tree at `407cbafaf`, whose `ui` tree is `55125cd55687`, with only the new test files added; 2026-12-29 01:46Z to 01:48Z): B1 33, B2 84, B3 27 and B4 55 passed, with no `stderr |` header in B1 and B2; in B3 `PerceptionLivePanel.sourceBindings` has 3 `stderr |` headers and 7 `not wrapped in act` lines, `PerceptionLivePanel.cameraBindings` 2 and 3, and `PerceptionLivePanel.modeSection` 1 and 1; in B4 `CompactApp.shell.ad1308s3b` has 1 header and no act line, `CompactApp.sidebar-integration` 2 and 2, `layoutCrossing.ad1308s3c` 3 and 1, and `liveToolProgress.shells` 2 and none.

| Step | Result |
|---|---|
| The oracle of revision 3, the first one of the build (a scratch tree at `407cbafaf`, 01:41Z to 01:48Z) | `npx tsc -b` exit 0 (29.8 s, peak 1,416 MB); the three test files over the base's code: **25 run, 23 failed, 2 passed** (B-5 ['listed'] and B-7 are the two that pass); green: A 25, B1 33, B2 84, B3 27, B4 55, each file's count equal to the base's; with the settling `for` line of each teardown removed, exactly A-2 and B-4 failed |
| The Builder (M1 and M2; no test run) | the ten files, 10 of 10 SHA-256 equal to `oracle-r4`; staged +769 and -54, tree `0f9c2ee09dba665ba17cf4adb99f1b9a0548280a` |
| Code review round 1 (02:33Z, 571 s) | NOT READY: two findings in the new test files (below); the repair is revision 4 of the contract (r5) |
| The delta Builder (193 s) | the two test files equal `oracle-r5`; the ten files equal it; staged +777 and -54, tree `07ef8eadc448f1862974340dc892e7688dc1a2ba`; code review round 2 READY |
| My check on the final `ui` tree (a scratch tree at `407cbafaf` plus the ten files, whose `ui` subtree `2ba22b04ccdc695fe53fb34c51858d3b36f9ba0d` equals commit 1's; 03:15Z to 03:19Z) | `npx tsc -b` exit 0 (31.3 s, peak 1,468 MB); **A 25 passed** (TA-1 9, TB-1 12, TC-1 4; 8.7 s, peak 417 MB, no `stderr |` line), B1 33, B2 84, B3 27 and B4 55 passed: each file's count equals the base's; the `stderr |` headers equal the base's except `PerceptionLivePanel.sourceBindings`, which reads 5 headers and 9 act lines against the base's 3 and 7: that file has three cases that open the table, and the contract allows one more line for each time a case opens it |
| M1 on the base once more, the final test files (a scratch tree at `407cbafaf` with the three final test files (r5); 2026-12-29 04:42Z, beside the main lane's gate with its yes; 16.1 s, peak 410 MB) and the one-off check on the final candidate tree (04:43Z; 5.2 s, peak 354 MB) | **25 run, 23 failed, 2 passed** (TA-1, TB-1 and TC-1 all fail as files; the two runs that pass are the guards B-5 ['listed'] and B-7); with the settling `for` line of the two teardowns removed, exactly **A-2** (expected [ 'held' ] to not include 'held') and **B-4** (expected [ 'held', 'answered' ] to not include 'held') fail and the other 19 runs of the two files pass; both files were restored to the oracle digests afterwards |

### Campaign of record

The mutation campaign is the 32 rows of the contract's section 6 over a baseline of 25 runs (the three new files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap, a start only at a commit charge of 82% or less) in a scratch work tree whose ten files equal `oracle-r5` (hash-checked first; its `ui` tree is the commit's), each row a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file comes from the verbose log of the orchestrator's own Run A on that tree. A dry run, which executed nothing, read the 32 rows, found each `old` text once in its file, found each named case with runs (the labelled ones by their labels) and its title in its test file, and passed the hash checks. **03:20:09Z to 03:25:07Z (5 minutes), 2026-12-29: the baseline passed 25 of 25; every one of the 32 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** Row 32 (the abort of the superseded roster read, which code review round 1 found unchecked) is killed by B-4 alone; rows 28 and 30 (the strip never drawn, and the indicator mounted without the placement) fail all four runs of TC-1. The base tree is `c4fd2a73d`, whose `ui` tree is `55125cd55687`; the sha256 of the seven production files as they stand in the work tree (CRLF; the oracle's final digests, which the campaign's tree matched before and after every row) are: CP `AD4A6A3CC690D61AA20B0224D490C01DE1D48420CAA3DA77D715C8F5D03BEE05`, BN `42CACC9043E95D50FDB8B90751FC2A75F0BF2A12F27EE2567B6B717F31784E7D`, PL `FE1F9E32AD2F7B035711EABD9D064B52840F18A675E10835502C4407C645A843`, FS `2B998EB2BE034DAAF9A61555431EA97EC9C3F0AB1E53C1E1BA6CB8766DC87A8E`, HS `6191D3360BF2FA016A591510530BCEFB4A8290A28BFBBEAD0C041D77F8B32896`, CI `5E1609F53AD4E8DA02C595EAF9C83A910E67DA69D71A3FC1ED4FF98C7DBE3BE0` and CA `71977614E6A2C1BC59CE5C95A2A4EC81B3D88FB9CACEB19746DB5A416308E632`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (chunk 1, rows 1 to 32) | none (baseline: the three test files of the campaign) | none | 25 passed (25) | none |
| 1 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-4 [admit all] | 1 failed, 8 passed (9) | **A-4** |
| 2 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-1 | 4 failed, 5 passed (9) | **A-1**, A-4, A-6, A-7 |
| 3 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-4 [the same picture again, not forced] | 1 failed, 8 passed (9) | **A-4** |
| 4 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-4 [forced, found busy] | 1 failed, 8 passed (9) | **A-4** |
| 5 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-3 | 2 failed, 7 passed (9) | **A-3**, A-6 |
| 6 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-3 | 2 failed, 7 passed (9) | **A-3**, A-7 |
| 7 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-1 | 4 failed, 5 passed (9) | **A-1**, A-3, A-6, A-7 |
| 8 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-1, A-2 | 5 failed, 4 passed (9) | **A-1**, **A-2**, A-3, A-6, A-7 |
| 9 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-4 [admit all] | 5 failed, 4 passed (9) | A-3, **A-4**, A-7 |
| 10 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-1 | 1 failed, 8 passed (9) | **A-1** |
| 11 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-6 | 1 failed, 8 passed (9) | **A-6** |
| 12 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-5 [listed] | 1 failed, 11 passed (12) | **B-5** |
| 13 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-5 [a list without ids] | 1 failed, 11 passed (12) | **B-5** |
| 14 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-2, B-4 | 3 failed, 9 passed (12) | **B-2**, **B-4** |
| 15 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-2 [no value for the member] | 1 failed, 11 passed (12) | **B-2** |
| 16 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-1 | 6 failed, 6 passed (12) | **B-1**, B-3, B-4, B-6, B-7 |
| 17 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-6 | 2 failed, 10 passed (12) | **B-6** |
| 18 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-6 [without a name] | 1 failed, 11 passed (12) | **B-6** |
| 19 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-7 | 1 failed, 11 passed (12) | **B-7** |
| 20 | `ui/src/components/settings/sections/cameraBindingNotes.ts` | B-2 [no value for the member] | 1 failed, 11 passed (12) | **B-2** |
| 21 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | B-4 | 1 failed, 11 passed (12) | **B-4** |
| 22 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | B-3, B-4 | 2 failed, 10 passed (12) | **B-3**, **B-4** |
| 23 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | B-5 [listed] | 3 failed, 9 passed (12) | **B-5** |
| 24 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | B-1 | 3 failed, 9 passed (12) | **B-1**, B-6 |
| 25 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-4 | 1 failed, 3 passed (4) | **C-4** |
| 26 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1 | 1 failed, 3 passed (4) | **C-1** |
| 27 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1, C-3 | 2 failed, 2 passed (4) | **C-1**, **C-3** |
| 28 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1, C-3 | 4 failed, 0 passed (4) | **C-1**, C-2, **C-3**, C-4 |
| 29 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1 | 1 failed, 3 passed (4) | **C-1** |
| 30 | `ui/src/CompactApp.tsx` | C-1 | 4 failed, 0 passed (4) | **C-1**, C-2, C-3, C-4 |
| 31 | `ui/src/components/perception/CameraPreviewPanel.tsx` | A-7 | 1 failed, 8 passed (9) | **A-7** |
| 32 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | B-4 | 1 failed, 11 passed (12) | **B-4** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (through the guarded wrapper): on the final `ui` tree exit 0 (31.3 s, 03:15:56Z).

**The whole UI suite, on the candidate's `ui` tree.** The tree is the scratch tree of the check above (`origin/main` `407cbafaf` plus the ten files; its `ui` subtree `2ba22b04ccdc695fe53fb34c51858d3b36f9ba0d` equals commit 1's, proved with a temporary index). Three shards of one worker each through the orchestrator's runner, 2026-12-29 03:26:53Z to 03:50:52Z (the interval of my END note on the coordination issue, `8173532971`; the first shard's record is stamped 03:26:56Z and the third's 03:43:47Z, and the third's output was last written at 03:50:52Z; the series stopped once, between shards 2 and 3, because the main lane posted a note on the coordination issue): **611 files, 7,523 passed and 1 skipped** (shard 1: 204 files and 2,355 tests, 493 s, peak 1,385 MB; shard 2: 204 files and 2,745 tests, 479 s, peak 1,241 MB; shard 3: 203 files, 2,423 passed and 1 skipped, 425 s, peak 1,481 MB). The base is the batch's `ui` tree `55125cd55687`, on which the build notes of BF-1150 and BF-1151 measured **608 files, 7,498 passed and 1 skipped**; this change adds 3 files and 25 tests, and 608 + 3 and 7,498 + 25 are the measured 611 and 7,523. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The browser probe.** The contract's section 12 names three page rows: P-1 and P-2 in the full app at 1280 x 800 (the preview panel; Settings, Perception, SOURCE BINDINGS) and P-3 in Compact at 480 x 800 (`#compact`: the strip, and a real press on REVOKE). They ran in Chromium 148.0.7778.96 from lab files outside the repository: `bf1153-probe.spec.ts`, a copy of the isolation helper (`_helpers.bf1153.ts`) with the contract's three camera changes, and its own Playwright and Vite configuration on port 5253 with two projects (`d1280` and `d480`). Chromium started with `--use-fake-device-for-media-stream` and `--use-fake-ui-for-media-stream` and the permission `camera` and no other, so that the page opens a real video track from a fake device; the app came from the Vite dev server with a real mouse, every request listed and an unlisted one denied and reported, and a label `base` or `cand` that the spec checks against the files of the tree it serves. A fresh `general-purpose` Builder (`claude-sonnet-5.5`, 47 minutes) wrote the spec, and a read-only `Diff Reviewer` on `gpt-6.1-sol` reviewed it in two rounds. Round 1 (1,347 s) was NOT READY with six findings and `Size findings: 1`. Four were of ordinary reach: a hidden FORCE DESCRIBE on the base would stop the later rows under the config's `maxFailures: 1` (the orchestrator's runner overrides it with `--max-failures=0`, which Playwright honours over the config, so the repair was the config's comment); 0.5 px tolerances in the window, containment and overlap tests that the contract does not give (the half pixel stays only in the scroll-box test, which is recorded and not judged, because the client sizes are whole pixels); a base file that the candidate's P-1 accepted after checking only its tree and its numbers, and not that it was this pair's finished base row; and the unreachable automatic-scroll branch of the measuring function (the size finding, deleted in round 1). Two were injected-only and are not repaired: P-2 judges the selected option without judging that the select has a visible box, and `unrouteAll({ behavior: 'ignoreErrors' })` hides later handler errors (inherited from the BF-1151 probe). Neither has product reach, and the probe is a lab file outside the repository, so they are recorded here and not filed. A second Builder (396 s) made the four repairs, and round 2 (a delta, 613 s) was READY with no finding and `Size findings: 0`. The contract's result table says that the base rows run before M1; both sides ran after commit 1, because the probe was written and reviewed after the build and the host was not free before (the base is a clean work tree at `c4fd2a73d`, whose `ui` tree `55125cd55687` is also the `ui` tree of `origin/main` before this change, so the order does not weaken the base rows). The probe ran twice on 2026-12-29 through the orchestrator's runner (the lab's source made equal to the tree's by file count and SHA-1, a CPU sampler beside it, one worker, every row run), watched from outside: the runner stops the tree at the first new warning of the guard of the main lane's gate, above 3,800 MB, or after three minutes; the main lane's gate `ad1337s6` ran beside it, with the lane's yes on the coordination issue (`8174166764`), and its guard log held no warning. **On the base** (the anchor tree at `c4fd2a73d`, the lab's source identical to its 1,016 files; 04:31:01Z to 04:31:29Z, 28 s, a tree peak of 2,461 MB) **3 passed with no failed verdict**: in P-1 the preview's summary counts 2 described and 1 dropped, with the last drop "unusable_description 0.42" (the defect), there is no line, and FORCE DESCRIBE (top 756.5, bottom 773.5) is in view in the 800 px window; in P-2 the select shows "(unbound)", no line stands under the member and the roster is not read (0 reads); in P-3 the page has no camera indicator, no strip and no text "CAMERA LIVE" while the camera is live (2 frames reached the stub). **On the candidate** (the work tree f167 at `e5e6c69a4`, the lab's source identical to its 1,021 files; 04:32:04Z to 04:32:27Z, 23 s, a tree peak of 2,363 MB) **3 passed with no failed verdict**: in P-1 the summary counts 2 admitted, 1 unusable and 0 dropped, and the line "MODEL: NO USABLE DESCRIPTION" with its age ("7s ago") is in view, inside the panel, at top 664.31 and bottom 679.50 over the picture's lower edge (the description area's top is 678.50, so the gap is 1.0 px against the contract's 2 px), while the panel's top (432) and bottom (782.5) and FORCE DESCRIBE's top and bottom are those of the base (all four differences are 0); in P-2 the select shows the option "camera 1a2b3c4d (not in this browser's list)", whose value is the bound id, and the two lines stand under the member (ambient vision is off; another camera is live, "fake_device_0") and are in view, after one read of the roster; in P-3 the strip is in view at 480 px, shares an edge with the title bar and with the hearing strip without overlapping either (the vertical overlap is 0 for both), its lower edge is 686 px above the composer's top, FULL HXI and REVOKE are in view, and a real press on REVOKE at (150.8, 58) stops the camera (the track ended, the store is inactive) and removes the strip (the hearing strip stays at 39 to 78 px). The labels agree with the trees (the candidate holds `flowStrip.ts` and `cameraBindingNotes.ts`, the base neither); P-1 accepted the base run's file as the pair's reference (the same digest of the answer on both sides); and no request was denied, no request escaped and no browser error or console error was raised in any of the six rows. Both were the first runs of a spec that had never run, and nothing was repaired or run again. During them the machine's CPU load, sampled every 3 seconds, read in the samples taken while Chromium ran (5 on the base's run, 4 on the candidate's) a mean of 3.2% (max 8) on the base's run and 13.2% (max 31) on the candidate's, and over all the samples of each run (10 and 9) a mean of 4.1% (max 14) and 7.6% (max 31), with 4 to 6 pytest processes of the main lane's gate beside them. The probe does not exercise the desktop window, a real camera or a real vessel.

### Review

The contract's review and the code reviews used a read-only `Diff Reviewer` on `gpt-6.1-sol` (passed explicitly for each agent); each round used a fresh agent.

**The contract** (four rounds, and the round-three brake). Round 1 (1,487 s): **NOT READY**, 11 findings (one P2, seven P3 and three P4), `Size findings: 0`. Its P2: the e2e isolation helper of the earlier probes (`ui/e2e/_helpers.ts:185-189, 216-218`) refuses the camera, so the page rows could not hold their premises; the contract now says that the probe uses a copy of the helper with three changes. Its P3 findings included the pairing of a `forced` entry with its `busy` entry, and an older answer that arrives late overwriting a newer failure. Revision 1 (the Architect, 64 patches, 7 minutes) repaired all eleven. Round 2 (968 s): **NOT READY**, 3 findings (two P3 and one P4; none a size finding): the lift of the default place could hide the header in a short window, the held reads of the new tests were not released on a failure, and a column heading. Revision 2 (35 patches, 5 minutes 55 seconds) repaired them with a bounded default place and a held-read state that the teardown settles; it was committed as `3ebbd6919`. Round 3 (1,136 s): **NOT READY**, 4 findings (two P3 and two P4, three of them regressions of revision 2), `Size findings: 0`: the 120 px fallback of the inset could leave the header behind a higher indicator, a page row treated a description overflow as a broken page, and two gaps in the settling of held reads. **The brake** (a read-only Architect consult, 01:07:33Z to 01:10:37Z; the decision is recorded on #2034, `8170141945`): `Design: suspect`, because one choice, moving the preview's default place to make room for the line, had produced four findings of the first three rounds, and each repair had opened the next edge; decision: **redesign**. A separate drafting call (01:18:45Z to 01:22:56Z) wrote revision 3: the line takes no height, which removed the bounded default place and the inset reader's use (the drag start, the five-pair place block, two cases, seven mutation rows and two page-row runs); it was committed as `0a2fd8d51`. Round 4 (the one round that the redesign grants; 26 minutes): **NOT READY**, one P4, `Size findings: 0`: section 10's property 10 left the retained description out of "the same answer"; the reviewer's own wording was applied (the round-4 wording, r4, `49af64a77`; recorded on #2034, `8171047821`); no further round was started. The block checker reads the final text (r5) CLEAN: 29 production blocks, 3 test blocks, 1 tracker block, 5 new files, 29 SEARCH/REPLACE pairs and 32 mutation rows.

**The code** (two rounds). Code review round 1 (571 s, over the staged candidate of ten files, equal to the oracle): **NOT READY**, two findings, `Size findings: 0`; the production files and the other properties held. **TB-1 (P3, ordinary reach):** B-4 did not check that the superseded roster read was cancelled: deleting `return () => controller.abort();` in the panel's effect left it green, and mutation row 21 covers the guard of the line before, not that call. **TC-1 (P4):** the header of the Compact test said that its stores are real, but the settings store is a stub with no snapshot. **The Architect's revision 4** (r5; a read-only consult, 02:47:20Z to 02:49:20Z, 18 patches) repaired both: the network double records the signal of each roster request, B-4 asserts that the first is held after the table opens and that the recorded signals read aborted and not aborted after REFRESH DEVICES, a new mutation row 32 covers the abort call, and the header and the sentence of section 4 now say what is real and what is replaced; the production blocks did not change. Code review round 2 (the delta, 395 s): **READY**, no finding, `Size findings: 0`; it traced B-4 against the code and the five mutated variants by reading, and checked the ten files and the counts. Its report says what it did not run: the tests, the compiler and the mutants; the orchestrator's own runs above did.

### Departures

None from the contract's blocks: the files of every Builder equal the Architect's emitted files by SHA-256 (the orchestrator's checks above). **The base** of the build is the batch's branch head `c4fd2a73d` (the `ui` tree `55125cd55687` that `origin/main` holds after #2300); the contract's section 7 names `origin/main` after the batch, which has the same `ui` tree. **The page rows' base run** ran after commit 1 and not before M1 as section 12's text says (the browser paragraph gives the reason). **The Builder's budget** of M1 and M2: the contract's section 7 says about 25 tool calls and a stop and report at 60; the brief that the Builder received counted about 30 single `edit` calls and five `create` calls for the blocks, and said about 45 and a stop at 100; the Builder used 68, above the contract's 60 and within the brief's 100, and finished with every file equal to the oracle.

### Findings recorded

To be filed on #2034 after the merge, one checklist item each (the contract's section 9): for the main lane, `recent_decisions` does not say that a frame was described or whom it reached (P3); in the preview's default place a longer description pushes FORCE DESCRIBE below the window (P3, ordinary reach; not a regression); the bound camera is never opened (P3); the MODE badge and the per-member modes never load (P3); the mobile shell shows no live camera (P3); before the browser allows the camera, the select has blank entries (P4). F432 (a camera binding does nothing until SOURCE BINDINGS was opened, P2) was filed earlier and is BF-1154's. F403, F404 and F359 are closed by this change. The browser probe's own review recorded two more findings of the lab spec, injected-only and without product reach, which are recorded in the browser paragraph and not filed.
