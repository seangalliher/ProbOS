# BF-1095 -- the main chat's hands-free listening pauses while a conversation or press-to-talk has the microphone (#2034 F249)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (round-1 review repairs F1 to F6; candidate c1 `9dac5f543`)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (round-2 review repairs R1 to R3; candidate c2 `cd07df966`)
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

1. While `cognitive.offline_stt_enabled` and wake-word mode are on, the main chat arms its own capture scope and submits every non-empty transcript it hears (an empty one returns at `:312`) (`IntentSurface.tsx:303-326`: arm at `:309`, submit at `:310-319`).
2. It takes no arbiter lease and reads no holder. A profile's conversation open mic holds `holder: 'conversation'` at `PRIORITY_CONVERSATION` (`conversationController.ts:417-450`). The wake-word loop parks under any holder above `PRIORITY_WAKE_WORD` (`wakeWord.ts:330-333`). The main chat's capture keeps listening.
3. Each capture scope transcribes the same utterance (BF-1090's U1 and S3), so a sentence meant for the profile's agent is also submitted to the main chat (`POST /api/chat`, `IntentSurface.audioRender.test.tsx:148-149`). BF-1090's S3 (`:300-332`) pins this as its contract.

## 2. Solution (where another section's wording differs, this section governs)

1. **The yield rule.** The main chat's hands-free capture is armed only while no arbiter holder has a priority above `PRIORITY_WAKE_WORD`. That is the wake-word loop's rule (`wakeWord.ts:330-333`). The arming follows the main chat's render of the holder; item 2 says what follows the render and what acts at the grant itself. Among such holders are a conversation's open mic (`conversationController.ts:418-419`) and press-to-talk through `startListening` (`speechInput.ts:130-132`), the main chat's own mic button included (`IntentSurface.tsx:2481`).
2. **While a holder yields it** (`sttEnabled && wakeWordEnabled` and a holder above the wake word):
   - the capture is not armed, so nothing is transcribed or submitted from it in the main chat (S3, Y3);
   - the notice `Hands-free listening paused: <name> has the microphone.` shows, where `<name>` is `a conversation`, `press-to-talk`, or any other holder's name as the arbiter knows it (S3, Y3);
   - an utterance being transcribed for the main chat when the yield starts is cancelled, as when wake-word mode is turned off (BF-1090 U2), and the "transcribing…" preview clears at once (Y2);
   - a render that sees no such holder clears the notice and, with both modes still on, arms the capture again (Y1).
   - **The four bullets above follow the main chat's render:** each render of the main chat acts on the holder it sees, so the first three take effect at a render that sees the holder and the fourth at a render that sees none. A lease granted and released before the main chat next renders (for example, both inside one task) shows no notice and disarms and cancels nothing (Y9 for the notice); an utterance being transcribed across it is judged at its delivery by the next bullet, like any other.
   - **The two delivery checks act at the grant itself,** a grant being one that the arbiter's observers see (§2.6). A transcript of the main chat's capture is shown and submitted only if no holder above the wake word holds the microphone when it is delivered (Y7). Its 50 ms submit then goes out only if no such holder has been granted since the delivery, whether or not that holder still holds the microphone when the 50 ms end (Y8, Y9). A dropped submit leaves its text in the input, unsent, until the Captain edits, sends or clears it or a later transcript replaces it.
   - **A lease released inside its own grant callback is not a grant to these checks.** Both of the arbiter's notifications for it run after that release (§2.6), so no observer sees it. Among such leases: a press-to-talk start whose `recognition.start()` throws (`speechInput.ts:249-253`, whose `cancel()` releases the lease at `:165`, inside `onAcquired`), and the stale-grant guards (`speechInput.ts:133-136`, `conversationController.ts:420-430`). Such a lease captured no audio, and a submit pending across it goes out.
   - **A mode switched during a lease takes effect at the main chat's next render, as a grant does, and each render acts on the modes it sees.** A render that sees offline speech-to-text or wake-word mode off shows no notice and leaves the capture unarmed, whether or not a holder holds, as with that mode off before this change. A render that sees both modes on and a holder above the wake word shows the notice and leaves the capture unarmed. A switch undone before the main chat renders changes neither the notice nor the capture. S1 shows the capture unarmed after wake-word mode is switched off under a holder (one job, the open mic's); the rest is by reading `IntentSurface.tsx:340`, `:365` and `:1046`, and no case pins it.
