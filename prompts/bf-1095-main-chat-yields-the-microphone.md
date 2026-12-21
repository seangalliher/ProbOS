# BF-1095 -- the main chat's hands-free listening pauses while a conversation or press-to-talk has the microphone (#2034 F249)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Status:** ready to build after wave 2 (BF-1025 slice 2b-4 and BF-1091) merges. Every block is written against tree `5b999c8061a3690168aa200bb33159307868251c`; none of the four files this change edits is changed by wave 2 (`git diff --stat origin/main HEAD --` over them prints nothing). If main moves an anchor line, re-anchor mechanically; ask the Architect only if a design point moves.
**Dependencies:** none in code. Wave 2 merged first (one wave at a time).
**Estimated tests:** §4.
**Save as:** `prompts/bf-1095-main-chat-yields-the-microphone.md`

## 0. Scope

**In scope (UI only):** the speech arbiter's holder observer; the main chat's offline speech-to-text capture yielding to a holder above the wake word, with a visible notice.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`;
- `wakeWord.ts`, `WakeWordIndicator.tsx`, `speechInput.ts`, `conversationController.ts`, `transformersStt.ts`, `ProfileChatTab.tsx`;
- the arbiter's grant, queue, preempt and priority rules;
- a profile's local press-to-talk capture and the wake-word indicator's park state (§9).

## 1. Problem (anchors in tree `5b999c806`)

1. While `cognitive.offline_stt_enabled` and wake-word mode are on, the main chat arms its own capture scope and submits every transcript it hears (`IntentSurface.tsx:303-326`: arm at `:309`, submit at `:310-319`).
2. It takes no arbiter lease and reads no holder. A profile's conversation open mic holds `holder: 'conversation'` at `PRIORITY_CONVERSATION` (`conversationController.ts:417-450`). The wake-word loop parks under any holder above `PRIORITY_WAKE_WORD` (`wakeWord.ts:330-333`). The main chat's capture keeps listening.
3. Each capture scope transcribes the same utterance (BF-1090's U1 and S3), so a sentence meant for the profile's agent is also submitted to the main chat (`POST /api/chat`, `IntentSurface.audioRender.test.tsx:148-149`). BF-1090's S3 (`:300-332`) pins this as its contract.

## 2. Solution (the rule is stated here only; every other mention refers to this section)

1. **The yield rule.** The main chat's hands-free capture is armed only while no arbiter holder has a priority above `PRIORITY_WAKE_WORD`. That is the wake-word loop's rule (`wakeWord.ts:330-333`). Among such holders are a conversation's open mic (`conversationController.ts:418-419`) and press-to-talk through `startListening` (`speechInput.ts:130-132`), the main chat's own mic button included (`IntentSurface.tsx:2481`).
2. **While a holder yields it** (`sttEnabled && wakeWordEnabled` and a holder above the wake word):
   - the capture is not armed, so nothing is transcribed or submitted in the main chat (S3, Y3);
   - the notice `Hands-free listening paused: <name> has the microphone.` shows, where `<name>` is `a conversation`, `press-to-talk`, or any other holder's name as the arbiter knows it (S3, Y3);
   - an utterance being transcribed for the main chat when the yield starts is cancelled, as when wake-word mode is turned off (BF-1090 U2), and the "transcribing…" preview clears at once (Y2);
   - at the release the capture is armed again and the notice clears (Y1).
3. **The wake-word loop's own holder** (`'wake_word'` at `PRIORITY_WAKE_WORD`) does not pause it (Y4).
4. **A main chat mounted while a holder yields it** never arms (Y6).
5. **With wake-word mode off,** no notice shows (Y5).
6. **The arbiter observer.** `onHolderChange(listener): () => void`.
   - It runs after an `acquire` that grants (immediate grant or preemption) and after a `release` that frees the active lease, once the state is settled. The listener reads `currentHolder()` (H1–H4).
   - A queued `acquire` and a stale `release` notify no one (H2, H4).
   - A listener that throws is skipped; the grant and the other listeners go on (H5).
   - The returned unsubscribe works (H5); `_resetForTests` clears the listeners (H6).

**Rejected:**
- A lease for the main chat's capture. The wake-word loop holds `'wake_word'` at 50 while it runs (`wakeWord.ts:366-368`, `speechInput.ts:128-147`), and an equal or lower request queues (`speechRecognitionArbiter.ts:93-102`), so the main chat would not arm while the loop runs.
- Dropping transcripts on arrival while staying armed. Each utterance would still be transcribed twice on the shared worker, and the main chat's preview would show for speech it then drops.
- Polling `currentHolder()` as `wakeWord.ts:387-399` does: a 250 ms window and a timer per mount.
- The conversation yielding to the main chat: it reverses BF-318's order.

## 3. The change

### 3.1 `ui/src/audio/speechRecognitionArbiter.ts`

**ARB-E1** (`:68-71`)

SEARCH:
```ts
let _nextLeaseId = 1;
let _activeLease: Lease | null = null;
let _activeOpts: AcquireOptions | null = null;
let _queue: QueuedRequest[] = [];
```
REPLACE:
```ts
let _nextLeaseId = 1;
let _activeLease: Lease | null = null;
let _activeOpts: AcquireOptions | null = null;
let _queue: QueuedRequest[] = [];
// BF-1095 (#2034 F249): observers of the holder (the main chat's hands-free capture yields while one is above it).
const _holderListeners = new Set<() => void>();
```

**ARB-E2** (`:122-125`)

SEARCH:
```ts
  // Promote the highest-priority queued waiter, if any survived the
  // snapshot phase (they may have self-promoted via a new acquire()).
  _promoteNext();
}
```
REPLACE:
```ts
  // Promote the highest-priority queued waiter, if any survived the
  // snapshot phase (they may have self-promoted via a new acquire()).
  _promoteNext();
  _notifyHolderChange(); // BF-1095: after the release and any promotion
}
```

**ARB-E3** (`:127-139`)

SEARCH:
```ts
/** Read-only observer (HXI / tests). */
export function currentHolder(): { holder: string; priority: number } | null {
  if (_activeLease === null) return null;
  return { holder: _activeLease.holder, priority: _activeLease.priority };
}

