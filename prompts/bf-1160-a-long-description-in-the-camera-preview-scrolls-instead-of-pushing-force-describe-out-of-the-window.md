# BF-1160 -- a long description in the camera preview scrolls instead of pushing FORCE DESCRIBE out of the window

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29
**Revised by:** the orchestrator, 2026-12-29 (revision 0b: the heading of CP-1 names its file, the form that the block checker reads; no other change)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29 (revision 1: the seven findings of contract review round 1 and two of the page's own; no production statement, test case or mutation row changes)
**Revised by:** the orchestrator, 2026-12-29 (revision 1b: the pull request's first sentence about the bound says it holds for a top above the window's lower edge, in the words of contract review round 2; no other change)

**Status:** revision 1, after contract review round 1
**Issue:** #2034 (F433). It stays open.
**Depends on:** nothing. The batch of BF-1154, BF-1155 and BF-1156 is in the tree of the anchors and merges first. BF-1157 and BF-1161 share no file with this change but `DECISIONS.md`, `PROGRESS.md` and the ledger documents. BF-1162 is not expected to touch the camera preview.
**Tests:** 7 new runs in 1 new file. No existing test changes.
**Tree of every anchor:** `8965f66a480a1e7044154515d497766ca4eb7d33`, `HEAD:ui` = `752656cc3526e19e2a997d749846a3fd0e60062a`. Line numbers are those of this tree.

## 0. Scope

The camera preview keeps its FORCE DESCRIBE button in the window when the description is long, where the window has room for the panel's other parts (Limits, section 2). UI only.

**Short names:** **CP** `ui/src/components/perception/CameraPreviewPanel.tsx`; **TA** `ui/src/components/perception/__tests__/CameraPreviewPanel.room.bf1160.test.tsx` (new); **CS** `ui/src/store/useCameraStore.ts`; **CO** `src/probos/perception/consumer.py`.

| Blocks | Runs | On the base | Mutation rows | Page rows | Whole suite, one test skipped |
|---|---|---|---|---|---|
| CP-1 to CP-7, TA-1 | 7 | 7 fail | 1 to 13 | P-1 to P-4 | 615 files, 7,586 passed |

The suite figure adds to 614 files and 7,579 passed on this tree. The orchestrator measures the base first.

## 1. Problem

| Premise | Evidence |
|---|---|
| The default place is the lower left corner, for a panel of 360 px, at least 8 px from the top | CP:21, 95-100 |
| The description area has a minimum height of 48 px, no maximum and no scroll | CP:298-312 |
| FORCE DESCRIBE stands below the area and the summary, in the panel's flow | CP:337-374 |
| The vessel cuts a description at 400 characters. Its prompts ask for one or two sentences, or for less than 80 words | CO:816, 1217, 1231 |
| The page does not scroll, so what leaves the window cannot be reached there | `ui/index.html:17-20` |
| While he drags, the panel's real height keeps it in the window. A text that arrives later is not reckoned with | CP:206-220 |
| BF-1153's line stands above the area's own box | CP:307, 313-323 |

**The panel's parts,** as BF-1153's probe measured them in Chromium 148.0.7778.96 at 1280 x 800 with a one-line description:

| Part | Height in px | Can it grow? |
|---|---|---|
| border and padding, above and below | 9 + 9 | no |
| header, and the space below it | 10 + 6 | no |
| picture | 211.5 | no |
| from the picture to the area: 6 px margin and 4 px below an inline picture | 10 | no |
| **description area** | **48** | **yes, without a limit** |
| space, and the summary on two lines | 4 + 20 | by the summary's lines |
| space, and FORCE DESCRIBE | 6 + 17 | no |
| sum | 350.5 | |

A line of text is 14 px. By calculation the button leaves the window from the fourth line on. 400 characters are about nine lines.

**Reach.** Ordinary. The panel stands in its default place, or he put it at the lower edge while the text was short, and a description of four lines or more arrives.

## 2. Solution

### Rules

1. The panel's greatest height is what the window has below the panel's top: in the default place, in one that he chose, and during a drag. This holds for every place whose top lies above the window's lower edge. Each render reads the window's height, so a changed window counts from the next render on.
2. When the parts need more than that, only the description area gives way, down to its 48 px. The text in it scrolls. The other parts keep their size, so FORCE DESCRIBE stays in the window where there is room for them. The Limits name the exceptions.
3. When there is room, the whole text shows, as before.
4. The last real text stays whole. While a newer answer was no description, BF-1153's line stands above the text, and the text can still be scrolled.
5. The box with the text takes the keyboard's focus and is named "last description". The arrow keys, Page Up, Page Down, Home and End scroll it.
6. A new description shows from its beginning. The same description, read again every two seconds, leaves the box where he scrolled it.
7. A word that is longer than a line breaks. It does not stick out of the panel.

### The arithmetic

The picture becomes a flex item and loses the 4 px below an inline picture. At its smallest the panel then needs 350.5 - 4 = 346.5 px with a summary of two lines. FORCE DESCRIBE ends 9 px above the panel's lower edge. All by calculation from the table of section 1.

| Place | Height below its top | Description area |
|---|---|---|
| the default place, in a window of at least 376 px | 368 px | up to 69.5 px, about three lines, then it scrolls |
| the lower edge, as far down as a drag puts it | the panel's height when the drag stopped there | what it had then, and a longer text scrolls: 48 px after a short text; 69.5 px when a long text stood in the default place, which is already as far down as that panel goes |
| a place higher up | more | the whole text when it fits |

### Limits

- Where fewer than about 338 px remain below the panel's top, the button is still cut: in a window lower than about 346 px, or in a place that was stored in a higher window. On the base it was cut there too.
- A stored place can also have its top below the window's lower edge (section 9). The room is then negative, which is no valid greatest height, so the browser ignores it and rule 1 does not hold. The whole panel is outside the window, as on the base.
- A summary that grows from one line to two while the panel stands at the lower edge and its area is at 48 px moves the button down by 10 px, about 1 px past the window's edge.
- While the text is squeezed, the panel can be dragged up and sideways, but not further down, because a drag keeps the whole panel in the window, as before. The panel grows when he drags it up. A double click on the header brings the default place back.
- The camera indicator and the hearing block still lie over the preview when he puts them in the lower left corner. The row leaves that as it is.
- The box is one more stop for Tab, also when nothing scrolls. In the full HXI, a Space in it without Ctrl, Alt or Meta also opens a command line that is not active, as on any other place of the page that is no input, no textarea and no button.

### Rejected

| Option | Why not |
|---|---|
| a maximum height in px on the description area (the row's shape) | within 360 px it leaves the area about 57 px. A panel higher up would then hide text that shows in full today, and the number depends on the font and the summary's lines |
| a scroll on the description area itself | it cuts off BF-1153's line, which stands above the area's box |
| hold the panel by its lower edge, or measure it for its default place | the header would move with every text, and the drag would need a new start. BF-1153 tried it and took it out after three review rounds |
| a higher estimate | it moves the default place up for every text and stays a guess |
| cut the text off | he would lose what the model saw |
| a floor of 0 for the room | it changes only a panel that is wholly outside the window, and brings nothing back |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied. CP is `ui/src/components/perception/CameraPreviewPanel.tsx`.

**CP-1.** `ui/src/components/perception/CameraPreviewPanel.tsx`, the box's reference:

```
<<<<<<< SEARCH
  const dragStateRef = useRef<{ startX: number; startY: number; panelX: number; panelY: number } | null>(null);
=======
  const dragStateRef = useRef<{ startX: number; startY: number; panelX: number; panelY: number } | null>(null);
  const textRef = useRef<HTMLDivElement | null>(null);
>>>>>>> REPLACE
```

**CP-2.** A new description starts at its beginning:

```
<<<<<<< SEARCH
  if (!active || !previewEnabled) return null;
=======
  // BF-1160: a new description is shown from its beginning. The same one, read again, leaves the scroll where it is.
  const describedAt = latest?.timestamp;
  useEffect(() => {
    if (textRef.current) textRef.current.scrollTop = 0;
  }, [describedAt]);

  if (!active || !previewEnabled) return null;
>>>>>>> REPLACE
```

**CP-3.** The room:

```
<<<<<<< SEARCH
  const pos = previewPosition ?? _defaultPosition();
=======
  const pos = previewPosition ?? _defaultPosition();
  // BF-1160 (#2034 F433): the panel's greatest height is what the window has below its top, for a top above the window's
  // lower edge. When its parts need more, the description area gives way, down to its minimum, and its text scrolls. The
  // other parts keep their size, so FORCE DESCRIBE is still cut where the window has no room for them.
  const room = window.innerHeight - pos.y;
>>>>>>> REPLACE
```

**CP-4.** The panel:

```
<<<<<<< SEARCH
        width: PANEL_WIDTH,
=======
        width: PANEL_WIDTH,
        maxHeight: room, display: 'flex', flexDirection: 'column',
>>>>>>> REPLACE
```

**CP-5.** The picture:

```
<<<<<<< SEARCH
          width: '100%',
          aspectRatio: '4 / 3',
=======
          width: '100%',
          flexShrink: 0, // BF-1160: the picture does not give way
          aspectRatio: '4 / 3',
>>>>>>> REPLACE
```

**CP-6.** The description area. Its padding moves to the box of CP-7:

```
<<<<<<< SEARCH
          marginTop: 6,
          padding: '6px 8px',
          background: 'rgba(0,0,0,0.4)',
          border: `1px solid ${STROKE_DIM}`,
          borderRadius: 3,
          minHeight: 48,
          position: 'relative', // BF-1153: the line stands on its upper edge
=======
          marginTop: 6,
          background: 'rgba(0,0,0,0.4)',
          border: `1px solid ${STROKE_DIM}`,
          borderRadius: 3,
          // BF-1160: the box with the text scrolls, not this area. A scroll here would cut off the line, which stands above it.
          minHeight: 48, display: 'flex', flexDirection: 'column',
          position: 'relative', // BF-1153: the line stands on its upper edge
>>>>>>> REPLACE
```

**CP-7.** The box with the text:

```
<<<<<<< SEARCH
        {latest ? (
          <>
            <div style={{ fontSize: 8, color: STROKE_DIM, marginBottom: 3, letterSpacing: 1 }}>
              LAST DESCRIBED · {ageSec !== null ? _formatAge(ageSec) : '—'} · novelty {latest.novelty_score.toFixed(2)}
            </div>
            <div>{latest.description}</div>
          </>
        ) : (
          <div style={{ color: STROKE_DIM, fontStyle: 'italic' }}>
            Waiting for first description… force a frame or wait for novelty.
          </div>
        )}
      </div>
=======
        <div
          ref={textRef}
          role="group"
          aria-label="last description"
          tabIndex={0}
          data-hxi-focus=""
          style={{ padding: '6px 8px', overflowY: 'auto', overflowWrap: 'anywhere' }}
        >
          {latest ? (
            <>
              <div style={{ fontSize: 8, color: STROKE_DIM, marginBottom: 3, letterSpacing: 1 }}>
                LAST DESCRIBED · {ageSec !== null ? _formatAge(ageSec) : '—'} · novelty {latest.novelty_score.toFixed(2)}
              </div>
              <div>{latest.description}</div>
            </>
          ) : (
            <div style={{ color: STROKE_DIM, fontStyle: 'italic' }}>
              Waiting for first description… force a frame or wait for novelty.
            </div>
          )}
        </div>
      </div>
>>>>>>> REPLACE
```

The header, the summary and the button's row need no style of their own. A flex item that does not scroll is not made smaller than its content.

## 4. Tests

| Case | What it asserts | On the base |
|---|---|---|
| R-1 (3) the default place, a place that he chose, a low window | the panel's top and its greatest height, which is what the window has below the top | fails: no greatest height |
| R-2 | the height follows a drag, and a lower window at the next tick | fails: no greatest height |
| R-3 | the box with the text has a name, takes the focus, scrolls and breaks long words. The area does not scroll and keeps its minimum, the line stands outside the box, and the picture does not give way | fails: no such box |
| R-4 | the "Waiting" text stands in the same box | fails: no such box |
| R-5 | the scroll stays when the same description is read again and when an unusable answer comes. A new description starts at 0 | fails: no such box |

**What only the browser shows.** jsdom has no layout. That the area gives way, that the text scrolls, that the line is not cut off, that the other parts keep their size and that the button is in the window are P-1 to P-4 (section 12).

**TA-1.** New file `ui/src/components/perception/__tests__/CameraPreviewPanel.room.bf1160.test.tsx`:

```tsx
/** BF-1160 (#2034 F433): the camera preview's greatest height is what the window has below its top, for a top above the
 * window's lower edge, and a long description scrolls in a box of its own. The component and the store are real; `fetch`
 * answers one route, and any other request fails the case. jsdom has no layout, so these cases read styles, the place and the
 * scroll offset. That FORCE DESCRIBE stays in the window, where there is room for the parts that do not shrink, is measured in
 * Chromium, by section 12 of
 * prompts/bf-1160-a-long-description-in-the-camera-preview-scrolls-instead-of-pushing-force-describe-out-of-the-window.md */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import CameraPreviewPanel from '../CameraPreviewPanel';
import { useCameraStore } from '../../../store/useCameraStore';

interface Entry { timestamp: number; reason: string; sha: string; novelty_score: number }
interface Recent { observations: unknown[]; recent_decisions: Entry[] }
interface Place { x: number; y: number }

const RECENT = 'GET /api/perception/recent?limit=16';
/** The time at which each case starts, in seconds. */
const NOW = 1_900_000_000;
const LONG = `${'A person in a blue shirt sits at a desk and holds a white mug. '.repeat(5)}${'x'.repeat(60)}`;

let answer: Recent = { observations: [], recent_decisions: [] };
let unexpected: string[] = [];

const described = (description: string, age: number): unknown => ({
  agent_id: 'ezri-1', timestamp: NOW - age, attachment_ref: 'aaaa1111ffff', description, novelty_score: 0.3,
  subject_identity: 'unknown', session_id: 'cam-1',
});
const unusable = (age: number): Entry => (
  { timestamp: NOW - age, reason: 'unusable_description', sha: 'bbbb2222', novelty_score: 0.42 }
);

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === RECENT) return new Response(JSON.stringify(answer), { status: 200 });
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

async function pass(ms: number): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function mount(first: Recent, place: Place | null = null): Promise<void> {
  answer = first;
  useCameraStore.setState({ previewPosition: place });
  render(<CameraPreviewPanel />);
  await pass(0);
}

/** The panel reads every two seconds. */
async function nextRead(next: Recent): Promise<void> {
  answer = next;
  await pass(2000);
}

const panel = (): HTMLElement => screen.getByTestId('camera-preview-panel');
const area = (): HTMLElement => screen.getByTestId('camera-preview-description');
const text = (): HTMLElement => screen.getByRole('group', { name: 'last description' });

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW * 1000);
  unexpected = [];
  useCameraStore.setState({ ...useCameraStore.getInitialState(), active: true, previewEnabled: true, previewPosition: null }, true);
  vi.stubGlobal('innerHeight', 800);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  localStorage.clear(); // a drag stores its place
  expect(unexpected).toEqual([]);
});

describe('BF-1160: the camera preview and a long description', () => {
  it.each<{ name: string; height: number; place: Place | null; top: number; room: number }>([
    { name: 'the default place', height: 800, place: null, top: 432, room: 368 },
    { name: 'a place that he chose', height: 800, place: { x: 240, y: 100 }, top: 100, room: 700 },
    { name: 'a low window', height: 300, place: null, top: 8, room: 292 },
  ])('R-1 [$name] the panel is no higher than the window has room below its top', async ({ height, place, top, room }) => {
    vi.stubGlobal('innerHeight', height);
    await mount({ observations: [described(LONG, 5)], recent_decisions: [] }, place);

    expect([panel().style.top, panel().style.maxHeight]).toEqual([`${top}px`, `${room}px`]);
    expect([panel().style.display, panel().style.flexDirection]).toEqual(['flex', 'column']);
  });

  it('R-2 the room follows a drag, and a lower window at the next tick', async () => {
    await mount({ observations: [described(LONG, 5)], recent_decisions: [] }, { x: 240, y: 100 });
    fireEvent.pointerDown(screen.getByTestId('camera-preview-header'), { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(window, { clientX: 0, clientY: 30 });
    fireEvent.pointerUp(window, { clientX: 0, clientY: 30 });
    expect([panel().style.top, panel().style.maxHeight]).toEqual(['130px', '670px']);

    vi.stubGlobal('innerHeight', 600);
    await pass(1000);
    expect([panel().style.top, panel().style.maxHeight]).toEqual(['130px', '470px']);
  });

  it('R-3 the text scrolls in a box of its own, which the line and the picture stand outside of', async () => {
    await mount({ observations: [described(LONG, 58)], recent_decisions: [unusable(12)] });

    expect(area()).toContainElement(text());
    expect(text()).toHaveTextContent('LAST DESCRIBED · 58s ago');
    expect(text()).toHaveTextContent(LONG);
    expect(text()).toHaveAttribute('tabindex', '0');
    expect([text().style.overflowY, text().style.overflowWrap]).toEqual(['auto', 'anywhere']);

    // A scroll on the area would cut the line off, because the line stands above it.
    expect(text()).not.toContainElement(screen.getByTestId('camera-preview-unusable'));
    expect([area().style.overflow, area().style.overflowY]).toEqual(['', '']);
    expect([area().style.minHeight, area().style.display, area().style.flexDirection]).toEqual(['48px', 'flex', 'column']);
    expect(screen.getByTestId('camera-preview-video').style.flexShrink).toBe('0');
  });

  it('R-4 the text for no description yet stands in the same box', async () => {
    await mount({ observations: [], recent_decisions: [] });

    expect(text()).toHaveTextContent('Waiting for first description');
    expect(text()).toHaveAttribute('tabindex', '0');
  });

  it('R-5 only a new description goes back to the beginning', async () => {
    await mount({ observations: [described(LONG, 58)], recent_decisions: [] });
    text().scrollTop = 40;

    await nextRead({ observations: [described(LONG, 58)], recent_decisions: [] });
    expect(text().scrollTop, 'the same description, read again').toBe(40);

    await nextRead({ observations: [described(LONG, 58)], recent_decisions: [unusable(-3)] });
    expect(screen.getByTestId('camera-preview-unusable')).toHaveTextContent('MODEL: NO USABLE DESCRIPTION');
    expect(text().scrollTop, 'an answer that is no description').toBe(40);

    await nextRead({ observations: [described('A mug on the desk.', -5)], recent_decisions: [] });
    expect(text()).toHaveTextContent('A mug on the desk.');
    expect(text().scrollTop, 'a new description').toBe(0);
  });
});
```

## 5. Enumeration

`grep -rlE 'camera-preview|CameraPreviewPanel' ui/src ui/e2e` finds 5 files, all in `ui/src`. None of the 38 e2e specs names the preview or its route.

| Changed | Consumers |
|---|---|
| the panel | one mount, `ui/src/App.tsx:155`. `App.unload.bf1126.test.tsx:44` replaces it. `Artifact.ad1074c.test.tsx` mounts the full App with the camera off, so it draws nothing |
| `PANEL_HEIGHT_ESTIMATE` (not changed) | CP:99 (the default place) and CP:214 (a drag without a layout, which is jsdom) |
| the description area's style | `CameraPreviewPanel.unusable.bf1153.test.tsx:123-124`: the line is the area's first child, the area is `relative` and the line `absolute`. All three stay |
| the area's text | the same file, :125-126, :134, :151, :208. The area still contains it |
| the panel's place | `CameraPreviewPanel.test.tsx:69-70, 88, 100, 120`: a stored place, a drag, a reset and a press. No test reads the default place |

No test and no spec reads the area's height, padding or overflow. `singleEntry.guard.ad1308` reads every production source for navigation names; this change adds none.

## 6. Mutation table

13 rows, all in CP. Each `old` is a part of one line and occurs once in the final file. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CP | `const room = window.innerHeight - pos.y;` | `const room = PANEL_HEIGHT_ESTIMATE;` | R-1, R-2 |
| 2 | CP | `maxHeight: room, display: 'flex', flexDirection: 'column',` | `display: 'flex', flexDirection: 'column',` | R-1, R-2 |
| 3 | CP | `maxHeight: room, display: 'flex', flexDirection: 'column',` | `maxHeight: room,` | R-1 |
| 4 | CP | `flexShrink: 0` | `flexShrink: 1` | R-3 |
| 5 | CP | `minHeight: 48, display: 'flex', flexDirection: 'column',` | `minHeight: 48,` | R-3 |
| 6 | CP | `minHeight: 48, display: 'flex', flexDirection: 'column',` | `minHeight: 0, display: 'flex', flexDirection: 'column',` | R-3 |
| 7 | CP | `minHeight: 48, display: 'flex', flexDirection: 'column',` | `minHeight: 48, display: 'flex', flexDirection: 'column', overflowY: 'auto',` | R-3 |
| 8 | CP | `overflowY: 'auto', overflowWrap: 'anywhere'` | `overflowWrap: 'anywhere'` | R-3 |
| 9 | CP | `overflowY: 'auto', overflowWrap: 'anywhere'` | `overflowY: 'auto'` | R-3 |
| 10 | CP | `tabIndex={0}` | (none) | R-3, R-4 |
| 11 | CP | `aria-label="last description"` | (none) | R-3, R-4, R-5 |
| 12 | CP | `if (textRef.current) textRef.current.scrollTop = 0;` | (none) | R-5 |
| 13 | CP | `}, [describedAt]);` | `}, [latest]);` | R-5 |

The campaign runs once, on the reviewed tree. Its baseline is TA, 7 runs, and every row runs TA. Record the base tree and the sha256 of CP.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 25. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat 8965f66a4 origin/main --` over CP, its two test files, CS, `ui/src/App.tsx`, `ui/index.html` and `ui/src/hooks/useCameraStream.ts`. Empty: go on. Any hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base.**
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, and the whole suite's base.

| Run | Files | Base, lines that begin a case | After M2 |
|---|---|---|---|
| A (1) | TA | new file | 7 runs |
| B (3) | `CameraPreviewPanel`, `CameraPreviewPanel.unusable.bf1153`, `Artifact.ad1074c` | 8, 6, 19 | as measured on the base |

The regex is `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds. Each run is guarded: one worker, the lane's memory cap and time limit. Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. TA is expected to read 0. A rise in B goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 7 run, 7 fail |
| M2 | CP-1 to CP-7; Runs A and B | A 7; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page on the candidate | exit 0; section 12's counts; 13 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The default place, the drag, a stored place, the double click and `PANEL_HEIGHT_ESTIMATE`.
- The panel's width, its z-order, and which blocks lie over it.
- FORCE DESCRIBE's request, the frames, their rate and whom they reach.
- The reads, the counts and the rules of BF-1153's line.
- The camera indicator, the hearing block, Compact and Mobile.
- The vessel, and the files of BF-1157 and BF-1161.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F433 on #2034.

**New row for #2034,** by reading; search for duplicates before filing:

- **A preview place that was stored in a larger window can lie outside a smaller one, and nothing in the HXI brings it back** (P4, ordinary reach, pre-existing). The stored place is used as it is (CS:48-66; CP:185, 249-250). The one reset is a double click on the panel's header (CP:267), which is then out of the window too. Hiding and showing the preview keeps the place (CS:129-134). A larger window brings the panel back.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every window height and every place whose top lies above the window's lower edge, the panel's greatest height is the window's height less the panel's top, at each render.
2. Only the description area gives way. Every other part keeps its size, and the area never goes below 48 px. FORCE DESCRIBE is in the window in every case but those that the Limits name.
3. BF-1153's line is outside every box that scrolls, and its place is the same as before relative to the area.
4. A short description, and the "Waiting" text, show whole, without a scroll.
5. The scroll goes back to the beginning exactly when the description's time changes.
6. A drag and the double click give the places that the same moves gave before for a panel of the same height.
7. The enumeration names every consumer of the panel, of the estimate and of the area's style.
8. Each `old` of section 6 occurs once in CP, and each `new` compiles under `strict`.
9. The Limits, the comments, the pull request's text and the documents say what the code does.

## 11. Tracking

- **This prompt's file:** `prompts/bf-1160-a-long-description-in-the-camera-preview-scrolls-instead-of-pushing-force-describe-out-of-the-window.md`. TA's header names it.
- **Number:** BF-1160, claimed on #2173 (`8192157250`). The Architect found no other use in the commit subjects of all refs or in the tree's Markdown, TypeScript and Python files on 2026-12-29. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree. Give the Chromium version and FORCE DESCRIBE's box in each page row, on the base and on the candidate.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading occurs once and stays, so the block applies before or after those of BF-1157, BF-1161 and BF-1162:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1160 -- a long description in the camera preview scrolls instead of pushing FORCE DESCRIBE out of the window (<date>, #2034 F433)
- **The rule.** The preview's greatest height is what the window has below its top, in the default place and in one that the Captain chose, as long as that top lies above the window's lower edge. When its parts need more, only the description area gives way, down to its 48 px, and the text scrolls in a box of its own. Where there is room, the whole text shows. The default place and the drag are unchanged.
- **Where the scroll is.** In a box inside the description area, not on the area. The line MODEL: NO USABLE DESCRIPTION stands above the area, and a scroll on the area would cut it off.
- **Reading.** The box takes the keyboard's focus. A new description starts at its beginning; the same one, read again, leaves the scroll where it is.
- **What still cuts the button.** Fewer than about 338 px below the panel's top: a window lower than about 346 px, or a place that was stored in a higher window. When the top of such a place lies below the window, the whole panel is outside it and has no bound. By about 1 px: a summary that grows to two lines while the panel stands at the lower edge with its description area at 48 px.
- **Rejected.** A fixed greatest height for the description area (it would hide text that has room, and it rests on a guess about the other parts), holding the panel by its lower edge, and a higher estimate for the default place.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. On a conflict with another prompt's top entry, keep both.
  - Heading: `**BF-1160 (<date>), #2034 -- a long description in the camera preview scrolls instead of pushing FORCE DESCRIBE out of the window.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Its text names all that still cuts the button, as the DECISIONS entry does: the low window, the place stored in a higher window, and the summary that grows at the lower edge.
  - Remaining: the new row of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: a long description in the camera preview scrolls, and FORCE DESCRIBE stays in reach`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1160: a long description in the camera preview scrolls instead of pushing FORCE DESCRIBE out of the window (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1160 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - Before, a description of about four lines or more pushed FORCE DESCRIBE below the window, in the preview's default place and in a panel that he had put at the lower edge.
  - When its top lies above the window's lower edge, the preview's greatest height is the room below its top. The description scrolls when it does not fit, by the wheel or by the arrow keys. Where there is room, the whole text shows.
  - In a window lower than about 346 px, or in a place that was stored in a higher window, the button can still be cut, and such a place can lie wholly outside the window. When the summary grows to two lines while the panel stands at the window's lower edge, the button can pass the edge by about 1 px.
  - The preview's default place, its drag and what FORCE DESCRIBE does are unchanged.
  - The measurement: the Chromium version, and FORCE DESCRIBE's box in the four rows on the base and on the candidate.
- `npx tsc -b`, and the whole UI suite on the candidate:

  | Base | Files | Passed | Skipped |
  |---|---|---|---|
  | this tree | **615** | **7,586** | 1 |
  | with BF-1157 (calculated) | 616 | 7,597 | 1 |
  | with BF-1157 and BF-1161 (calculated) | 617 | 7,604 | 1 |

  If the measured base differs, add 1 file and 7 passed to it.

**The page.** A lab file outside the repository, made from BF-1153's probe: its row P-1, its camera, its isolation helper with the three camera changes, its lists of requests, and its project `d1280` (the full App at 1280 x 800). Port 5262, or another free one. The helper is a new lab copy of this tree's `ui/e2e/_helpers.ts` with the three camera changes of BF-1153's section 12 and no other: `getUserMedia` without audio goes to the browser's own function, and only a stream whose video track is labelled like the fake device is handed over; `enumerateDevices` is the browser's own; `play` is the browser's own for a `MediaStream`. BF-1153's own copy does not serve, because it also holds an older lab edit of `initialStorage`. Compare the two files before the first run. BF-1153's lists of requests are older than two reads of this tree, so both must be answered too: `GET /api/perception/cameras`, which BF-1154 added before the first upload, and `GET /api/build/queue`, which BF-1155 added after each state snapshot, with `{ status: 'ok', items: [], active_count: 0 }`. Every answer is registered before the page loads. The page counts the reads of the queue.

- **The answers** of `/api/perception/recent`, the same on both trees:
  - **SHORT:** BF-1153's answer: `A person in a blue shirt.` and a newer `unusable_description`.
  - **LONG:** the same three decisions, and a description of 400 characters: the sentence `A person in a blue shirt sits at a desk and holds a white mug. ` repeated and cut at 330 characters, a space, and 69 times `x`. In P-2 and P-3 its times are those of SHORT, so the unusable answer is newer than the description. In P-4 the description of LONG is the newest entry.
- **The answers' times are fixed once per row,** at the row's first read, and every later answer of the row uses them. BF-1153's probe stamps each answer anew. Here every read would then be a new description, and the box would go back to its beginning every two seconds.
- **Every row starts on a fresh page,** in a new browser context, with the indicator's corner `tr` and no stored place. It draws SHORT first. "Then LONG" means: answer LONG from now on, and wait until its text is drawn.
- **Premises of every row, asserted before its verdict:** those of BF-1153's P-1 (the fake camera is live, a frame reached its stub, the preview's picture plays, the corner is `tr`), the answer is drawn, the summary has two lines (20 px within 1 px; with LONG again), and at least one `GET /api/build/queue` was answered after the state snapshot was sent.
- **In view** means that the box lies inside the window and that `document.elementFromPoint` at its centre gives the element or a child of it.
- **The sizes,** judged as a part of the columns of P-2 to P-4 on both trees: with LONG, the header, the picture, the summary and FORCE DESCRIBE are each as high as with SHORT in the same row, within 0.5 px, and the description area is at least 48 px high, within 0.5 px. The page measures SHORT when it is drawn, and LONG when the row's columns are judged.
- **The low window** is the last step of P-2, on the candidate only, after all else in the row is judged: `page.setViewportSize` to 1280 x 300. The check of the window against the project's viewport runs when the page opens, as in BF-1153's probe. After this step the page checks the window against 1280 x 300 instead, as a premise. The base does not take the step: nothing gives way there, so it has nothing to compare.
- Every drag and every press is a real mouse. A drag moves in at least 10 steps.

| Row | Do | Expected on the base | Expected on the candidate |
|---|---|---|---|
| P-1 | SHORT, the default place | the header, the line and FORCE DESCRIBE are in view | the same. The panel's top is the base's within 1 px, and FORCE DESCRIBE is at most 1 px lower than on the base. The header, the picture, the summary and FORCE DESCRIBE are as high as in the base's P-1 record, within 0.5 px. The text box does not scroll (`scrollHeight` is not above `clientHeight`) |
| P-2 | SHORT, the default place. Then LONG. On the candidate only: press FORCE DESCRIBE, press Shift+Tab, press End. When the box stands at its end, note the number of answered reads of `/api/perception/recent`, and wait until two more are answered. Last, the low window: wait until the panel's top is 8 px | the line is in view. FORCE DESCRIBE is not in view: its top is below 800 px (about 863 by calculation) | the header, the line and FORCE DESCRIBE are in view, and the panel's lower edge is at most 800.5 px. The text box scrolls, and its `scrollWidth` is not above its `clientWidth`. After the press the button has the focus. After Shift+Tab the text box has it. After End the box stands at its end within 1 px, and still does after the two reads. In the low window the panel's top is 8 px, the header, the picture, the summary and FORCE DESCRIBE keep their heights within 0.5 px, and the area is 48 px high within 0.5 px. FORCE DESCRIBE may be cut there, as the Limits say: record its box |
| P-3 | SHORT. Then LONG. Drag the header 300 px up | FORCE DESCRIBE is in view | the panel's top is the base's within 1 px. FORCE DESCRIBE is in view. The text box does not scroll |
| P-4 | SHORT. Drag the header 200 px down; the panel's lower edge is then at 800 px within 1 px (a premise on both trees). Then LONG | FORCE DESCRIBE is not in view | the panel's top has not moved. FORCE DESCRIBE is in view. The text box scrolls, and the area is 48 px high within 0.5 px, as it was with SHORT |

Record in every row, also where no column judges it: the boxes of all parts with SHORT and with LONG, the text box's `clientHeight` and `scrollHeight`, whether the frame after the press carried `force`, and a screenshot.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, a page error, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | P-2 or P-4 on the base: FORCE DESCRIBE is in view with LONG | stop. The row's premise goes back to the Architect |
| 3 | a row on the base differs from its column or from the sizes in another way | stop. The premise goes back to the Architect |
| 4 | a row on the candidate differs from its column or from the sizes, the low window included | stop. The finding goes to the Architect |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel: start the camera, show the preview and double-click its header, so that it stands in its default place. Press FORCE DESCRIBE until a description of several lines comes. In a window of at least about 346 px the button stays in the window, and the wheel over the text scrolls it.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 13 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page's rows end on "go on" in section 12's result table.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- BF-1153 put its line above the area so that it takes no height, and found this row. Its redesign after round three is why the default place stays.
- `CapabilityRequestCard.tsx:138-139` scrolls a long payload in a box with `tabIndex={0}`, a name and `overflowWrap: 'anywhere'`. This change follows it and adds a role, because a plain `div` does not carry a name.
- `BridgePanel.tsx:442` holds the focus ring's style for `data-hxi-focus`. The full HXI keeps that panel mounted (`IntentSurface.tsx:1044`, `App.tsx:131`).

**External.** Not searched: this is CSS layout of one existing panel.

**Blind spots that the row does not name**

- A panel at the lower edge has the same defect when a longer text arrives after the drag.
- A scroll on the description area would cut off BF-1153's line, and no unit test would show it.
- On the base, the first move of a drag throws a panel with a long text up by the missing height, because the drag keeps the whole panel in the window (CP:214-217). In a place that a drag can reach, the bound keeps the panel within its room, so it does not jump.
- A box that scrolls keeps its offset when its text changes. Without CP-2 a new description would show from the middle.
- Considered, deferred: a stored place outside the window (section 9).

## 15. Verified Against Codebase (2026-12-29, tree `8965f66a4`)

| Claim | Line |
|---|---|
| the estimate, the default place, the place that is used | CP:21, 95-100, 185 |
| the drag: its start, the measured height, the clamp | CP:191-220 |
| the read every two seconds; the same observation is a new object at each read | CP:153-171 (`_newer`, CP:79-81) |
| while the preview is shown, an interval scheduled every 1,000 ms sets `now`, and the render that follows reads the window's height again. It is a schedule, not a deadline | CP:176-180, 185, 95-100 |
| the panel's style, the picture, the area, the line, the text, the summary, the button | CP:247-259, 286-297, 298-312, 313-323, 324-335, 337-356, 357-374 |
| `box-sizing: border-box` on everything, so the greatest height includes the panel's padding and border | `ui/index.html:16` |
| the measured heights | `prompts/bf-1153-the-hxi-says-what-it-knows-about-a-camera.md`, Build notes, the browser probe (panel 432 to 782.5, FORCE DESCRIBE 756.5 to 773.5, equal on both trees); the other parts are in the lab's record `b1153p1-base-d1280-p1.json` |
| a sentence with a long run of one character is a usable description | CO:119-127 |
| type-to-focus ignores a key while an input or a textarea has the focus, a Space on a button, and a key with Ctrl, Alt or Meta; a command line that is not active then opens, and a timer set to 50 ms focuses it | `ui/src/App.tsx:55-64`; `ui/src/components/IntentSurface.tsx:183-190` |
| the indicator and the hearing block lie above the preview, also in the lower left corner | `CameraLiveIndicator.tsx:43, 139`; `HearingStatus.tsx:42, 209`; CP:251 |
| FORCE DESCRIBE marks the next frame with `force` | `ui/src/hooks/useCameraStream.ts:64-66, 194-197` |
| `scrollTop` can be set and read in jsdom 29.0.0 | `jsdom/lib/jsdom/living/nodes/Element-impl.js:45` |
| `vi.stubGlobal('innerHeight', ...)` for a panel's place has a precedent | `ui/src/components/chats/__tests__/ChatsPanel.drag.test.tsx:25` |
| `strict`, tests included; unused names are not an error | `ui/tsconfig.json:14-16, 21` |
| the isolation sends a state snapshot; accepting it reads the build queue, whose answer needs an `items` list | `ui/e2e/_helpers.ts:287-301`; `ui/src/store/useStore.ts:3569`; `ui/src/store/buildQueueRead.ts:9, 34-36` |
| a greatest height takes no negative length; a stored place may be any finite pair | `ui/node_modules/mdn-data/css/properties.json:7897-7898`; CS:48-66 |
| BF-1153's answer takes its times from the moment of each answer | the lab's `bf1153-probe.spec.ts:152-167` |

**The row's premises.** F433 holds, at its own lines. Its sentence that a dragged panel is measured holds only while he drags.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other mount and no other test of the panel | `CameraPreviewPanel` over `ui` without `node_modules` and `dist` | 5 files: `App.tsx`, CP, its two tests, `App.unload.bf1126` |
| no e2e spec knows the preview | `camera-preview`, `CameraPreview`, `preview_enabled`, `api/perception/recent` over `ui/e2e` (38 specs) | 0 |
| no other reader of the estimate | `PANEL_HEIGHT_ESTIMATE` over the same as the first row | CP:21, 99, 214 |
| no other reader of the route | `api/perception/recent` over `ui/src` | CP:148, 155 and BF-1153's test, :11 |
| the double click is the one reset of the place | `resetPreviewPosition` over `ui/src` | CP:107, 267; CS:101, 139 |
| the box's name is free | `last description` over `ui/src` and `ui/e2e` | 0 |
| the new number is free | `BF-1160`, `bf1160` over the repository's `.md`, `.ts`, `.tsx` and `.py` files; `git log --all --grep=BF-1160` | 0 and 0 |
| the anchor of the DECISIONS block occurs once | the heading in `DECISIONS.md` | line 11 only |

Not run for this prompt: any test, build, type check, block checker or page. The red and green tables, the mutation killers, the browser columns and every figure of the candidate's layout are by reading or by calculation.

## Build notes

Built on 2026-12-29 and 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f179` on the branch `fix/bf-1160-a-long-description-in-the-camera-preview-scrolls-instead-of-pushing-force-describe-out-of-the-window-20261229`, cut from `09dbb6e33` (an older `origin/main`; its `ui` tree is `752656cc3526e19e2a997d749846a3fd0e60062a`), and merged, with the other items of batch 4 (BF-1160, BF-1161 and BF-1162), into the batch branch `fix/bf-1160-bf-1161-bf-1162-the-hxi-batch-4-20261230`, cut from `origin/main` `0b51c7e0a80dd0193ef31045835723c0bdd71800` (the merge of the HXI batch of BF-1157 and BF-1163 as #2331, merged 2026-12-30 07:43:16Z; its `ui` tree is `1ba740c2ceb8b174fe985cf40bd082e1acfab892`) and merged with `origin/main` `0114847cc1c1752390435c602157f176a5025612` (the main lane's pull request #2332, 20 paths and none under `ui/`: the batch's `ui` tree differs from `1ba740c2ceb8` only by the nine `ui/` paths of BF-1160, BF-1161 and BF-1162). One change for #2034 (F433): **BF-1160**: a long description in the camera preview scrolls instead of pushing FORCE DESCRIBE out of the window. UI and documents only; no new AD number. The number BF-1160 was claimed on #2173 (`8192157250`, with BF-1161 and BF-1162). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1160-a-long-description-in-the-camera-preview-scrolls-instead-of-pushing-force-describe-out-of-the-window.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-29 and revised three times: revision 0b (the orchestrator: the heading of CP-1 names its file, the form that the block checker reads; no other change), revision 1 (the Architect) after contract review round 1 (7 findings, and two of the page's own; `Size findings` 0; no production statement, test case or mutation row changed) and revision 1b (the orchestrator) after round 2, a delta review (one sentence: the pull request's first sentence about the bound says that it holds for a top above the window's lower edge; `Size findings` 0). It was committed before the code, as `5c4832dfe`. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1160: a long description in the camera preview scrolls instead of pushing FORCE DESCRIBE out of the window.** The description area of the camera preview panel had a minimum height of 48 px and no maximum and no scroll, and FORCE DESCRIBE stands below it in the panel's flow. By calculation from BF-1153's probe the button left the window from the fourth line of text on, in the default place (the lower left corner) and in a place that was put at the lower edge while the text was short; the vessel cuts a description at 400 characters, about nine lines, and the page does not scroll, so what left the window could not be reached. Now the panel's greatest height is what the window has below the panel's top, read at each render; when the parts need more than that, only the description area gives way, down to its 48 px, and the text in it scrolls in a box of its own that takes the keyboard focus and is named "last description" (the arrow keys, Page Up, Page Down, Home and End scroll it), so FORCE DESCRIBE stays in the window where there is room for the other parts; when there is room, the whole text shows as before; a new description shows from its beginning and the same one, read again every two seconds, leaves the box where it was scrolled; a word longer than a line breaks; BF-1153's line stays above the box and the last real text stays whole. The picture becomes a flex item and loses the 4 px below an inline picture. Limits, as the contract states them (the figures are by calculation from BF-1153's probe): where fewer than about 338 px remain below the panel's top the button is still cut (as on the base); a summary that grows from one line to two while the panel stands at the lower edge with its description area at 48 px moves the button down by 10 px, about 1 px past the window's edge; a stored place whose top lies below the window's lower edge is outside the window, as on the base; the box is one more stop for Tab.
- **The files.** Production (1): `ui/src/components/perception/CameraPreviewPanel.tsx` (48 changed lines). Tests: 1 new file, `ui/src/components/perception/__tests__/CameraPreviewPanel.room.bf1160.test.tsx` (TA, 145 lines, 7 runs). No existing test changes and none is retired. Two paths in all, 180 insertions and 13 deletions (the commit `31a4d2e75`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `5c4832dfe`; commit 1, the code, `31a4d2e759c06f480b0c061119200189a8e149a6` (tree `4cc4b94d92d120e94946063e7dc797fdfc2255cf`; its `ui` subtree `67ccc582f1dd32250ea2b3e810dccfaec9914e19`; the two `ui/` paths). The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (no test run in its brief). The orchestrator checked the two files against the block checker's `oracle-r1b` by SHA-256 (the production file `E210B729...` and TA `44D8FA9E...`, both equal; checked 2026-12-30 05:17Z), and the commit is that tree.
- **Not changed,** as the contract's section 8 lists: the default place, the drag, a stored place, the double click and `PANEL_HEIGHT_ESTIMATE`; the panel's width, its z-order and which blocks lie over it; FORCE DESCRIBE's request, the frames, their rate and whom they reach; the reads, the counts and the rules of BF-1153's line; the camera indicator, the hearing block, Compact and Mobile; the vessel; and the files of the other items of the batch.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the commit charge read 59.9% to 60.0% at those steps, the main lane ran no gate then, and the coordination issue was read before each step). Run definitions: **A** = the new file TA; **B1** = `CameraPreviewPanel.test.tsx`, `CameraPreviewPanel.unusable.bf1153.test.tsx` and `Artifact.ad1074c.test.tsx`. **The base** is the tree of `09dbb6e33` (the detached work tree `speech-hxi-f170`; the same `ui` tree as `c517d984d`): B1 51 passed (`Artifact.ad1074c` 34, `CameraPreviewPanel` 8, `.unusable.bf1153` 9; 16.0 s, peak 588 MB, 3 act lines, all in `Artifact.ad1074c`; corrected on 2026-12-30: the first count read only the stdout log and said 0).

| Step | Result |
|---|---|
| The red table (TA over the base's code in a scratch tree at `c517d984d`, removed afterwards; 2026-12-30 07:26:19Z) | **A: 7 run, 7 failed**, exit 1 (2.8 s, peak 386 MB), as the contract says |
| `npx tsc -b` in the work tree (2026-12-30 07:24:11Z) | exit 0 (24.4 s, peak 1,436 MB) |
| Green on the candidate (07:24:56Z to about 07:25:22Z) | **A 7 passed** (3.6 s, peak 338 MB, 0 `stderr` headers); **B1 51 passed**, each file's passed, failed and skipped counts equal the base's (17.8 s, peak 610 MB), the same `not wrapped in act` lines as on the base: 3, all in `Artifact.ad1074c` (corrected on 2026-12-30: the first count read only the stdout log and said 0) |

### Campaign of record

The mutation campaign is the 13 rows of the contract's section 6 over a baseline of 7 runs (TA). It runs one process at a time through the guarded wrapper (one worker, a 1,536 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. **2026-12-30, 07:27Z to about 07:30Z: the baseline passed 7 of 7; every one of the 13 rows failed the cases its cell names and no named case passed; there were 0 restore failures and no run was killed by the cap (the peaks were 362 to 392 MB).** The record is `campaign-bf1160.json` in the lane's files; the base tree is `c517d984d`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (baseline) | none (baseline) | none | 7 passed (7) | none |
| 1 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-1, R-2 | 4 failed, 3 passed (7) | **R-1**, **R-2** |
| 2 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-1, R-2 | 4 failed, 3 passed (7) | **R-1**, **R-2** |
| 3 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-1 | 3 failed, 4 passed (7) | **R-1** |
| 4 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3 | 1 failed, 6 passed (7) | **R-3** |
| 5 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3 | 1 failed, 6 passed (7) | **R-3** |
| 6 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3 | 1 failed, 6 passed (7) | **R-3** |
| 7 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3 | 1 failed, 6 passed (7) | **R-3** |
| 8 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3 | 1 failed, 6 passed (7) | **R-3** |
| 9 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3 | 1 failed, 6 passed (7) | **R-3** |
| 10 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3, R-4 | 2 failed, 5 passed (7) | **R-3**, **R-4** |
| 11 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-3, R-4, R-5 | 3 failed, 4 passed (7) | **R-3**, **R-4**, **R-5** |
| 12 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-5 | 1 failed, 6 passed (7) | **R-5** |
| 13 | `ui/src/components/perception/CameraPreviewPanel.tsx` | R-5 | 1 failed, 6 passed (7) | **R-5** |

### Type check, the whole UI suite and the page

`npx tsc -b`: exit 0 on the candidate (above). **The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1160-bf-1161-bf-1162-the-hxi-batch-4-20261230` at `552619125` (its `ui` subtree `29f217f4bc80997c77468ac7a3a8cb166fc94bae`; against `origin/main` `0b51c7e0a`, whose `ui` subtree is `1ba740c2ceb8b174fe985cf40bd082e1acfab892`, nine `ui/` paths differ). Three shards of one worker each through the orchestrator's runner, 2026-12-30 09:38:08Z to about 10:15:36Z (each shard started after a read of the main lane's coordination issue, at the commit charge that the runner read at its start: 75%, 81.8%, 59.2%; the nightly gate's test-map capture ran beside the first two shards and until 10:15:13Z beside the third, as the record `suite-b4-nightly-end.txt` reads): **618 files, 7,615 passed and 1 skipped** (shard 1: 206 files and 2,363 passed, 539 s, peak 1,375 MB; shard 2: 206 files and 2,785 passed, 527 s, peak 1,244 MB; shard 3: 206 files and 2,467 passed and 1 skipped, 414 s, peak 1,428 MB). The base is that `ui` subtree `1ba740c2ceb8`, on which the whole-suite run of the previous batch measured **615 files, 7,591 passed and 1 skipped**; this batch adds 3 files and 24 runs (BF-1160 7 runs in its new file, BF-1161 7 runs in its new file, BF-1162 10 runs in its new file; one number in an existing case of BF-1162 changes and adds no run), and 615 + 3 and 7,591 + 24 are the measured 618 and 7,615. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30; port 5262; the project `d1280`, the full App at 1280 x 800; a fake video device with its permission prompt accepted; the lab's source made equal to each tree's by file count and SHA-1).** The probe ran through the orchestrator's runner (a CPU sampler beside it, one worker, every row run) first on the base (the detached work tree `speech-hxi-f170`; 08:37:12Z to 08:37:46Z, 33 s of Playwright, a tree peak of 2,429 MB) and then on the candidate (the slice tree; 08:38:10Z to 08:38:48Z, 37 s, a peak of 2,346 MB). **4 passed on each side, with no failed verdict, no page error and no unlisted request.** P-2 (SHORT, then LONG, in the default place): on the base FORCE DESCRIBE is not in view (its top at 848.7 px in a window of 800 px, the panel's lower edge at 874.7 px; 863 px by the contract's calculation) and the description area grows to 140.2 px; on the candidate the header, the line and FORCE DESCRIBE are in view (FORCE DESCRIBE's top at 774 px, the panel's lower edge at 800 px), the text box scrolls (68 px high over 152 px of content) and its `scrollWidth` does not exceed its `clientWidth`, the description area is 69.5 px with LONG and 48 px with SHORT, and the header, the picture, the summary and FORCE DESCRIBE are as high with LONG as with SHORT (within 0.5 px); after the press FORCE DESCRIBE has the focus, after Shift+Tab the text box has it, and after End the box stands at its end and still does after two more reads; in the low window (1280 x 300) the panel's top is 8 px, the four parts keep their heights, the area is 48 px high and FORCE DESCRIBE is cut (its top at 328.5 px), as the contract's Limits say. P-3 (the header dragged 300 px up): the panel's top is 132 px on both sides, FORCE DESCRIBE is in view (548.7 px on the base, 558.7 px on the candidate) and the text box does not scroll. P-4 (the header dragged 200 px down to the window's lower edge, then LONG): on the base FORCE DESCRIBE is not in view (its top at 866.2 px, the panel's lower edge at 892.2 px); on the candidate FORCE DESCRIBE is in view (774 px, the panel's lower edge at 800 px) and the text box scrolls. P-1 (SHORT in the default place) read as its column says on both sides. **The contract's result table, line 5 on every row: go on.** The evidence is in the lane's files (`chromium-bf1160`, the labels `bf1160-run1-base` and `bf1160-run1-cand`).

FORCE DESCRIBE's box (left, top, width x height, in px) in the four rows, as the probe recorded it (with SHORT in P-1, with LONG in the others):

| Row | Base | Candidate |
|---|---|---|
| P-1 (SHORT, the default place) | 185.7, 756.5, 113.3 x 17 | 185.7, 752.5, 113.3 x 17 |
| P-2 (LONG, the default place) | 185.7, 848.7, 113.3 x 17 | 185.7, 774, 113.3 x 17 |
| P-2, the low window (1280 x 300; the candidate only) | not taken | 185.7, 328.5, 113.3 x 17 |
| P-3 (LONG, the header dragged 300 px up) | 185.7, 548.7, 113.3 x 17 | 185.7, 558.7, 113.3 x 17 |
| P-4 (LONG, the header dragged 200 px down to the window's lower edge) | 185.7, 866.2, 113.3 x 17 | 185.7, 774, 113.3 x 17 |

### Review

- **Contract:** round 1 NOT READY (7 findings; `Size findings` 0), round 2 (a delta) NOT READY (one sentence; `Size findings` 0); each round a fresh read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`; nothing was run): **READY, no finding, `Size findings` 0**.
- **The page probe** (lab files outside the repository, not committed): three review rounds by a read-only `Diff Reviewer` on `gpt-6.1-sol`. Round 1 NOT READY (8 findings: 2 P2, 5 P3 of which one injected-only, and 1 P4; all eight repaired: the base record must be a passed run and is a hard premise, a failed settle fails, the press record says what it measured, evidence is persisted before an assertion, and the injected-only finding, that the current camera track and the preview's stream must be asserted live, was added as a hard premise because it was cheap); round 2 (a delta) NOT READY (2 ordinary P3: exact positions, since the 1/64 px unit was no authorized tolerance, and the evidence of the liveness premise; and one injected-only P3: a failure of the terminal cleanup can leave a passed base reference); round 3 (a delta) READY with no finding and `Size findings` 0. The injected-only finding is recorded: a cleanup failure after the status was persisted can leave a passed base reference, and the smallest repair is to persist the failed status before rethrowing.
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the one row of the contract's section 9: a preview place that was stored in a larger window can lie outside a smaller one, and nothing in the HXI brings it back (P4, pre-existing; the one reset, a double click on the panel's header, is then out of the window too; a larger window brings the panel back).