3. **The wake-word loop's own holder** (`'wake_word'` at `PRIORITY_WAKE_WORD`) does not pause it (Y4).
4. **A main chat mounted while a holder yields it** does not arm until the release (Y6; the release is Y1's open-mic-first order).
5. **With wake-word mode off,** no notice shows (Y5).
6. **The arbiter observer.** `onHolderChange(listener): () => void`.
   - It runs after an `acquire` that grants (immediate grant or preemption) and after a `release` that frees the active lease, once the state is settled. The listener reads `currentHolder()` (H1–H4).
   - A queued `acquire` and a stale `release` notify no one (H2, H4).
   - A listener that throws is skipped; the grant and the other listeners go on. The failure is reported once per page with a fixed text and the thrown value (log-and-degrade, BF-1091's pattern for the barge-in detector's callbacks) (H5, H7). The report is best effort: a console that throws is ignored, so the grant, the release and the other listeners still go on (H8).
   - The returned unsubscribe works (H5); `_resetForTests` clears the listeners and the report's latch (H6, H7).
   - It is a level signal, not a stream of transitions: a listener reads `currentHolder()` and may run more than once for one change, for example when a grant's own callback releases the lease (the stale-grant guards at `conversationController.ts:420-430` and `speechInput.ts:133-136`). Both of those runs come after that release, so no listener sees a lease that its own grant callback released (§2.2). The one listener, the main chat's, sets React state and counts the runs that see a holder above the wake word; its consumer asks only whether the count moved, so neither depends on how many runs one change makes. No case pins the count.
7. **Scope of the guarantee.** Items 1 to 5 govern the main chat's offline speech-to-text capture. The main chat's press-to-talk submit and the AD-705 wake-phrase submit (`onWake` in the main chat's wake-word effect) are not this capture's; the second is gated by the wake-word loop's own BF-318 park and is unchanged here (§9).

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
let _holderListenerFailureReported = false; // BF-1095: a throwing observer is reported once per page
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
 *  stale release notifies no one. A listener that throws is skipped and reported once per page. It is a level signal:
 *  a listener may run more than once for one change (a grant's own callback that releases), and no listener sees a
 *  lease that its own grant callback released, since both runs come after that release. Returns the unsubscribe. */
export function onHolderChange(listener: () => void): () => void {
  _holderListeners.add(listener);
  return () => { _holderListeners.delete(listener); };
}

/** Reset all state, the holder's observers and their failure report included. Tests only. */
export function _resetForTests(): void {
  _activeLease = null;
  _activeOpts = null;
  _queue = [];
  _nextLeaseId = 1;
  _holderListeners.clear(); // BF-1095: an observer of one case is not the next case's
  _holderListenerFailureReported = false; // BF-1095: the once-per-page report, for test order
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

/** Internal (BF-1095): tell every observer the holder may have changed. A listener that throws is skipped, so the
 *  others and the grant go on, and is reported once per page (log-and-degrade, as BF-1091 reports the barge-in
 *  detector's callbacks). The report is best effort: a console that throws is ignored, so it cannot undo the grant or
 *  the release or skip the other observers. The text is fixed and holds no audio, no transcript and no agent id; the
 *  second argument is the thrown value, passed as it is. */
function _notifyHolderChange(): void {
  for (const listener of [..._holderListeners]) {
    try { listener(); } catch (err) { _reportHolderListenerFailure(err); } // BF-1095: the others and the grant go on
  }
}

function _reportHolderListenerFailure(err: unknown): void {
  if (_holderListenerFailureReported) return;
  _holderListenerFailureReported = true;
  try { console.warn('[voice] BF-1095: a speech-arbiter holder observer failed; the grant and the other observers went on, and that observer may show a stale holder.', err); } catch { /* BF-1095: best effort; a failing console must not undo the grant or skip the other observers */ }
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
  // BF-1095: the arbiter's notifications that saw a holder above the wake word, counted as they run; a pending
  // hands-free submit is dropped when the count moves, even if that holder released before React rendered it.
  const micGrantsSeenRef = useRef(0);
  useEffect(() => {
    setMicHeldBy(micHolderAboveWakeWord()); // BF-1095: a change between the first render and this subscription
    return onMicHolderChange(() => {
      const heldBy = micHolderAboveWakeWord();
      if (heldBy !== null) micGrantsSeenRef.current += 1; // BF-1095: counted inside the arbiter's notification, before React renders
      setMicHeldBy(heldBy);
    });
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
    // BF-1095 (#2034 F249): not armed while sttYielded, i.e. while the rendered state shows a holder above the wake
    // word. The rule and its delivery checks: BF-1095 in DECISIONS.md.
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

**IS-E7** (`:310-319`, the transcript listener inside IS-E4's effect; it does not overlap IS-E4 or IS-E5)

SEARCH:
```ts
    const unsubTranscript = onTranscript((text: string) => {
      const trimmed = (text || '').trim();
      if (!trimmed) return;
      setActive(true);
      setInput(trimmed);
      setTimeout(() => {
        const form = inputRef.current?.closest('form');
        if (form) form.requestSubmit();
      }, 50);
    }, scope);
```
REPLACE:
```ts
    const unsubTranscript = onTranscript((text: string) => {
      const trimmed = (text || '').trim();
      if (!trimmed) return;
      if (micHolderAboveWakeWord() !== null) return; // BF-1095: delivered after the grant, before this effect's cleanup
      setActive(true);
      setInput(trimmed);
      const grantsAtDelivery = micGrantsSeenRef.current; // BF-1095: a holder granted after this drops the submit
      setTimeout(() => {
        if (micGrantsSeenRef.current !== grantsAtDelivery) return; // BF-1095: a holder was granted within the 50 ms; unsent
        const form = inputRef.current?.closest('form');
        if (form) form.requestSubmit();
      }, 50);
    }, scope);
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
  const HOLDER_OBSERVER_FAILED = '[voice] BF-1095: a speech-arbiter holder observer failed; the grant and the other observers went on, and that observer may show a stale holder.';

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

  it('H5 an unsubscribed listener hears nothing, and a throwing listener stops neither the grant nor the next listener and is reported', () => {
    // H5: three observers in order: one unsubscribed, one that throws, one that records. The throw is reported once
    // with the fixed text and the thrown value (log-and-degrade, BF-1091's pattern).
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const removed = vi.fn();
      const off = onHolderChange(removed);
      off();
      const failure = new Error('observer failed');
      const thrower = vi.fn(() => { throw failure; });
      onHolderChange(thrower);
      const seen = watch();
      const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      expect(lease).not.toBeNull();
      expect(thrower).toHaveBeenCalledTimes(1);
      expect(seen).toEqual(['conversation']);
      expect(removed).not.toHaveBeenCalled();
      expect(warn).toHaveBeenCalledTimes(1);
      expect(warn).toHaveBeenCalledWith(HOLDER_OBSERVER_FAILED, failure);
    } finally {
      warn.mockRestore();
    }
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

  it('H7 a throwing listener is reported once per page, and the test reset reports it again', () => {
    // H7: the same observer throws at a grant and at its release; only the first is reported until the reset.
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const thrower = () => { throw new Error('observer failed again'); };
      onHolderChange(thrower);
      const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      release(lease!);
      expect(currentHolder()).toBeNull();
      expect(warn).toHaveBeenCalledTimes(1);
      _resetForTests();
      onHolderChange(thrower);
      acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      expect(warn).toHaveBeenCalledTimes(2);
    } finally {
      warn.mockRestore();
    }
  });

  it('H8 a console that throws while reporting stops neither the grant, the release nor the next listener', () => {
    // H8: the report is best effort. The warning sink itself throws, first at a grant and then, after the reset, at a
    // release; each call returns, the state is settled, and the later observer reads the holder.
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => { throw new Error('console failed'); });
    try {
      onHolderChange(() => { throw new Error('observer failed'); });
      const granted = watch();
      const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      expect(lease).not.toBeNull();
      expect(currentHolder()?.holder).toBe('conversation');
      expect(granted).toEqual(['conversation']);
      expect(warn).toHaveBeenCalledTimes(1);
      _resetForTests();
      const held = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      onHolderChange(() => { throw new Error('observer failed at the release'); });
      const released = watch();
      release(held!);
      expect(currentHolder()).toBeNull();
      expect(released).toEqual([null]);
      expect(warn).toHaveBeenCalledTimes(2);
    } finally {
      warn.mockRestore();
    }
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
  it('S3 with the open mic armed, one utterance reaches the open mic only, and the main chat says that it yields', async () => {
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

  it('Y7 a transcript delivered after a holder takes the microphone, before the main chat re-renders, is neither shown nor submitted', async () => {
    // Y7: the grant and the main chat's transcript arrive in one act, so React has not yet run the capture's cleanup
    // when the transcript is delivered (the worker's message is delivered synchronously).
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      act(() => {
        acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
        capture.finish(posted[0], 'heard as the pause began');
      });
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      expect(screen.queryByDisplayValue('heard as the pause began')).toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y8 a transcript delivered before a holder takes the microphone is not submitted when the holder takes it within the 50 ms', async () => {
    // Y8: the transcript is in the main chat's input and its 50 ms submit is pending when press-to-talk takes the
    // microphone; the text stays in the input, unsent.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'said before the pause'); });
      expect(screen.queryByDisplayValue('said before the pause')).not.toBeNull();
      act(() => { acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK }); });
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('said before the pause')).not.toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y9 a holder granted and released within the 50 ms still stops the pending submit, and leaves no notice', async () => {
    // Y9: the transcript is in the main chat's input with its 50 ms submit pending; press-to-talk is granted and
    // released in one act, so no holder is left when the 50 ms end. The text stays in the input, unsent.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'said before a short lease'); });
      expect(screen.queryByDisplayValue('said before a short lease')).not.toBeNull();
      const leases: Lease[] = [];
      act(() => {
        const granted = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
        if (granted !== null) { leases.push(granted); release(granted); }
      });
      expect(leases).toHaveLength(1);
      expect(currentHolder()).toBeNull();
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('said before a short lease')).not.toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });
```

**T2-E5** (S1's opening comment; comments only; at c5 `:253-254`)

SEARCH:
```ts
    // S1: with the main chat's wake-word capture and a profile's open mic both armed, turning wake-word mode off
    // leaves the open mic's capture hearing, and its utterance is submitted.
```
REPLACE:
```ts
    // S1: with a profile's open mic armed and the main chat's wake-word capture yielded to it (BF-1095), turning
    // wake-word mode off leaves the open mic's capture hearing, and its utterance is submitted.
```

**T2-E6** (S2's opening comment; comments only; at c5 `:282-283`)

SEARCH:
```ts
    // S2: with both armed, the open mic's release leaves the main chat's wake-word capture hearing, and its
    // utterance is submitted to the main chat.
```
REPLACE:
```ts
    // S2: with a profile's open mic armed and the main chat's wake-word capture yielded to it (BF-1095), the main
    // chat's capture hears again after the open mic's release, and its utterance is submitted to the main chat.
```

**Red first and green guards.** "Base" = the test blocks on the base with no production block. "c2" = this round's test blocks on candidate c2 (`refs/review/bf1095-c2`, `cd07df966`) with c2's production files (§7 D3). Round 2's red-on-c1 set is recorded below and in §7 D1.

| Case | Base | c2 | First failing assertion, and why |
|---|---|---|---|
| H1–H7 | red | green | base: `onHolderChange is not a function`: the export does not exist |
| H8 | red | red | base: as H1; c2: the first `acquire` throws `console failed`: c2's report calls `console.warn` unguarded inside the catch |
| S3 | red | green | base: `getByTestId('stt-main-chat-yielded')` throws: no notice; the main chat stays armed |
| Y1 (both orders) | red | green | base: the notice is null where it is expected |
| Y2 | red | green | base: the preview stays: the main chat's job is still subscribed |
| Y3 (both params) | red | green | base: `getByTestId('stt-main-chat-yielded')` throws |
| Y6 | red | green | base: the notice is null after the render |
| Y7 | red | green | base: the notice is null |
| Y8 | red | green | base: the notice is null |
| Y9 | red | red | base and c2: one `/api/chat` submission: the base has no fence, and c2's 50 ms timer reads the holder when it fires, after the lease is gone |
| Y4 | green | green | guard: the wake word's own holder pauses nothing |
| Y5 | green | green | guard: no notice with wake-word mode off |
| S1, S2 (with T2-E2, T2-E3; comments T2-E5, T2-E6) | green | green | unchanged assertions; T2-E5 and T2-E6 change their opening comments only |

- **New test instances** (from the table): 19 = T1's 8 (H1–H8) + T2's 11 (Y1 ×2, Y2, Y3 ×2, Y4, Y5, Y6, Y7, Y8, Y9).
- **Red on the base:** 18 = 17 new (H1–H8, Y1 ×2, Y2, Y3 ×2, Y6, Y7, Y8, Y9) + the rewritten S3. Y4 and Y5 are green guards.
- **Red on c2 (D3):** 2 = H8, Y9.
- **Red on c1 (round 2's D1, recorded):** 4 = H5, H7, Y7, Y8.
- S3 is rewritten in place (and H5 in round 2), so neither changes a count.

## 5. Enumeration (for the reviewer)

- **Production importers of the arbiter:** `Grep speechRecognitionArbiter` over `ui/src` (non-test) gives `conversationController.ts`, `wakeWord.ts`, `speechInput.ts`; this change adds `IntentSurface.tsx`.
- **Holders in production:** `Grep "holder: '|holder = '|priority = PRIORITY|PRIORITY_PRESS_TO_TALK"` (non-test) gives `wakeWord.ts:368` (`'wake_word'`), `speechInput.ts:131-132` (default `'press_to_talk'`, `PRIORITY_PRESS_TO_TALK`) and `conversationController.ts:418` (`'conversation'`).
- **Test files that mount `IntentSurface`:** `Grep "<IntentSurface" ui/src --count` lists 23 files: `ui/src/App.tsx` (production) and 22 test files that mount it directly. One more test file mounts it through `<App />`: `Artifact.ad1074c.test.tsx:394` (Absence row 11). Its fixture sets `snapshot: null` and `wakeWordEnabled: false` (`:364-369`), so it never arms the hands-free capture. §7's Run B holds 12 of the 22 direct ones; the rest, and the App mount, run in the broad gate. Only T2 sets `offline_stt_enabled: true` and mounts it (Absence row 6).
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
| A3 | arb | `    try { listener(); } catch (err) { _reportHolderListenerFailure(err); } // BF-1095: the others and the grant go on` | `    listener();` | H5 |
| A4 | arb | `  return () => { _holderListeners.delete(listener); };` | `  return () => {};` | H5 |
| A5 | arb | `  _holderListeners.clear(); // BF-1095: an observer of one case is not the next case's` | (empty) | H6 |
| A6 | arb | `  try { console.warn('[voice] BF-1095: a speech-arbiter holder observer failed; the grant and the other observers went on, and that observer may show a stale holder.', err); } catch { /* BF-1095: best effort; a failing console must not undo the grant or skip the other observers */ }` | (empty) | H5 |
| A7 | arb | `  _holderListenerFailureReported = true;` | (empty) | H7 |
| A8 | arb | `  _holderListenerFailureReported = false; // BF-1095: the once-per-page report, for test order` | (empty) | H7 |
| A9 | arb | `  try { console.warn('[voice] BF-1095: a speech-arbiter holder observer failed; the grant and the other observers went on, and that observer may show a stale holder.', err); } catch { /* BF-1095: best effort; a failing console must not undo the grant or skip the other observers */ }` | `  console.warn('[voice] BF-1095: a speech-arbiter holder observer failed; the grant and the other observers went on, and that observer may show a stale holder.', err);` | H8 |
| I1 | is | `  return holder !== null && holder.priority > PRIORITY_WAKE_WORD ? holder.holder : null;` | `  return holder !== null && holder.priority >= PRIORITY_WAKE_WORD ? holder.holder : null;` | Y4 |
| I2 | is | `    if (!sttEnabled \|\| !wakeWordEnabled \|\| sttYielded) return;` | `    if (!sttEnabled \|\| !wakeWordEnabled) return;` | S3 |
| I3 | is | `  }, [sttEnabled, wakeWordEnabled, sttYielded]);` | `  }, [sttEnabled, wakeWordEnabled]);` | S3 |
| I4 | is | `      setMicHeldBy(heldBy);` | (empty) | S3 |
| I5 | is | `      {sttEnabled && wakeWordEnabled && micHeldBy !== null && (` | `      {sttEnabled && micHeldBy !== null && (` | Y5 |
| I6 | is | `  if (holder === 'conversation') return 'a conversation';` | (empty) | S3 |
| I7 | is | `  if (holder === 'press_to_talk') return 'press-to-talk';` | (empty) | Y3 |
| I8 | is | `  const [micHeldBy, setMicHeldBy] = useState<string \| null>(() => micHolderAboveWakeWord());` | `  const [micHeldBy, setMicHeldBy] = useState<string \| null>(null);` | Y6 |
| I9 | is | `  return holder; // BF-1095: named as the arbiter knows it` | `  return 'press-to-talk';` | Y3 |
| I10 | is | `      if (micHolderAboveWakeWord() !== null) return; // BF-1095: delivered after the grant, before this effect's cleanup` | (empty) | Y7 |
| I11 | is | `        if (micGrantsSeenRef.current !== grantsAtDelivery) return; // BF-1095: a holder was granted within the 50 ms; unsent` | (empty) | Y8 |
| I12 | is | `      if (heldBy !== null) micGrantsSeenRef.current += 1; // BF-1095: counted inside the arbiter's notification, before React renders` | (empty) | Y9 |
| I13 | is | `      const grantsAtDelivery = micGrantsSeenRef.current; // BF-1095: a holder granted after this drops the submit` | `      const grantsAtDelivery = -1;` | Y1 |

- Totals (from the table): 22 rows (9 arb, 13 is). A6 and A9 share one `old` line, which still prints 1.
- The two delivery checks cover different windows, so each row has its own killer. Under I10, Y7's transcript reaches the input (its input assertion, made before the timers run, fails), and its count was taken after the grant, so its submit also goes out. Under I11 nothing reads at the timer, so Y8 submits with the holder still holding. Under I12 the count never moves, so Y9 (and Y8) submit. Under I13 every pending submit is dropped, so Y1's main-chat submission is missing.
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
| D1 | Builder (round 2, on c1) | the parts of T1-E2 (the constant, H5, H7) and T2-E4 (Y7, Y8) that differ from c1 | Applied to c1's test files; T1 and T2 run. Held (recorded): H5, H7, Y7, Y8 red, every other case green (§4's round-2 line). | each case's result and first failing assertion |
| D2 | Builder (round 2) | the parts of ARB-E1, ARB-E3, ARB-E4 and IS-E7 that differ from c1 | Run A, then Run B: all green | each run's counts and warning lines against M2's; sha256 of the 2 production files and the 2 test files |
| Campaign 2 | orchestrator | none | every §6 row (both production files change); not probe P1 | the campaign of record for c2 |
| D3 | Builder (round 3, on c2) | the parts of T1-E2 (H8) and T2-E4 (Y9) that differ from c2 | Apply them to c2's test files; run T1 and T2. §4's c2 column must hold: H8 and Y9 red, every other case green; any departure is a hard stop. | each case's result and first failing assertion |
| D4 | Builder (round 3) | the parts of ARB-E3, ARB-E4, IS-E3 and IS-E7 that differ from c2 | Run A, then Run B: all green | each run's counts and warning lines against D2's; sha256 of the 2 production files and the 2 test files |
| Campaign 3 | orchestrator | none | every §6 row (both production files change); not probe P1 | the campaign of record for the repaired candidate |
| D5 | Builder (round 5, on c5) | T2-E5, T2-E6 (comments only) | Apply them to c5's T2 file; run T2: every case green. `git diff --stat` of T2 against c5 shows 4 insertions and 4 deletions, and every changed line is a `//` comment line. | T2's result; the diff's counts; sha256 of T2 before and after |
| D6 | Builder (round 6, on c7a) | IS-E4's comment, T2-E4's S3 title | Make `IntentSurface.tsx:338-339` equal IS-E4's REPLACE comment and T2's S3 title (`:310`) equal T2-E4's REPLACE title; run T2: 25 cases green; `npx tsc -b` exits 0. `git diff --stat` against c7a shows 2 insertions and 2 deletions in `IntentSurface.tsx`, each a `//` comment line, and 1 and 1 in T2. | T2's result; the diff's counts; sha256 of `IntentSurface.tsx` and T2 before and after |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - Nothing is left to your reading.
  - If a new `not wrapped in act(...)` warning appears in Run B, report its case; do not add waits or `act` calls.
  - No `git stash`; stage by path.
- **Re-runs:** if a production file's sha256 changes after the campaign, rerun only that file's rows.
- **Round 2:** §3 and §4's blocks applied to the base give the final files; D1 and D2 apply only what differs from c1. Campaign 2 replaces the first campaign as the record; P1's recorded result stands.
- **Round 3:** the same from c2: D3 and D4 apply only what differs from c2, and Campaign 3 replaces Campaign 2 as the record; P1's recorded result stands (its line and premise are unchanged).
- **Round 5:** T2-E5 and T2-E6 change two comments in T2 and nothing else, so no §6 row is rerun (the re-run rule above names production files, and no kill depends on a comment) and Campaign 3 stays the record; §4's red/green table and counts are unchanged, and no red-on-base result is regenerated. The Build notes record T2's sha256 before and after D5.
- **Round 6:** D6 changes `IntentSurface.tsx`'s sha256, so under the re-run rule above the orchestrator reruns that file's baseline and its 13 rows (I1 to I13) on D6's tree; the 9 arbiter rows stand, and Campaign 3 with these reruns is the record. T2's renamed S3 keeps its `S3 ` prefix, and the rerun rows that name S3 as killer run the renamed case. §4's red/green table and counts are unchanged. The Build notes record the sha256 of `IntentSurface.tsx` and T2 before and after D6.

## 8. What does not change

- The arbiter's grant, queue, preempt and promotion rules (the existing T1 cases).
- The wake-word loop, its park and its indicator; `speechInput.ts`; the conversation controller and its lease.
- The main chat's hands-free capture, apart from what §2.2 states (U1, U2, S1, S2, Y4): its arming still requires offline speech-to-text and wake-word mode both on (`IntentSurface.tsx:340`; with either mode off it is not armed, as before, and no notice shows: `:1046`, Y5), it still captures in BF-1090's own scope (`:341-345`), and a transcript it delivers is still shown and submitted as before unless one of §2.2's delivery checks drops it. For what a holder above the wake word changes, a mode switched during its lease included, see §2.2.
- `transformersStt.ts`, `ProfileChatTab.tsx`, `voice.ts`.

## 9. Follow-ups

**Settled here:** #2034 F249.

**Considered, deferred (the orchestrator records them on #2034 as new items after a duplicate search; §11 step 8):**
- A profile's local press-to-talk capture arms a scope with no lease (`ProfileChatTab.tsx:3432`), so the main chat does not yield to it. A press-to-talk lease would preempt a conversation's open mic (`conversationController.ts:436-449`): a design of its own.
- `WakeWordIndicator` stays "armed" while the wake-word loop has parked under a higher holder (`wakeWord.ts:330-333`, `:369-376`). With offline speech-to-text on, this change's notice covers that state; without it, nothing shows the park.
- A wake-phrase command being captured when a higher holder preempts the wake-word loop is still committed by the loop's silence or maximum-duration timer and reaches the main chat through `onWake`. The loop's `onPreempted` schedules only its re-arm poll (`wakeWord.ts:369-376`, `:387-399`), and its capture timers end in `_commitUtterance` (`:479-491`, `:501-537`); `_cancelCapture` is called only at `:673` (Absence row 12). A wake phrase addresses the main chat explicitly, so whether such a command should be dropped is the loop's design question, in a file this change does not touch (§0).
- BF-1025's and BF-1091's reports in the barge-in detector call `console.warn` with no guard (`bargeInDetector.ts:93`, `:108`), so a console that throws escapes the isolation those reports sit in: round 2's R2, repaired here for the arbiter only. Only an injected failing console reaches it, and the file is not among this change's four (§13 item 2).

**Stated limits (not deferred):**
- §2.2's delivery checks cover the hands-free capture only; the main chat's press-to-talk submit and the `onWake` submit are outside them (§2.7).
- The arming, the notice and the cancellation follow the main chat's render (§2.2): a lease granted and released before that render changes none of them, and an utterance transcribed across it is judged at its delivery like any other.
- A lease released inside its own grant callback is seen by no observer, so it drops no pending submit (§2.2, §2.6). Such a lease captured no audio.
- A dropped submit leaves its text in the input, unsent (Y8, Y9).
- `onHolderChange` is a level signal; a listener may run more than once for one change (§2.6).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1095 (#2034 F249), UI only. While offline speech-to-text and wake-word mode are on, the main chat's hands-free capture is not armed while a speech-arbiter holder above the wake word (a conversation's open mic, press-to-talk) has the microphone, and a notice says so. The arbiter gains a holder observer. Contract: `prompts/bf-1095-main-chat-yields-the-microphone.md`, section 2.
>
> **Verify these properties:**
> 1. `onHolderChange` notifies after a grant and after a release that frees the active lease, with the state settled. It notifies no one for a queued acquire or a stale release. A throwing listener is skipped and reported once per page with a fixed text and the thrown value; the report is best effort, so a console that throws stops neither the grant, the release nor the other listeners; unsubscribe works; the test reset clears the listeners and the report's latch (H1–H8). No listener sees a lease that its own grant callback released (§2.6). It is a level signal: a listener may run more than once for one change (§2.6), which is not a finding. Grant, queue and preempt behaviour is unchanged.
> 2. The main chat's capture yields exactly under §2.1's rule, which is the wake-word loop's (`wakeWord.ts:330-333`), and not to the loop's own holder (S3, Y3, Y4).
> 3. While it yields (at each main-chat render that sees such a holder), nothing from this capture is transcribed or submitted, the notice names the holder, and a pending transcription is cancelled with its preview cleared. A render that sees no such holder clears the notice and re-arms the capture; a main chat mounted while a holder yields it does not arm until the release; there is no notice with wake-word mode off (S3, Y1–Y3, Y5, Y6). The two delivery checks act at the grant: a transcript delivered while a holder above the wake word holds the microphone is neither shown nor submitted, and a submit pending when such a holder is granted is dropped with its text left in the input, even if that holder has released when the 50 ms end (§2.2; Y7, Y8, Y9). Two stated limits are not findings (§2.2, §9): a lease shorter than a render disarms and cancels nothing, and a lease released inside its own grant callback is seen by no observer and drops nothing. The press-to-talk and `onWake` submits are outside this (§2.7, §9).
> 4. The rewritten S3 states its own premise and what changed. S1 and S2 keep their assertions.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:** `grep -c -F "### BF-1095 -- " DECISIONS.md` prints 0, and the BF enumeration still gives BF-1095 as free.

1. **This prompt:** append `## Build notes` with M1's results, M2's counts, the campaign of record with probe P1's result, and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open` (see BF-1090's §11): `**BF-1095 (<date>), #2034 F249 -- the main chat's hands-free listening pauses while a conversation or press-to-talk has the microphone.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2, with §2.2's premise that offline speech-to-text and wake-word mode are on, and what a mode switched during a lease does; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F249 of #2034 repaired";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1095 -- the main chat's hands-free listening pauses while a conversation or press-to-talk has the microphone (<date>, #2034 F249)
   - **The rule.** While offline speech-to-text and wake-word mode are both on, the main chat's hands-free capture follows the wake-word loop's BF-318 rule: it is armed only while no speech-arbiter holder above PRIORITY_WAKE_WORD holds the microphone. Each main-chat render acts on what it sees: a render that sees such a holder, with both modes on, shows "Hands-free listening paused: <holder> has the microphone." and leaves that capture unarmed, so nothing from it is transcribed or submitted, and a pending transcription is cancelled, as when wake-word mode is turned off; a lease granted and released before the main chat renders shows no notice and disarms and cancels nothing. From the grant itself, a transcript delivered while such a holder holds the microphone is not submitted, and a submit still pending at the grant is dropped even if the holder releases within its 50 ms; a lease released inside its own grant callback is seen by no observer and drops nothing. A render that sees no such holder, with both modes on, leaves the capture armed, arming it again after a yield; with either mode off it is not armed, as before, and no notice shows. The arbiter gains `onHolderChange`, whose failing observers are reported once per page, best effort.
   - **Why.** #2034 F249: with wake-word mode on, a sentence meant for a profile's conversation was also submitted to the main chat.
   - **Not covered.** A profile's local press-to-talk capture, which takes no lease; the wake-word indicator's silent park; a wake-phrase command already being captured when the wake-word loop is preempted.
   - **Rejected.** A lease for the main chat (it would queue behind the wake-word loop's own lease); dropping transcripts on arrival (double transcription, a false preview); polling the holder.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. None was examined, and no Speech and voice row is overdue on 2026-12-20.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path, its message ending with `Refs #2034`. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1095 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub).**
   - In comment `7872271647`, change F249's `- [ ]` to `- [x]` in place and add: `  - Done: repaired by BF-1095 in pull request #<n> (merge commit `<sha>`, <date>). While offline speech-to-text and wake-word mode are on, the main chat's hands-free capture now yields to a speech-arbiter holder above the wake word and says so. Contract: `prompts/bf-1095-main-chat-yields-the-microphone.md`.`
   - File §9's four deferrals as new items on #2034, after a duplicate search, under its filing policy.

## 12. PR text rules and the live check

**Title:** `HXI voice: the main chat's hands-free listening pauses while a conversation has the microphone` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect: while offline speech-to-text and wake-word mode are on, the main chat yields under BF-318's priority order, by observing the arbiter rather than taking a lease, and shows a notice.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`, also run over the title and the body, prints nothing.

**The live check (the Captain's actions, after the merge).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. **The speech microphone is admitted:** `perception.vad_engagement_enabled` is true in the live configuration (`ui/src/App.tsx:112-115`), and the HXI's speech line reads `Speech mic: <your microphone's name>` (`HearingStatus.tsx:214-220`, mounted at `App.tsx:153`). The line shows that the guard admitted the microphone (`speechMicGuard.ts:106`), not that audio reaches the speech loop: the capture worklet is installed afterwards, and if that fails the line stays while the browser console shows `[voiceActivity] BF-308: failed to install PCM capture worklet` (`voiceActivity.ts:742-776`). Step 1 is the end-to-end proof. `Speech mic: off`, a refusal alert in its place, or no speech line means the loop is not armed (`voiceActivity.ts:704-721`). In that case choose, in the browser's microphone setting for the site, a one-channel microphone that is not the hearing input (`speechMicGuard.ts:26-41`), hard-refresh, and look again.
3. **Offline speech-to-text:** `cognitive.offline_stt_enabled` is true (`IntentSurface.tsx:114-116`).
4. **The local speech model** is loaded, as in slice 2b-4's live check, prerequisite 4.
5. **Wake-word listening on:** Bridge, Environment, the wake-word toggle (title "Enable wake-word listening", `BridgeEnvironment.tsx:262-265`).
6. **Ezri's default 1:1 thread** open in her profile, with Conversation mode off at the start. The open mic posts with no thread id (`conversationController.ts:660-663`), so the vessel writes to the agent's default 1:1 thread (`src/probos/routers/agents.py:3056-3068`), and a profile shows live replies only for the thread it has open.

Steps:
1. Say "Main chat check one." Expected: it is sent in the main chat (it shows in the main chat's history), and no pause notice is shown.
2. In Ezri's chat, right-click the mic and pick **Conversation mode**. Expected: "Hands-free listening paused: a conversation has the microphone." appears at the top centre.
3. Say "Ezri, main chat pause check." Expected: it appears once in Ezri's default 1:1 thread; nothing appears in the main chat's input or history; no "transcribing…" pill shows.
4. Turn Conversation mode off. Expected: the notice clears. Say "Main chat check two." Expected: it is sent in the main chat.
5. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 4 as expected | BF-1095 holds |
| Step 1: nothing in the main chat | check prerequisites 2 to 5, prerequisite 2's speech line first. If the line names the microphone, look in the browser console for prerequisite 2's BF-308 worklet warning: if it is there, the speech loop hears no audio; hard-refresh and run step 1 again, and if the warning recurs paste it on #2034. Until step 1 holds, the steps say nothing about this change |
| Step 2: no notice | defect: paste on #2034 |
| Step 3: the sentence also in the main chat | defect |
| Step 3: the sentence not in the open thread | open Ezri's default 1:1 thread (prerequisite 6) and look there; if it is there, step 3 holds and the open thread was the prerequisite. If it is in neither, check prerequisites 2 and 4; if they hold, paste on #2034 (the conversation's capture and its posting are unchanged by this change) |
| Step 4: the notice stays, or "Main chat check two." is not sent | defect |

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `ui/src/audio/speechRecognitionArbiter.ts`, `ui/src/components/IntentSurface.tsx`, the two §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1, M2 and D1 to D4 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case, and records probe P1's result.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1095 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [Android, "Respecting Audio Focus"](https://android-developers.googleblog.com/2013/08/respecting-audio-focus.html?hl=en): on a transient loss an app suspends its use of audio until focus returns, and may keep its resources. **Absorbed:** with offline speech-to-text and wake-word mode on, the capture pauses at a render that sees a holder and re-arms at a render that sees none (§2.2), and the model stays resident (`transformersStt.ts:835-837`).
- [W3C Audio Session](https://w3c.github.io/audio-session/) and [MDN `AudioSession.state`](https://developer.mozilla.org/en-US/docs/Web/API/AudioSession/state): an `interrupted` state that is visible to the page. **Absorbed** as a visible paused state. The API is **not adopted**: it is page-level and experimental, and this conflict is between two captures inside one page.
- `docs/research/reference-projects.md`, judged on 2026-12-20: no Speech and voice row is overdue.
- Internal: BF-318 (the arbiter; the wake word yields), AD-705 and AD-705a (wake-word mode and offline speech-to-text), BF-320 (cheap re-arm), BF-1090 (capture scopes; U2's cancel).
- Blind spots settled: a mount while held (Y6); the loop's own holder (Y4); a transcription in flight at the yield (Y2); a holder with no label (Y3); a transcript delivered at the grant, before React's cleanup (Y7), or with its submit pending (Y8); a throwing observer, reported once (H5, H7); a holder granted and released within the 50 ms (Y9); a console that throws while reporting (H8); a lease released inside its own grant callback, which no observer sees (§2.2, a stated limit). Deferred: §9. Round 3 repairs this change's own edges; no outside prior art applies, and none was searched.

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
Round 2 (2026-12-20; candidate c1 9dac5f543, base e23e501ef):
IntentSurface.tsx (c1, Read): 339-348 the transcript listener (341 the empty return; 344-347 the untracked 50 ms submit); 141-142 the observer only sets state; base: the same listener at 310-319
Grep "const unsubTranscript = onTranscript" IntentSurface.tsx -> 1 hit (339); the setTimeout/requestSubmit lines also occur at 307-310 (onWake) and 2541, so IS-E7's SEARCH starts at the unique line
transformersStt.ts (Read): 764-803 a worker message is handled synchronously; 795-801 a transcript calls its listeners in the same call
bargeInDetector.ts (Read): 96-109 BF-1091's once-per-page callback reports; 111-115 their test reset
wakeWord.ts (Read): 369-376 onPreempted schedules the re-arm poll only; 479-491 capture and silence timers; 501-537 _commitUtterance calls _onWake; 543-553 _cancelCapture
conversationController.ts (git show HEAD): 420-430 a stale grant releases inside onAcquired; 660-663 the open mic posts { message, history } with no thread id
speechInput.ts (git show HEAD): 133-136 a stale grant releases inside onAcquired
src/probos/routers/agents.py (Grep): 3056 the explicit thread_id; 3066 get_or_create_default_for_agent
HearingStatus.tsx (Read): 214-220 the speech line (Speech mic: <name> | Speech mic: off | a refusal alert); App.tsx:153 mounts it
speechMicGuard.ts (Read): 26-41 the verdict; voiceActivity.ts (Read): 702-722 a refusal leaves the loop unarmed and publishes 'refused'
Artifact.ad1074c.test.tsx (git show HEAD): 394 renders <App />; 364-369 snapshot null, wakeWordEnabled false
ProfileChatTab.tsx:1007-1008, useStore.ts:3600-3612: the orchestrator's reading (round-1 brief), not re-read here
Round 3 (2026-12-20; candidate c2 cd07df966, base e23e501ef):
speechInput.ts (Read, c2): 133-140 onAcquired (134-136 the stale guard releases; 139 spawn()); 249-253 recognition.start() throws -> cancel(); 165 cancel() releases the lease, so that release runs inside onAcquired
speechRecognitionArbiter.ts (Grep, c2): 128 the release notifies after _promoteNext; 167 onAcquired; 168 the grant's notification after it; 185 console.warn unguarded in the report the catch calls
IntentSurface.tsx (Grep, c2): 3 useRef imported; 18 onMicHolderChange import; 139-142 the state and its observer; 342 the delivery read; 346 the timer read
speechMicGuard.ts (Read, c2): 106 publishes armed: refusal === null right after the verdict
voiceActivity.ts (Read, c2): 742-765 the worklet installed after admission; 766-776 its failure logs BF-308 and leaves production capture dead; 810 still publishes state 'open'
bargeInDetector.ts (Grep, c2): 93 (BF-1025) and 108 (BF-1091) console.warn, neither inside a try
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
| 9 | On c1, neither the transcript listener nor its timer reads the holder | `Grep "micHolderAboveWakeWord" IntentSurface.tsx` (c1) | `:45` (definition), `:139`, `:141`, `:142` (the state and its observer) | yes |
| 10 | On c1, the arbiter logs nothing | `Grep "console\." speechRecognitionArbiter.ts` (c1) | nothing | yes |
| 11 | One test file mounts the whole App | `Grep "<App\b" ui/src` | `main.tsx:49` (production), `Artifact.ad1074c.test.tsx:394`, `App.bf710.test.tsx:34` (a comment) | yes |
| 12 | The wake-word loop's preemption does not cancel a capture under way | `Grep "_cancelCapture\(\|_teardown\(\)" wakeWord.ts`; Read `:369-376` | `_cancelCapture` called only at `:673` (`_cancelCurrentCapture`); `_teardown` at `:174`, `:259`, `:350`, `:358`, `:683`; `onPreempted` calls only `_scheduleRearmAfterRelease` | yes |
| 13 | On c2, nothing in the main chat records a grant between a transcript's delivery and its submit | `Grep "micHolderAboveWakeWord\|useRef" IntentSurface.tsx`; `Grep "onMicHolderChange\|useRef\(0\)" IntentSurface.tsx` (c2) | holder reads at `:45`, `:139`, `:141`, `:142`, `:342`, `:346`; `useRef` only for element refs (`:93`–`:116`); `onMicHolderChange` at `:18` (import) and `:142` (it sets state only); no counter | yes |

## Self-audit of this contract's own sentences

- Each "every", "only" and "none" above names its command (§5, Absence rows 3, 4, 6 and 7) or a case.
- §2.2's routes match §9 and §11: the four deferrals go to #2034 as new items, in §9 and in §11 step 8.
- The live-check rows name their steps.
- The commit endings (§12) agree with the documents commit (§11 step 7).
- Round 2: the grant fence is stated in §2.2; §9, §10, §11 and §14 refer to it. The level-signal sentence is stated in §2.6; §9 and §10 refer to it.
- Round 2: every new count is derived from its table: §4, 17 new, 16 red on the base, 4 red on c1; §6, 19 rows (8 arb, 11 is).
- Round 2: the new "only" and "none" claims name their commands (Absence rows 9 to 12); the two readings not repeated here are marked as the orchestrator's (§15).
- Round 2: IS-E7's SEARCH occurs once on the base and overlaps neither IS-E4 nor IS-E5; ARB-E1, E3 and E4 keep their SEARCH text, and only their REPLACE text changed.
- Round 3: the rule is still stated in §2.2, now split into what follows the main chat's render and what acts at the grant; §2.1, §9, §10, §11 and §14 refer to it. Every sentence that said the yield "begins at the grant" was rewritten: the arming, the notice and the cancellation follow the render (a lease shorter than a render changes none of them), and only the two delivery checks act at the grant.
- Round 3: the one lease no observer sees (released inside its own grant callback) is stated in §2.2, §2.6 and the arbiter's docstring, with its sources read at `speechInput.ts:133-140`, `:249-253`, `:165` and `conversationController.ts:420-430`; §2.2 says "among such leases", not a closed list.
- Round 3: the timer's holder read is replaced by the count, not kept beside it. A holder present when the 50 ms end and absent at the delivery was granted in between, with a notification that the main chat's observer counted (it subscribes from the mount, in IS-E3's effect, which runs before IS-E4's effect arms the capture). Each check covers its own window and has its rows (I10; I11, I12, I13).
- Round 3: every new count is derived from its table: §4, 19 new, 18 red on the base, 2 red on c2; §6, 22 rows (9 arb, 13 is). The SEARCH texts of ARB-E3, ARB-E4, IS-E3 and IS-E7 are unchanged; only their REPLACE texts changed.
- Round 3: the new deferral (§9) goes to #2034 with the other three (§11 step 8); the speech line is described as admission, with step 1 as the proof (§12).
- Round 3, R4: §8's capture bullet now says the capture is as before only while no holder above the wake word is granted, and names the three ways a holder-free state reached through a grant differs, each already stated in §2.2 (Y9; Y2; Y1, S2). §2.2, §9, §10, §13 and §15 needed no change with it: §2.2's render and delivery bullets state all three, §9 and §10 refer to §2.2, §13 makes no behavioural promise, and §15 records base, c1 and c2 state.
- Round 4, R5: every sentence that says the capture is armed, re-arms, shows or clears now states offline speech-to-text and wake-word mode on, in itself or in its own paragraph or list: §8 and §11 steps 2, 3 and 8, §12's body and §14 now state it; §1 item 1, §2.2's header (which §2.3 to §2.5 use through "yields"), §9's park bullet, §10's Change paragraph, §12's prerequisites 3 and 5 and the code and test comments already did. A mode switched during a lease is stated in §2.2's last bullet, by reading `IntentSurface.tsx:340`, `:365`, `:1046`, with S1 for the capture; §8 refers to it.
- Round 5, R6 and O1: every sentence that told when the capture re-arms or the notice clears, outside §2.2's delivery checks, now says what a render that sees the holder or the modes does: §2.2's fourth, render and mode-switch bullets, §10 property 3, §11 step 3, §14 and the PROGRESS Change; §8's capture bullet is a pointer to §2.2 with no timing claim. The clauses "next render" and "before the main chat (next) renders" were checked against a mode change and the release in one batch, two grants in one batch, a grant, a release and a mode change in one batch, a mode switched on and off within a lease, and a release and a new grant in one batch. §2.1 and §9 refer to §2.2; §2.4's "does not arm until the release" is a necessary condition. S1's and S2's opening comments now state the yield (T2-E5, T2-E6, D5).
- Round 6, R7, R8, O2 and O3: §2's heading says §2 governs where another section's wording differs; §8's last sentence is a pointer to §2.2; the Round 5 line names the two clauses it checked, with no claim about the rest. IS-E4's comment names its guard and points to DECISIONS.md, with no timing claim; S3's title says the open mic is armed (T2-E4). D6 applies both to the code, and §7's Round 6 bullet says which rows rerun.