/** Reset all state. Tests only. */
export function _resetForTests(): void {
  _activeLease = null;
  _activeOpts = null;
  _queue = [];
  _nextLeaseId = 1;
}
```
REPLACE:
```ts
/** Read-only observer (HXI / tests). */
export function currentHolder(): { holder: string; priority: number } | null {
  if (_activeLease === null) return null;
  return { holder: _activeLease.holder, priority: _activeLease.priority };
}

/** BF-1095 (#2034 F249): run ``listener`` after an ``acquire`` that grants and after a ``release`` that frees the
 *  active lease, once the state is settled, so it reads the holder with ``currentHolder()``. A queued acquire or a
 *  stale release notifies no one. A listener that throws is skipped. Returns the unsubscribe. */
export function onHolderChange(listener: () => void): () => void {
  _holderListeners.add(listener);
  return () => { _holderListeners.delete(listener); };
}

/** Reset all state, the holder's observers included. Tests only. */
export function _resetForTests(): void {
  _activeLease = null;
  _activeOpts = null;
  _queue = [];
  _nextLeaseId = 1;
  _holderListeners.clear(); // BF-1095: an observer of one case is not the next case's
}
```

**ARB-E4** (`:150-154`)

SEARCH:
```ts
  // Fire onAcquired AFTER state is committed so handlers see
  // currentHolder() returning the new holder.
  opts.onAcquired?.(lease);
  return lease;
}
```
REPLACE:
```ts
  // Fire onAcquired AFTER state is committed so handlers see
  // currentHolder() returning the new holder.
  opts.onAcquired?.(lease);
  _notifyHolderChange(); // BF-1095: after the grant's own callback
  return lease;
}

/** Internal (BF-1095): tell every observer the holder may have changed. */
function _notifyHolderChange(): void {
  for (const listener of [..._holderListeners]) {
    try { listener(); } catch { /* Tier-2: one observer cannot stop the others or the grant */ }
  }
}
```

### 3.2 `ui/src/components/IntentSurface.tsx`

**IS-E1** (`:11-16`)

SEARCH:
```ts
import {
  armTransformersStt as armWhisperStt,
  onTransformersTranscript as onTranscript,
  onTransformersTranscribing as onTranscribing,
} from '../audio/transformersStt';
import { useSettingsStore } from '../store/useSettingsStore';
```
REPLACE:
```ts
import {
  armTransformersStt as armWhisperStt,
  onTransformersTranscript as onTranscript,
  onTransformersTranscribing as onTranscribing,
} from '../audio/transformersStt';
import {
  currentHolder as currentMicHolder,
  onHolderChange as onMicHolderChange,
  PRIORITY_WAKE_WORD,
} from '../audio/speechRecognitionArbiter';
import { useSettingsStore } from '../store/useSettingsStore';
```

**IS-E2** (`:38-39`)

SEARCH:
```ts
/* ── spring easing ── */
const spring = 'cubic-bezier(0.34, 1.56, 0.64, 1)';
```
REPLACE:
```ts
/** BF-1095 (#2034 F249): the holder the main chat's hands-free capture yields to, or null. The rule is the wake-word
 *  loop's (BF-318, `wakeWord.ts` `_startContinuousRecognition`): a holder above PRIORITY_WAKE_WORD has the microphone. */
function micHolderAboveWakeWord(): string | null {
  const holder = currentMicHolder();
  return holder !== null && holder.priority > PRIORITY_WAKE_WORD ? holder.holder : null;
}

/** BF-1095: the holder as the pause notice names it. */
function micHolderLabel(holder: string): string {
  if (holder === 'conversation') return 'a conversation';
  if (holder === 'press_to_talk') return 'press-to-talk';
  return holder; // BF-1095: named as the arbiter knows it
}

/* ── spring easing ── */
const spring = 'cubic-bezier(0.34, 1.56, 0.64, 1)';
```

**IS-E3** (`:116-118`)

SEARCH:
```ts
  );
  const [sttTranscribing, setSttTranscribing] = useState(false);
  const transporterProgress = useStore((s) => s.transporterProgress);
```
REPLACE:
```ts
  );
  const [sttTranscribing, setSttTranscribing] = useState(false);
  // BF-1095 (#2034 F249): the holder above the hands-free capture (null when none), read at the first render and at
  // every change of the arbiter's holder.
  const [micHeldBy, setMicHeldBy] = useState<string | null>(() => micHolderAboveWakeWord());
  useEffect(() => {
    setMicHeldBy(micHolderAboveWakeWord()); // BF-1095: a change between the first render and this subscription
    return onMicHolderChange(() => setMicHeldBy(micHolderAboveWakeWord()));
  }, []);
  const sttYielded = micHeldBy !== null;
  const transporterProgress = useStore((s) => s.transporterProgress);
```

**IS-E4** (`:303-305`)

SEARCH:
```ts
  useEffect(() => {
    if (!sttEnabled || !wakeWordEnabled) return;
    // BF-1090 (#1959): a capture scope of the main chat's own. The legacy domain is a profile's open mic; sharing
```
REPLACE:
```ts
  useEffect(() => {
    // BF-1095 (#2034 F249): not armed while a holder above the wake word has the microphone, so what the Captain says
    // to a conversation or by press-to-talk is neither transcribed nor submitted here; armed again at the release.
    if (!sttEnabled || !wakeWordEnabled || sttYielded) return;
    // BF-1090 (#1959): a capture scope of the main chat's own. The legacy domain is a profile's open mic; sharing
```

**IS-E5** (`:324-326`)

SEARCH:
```ts
      try { unarm(); } catch { /* Tier-2 */ }
    };
  }, [sttEnabled, wakeWordEnabled]);
```
REPLACE:
```ts
      try { unarm(); } catch { /* Tier-2 */ }
    };
  }, [sttEnabled, wakeWordEnabled, sttYielded]);
```

**IS-E6** (`:1003-1006`)

SEARCH:
```tsx
          transcribing…
        </div>
      )}
      {/* ── Bridge launcher (AD-325; AD-1202 1a: shared Button, aria-expanded,
```
REPLACE:
```tsx
          transcribing…
        </div>
      )}
      {/* BF-1095 (#2034 F249): the hands-free capture is paused while a holder above the wake word has the microphone. */}
      {sttEnabled && wakeWordEnabled && micHeldBy !== null && (
        <div
          data-testid="stt-main-chat-yielded"
          role="status"
          style={{
            position: 'fixed',
            top: 12,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 200,
            padding: '4px 12px',
            borderRadius: 12,
            background: 'rgba(20, 22, 30, 0.85)',
            border: '1px solid #666680',
            color: '#aaaabb',
            fontSize: 12,
            letterSpacing: '0.05em',
            pointerEvents: 'none',
          }}
        >
          {`Hands-free listening paused: ${micHolderLabel(micHeldBy)} has the microphone.`}
        </div>
      )}
      {/* ── Bridge launcher (AD-325; AD-1202 1a: shared Button, aria-expanded,
```

## 4. Tests (counts stated here and in §6 only)

**T1** = `ui/src/audio/__tests__/speechRecognitionArbiter.test.ts`; **T2** = `ui/src/__tests__/IntentSurface.audioRender.test.tsx`.

**T1-E1** (`:9-17`)

SEARCH:
```ts
import {
  acquire,
  release,
  currentHolder,
  _resetForTests,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_CONVERSATION,
  PRIORITY_WAKE_WORD,
} from '../speechRecognitionArbiter';
```
REPLACE:
```ts
import {
  acquire,
  release,
  currentHolder,
  _resetForTests,
  onHolderChange,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_CONVERSATION,
  PRIORITY_WAKE_WORD,
} from '../speechRecognitionArbiter';
```

**T1-E2** (`:139-144`)

SEARCH:
```ts
  it('PRIORITY_CONVERSATION constant exported for AD-747 consumer', () => {
    expect(PRIORITY_CONVERSATION).toBe(75);
    expect(PRIORITY_PRESS_TO_TALK).toBeGreaterThan(PRIORITY_CONVERSATION);
    expect(PRIORITY_CONVERSATION).toBeGreaterThan(PRIORITY_WAKE_WORD);
  });
});
```
REPLACE:
```ts
  it('PRIORITY_CONVERSATION constant exported for AD-747 consumer', () => {
    expect(PRIORITY_CONVERSATION).toBe(75);
    expect(PRIORITY_PRESS_TO_TALK).toBeGreaterThan(PRIORITY_CONVERSATION);
    expect(PRIORITY_CONVERSATION).toBeGreaterThan(PRIORITY_WAKE_WORD);
  });
});

describe('BF-1095 onHolderChange', () => {
  function watch(): Array<string | null> {
    const seen: Array<string | null> = [];
    onHolderChange(() => { seen.push(currentHolder()?.holder ?? null); });
    return seen;
  }

  it('H1 a grant notifies once, and the listener reads the new holder', () => {
    // H1: with no holder, an acquire is granted at once and its observers read the granted holder.
    const seen = watch();
    expect(currentHolder()).toBeNull();
    acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(seen).toEqual(['conversation']);
  });

  it('H2 a queued acquire notifies no one; the release that promotes it notifies once with the promoted holder', () => {
    // H2: a lower request queues behind press-to-talk; its promotion happens inside the release.
    const ptt = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    const seen = watch();
    expect(acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD })).toBeNull();
    expect(seen).toEqual([]);
    release(ptt!);
    expect(seen).toEqual(['wake_word']);
  });

  it('H3 a preempting acquire notifies once with the new holder', () => {
    // H3: a higher request preempts the wake word and is granted in the same call.
    acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD });
    const seen = watch();
    acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(seen).toEqual(['conversation']);
  });

  it('H4 a stale release notifies no one; the last release notifies with no holder', () => {
    // H4: the preempted wake word's lease is stale; releasing press-to-talk with no waiter leaves no holder.
    const stale = acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD });
    const ptt = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    const seen = watch();
    release(stale!);
    expect(seen).toEqual([]);
    release(ptt!);
    expect(seen).toEqual([null]);
  });

  it('H5 an unsubscribed listener hears nothing, and a throwing listener stops neither the grant nor the next listener', () => {
    // H5: three observers in order: one unsubscribed, one that throws, one that records.
    const removed = vi.fn();
    const off = onHolderChange(removed);
    off();
    const thrower = vi.fn(() => { throw new Error('observer failed'); });
    onHolderChange(thrower);
    const seen = watch();
    const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(lease).not.toBeNull();
    expect(thrower).toHaveBeenCalledTimes(1);
    expect(seen).toEqual(['conversation']);
    expect(removed).not.toHaveBeenCalled();
  });

  it('H6 the test reset forgets every listener', () => {
    // H6: a listener registered before the reset is not called by a later grant.
    const forgotten = vi.fn();
    onHolderChange(forgotten);
    _resetForTests();
    acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(currentHolder()?.holder).toBe('conversation');
    expect(forgotten).not.toHaveBeenCalled();
  });
});
```

**T2-E1** (`:19`)

SEARCH:
```ts
import { _resetForTests as _resetArbiter } from '../audio/speechRecognitionArbiter';
```
REPLACE:
```ts
import {
  _resetForTests as _resetArbiter,
  acquire,
  currentHolder,
  release,
  PRIORITY_CONVERSATION,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_WAKE_WORD,
  type Lease,
} from '../audio/speechRecognitionArbiter';
```

**T2-E2** (`:236-238`, inside `armOpenMic`)

SEARCH:
```ts
    const handles: OpenMicCapture[] = [];
    armConversationMode({ agentId: 'ezri', submitTranscript, onCapture: (handle) => { handles.push(handle); } });
    expect(handles).toHaveLength(1);
```
REPLACE:
```ts
    const handles: OpenMicCapture[] = [];
    // BF-1095: the arm changes the arbiter's holder, which a mounted main chat renders.
    act(() => { armConversationMode({ agentId: 'ezri', submitTranscript, onCapture: (handle) => { handles.push(handle); } }); });
    expect(handles).toHaveLength(1);
```

**T2-E3** (S1's `finally`, `:262-265`)

SEARCH:
```ts
      expect(submitTranscript).toHaveBeenCalledWith('open mic still hears', []);
      expect(capture.submissions()).toEqual([]);
    } finally {
      _resetConversationControllerForTests();
```
REPLACE:
```ts
      expect(submitTranscript).toHaveBeenCalledWith('open mic still hears', []);
      expect(capture.submissions()).toEqual([]);
    } finally {
      act(() => { _resetConversationControllerForTests(); }); // BF-1095: the release changes the holder the main chat renders
```

**T2-E4** (S3, `:300-332`; it is rewritten in place and the Y cases follow it inside the same `describe`)

SEARCH:
```tsx
  it('S3 with both armed, each owner hears its own capture and the preview follows the main chat only', async () => {
    // S3: with both armed, one utterance gives one job per owner; each transcript reaches one owner, and the main
    // chat's preview shows exactly while the main chat's own job is pending.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      const { submitTranscript, openMic } = armOpenMic();
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(2);
      expect(posted[0].captureId).not.toBe(posted[1].captureId);
      expect(screen.queryByTestId('stt-transcript-preview')).not.toBeNull();
      act(() => { capture.finish(posted[0], 'alpha'); });
      const mainChatHeardFirst = screen.queryByDisplayValue('alpha') !== null;
      expect(screen.queryByTestId('stt-transcript-preview') === null).toBe(mainChatHeardFirst);
      act(() => { capture.finish(posted[1], 'bravo'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      expect(submitTranscript).toHaveBeenCalledTimes(1);
      expect(capture.submissions()).toHaveLength(1);
      expect(new Set([
        submitTranscript.mock.calls[0][0],
        JSON.parse(String(capture.submissions()[0][1]?.body)).message,
      ])).toEqual(new Set(['alpha', 'bravo']));
    } finally {
      _resetConversationControllerForTests();
      _resetArbiter();
      capture.dispose();
    }
  });
```
REPLACE:
```tsx
  it('S3 with both armed, one utterance reaches the open mic only, and the main chat says that it yields', async () => {
    // S3 (BF-1095 changed this case; before it, both captures heard the utterance, #2034 F249): while a profile's open
    // mic holds the microphone, the main chat's capture is not armed and shows the pause notice.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      const { submitTranscript, openMic } = armOpenMic();
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      expect(screen.getByTestId('stt-main-chat-yielded').textContent)
        .toBe('Hands-free listening paused: a conversation has the microphone.');
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(1);
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      act(() => { capture.finish(posted[0], 'meant for the profile'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(submitTranscript).toHaveBeenCalledTimes(1);
      expect(submitTranscript).toHaveBeenCalledWith('meant for the profile', []);
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('meant for the profile')).toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it.each(['wake-word mode first', 'open mic first'] as const)('Y1 the pause notice clears when the open mic ends, and the main chat hears again (%s)', async (order) => {
    // Y1: the notice shows while the open mic holds the microphone; after its release the main chat's capture is armed
    // again and its utterance is submitted to the main chat.
    const capture = await setupCapture();
    try {
      const surfaceFirst = order === 'wake-word mode first';
      if (surfaceFirst) render(<IntentSurface />);
      armOpenMic();
      if (!surfaceFirst) render(<IntentSurface />);
      expect(getConversationState()).toBe('listening');
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      act(() => { disarmConversationMode(); });
      expect(getConversationState()).toBe('inactive');
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'main chat again'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toHaveLength(1);
      expect(JSON.parse(String(capture.submissions()[0][1]?.body)).message).toBe('main chat again');
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y2 a main chat utterance still being transcribed when the open mic takes the microphone is not submitted, and the preview clears', async () => {
    // Y2: the main chat's job is pending (its preview shows) when a profile's open mic is armed.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      expect(screen.queryByTestId('stt-transcript-preview')).not.toBeNull();
      armOpenMic();
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      act(() => { capture.finish(posted[0], 'spoken before the pause'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('spoken before the pause')).toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it.each<[string, number, string]>([
    ['press_to_talk', PRIORITY_PRESS_TO_TALK, 'press-to-talk'],
    ['other_capture', PRIORITY_CONVERSATION, 'other_capture'],
  ])('Y3 a holder above the wake word (%s) pauses the main chat and is named in the notice', async (holder, priority, named) => {
    // Y3: a holder above PRIORITY_WAKE_WORD, granted at once, pauses the main chat's capture until it releases.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      const leases: Lease[] = [];
      act(() => {
        const granted = acquire({ holder, priority });
        if (granted !== null) leases.push(granted);
      });
      expect(leases).toHaveLength(1);
      expect(screen.getByTestId('stt-main-chat-yielded').textContent)
        .toBe(`Hands-free listening paused: ${named} has the microphone.`);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5]); });
      expect(posted).toEqual([]);
      act(() => { release(leases[0]); });
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      act(() => { posted = capture.utterance([0.75]); });
      expect(posted).toHaveLength(1);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y4 the wake-word loop holding the arbiter does not pause the main chat', async () => {
    // Y4: the holder is the wake-word loop's own, at PRIORITY_WAKE_WORD.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      act(() => { acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD }); });
      expect(currentHolder()?.holder).toBe('wake_word');
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5]); });
      expect(posted).toHaveLength(1);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y5 with wake-word mode off, a conversation holding the microphone shows no notice', async () => {
    // Y5: wake-word mode is off before the main chat mounts; a profile's open mic then holds the microphone.
    const capture = await setupCapture();
    try {
      act(() => { useStore.setState({ wakeWordEnabled: false }); });
      render(<IntentSurface />);
      armOpenMic();
      expect(currentHolder()?.holder).toBe('conversation');
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y6 mounted while the open mic holds the microphone, the main chat never arms its capture', async () => {
    // Y6: the open mic holds the microphone before the main chat mounts; the controller arms only the legacy domain.
    const capture = await setupCapture();
    try {
      armOpenMic();
      expect(currentHolder()?.holder).toBe('conversation');
      const scopedArms = () => capture.armSpy.mock.calls.filter(([scope]) => typeof scope === 'symbol');
      expect(scopedArms()).toEqual([]);
      render(<IntentSurface />);
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      expect(scopedArms()).toEqual([]);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });
```

**Red first and green guards (test blocks on the base, no production block):**

| Case | Base | First failing assertion on the base, and why |
|---|---|---|
| H1–H6 | red | `onHolderChange is not a function`: the export does not exist |
| S3 | red | `getByTestId('stt-main-chat-yielded')` throws: no notice; the main chat stays armed |
| Y1 (both orders) | red | the notice is null where it is expected |
| Y2 | red | the preview stays: the main chat's job is still subscribed |
| Y3 (both params) | red | `getByTestId('stt-main-chat-yielded')` throws |
| Y6 | red | the notice is null after the render |
| Y4 | green | guard: the wake word's own holder pauses nothing |
| Y5 | green | guard: no notice with wake-word mode off |
| S1, S2 (with T2-E2, T2-E3) | green | unchanged assertions |

- **New test instances:** 14, of which 13 are red on the base. T1 adds 6 (H1–H6). T2 adds 8: Y1 ×2, Y2, Y3 ×2, Y4, Y5, Y6.
- **Red instances:** 13 = 6 (H) + 1 (S3) + 6 (Y1 ×2, Y2, Y3 ×2, Y6).
- S3 is rewritten in place, so its count does not change.

## 5. Enumeration (for the reviewer)

- **Production importers of the arbiter:** `Grep speechRecognitionArbiter` over `ui/src` (non-test) gives `conversationController.ts`, `wakeWord.ts`, `speechInput.ts`; this change adds `IntentSurface.tsx`.
- **Holders in production:** `Grep "holder: '|holder = '|priority = PRIORITY|PRIORITY_PRESS_TO_TALK"` (non-test) gives `wakeWord.ts:368` (`'wake_word'`), `speechInput.ts:131-132` (default `'press_to_talk'`, `PRIORITY_PRESS_TO_TALK`) and `conversationController.ts:418` (`'conversation'`).
- **Test files that mount `IntentSurface`:** `Grep "<IntentSurface" ui/src --count` lists 23 files. §7's Run B holds 12 of them; the rest run in the broad gate. Only T2 sets `offline_stt_enabled: true` and mounts it (Absence row 6).
- **Mocks:** no test file mocks the arbiter module (Absence row 3).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and each file's sha256; this is the campaign of record.

**Files:** `arb` = `speechRecognitionArbiter.ts` (H cases in T1); `is` = `IntentSurface.tsx` (S and Y cases in T2).

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| A1 | arb | `  _notifyHolderChange(); // BF-1095: after the grant's own callback` | (empty) | H1 |
| A2 | arb | `  _notifyHolderChange(); // BF-1095: after the release and any promotion` | (empty) | H2 |
| A3 | arb | `    try { listener(); } catch { /* Tier-2: one observer cannot stop the others or the grant */ }` | `    listener();` | H5 |
| A4 | arb | `  return () => { _holderListeners.delete(listener); };` | `  return () => {};` | H5 |
| A5 | arb | `  _holderListeners.clear(); // BF-1095: an observer of one case is not the next case's` | (empty) | H6 |
| I1 | is | `  return holder !== null && holder.priority > PRIORITY_WAKE_WORD ? holder.holder : null;` | `  return holder !== null && holder.priority >= PRIORITY_WAKE_WORD ? holder.holder : null;` | Y4 |
| I2 | is | `    if (!sttEnabled \|\| !wakeWordEnabled \|\| sttYielded) return;` | `    if (!sttEnabled \|\| !wakeWordEnabled) return;` | S3 |
| I3 | is | `  }, [sttEnabled, wakeWordEnabled, sttYielded]);` | `  }, [sttEnabled, wakeWordEnabled]);` | S3 |
| I4 | is | `    return onMicHolderChange(() => setMicHeldBy(micHolderAboveWakeWord()));` | `    return undefined;` | S3 |
| I5 | is | `      {sttEnabled && wakeWordEnabled && micHeldBy !== null && (` | `      {sttEnabled && micHeldBy !== null && (` | Y5 |
| I6 | is | `  if (holder === 'conversation') return 'a conversation';` | (empty) | S3 |
| I7 | is | `  if (holder === 'press_to_talk') return 'press-to-talk';` | (empty) | Y3 |
| I8 | is | `  const [micHeldBy, setMicHeldBy] = useState<string \| null>(() => micHolderAboveWakeWord());` | `  const [micHeldBy, setMicHeldBy] = useState<string \| null>(null);` | Y6 |
| I9 | is | `  return holder; // BF-1095: named as the arbiter knows it` | `  return 'press-to-talk';` | Y3 |

- Totals: 14 rows (5 arb, 9 is).
- The `\|` in the table is markdown escaping; the `old` text has a bare `|`.
- **Probe P1 (a line left without a row).** Delete `    setMicHeldBy(micHolderAboveWakeWord()); // BF-1095: a change between the first render and this subscription`, run T2, and record which cases fail. The probe's premise: `render` flushes the mount effects inside `act`, so no case changes the holder between the first render and the subscription. Record the result beside the campaign; the line stays whatever it shows.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run A (arbiter and its consumers), 12 files:** `src/audio/__tests__/speechRecognitionArbiter.test.ts`, `src/__tests__/speechInput.test.ts`, `src/__tests__/wakeWord.stateMachine.test.ts`, `src/__tests__/wakeWord.fallback.test.ts`, `src/__tests__/wakeWord.bargeIn.test.ts`, `src/audio/__tests__/wakeWord.micPermission.test.ts`, `src/audio/__tests__/conversationController.test.ts`, `src/audio/__tests__/conversationController.group.test.ts`, `src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`, `src/__tests__/conversationSttRecovery.bf1029s3.test.ts`, `src/__tests__/ProfileChatTabVoice.test.tsx`, `src/__tests__/WakeWordIndicator.test.tsx`.

**Run B (the main chat), 12 files:** `src/__tests__/IntentSurface.{audioRender,engage,commandPalette,atMention,crewPalette.ad1308,toolGrant,pickerKeyboard,imagePaste,dragDrop,selfModApprove,refusalNotAgentTurn}.test.tsx`, `src/components/shell/__tests__/ShipNav.ad1308s2b.test.tsx`.

Neither run includes `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| M1 | Builder | T1-E1, T1-E2, T2-E1 to T2-E4 | Apply them on the base; run T1 and T2. §4's red/green table must hold; any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | ARB-E1 to E4; IS-E1 to E6 | Run A, then Run B: all green | each run's counts and warning lines against the base's; sha256 of the 2 production files |
| Campaign | orchestrator | none | §6, and probe P1 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - Nothing is left to your reading.
  - If a new `not wrapped in act(...)` warning appears in Run B, report its case; do not add waits or `act` calls.
  - No `git stash`; stage by path.
- **Re-runs:** if a production file's sha256 changes after the campaign, rerun only that file's rows.

## 8. What does not change

- The arbiter's grant, queue, preempt and promotion rules (the existing T1 cases).
- The wake-word loop, its park and its indicator; `speechInput.ts`; the conversation controller and its lease.
- The main chat's capture whenever no holder above the wake word holds the arbiter (U1, U2, S1, S2, Y4).
- `transformersStt.ts`, `ProfileChatTab.tsx`, `voice.ts`.

## 9. Follow-ups

**Settled here:** #2034 F249.

**Considered, deferred (the orchestrator records them on #2034 as new items after a duplicate search; §11 step 8):**
- A profile's local press-to-talk capture arms a scope with no lease (`ProfileChatTab.tsx:3432`), so the main chat does not yield to it. A press-to-talk lease would preempt a conversation's open mic (`conversationController.ts:436-449`): a design of its own.
- `WakeWordIndicator` stays "armed" while the wake-word loop has parked under a higher holder (`wakeWord.ts:330-333`, `:369-376`). With offline speech-to-text on, this change's notice covers that state; without it, nothing shows the park.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1095 (#2034 F249), UI only. While offline speech-to-text and wake-word mode are on, the main chat's hands-free capture is not armed while a speech-arbiter holder above the wake word (a conversation's open mic, press-to-talk) has the microphone, and a notice says so. The arbiter gains a holder observer. Contract: `prompts/bf-1095-main-chat-yields-the-microphone.md`, section 2.
>
> **Verify these properties:**
> 1. `onHolderChange` notifies after a grant and after a release that frees the active lease, with the state settled. It notifies no one for a queued acquire or a stale release. A throwing listener is skipped, unsubscribe works, and the test reset clears the listeners (H1–H6). Grant, queue and preempt behaviour is unchanged.
> 2. The main chat's capture yields exactly under §2.1's rule, which is the wake-word loop's (`wakeWord.ts:330-333`), and not to the loop's own holder (S3, Y3, Y4).
> 3. While it yields, nothing is transcribed or submitted in the main chat, the notice names the holder, and a pending transcription is cancelled with its preview cleared. At the release it re-arms and the notice clears; a main chat mounted while a holder yields it never arms; there is no notice with wake-word mode off (S3, Y1–Y3, Y5, Y6).
> 4. The rewritten S3 states its own premise and what changed. S1 and S2 keep their assertions.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:** `grep -c -F "### BF-1095 -- " DECISIONS.md` prints 0, and the BF enumeration still gives BF-1095 as free.

1. **This prompt:** append `## Build notes` with M1's results, M2's counts, the campaign of record with probe P1's result, and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open` (see BF-1090's §11): `**BF-1095 (<date>), #2034 F249 -- the main chat's hands-free listening pauses while a conversation or press-to-talk has the microphone.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F249 of #2034 repaired";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1095 -- the main chat's hands-free listening pauses while a conversation or press-to-talk has the microphone (<date>, #2034 F249)
   - **The rule.** The main chat's offline speech-to-text capture follows the wake-word loop's BF-318 rule: it is armed only while no speech-arbiter holder above PRIORITY_WAKE_WORD holds the microphone. While one does, the main chat shows "Hands-free listening paused: <holder> has the microphone.", transcribes nothing and submits nothing; a pending transcription is cancelled, as when wake-word mode is turned off. It re-arms at the release. The arbiter gains `onHolderChange`.
   - **Why.** #2034 F249: with wake-word mode on, a sentence meant for a profile's conversation was also submitted to the main chat.
   - **Not covered.** A profile's local press-to-talk capture, which takes no lease; the wake-word indicator's silent park.
   - **Rejected.** A lease for the main chat (it would queue behind the wake-word loop's own lease); dropping transcripts on arrival (double transcription, a false preview); polling the holder.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. None was examined, and no Speech and voice row is overdue on 2026-12-20.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path, its message ending with `Refs #2034`. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1095 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub).**
   - In comment `7872271647`, change F249's `- [ ]` to `- [x]` in place and add: `  - Done: repaired by BF-1095 in pull request #<n> (merge commit `<sha>`, <date>). The main chat's hands-free capture now yields to a speech-arbiter holder above the wake word and says so. Contract: `prompts/bf-1095-main-chat-yields-the-microphone.md`.`
   - File §9's two deferrals as new items on #2034, after a duplicate search, under its filing policy.

## 12. PR text rules and the live check

**Title:** `HXI voice: the main chat's hands-free listening pauses while a conversation has the microphone` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect: the main chat yields under BF-318's priority order, by observing the arbiter rather than taking a lease, and shows a notice.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`, also run over the title and the body, prints nothing.

**The live check (the Captain's actions, after the merge).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. **The audio loop:** `perception.vad_engagement_enabled` is true in the live configuration (`ui/src/App.tsx:112-115`).
3. **Offline speech-to-text:** `cognitive.offline_stt_enabled` is true (`IntentSurface.tsx:114-116`).
4. **The local speech model** is loaded, as in slice 2b-4's live check, prerequisite 4.
5. **Wake-word listening on:** Bridge, Environment, the wake-word toggle (title "Enable wake-word listening", `BridgeEnvironment.tsx:262-265`).
6. **A 1:1 chat** with a crew member (for example Ezri) open in its profile, with Conversation mode off at the start.

Steps:
1. Say "Main chat check one." Expected: it is sent in the main chat (it shows in the main chat's history), and no pause notice is shown.
2. In Ezri's chat, right-click the mic and pick **Conversation mode**. Expected: "Hands-free listening paused: a conversation has the microphone." appears at the top centre.
3. Say "Ezri, main chat pause check." Expected: it appears once in Ezri's thread; nothing appears in the main chat's input or history; no "transcribing…" pill shows.
4. Turn Conversation mode off. Expected: the notice clears. Say "Main chat check two." Expected: it is sent in the main chat.
5. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 4 as expected | BF-1095 holds |
| Step 1: nothing in the main chat | check prerequisites 2 to 5; the steps say nothing about this change |
| Step 2: no notice | defect: paste on #2034 |
| Step 3: the sentence also in the main chat | defect |
| Step 3: the sentence not in Ezri's thread | check prerequisite 4; if it holds, paste on #2034 (the conversation's capture is unchanged by this change) |
| Step 4: the notice stays, or "Main chat check two." is not sent | defect |

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `ui/src/audio/speechRecognitionArbiter.ts`, `ui/src/components/IntentSurface.tsx`, the two §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case, and records probe P1's result.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1095 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [Android, "Respecting Audio Focus"](https://android-developers.googleblog.com/2013/08/respecting-audio-focus.html?hl=en): on a transient loss an app suspends its use of audio until focus returns, and may keep its resources. **Absorbed:** the capture pauses while held and re-arms at the release, and the model stays resident (`transformersStt.ts:835-837`).
- [W3C Audio Session](https://w3c.github.io/audio-session/) and [MDN `AudioSession.state`](https://developer.mozilla.org/en-US/docs/Web/API/AudioSession/state): an `interrupted` state that is visible to the page. **Absorbed** as a visible paused state. The API is **not adopted**: it is page-level and experimental, and this conflict is between two captures inside one page.
- `docs/research/reference-projects.md`, judged on 2026-12-20: no Speech and voice row is overdue.
- Internal: BF-318 (the arbiter; the wake word yields), AD-705 and AD-705a (wake-word mode and offline speech-to-text), BF-320 (cheap re-arm), BF-1090 (capture scopes; U2's cancel).
- Blind spots settled: a mount while held (Y6); the loop's own holder (Y4); a transcription in flight at the yield (Y2); a holder with no label (Y3). Deferred: §9.

## 15. Verified Against Codebase (2026-12-20, base: `5b999c8061a3690168aa200bb33159307868251c`, wave 2 merged with `origin/main` `56a086f07`)

```
git diff --stat origin/main HEAD -- ui/src/components/IntentSurface.tsx ui/src/audio/speechRecognitionArbiter.ts ui/src/__tests__/IntentSurface.audioRender.test.tsx ui/src/audio/__tests__/speechRecognitionArbiter.test.ts
  (nothing)
speechRecognitionArbiter.ts (Read): 29-31 priorities; 68-71 module state; 83-103 acquire (93-102 equal or lower queues); 107-125 release (122-124 promote); 128-131 currentHolder; 134-139 reset; 142-154 _grantSync (152 onAcquired); 157-162 preempt; 166-186 promote
IntentSurface.tsx (Read): 3 useState/useEffect import; 11-15 transformersStt import; 16 useSettingsStore; 38-39 spring; 111 wakeWordEnabled; 114-116 sttEnabled; 117 sttTranscribing; 303-326 the STT effect (304 gate, 309 arm, 310-319 submit, 320 transcribing, 324 unarm, 326 deps); 983-1005 the preview (1003 text); 1006 Bridge launcher comment; 2472-2487 the mic button's startListening
grep -c -F "spring easing" IntentSurface.tsx -> 1; grep -n -F "try { unarm(); } catch" -> 324; grep -n -F "transcribing…" -> 1003
conversationController.ts (Read; a file wave 2 changes): 50-54 arbiter import; 417-450 acquire 'conversation' at PRIORITY_CONVERSATION (436-449 onPreempted tears down); 931-933 release; 940-953 test reset releases the lease
wakeWord.ts (Read): 330-333 park under a holder above PRIORITY_WAKE_WORD; 366-368 priority and holder 'wake_word'; 369-376 onPreempted; 387-399 the 250 ms poll
speechInput.ts (Read): 128-147 acquire; 131-132 default 'press_to_talk' at PRIORITY_PRESS_TO_TALK
transformersStt.ts (Read): 266-268 _isArmed; 835-837 arm reuses the resident worker; 841-874 arm; 910-919 unsubscribe emits a terminal false
ProfileChatTab.tsx (Read; a file wave 2 changes): 3432 local press-to-talk arms a scope with no lease
BridgeEnvironment.tsx (Grep): 262-265 the wake-word toggle
App.tsx (Grep): 112-115 perception.vad_engagement_enabled
IntentSurface.audioRender.test.tsx (Read): 19 arbiter import; 40-119 setupCapture (77 armSpy, 84 wakeWordEnabled true); 233-240 armOpenMic; 242-269 S1; 271-298 S2; 300-332 S3; 333 describe end
speechRecognitionArbiter.test.ts (Read): 9-17 import; 19-21 beforeEach reset; 139-144 last case and describe end
ui/src/test/setup.ts (Read): no global reset of the speech-recognition arbiter
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1433; NEXT: AD-1434 (unused: this is a BF)
```

### Absence Verified (2026-12-20, tree `5b999c806`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | None of the new names exists yet | `Grep "onHolderChange\|stt-main-chat-yielded\|Hands-free listening\|_holderListeners" ui --count` | 0 occurrences | yes |
| 2 | The main chat takes no lease | `Grep "armWhisperStt\|sttEnabled && wakeWordEnabled\|acquire\|release\|arbiter\|Arbiter" IntentSurface.tsx` | `:12`, `:306` (the word "release" in a comment), `:309` | yes |
| 3 | No test file mocks the arbiter module | `Grep "vi\.mock\([^)]*(speechRecognitionArbiter\|wakeWord)" ui/src` | `MicPermissionHint.test.tsx:10`, `useMeetingMic.test.tsx:35`, `IntentSurface.engage.test.tsx:16`: all mock `wakeWord` | yes |
| 4 | Production holders above the wake word are press-to-talk and the conversation | `Grep "holder: '\|holder = '\|priority = PRIORITY\|PRIORITY_PRESS_TO_TALK"` (non-test) | `wakeWord.ts:368`, `speechInput.ts:131-132`, `conversationController.ts:418` (and comment and declaration lines in the arbiter) | yes |
| 5 | No `?raw` import names either production file, and no test cites their lines | `Grep "(IntentSurface\|speechRecognitionArbiter)(\.tsx?)?\?raw"`; `Grep "IntentSurface\.tsx:\d\|speechRecognitionArbiter\.ts:\d"` | nothing; nothing | yes |
| 6 | T2 is the only file that mounts the main chat with offline speech-to-text on | `Grep "offline_stt_enabled: true" ui/src -l`; `Grep "IntentSurface\|wakeWordEnabled\|speechRecognitionArbiter\|acquire\(" CameraLiveIndicator.bf1011.test.tsx` | T2 and `CameraLiveIndicator.bf1011.test.tsx`; nothing in the second | yes |
| 7 | `ProfileChatTab.tsx` imports nothing from the arbiter | `Grep speechRecognitionArbiter ui/src` | non-test hits: `conversationController.ts`, `wakeWord.ts`, `speechInput.ts` | yes |
| 8 | Wave 2 changes none of the four files | `git diff --stat origin/main HEAD -- <the four files>` | nothing | yes |

## Self-audit of this contract's own sentences

- Each "every", "only" and "none" above names its command (§5, Absence rows 3, 4, 6 and 7) or a case.
- §2.2's routes match §9 and §11: the two deferrals go to #2034 as new items, in §9 and in §11 step 8.
- The live-check rows name their steps.
- The commit endings (§12) agree with the documents commit (§11 step 7).
