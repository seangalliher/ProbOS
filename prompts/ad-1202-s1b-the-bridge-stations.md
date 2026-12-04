# AD-1202 slice 1b: the Bridge stations, `Toggle`, the stacked `Field` and a pending `Button`

**One line.** Move the seven Bridge station bodies and cards onto the shared controls, add `Toggle`, the stacked `Field` and `Button`'s `pending` state, turn the right-click voice and volume popups into a visible labelled select and range (D4), name the Shutdown reason, give the Shutdown confirm an Escape and an in-flight guard, and bring the seven files under the converted-area guard.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 — amended for AD-738f S2 D9 (the Bridge voice select stays the browser-voice picker; S2 does not replace its source) and S2 D8 (`getServerPiperVoices` renamed `getServerVoiceCatalogue`). Changes listed in section 25a.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 — refreshed against AD-1202 1a as merged (`54505c33`) and AD-1308 slice 1 (`570c7446`): anchors, M0 checks 1 and 3, the slice 1 guard as a pin. Changes listed in section 25b.
**Amended by:** the HXI-lane orchestrator and a Builder (GitHub Copilot, Claude Sonnet 5.5), 2026-12-03 — after the build and its reviews: the mutation record (section 14), the audit evidence (section 15) and corrections to statements the build showed to be wrong or incomplete (sections 13, 18, 22, D19, D20, 6.4-8, 6.7 and section 5). Changes listed in section 25c.

| | |
|---|---|
| Issue | #1142 (AD-1202), program #1360 (AD-1307). The PR says `Refs #1142.` and closes nothing: 1a plus 1b completes AD-1202 **slice 1** (the Bridge exemplar). #1142 stays open for its later slices (safe rich content F3, Dialog F6, Input/Select F36, Menu/Tabs), because its acceptance lines 4 and 5 are not met by slice 1. |
| Status | **Ready to build.** 1a merged (`54505c33`, PR #2036); build on AD-1308 slice 1's merge (PR #2038, tree `570c7446`), section 16. Preflight M0 (section 13) is fail-closed. |
| Verified against | Re-verified 2026-12-03 at `570c74468ecefbfc6a180d15cc3b384d632244fe` (main `cf87ede8` plus AD-1308 slice 1), with 1a merged at `54505c33` (its guard, config pair and browser spec built); every anchor that moved is in section 25b. First drafted at `be749176c7e44fdc7c0145e3e20b870242fa4d73`, with the 1a primitives read at `refs/review/hxi1a-m2-r2` (`c42edbe4`) and 1a's amended contract at `refs/review/hxi1a-docs-r1` (`5a77c9c1`). |
| Numbering | No new number. AD-1202 exists. No BF is filed by this slice. |
| Depends on | AD-1202 1a merged (its `components/ui/*`, the guard `convertedAreas.guard.test.ts`, the config pair `playwright.ad1202.config.ts` / `vite.ad1202.config.ts`, the spec `ad1202-bridge-shell.spec.ts`). AD-1308 slice 1 merged first: nothing functional; one shared file (`BridgeNotifications.tsx`) and one guard that scans 1b's files (`singleEntry.guard.ad1308.test.ts`, section 6.7), section 16. |
| Estimated tests | **41 new Vitest cases** in 4 new files and 2 extended files (Button +6, Toggle 8, Field 7, M2 exemplar 8, M3 exemplar 9, guard +3); 1 edited constant in `tokens.test.ts`; 0 changed assertions elsewhere. 1 new isolated Playwright spec (5 tests x 3 viewports), run with 1a's spec under one widened config. |
| Scope | UI only. No backend contract, no new dependency (D2), no CSS file, no new `localStorage` key, no store slice. |
| License posture | No third-party code, asset or dependency is added. Nothing to record. |

---

## 0. The slice decision

One slice, not cut. 41 Vitest cases (limit about 80) and four milestones of real risk (M1 primitives, M2 System/Communications/Faults, M3 Environment/cards/notifications, M4 guard and browser), each with its own focused gate. M2 and M3 are split by risk so a review round sees one family of change: M2 is the Shutdown flow and plain migrations; M3 holds D4 (the largest diff) and the #1373 card.

What the Captain feels: the Shutdown footer (a visible reason label, Escape takes back an armed shutdown), the Engineering station's Environment (switches, an always-visible volume slider and voice dropdown instead of right-click popups), and every card button in the panel's face at a 24 px target.

---

## 1. Problem (anchors read at `be749176`; re-read at `570c7446`, where only `BridgeNotifications.tsx` moved)

1. **Raw controls in every station body.** 1a converted the shell only (`BridgePanel.tsx`, `BridgeLauncher.tsx`). The bodies still render plain `<button>`s with the browser's face, below 24 px, without the amber ring: `BridgeSystem.tsx:63-67,119-134,190-200`; `BridgeCommunications.tsx:108-118`; `BridgeEnvironment.tsx:85,129,201,232`; `BridgeCards.tsx:188-207`; `BridgeNotifications.tsx:254,299,331,347,352,357`; `BridgeFaults.tsx:64,76,99,104` (already semantic, own reset).
2. **A clickable `div` and a mouse-only list.** `BridgeCards.tsx:108-121`: the whole task card is a `<div onClick>` (no role, no Tab stop); `:162` a second `<div onClick={e => e.stopPropagation()}>` guards it. `BridgeEnvironment.tsx:169-193`: the voice options are `<div onClick>`s, reachable only by right-clicking the Voice button (`:131`); the volume slider exists only after right-clicking the Sound button (`:87`, `:108`), and it is 60x4 px (`:119`).
3. **Unnamed fields.** `BridgeSystem.tsx:106-108`: the Shutdown reason is placeholder-only (1a section 12: one of the 13 document-wide placeholder-only counts). `BridgeCommunications.tsx:52,74`: two selects with an adjacent, unassociated `<span>` (`:51,:73`); `:95-97`: the DM search box is placeholder-only.
4. **The Shutdown confirm has no in-flight guard and a stray timer.** `BridgeSystem.tsx:89-102`: the second click posts and `confirming` stays true until the request settles, so a third click posts again. `:121` disarms through a `setTimeout` that is never cleared. Escape inside the Bridge closes the whole panel (1a's lifecycle) even while Shutdown is armed.
5. **Toggles that report no state.** The four Environment buttons (`BridgeEnvironment.tsx:85-243`) show state by colour only: no `aria-pressed`, no `aria-checked`, no association with their row labels (`:104,141,227,242`).
6. **No `Toggle`, no `Field`, no `pending`.** 1a deferred them to this slice (1a D9; `Button` "No `pending` state in 1a (first consumer: 1b's Shutdown confirm)", 1a 4.3). Absence enumerated in section 20.

---

## 2. Solution

- **Three primitive changes, each with consumers in this slice:** `Button` gains `pending` (6 consumers); new `Toggle` (`role="switch"`, 4 consumers); new stacked `Field` (label, control, description, error; 3 consumers). Inline-label rows (Environment switches, Communications selects and search) use 1a's `useField` directly, so their layout does not move (1a D13's rule).
- **Migrate the seven files** onto `Button`, `IconButton`, `Disclosure`, `Toggle`, `Field`/`useField`. Native `<input>`/`<select>` stay native (D2) and are named.
- **D4**: the volume is an always-visible labelled range under Ambient sound; the voice picker is an always-visible native `<select>` under Voice output. The right-click gestures and the hand-rolled popup (and its document `mousedown` listener) go.
- **Shutdown**: confirm in place (no dialog), Escape disarms an armed confirm without closing the Bridge, blur disarms at once, `pending` while the request is in flight; request byte-identical.
- **Guard**: append the seven files; a `controlFree` kind for `BridgeKanban`; six allowlist entries for the named native fields; an entry must match exactly one token.

Heavier designs rejected:

| Rejected | What it adds | Why 1b does not need it |
|---|---|---|
| `Input`, `Select`, `Range` primitives now | Three primitives, ~15 cases, focus/size rules for native fields | Naming is the defect; `Field`/`useField` settle it. The six fields are allowlisted with a reason; the primitives belong with Settings' migration (F36, AD-1312). |
| A confirm dialog for Shutdown | A Dialog primitive and a modal lifecycle (F6's slice) | The in-place two-step already exists; Escape, blur and `pending` close its defects. |
| A listbox/combobox voice picker | A custom popup with its own keyboard engine | #1142: "use established accessible behavior rather than hand-rolling". A native `<select>` is that. |
| Wiring the voice catalogue now (`getServerPiperVoices` or Kokoro) | A backend-dependent data path | `getServerPiperVoices` returns `null` unless the backend is `piper` (`voice.ts:1272`); server voices (Piper, Kokoro) are a different setting, chosen per crew member in the profile (AD-738f S2 D9). This select stays the browser-voice picker; 1b leaves no seam for S2 (D21). |
| A toggle button (`aria-pressed`) for the Environment controls | — | Their state is on/off with a stable row label: the APG switch pattern. |

---

## 3. Decisions (decided by the Architect; recorded on #1142; the Captain can overrule)

Numbering continues 1a's D1 to D16.

| # | Decision | Reason |
|---|---|---|
| D17 | **`Toggle` contract** (4.2): a `Button` with `role="switch"` and `aria-checked`; `checked` plus `onCheckedChange(next)`; a name is **required by type**, from `aria-labelledby` (a `useField` spread) or `aria-label`, never both; no `aria-pressed`. Native Enter and Space toggle. | APG switch: role `switch`, `aria-checked`, Space (Enter optional), a label that does not change with state. The Environment rows have a stable visible label to point at. |
| D18 | **`Field` contract** (4.3): stacked, in DOM order label, control, description, error. A render prop hands the control `{ id, aria-labelledby, aria-describedby?, aria-invalid?, data-hxi-focus }`; the label is a real `<label htmlFor>` with the `useField` id. Rows whose label sits beside the control keep their layout and use `useField` directly. | One labelled-field primitive (#1142 item 2) without moving any inline row. The real `<label>` gives click-to-focus on the stacked fields. |
| D19 | **`Button` `pending`** (4.1): `aria-disabled="true"`, `aria-busy="true"`, `cursor: wait`; stays focusable and in the Tab order; activation (click, Enter, Space) does not call `onClick` and is `preventDefault`ed. `disabled` stays native and wins. Consumers: Shutdown, DM Search, notification Open, Retry, Pre-clear, Undo. Retry has it too but unmounts on activation, so it never shows it (F41). **Not** used where a pin reads native `disabled`: Refresh service status (`FullSystem.test.tsx:248`), Previous/Next faults (`BridgeFaults.test.tsx:309,313`). | #1142 acceptance line 2 ("disabled/pending"). A native-disabled button that holds focus drops it to `body`; `pending` keeps it. React Aria's `isPending` makes the same choice ("remain focusable, but are otherwise disabled"). |
| D20 | **Shutdown flow**: first activation arms (CONFIRM), second posts. While armed, Escape on the button disarms and is `preventDefault`ed and stopped, so the Bridge stays open (1a's lifecycle ignores a handled Escape, `overlay.ts` `onKeyDown`); unarmed, Escape is not handled there and closes the Bridge as today. Blur disarms at once (the 200 ms timer goes). `pending` while the POST is in flight. The request (URL, method, header, body `{ reason }`) is byte-identical. The reason is a stacked `Field` labelled **"Reason (optional)"** inside `role="group" aria-label="Shutdown"`. No `useOverlayLifecycle`: nothing opens or closes. | The label must not contain "shutdown": six pins find the button with `findByText(/SHUTDOWN/i)` (`stations.test.tsx:147,162,183`, `WorkStateReconciliation.issue1375.test.tsx:785,913`, `ApprovalsInBridge.test.tsx:199`), and a second text match would make them throw. The group carries the context through an attribute, which `getByText` does not read. |
| D21 | **D4 as built**: both controls live in the Engineering station's Environment body, always visible, each under its switch. Volume: `Field` "Ambient volume", a native range, `aria-valuetext` "NN%", the percentage shown beside it. Voice: `Field` "Voice", description "Used for browser speech.", a native `<select>` of the browser voices (`getAvailableVoices`), refreshed on `speechSynthesis` `voiceschanged`; the current choice from `getCurrentVoiceName()`; choosing calls `setPreferredVoiceName(name)` and, when voice output is on, `speakResponse('Voice selected')` as today. No voices: the select is disabled with one option "No browser voices". **The data source is not changed**: no server voice list is called (`getServerPiperVoices`, renamed `getServerVoiceCatalogue` by AD-738f S2 D8). The select stays the browser-voice picker after AD-738f S2: S2's per-agent server-voice picker is the profile's (`ProfileInfoTab.tsx`) and does not touch this select or its options (S2 D9). | The preferred name feeds the browser speech path only (`voice.ts:1184-1186`), so the description says that and no more. A server voice id (Piper or Kokoro) here would match no browser voice and break the browser fallback (S2 D9). |
| D22 | **Guard additions**: the seven files appended; `Toggle` and `Field` join the import list the vacuous check accepts; a `controlFree` kind for `BridgeKanban.tsx` (no primitive import required; any raw control fails; no allowlist entry may name it); six allowlist entries, one per named native field, matched by a snippet that sits **on the token's line** (`{...reasonControl}`, `{...volumeControl}`, `{...voiceControl}`, `{...dmRank.controlProps}`, `{...playRank.controlProps}`, `{...search.controlProps}`); an entry that matches zero tokens (1a's stale rule) or **more than one** token fails. | `BridgeKanban` has no control, so 1a's "imports a primitive" rule would fail it vacuously; it still must stay control-free. One-token matching stops an entry from silently admitting a later second raw field. |
| D23 | **No new open/close surface.** The voice popup is removed, not migrated; 1b adds no `useOverlayLifecycle` consumer. | The native select's popup is the browser's. |
| D24 | **Face and alignment after the shared reset** (section 10): a control that was a plain UA button and shows text takes the panel's JetBrains Mono. Approve and Reject (wide, `flex: 1`) and the glyph-only Refresh service status and thread lock set `textAlign: 'center'`. Mark read, Retry opening context and Undo pre-clearance had no font size and no padding (the UA's 13.33 px face; `index.html:14` zeroes padding): they take their card siblings' `fontSize: 10` and `padding: '3px 8px'` (`BridgeNotifications.tsx:310,315`). | 1a's lesson (section 10 item 3a): the reset is a visible change for a plain button; each one is listed so no reviewer has to find it. |
| D25 | `tokens.color.label = '#8888a0'` (in the tree at `BridgeEnvironment.tsx:67`, `BridgeCommunications.tsx:41`) for `Field`'s label; appended to `COLOURS_ALREADY_IN_THE_TREE` in `tokens.test.ts` in the same commit. | 1a's set-equality test requires it ("Adding a token means adding its literal here on purpose"). |
| D26 | Every named native field in the seven files carries `data-hxi-focus` (the amber ring) and `minHeight: size.minTarget`. | "Every control in the converted Bridge is at least 24 px and shows the HXI ring" holds for the whole exemplar, not only its buttons. |
| D27 | 1a's F5 (comment-only: "no global `box-sizing: border-box`" is wrong; `index.html:14` sets it) is repaired here, in M4. | 1a assigned it "with 1b". |
| D28 | One config pair: `playwright.ad1202.config.ts`'s `testMatch` widens to `/ad1202-bridge-(shell|stations)\.spec\.ts/`; port 5193 and everything else unchanged. | One isolated command runs the whole exemplar. |

Nothing here needs the Captain: presentation and accessibility inside #1360's direction; no control weakened; the shutdown, approval, build-queue and notification requests are unchanged; no recorded Captain decision reversed.

---

## 4. Contracts

### 4.1 `Button.tsx` (1a file; additive)

```ts
export type ButtonProps = Omit<React.ComponentPropsWithRef<'button'>, 'type'> & {
  type?: 'button' | 'submit';
  /** AD-1202 1b: an action in flight. Focusable, announced busy, not activatable. */
  pending?: boolean;
};
```

| `pending` | Renders | Activation |
|---|---|---|
| `false` or absent | exactly as 1a: no `aria-busy`, no `aria-disabled` added | `onClick` as given |
| `true` | `aria-disabled="true"`, `aria-busy="true"`, style `cursor: 'wait'` applied after the caller's style, before the minimums; **no** `disabled` attribute | the wrapper calls `event.preventDefault()` and does not call `onClick` |

`disabled` and `pending` together: native `disabled` is rendered and wins. Everything else in 1a's 4.3 holds (one `<button>`, `type` default, `data-hxi-focus`, the reset, the minimums last, no inline `outline`).

### 4.2 `Toggle.tsx` (new)

```ts
type ToggleName =
  | { 'aria-labelledby': string; 'aria-label'?: undefined }
  | { 'aria-label': string; 'aria-labelledby'?: undefined };
export type ToggleProps = Omit<ButtonProps,
  'role' | 'aria-checked' | 'aria-pressed' | 'aria-label' | 'aria-labelledby' | 'onClick' | 'onChange' | 'value' | 'type'>
  & ToggleName & { checked: boolean; onCheckedChange: (next: boolean) => void };
export function Toggle(props: ToggleProps): React.JSX.Element;
```

Renders `<Button {...rest} role="switch" aria-checked={checked} onClick={() => onCheckedChange(!checked)} />`. No wrapper, no visual of its own (the caller's style), children rendered as given (the Environment glyphs stay direct children: `BridgeEnvironment.test.tsx:65` reads `btn.querySelector('svg')`).

### 4.3 `Field.tsx` (new)

```ts
export type FieldControlProps = FieldA11y['controlProps'] & { id: string; 'data-hxi-focus': '' };
export interface FieldProps {
  label: string;
  description?: string;
  error?: string;
  style?: React.CSSProperties;                       // merged onto the container
  children: (control: FieldControlProps) => React.ReactNode;
}
export function Field(props: FieldProps): React.JSX.Element;
export const FIELD_LABEL_STYLE: React.CSSProperties;  // fontSize 10, letterSpacing 1, fontWeight 700, textTransform 'uppercase', color color.label
export const FIELD_SELECT_STYLE: React.CSSProperties; // BridgeCommunications.tsx:56-58 verbatim, plus minHeight size.minTarget
```

- Uses `useField({ hasDescription: Boolean(description), hasError: Boolean(error) })` and one `useId()` for the control id.
- Container `<div>`: `display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0`, then `style`.
- `<label id={labelId} htmlFor={controlId} style={FIELD_LABEL_STYLE}>{label}</label>`, then `children(control)`, then (when given) `<div id={descriptionId} style={{ fontSize: 10, color: color.textFaint }}>`, then `<div id={errorId} style={{ fontSize: 10, color: '#ff7777' }}>` (`'#ff7777'` is `BridgeCards.tsx:173`'s error colour; a literal, not a token, because no token holds it and D25 adds only one).
- `error` has no 1b consumer; it is the same branch `useField` already serves in Settings (1a). It stays part of the one labelled-field primitive (#1142 item 2) and is unit-tested.

### 4.4 What each replaces

| Primitive | Replaces in 1b |
|---|---|
| `Button` | Shutdown, DM Search, Approve/Reject, Open room context, Pre-clear, Undo, Mark read, Retry, Accept, Previous/Next faults |
| `Button` `pending` | Shutdown's untracked in-flight state; `disabled={searching}`, `disabled={loading}`, `disabled={preClear.state === 'busy'}` |
| `IconButton` | Refresh service status, thread Lock/Unlock, Refresh fault reports |
| `Disclosure` | the task card's clickable `div`, the fault row button |
| `Toggle` | the four Environment buttons |
| `Field` | the Shutdown reason, the volume range, the voice select (and its popup) |
| `useField` | the two rank selects and the DM search box (inline labels); the four switches' row labels |

---

## 5. Implementation sections

Each section is listed with the milestone that owns it (section 13). Style keys not named stay byte-identical. **Never write the literal `<button` in a comment of a converted file**: the guard scans raw source.

### Section 1 (M1): primitives

Add `pending` to `ui/src/components/ui/Button.tsx` (4.1); create `ui/src/components/ui/Toggle.tsx` (4.2) and `ui/src/components/ui/Field.tsx` (4.3); add `label: '#8888a0'` to `color` in `tokens.ts` with a source comment, and append `'#8888a0'` to `COLOURS_ALREADY_IN_THE_TREE` in `ui/src/components/ui/__tests__/tokens.test.ts` with an inline `// AD-1202 1b (D25)` note. Tests 6.1 to 6.3.

### Section 2 (M2): `BridgeSystem.tsx`

| Element (line at base) | Change |
|---|---|
| Refresh service status (`:63-67`) | `IconButton label="Refresh service status" title="Refresh service status"`, the same `disabled` (native, D19), `onClick`, style plus `textAlign: 'center'`. Also renders inside `FullSystem` (`FullSystem.tsx:66`), outside the Bridge: the same change there. |
| `ShutdownControl` (`:85-137`) | Replace whole, below. |
| Thread lock (`:190-200`) | `IconButton label={`${t.locked ? 'Unlock' : 'Lock'} thread ${t.title}`} title={t.locked ? 'Unlock thread' : 'Lock thread'}`, style `{ color: t.locked ? '#f0b060' : '#555', cursor: 'pointer', fontSize: 11, padding: '0 2px', textAlign: 'center' }` (`background`/`border: 'none'` dropped: the reset sets both). `toggleLock` unchanged. |

```tsx
/* ── Shutdown Control ──
 * AD-1202 1b: two steps in place. The first activation arms (CONFIRM), the
 * second posts. Escape takes back an armed confirm and is handled here, so the
 * Bridge's lifecycle (which ignores a handled Escape) stays open; unarmed,
 * Escape is left to the Bridge. Blur disarms. `pending` keeps the control
 * focusable and inert to activation while the request is in flight. The
 * request itself is unchanged. */
function ShutdownControl() {
  const [reason, setReason] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);

  const handleShutdown = async () => {
    if (!confirming) {
      setConfirming(true);
      return;
    }
    setSending(true);
    try {
      await fetch('/api/system/shutdown', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason }),
      });
    } catch { /* swallow */ }
    setSending(false);
    setConfirming(false);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>) => {
    if (event.key !== 'Escape' || !confirming) return;
    event.preventDefault();
    event.stopPropagation();
    setConfirming(false);
  };

  return (
    <div role="group" aria-label="Shutdown" style={{ display: 'flex', gap: 6, alignItems: 'flex-end', marginTop: 6 }}>
      <Field label="Reason (optional)" style={{ flex: 1 }}>
        {(reasonControl) => (
          <input {...reasonControl}
            type="text"
            placeholder="Shutdown reason..."
            value={reason}
            onChange={e => setReason(e.target.value)}
            style={{
              width: '100%', minHeight: size.minTarget, background: 'rgba(255,255,255,0.05)',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: 4, padding: '4px 8px',
              color: '#ccc', fontSize: 10,
              fontFamily: "'JetBrains Mono', monospace",
            }}
          />
        )}
      </Field>
      <Button
        pending={sending}
        onClick={handleShutdown}
        onKeyDown={handleKeyDown}
        onBlur={() => setConfirming(false)}
        style={{
          background: confirming ? '#c02020' : 'rgba(200,40,40,0.2)',
          border: confirming ? '1px solid #f04040' : '1px solid rgba(200,40,40,0.3)',
          borderRadius: 4, padding: '4px 10px',
          color: confirming ? '#fff' : '#f08080',
          fontSize: 9, cursor: 'pointer',
          fontFamily: "'JetBrains Mono', monospace",
          fontWeight: 700, letterSpacing: 1,
          textTransform: 'uppercase' as const,
        }}
      >
        {confirming ? 'CONFIRM' : 'SHUTDOWN'}
      </Button>
    </div>
  );
}
```

Imports: `Button`, `IconButton`, `Field` from `../ui/...`, `size` from `../ui/tokens`. `BridgeShutdown`, `BridgeThreads`, `BridgeSystem` and `ServiceReadiness` keep their exports and signatures (`BridgePanel.tsx` and `FullSystem.tsx` import them).

### Section 3 (M2): `BridgeCommunications.tsx`

- `const dmRank = useField({ hasDescription: false, hasError: false });` and likewise `playRank`, `search`.
- `:51` span: `id={dmRank.labelId}`; `:52` becomes `<select {...dmRank.controlProps} data-hxi-focus=""` on one line, style `{ ...FIELD_SELECT_STYLE }` (identical values plus the minimum height). Same for `:73`/`:74` with `playRank`.
- `:93` section label span: `id={search.labelId}`; `:95` becomes `<input {...search.controlProps} data-hxi-focus=""` on one line, the same props and style plus `minHeight: size.minTarget`. Placeholder kept.
- `:108-118`: `Button pending={searching}` (no `disabled`), the same `onClick` and style.

### Section 4 (M2): `BridgeFaults.tsx`

- `BUTTON` (`:6-10`) becomes `{ border: '1px solid rgba(255,255,255,0.15)', borderRadius: 3, padding: '6px 8px', color: '#c8cee0', cursor: 'pointer', overflowWrap: 'anywhere' }`. Dropped keys `appearance`, `background`, `font`, `textAlign` are what the reset already sets (`Button.tsx` `BARE_BUTTON`); dropping `font` also avoids mixing the shorthand with the reset's longhands.
- Refresh (`:64-67`): `IconButton label="Refresh fault reports" title="Refresh fault reports" onClick={reports.refresh} style={BUTTON}`.
- Row (`:76-81`): `Disclosure expanded={expanded} onToggle={() => reports.select(row.id)} controls={`fault-detail-${row.id}`}` with style `{ ...BUTTON, display: 'flex', gap: 6, alignItems: 'baseline', width: '100%' }` and the same two child spans. `select` toggles (`useFaultReports.ts:267`), so `onToggle` is exact. `aria-controls` is now present only while the region is rendered (was always).
- Previous/Next (`:99-105`): `Button`, native `disabled` unchanged.

`BridgeKanban.tsx`: **no change** (no control; D22's `controlFree`).

### Section 5 (M3): `BridgeEnvironment.tsx` (D4, D17, D21)

- Remove: `showVolume`, `showVoicePicker`, `voicePickerRef`, both effects (`:33-48`, the document `mousedown` listener included), both `onContextMenu`s, the popup (`:144-196`), and the `Sparkle`/`StatusPending` import if unused.
- Add: `const envLabelId = useId();` and `useField({ hasDescription: false, hasError: false })` four times (`sound`, `voiceOut`, `wake`, `legend`).
- `:81` span: `id={envLabelId}`. `:82` section `div`: `role="group" aria-labelledby={envLabelId}`.
- Each of the four rows: `Toggle {...x.controlProps} checked={...} onCheckedChange={setX} style={btnStyle(...)} title={...}` with the same glyph children; the row's label span gets `id={x.labelId}`. `data-testid="wake-word-toggle"` stays on the wake-word `Toggle`. Titles: off states unchanged (`Enable ambient sounds`, `Enable voice output`, `Enable wake-word listening ("Computer…")`, `Toggle visual legend`); on states lose their right-click hints (`Mute ambient sounds`, `Disable voice`).
- After the sound row: `Field label="Ambient volume" style={{ marginBottom: 8 }}` holding a row `<div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>` with `<input {...volumeControl} type="range"` (one line) `min="0" max="1" step="0.05" value={volume} aria-valuetext={`${pct}%`}`, the same `onChange`, style `{ flex: 1, maxWidth: 240, height: size.minTarget, minHeight: size.minTarget, margin: 0, cursor: 'pointer', accentColor: '#f0b060' }`, then `<span aria-hidden="true" style={rowLabelStyle}>{pct}%</span>`, where `pct = Math.round(volume * 100)`.
- After the voice row: `Field label="Voice" description="Used for browser speech." style={{ marginBottom: 8 }}` holding `<select {...voiceControl}` (one line) with style `FIELD_SELECT_STYLE`:
  - `const [voices, setVoices] = useState(() => getAvailableVoices());` and `const [voiceName, setVoiceName] = useState(() => getCurrentVoiceName());`
  - An effect: when `'speechSynthesis' in window`, add a `voiceschanged` listener on `window.speechSynthesis` that sets both from `getAvailableVoices()` and `getCurrentVoiceName()`; remove it on unmount.
  - Before 1b, `getAvailableVoices()` ran only after a right-click had opened the picker (`showVoicePicker` was false at start); it now runs at mount, so every suite that opens Engineering calls it. `voice.ts:1249-1250` returns `[]` when `speechSynthesis` is absent, so the call is guarded in jsdom.
  - Options (one `useMemo`, commented exactly `// The browser's voice for browser speech (findPreferredVoice). Server voices (Piper, Kokoro) are chosen per crew member in the profile (AD-738f S2 D9).`, the wording AD-738f S2's section 9.6 writes, so 9.6 finds nothing to change): each voice `{ value: v.name, label: v.name.replace(/ - English.*$/, '') + (v.name.includes('Online (Natural)') ? ' (natural)' : v.name.includes('Online') ? ' (online)' : '') }`; when `voiceName` is not among them and is not `'Default'`, it is prepended as `{ value: voiceName, label: voiceName }`.
  - No voices: `disabled` select with one option `No browser voices` (value `''`).
  - `onChange`: `setPreferredVoiceName(value); setVoiceName(value); if (voiceEnabled) speakResponse('Voice selected');`
- The `<select>` keeps no `size` attribute (a closed dropdown).

### Section 6 (M3): `BridgeCards.tsx` (`TaskCard`, `:91-214`)

- Outer card `div` (`:108-121`): drop `onClick` and `cursor: 'pointer'`; keep the rest and the hover handlers.
- The two header rows (`:122-152`) move inside `Disclosure expanded={expanded} onToggle={() => setExpanded(e => !e)} controls={bodyId}` (`const bodyId = useId()`), style `{ display: 'block', width: '100%', cursor: 'pointer' }`. Inside the button the two row `div`s become `span`s with the same styles plus `display: 'flex'` (a button holds phrasing content).
- The collapsed progress line (`:154-159`) stays below the button, unchanged.
- The expanded body (`:161-162`): `<div id={bodyId} style={{ marginTop: 6 }}>`, **no** `onClick` (nothing to stop: the card is no longer clickable).
- Approve and Reject (`:188-207`): `Button`, the same `onClick` and style plus `textAlign: 'center'`. `handleAction` unchanged.
- `DEPT_COLORS`, `STATUS_COLORS`, `STEP_ICON_COMPONENTS`, `formatElapsed`, `truncate` exports unchanged (`BridgeKanban.tsx:8`, `BridgeNotifications.tsx:9`).

### Section 7 (M3): `BridgeNotifications.tsx` (controls only)

**Must not change:** lines `:1-239` as at `570c7446` (the helpers, the `navigate` import at `:7`, `handleOpen` with its `sourceVisible` walk and `MutationObserver` at `:100-163`, hydration, AD-1308 slice 1's `navigate({ kind: 'room', hostId, threadId: thread.id })` at `:195` before the navigation record (slice 1's mutation 15), the navigation record, `handleAck`, `handleAccept`, `handlePreClear`, `handleUndoPreClear`), the card root `div` with `ref={cardRef}` as the Open control's **parent** (1a 6.7-11 reads `card.parentElement`), no new element between the card root and the section body, the `role="status"` elements and their texts, every `data-testid`, every accessible name.

| Control (line) | Change |
|---|---|
| Open room context (`:254-261`) | `Button pending={loading}`, the same `onClick` and `aria-label`; drop `disabled` and `aria-busy` (pending sets it); style `{ display: 'block', width: '100%', cursor: 'pointer', overflowWrap: 'anywhere' }` (the dropped `border: 0`, `padding: 0`, `background`, `textAlign`, `font` are the reset's). Its content is unchanged (F42). |
| Pre-clear (`:299-328`) | `Button pending={preClear.state === 'busy'}` (no `disabled`), the same testid, handler and style with `cursor: 'pointer'`. |
| Undo pre-clearance (`:331-339`) | `Button pending={preClear.state === 'busy'}`, `style={CARD_SECONDARY}`. |
| Mark read (`:347-349`) | `Button style={CARD_SECONDARY}`. |
| Retry opening context (`:352-354`) | `Button pending={loading} style={CARD_SECONDARY}`. |
| Accept (`:357-382`) | `Button`, the same testid, handler and style. |

`const CARD_SECONDARY: React.CSSProperties = { marginTop: 6, marginRight: 8, padding: '3px 8px', fontSize: 10, color: '#bbb', background: 'transparent', border: '1px solid #666680', borderRadius: 4, cursor: 'pointer' };` (D24).

### Section 8 (M4): the guard

Extend `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` (1a section 7) per D22: seven `?raw` imports (`../../bridge/BridgeSystem.tsx?raw` and the other six), `Toggle`/`Field` in the accepted imports, the `controlFree` kind, the six allowlist entries with reasons (`"native field named by its visible label through Field/useField (AD-1202 1b D18/D26); Input/Select primitives are F36"`), and the one-token rule. Tests 6.6. As merged, the guard keys files by their path under `src/components` (`'bridge/BridgeLauncher.tsx'`, `:33-36`) and a snippet is matched within the opening tag's text (`:83`, `:98`), so a snippet on the token's line satisfies it. AD-1308 slice 1's `singleEntry.guard.ad1308.test.ts` (`:9-12`) also scans the seven files and the new primitives; 1b adds no read or call of `openAgentProfile`/`openGroupChatThread` (a room opens only through `handleOpen`'s existing `navigate`), so the two guards never meet.

### Section 9 (M4): F5 comments (comment-only)

Correct the "no global `box-sizing: border-box`" rationale where it stands (grep, do not trust these lines): `BridgePanel.tsx` (`:143`, `:216` at `c42edbe4` and at `54505c33`), `ApprovalsKeyboard.bf724.test.tsx` (grep `box-sizing: border-box`, `:516-520` at `54505c33`), `StationRowsKeyboard.bf725.test.tsx:160-162`. New wording: the app sets it globally (`index.html:14`); jsdom does not load that stylesheet, so the inline `boxSizing` is what the unit tests can see. No code or assertion changes; `App.bf710.test.tsx` must pass unchanged.

### Section 10 (M4): the browser spec and the config

`ui/playwright.ad1202.config.ts`: `testMatch` becomes `/ad1202-bridge-(shell|stations)\.spec\.ts/` (D28). New spec `ui/e2e/ad1202-bridge-stations.spec.ts`, section 9.

---

## 6. Vitest tests (named cases)

### 6.1 `ui/__tests__/Button.test.tsx` (additions, 6)
1. `pending sets aria-disabled and aria-busy and stays focusable` (no `disabled` attribute; `focus()` lands).
2. `pending blocks activation by click, Enter and Space` (spy uncalled).
3. `pending prevents a submit button from submitting its form`.
4. `not pending renders neither aria-busy nor aria-disabled`.
5. `disabled wins over pending` (native `disabled` present).
6. `pending shows the wait cursor over the caller's cursor and keeps the minimums`.

### 6.2 `ui/__tests__/Toggle.test.tsx` (new, 8)
1. `renders one switch whose aria-checked tracks checked`.
2. `click, Enter and Space each call onCheckedChange with the negation once`.
3. `named by aria-labelledby` (`getByRole('switch', { name })`).
4. `named by aria-label`.
5. `a name is required, and only one` (`@ts-expect-error` for none and for both; `tsc -b` proves it).
6. `disabled blocks onCheckedChange`.
7. `is a Button: type button, data-hxi-focus, 24 px minimums`.
8. `never renders aria-pressed`.

### 6.3 `ui/__tests__/Field.test.tsx` (new, 7)
1. `the label is a label element for the control` (`getByLabelText`).
2. `the control's accessible name is the label text`.
3. `description then error are linked, with aria-invalid`.
4. `no description and no error: no aria-describedby, no aria-invalid, no extra elements`.
5. `stacked order: label, control, description, error; column container`.
6. `two Fields never share an id`.
7. `clicking the label focuses the control; the control carries data-hxi-focus`.

### 6.4 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx` (new, 8)
Harness: `<BridgePanel open onClose={onClose} />` with a `transport` stub shaped like `BridgeFaults.test.tsx:42-52` (faults from `e2e/fixtures/ad1207-faults.json` `pending.list`, `GET /api/wardroom/activity?limit=10&sort=recent` one thread, `/api/system/communications/settings`, everything else `[]`); stations expanded through their disclosures (`/^Engineering \(/`, `/^Communications \(/`).
1. `Shutdown sits in a group named Shutdown; its reason is named Reason (optional) by a visible label; the placeholder stays`.
2. `the first activation arms without a request; blur disarms`.
3. `Escape while armed disarms and leaves the Bridge open; Escape while unarmed closes it` (`onClose` uncalled, then called once).
4. `the second activation posts once in today's shape; while pending the button keeps focus, is busy and ignores a third activation` (held fetch; URL, `POST`, `Content-Type: application/json`, body `{"reason":"…"}`).
5. `Refresh service status and the thread lock are icon buttons with centred glyphs` (names, `title`s, inline `text-align: center`, Refresh `width/height: 28px`; the lock's PATCH unchanged).
6. `Communications: both rank selects and the search box are named by their visible labels; Search is pending while a search runs and keeps focus` (a second click sends no second archive read).
7. `Faults: the row is a disclosure that names its evidence only while it is rendered; Refresh is an icon button; Previous and Next keep native disabled`.
8. `every M2 control is a shared primitive and every M2 field is named` (each `button` in the System, Communications and Faults bodies and the footer (the `BridgeShutdown` group, mounted at `BridgePanel.tsx:562`): `type="button"`, `data-hxi-focus`, inline `min-width`/`min-height` `24px`; each `input`/`select`: non-empty accessible name, `data-hxi-focus`, inline `min-height: 24px`).

### 6.5 `ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx` (new, 9)
Harness: `BridgeEnvironment` alone for 1-4 (mocks as `BridgeEnvironment.test.tsx:6-22`, copied as that file stands at `HEAD`: its server-list mock key is `getServerPiperVoices` before AD-738f S2 Part B and `getServerVoiceCatalogue` after); `<BridgePanel open />` with seeded `agentTasks` (one `requires_action`, `working`) and `notifications` (one `action_required` with a pre-clear `action_url` and a `suggested_action`, id `'a'.repeat(64)`) for 5-9.
1. `four switches in a group named Environment, named by their row labels; aria-checked mirrors the store; Space flips it; off-state titles unchanged`.
2. `the volume is a visible range named Ambient volume with aria-valuetext; a change calls soundEngine.setVolume; no contextmenu handler remains` (`fireEvent.contextMenu` is not `defaultPrevented`).
3. `the voice picker is a select named Voice with its description; choosing a voice stores it and speaks only when voice output is on; no voices gives a disabled select`.
4. `the voice list follows voiceschanged and the listener leaves on unmount` (stub `window.speechSynthesis` with an `EventTarget`).
5. `task card: the header is a disclosure (Enter expands; aria-controls names the rendered body); Approve and Reject post today's request and leave the card expanded`.
6. `styles the 1b migration sets on purpose` (inline: Approve/Reject `text-align: center`, `font-size: 10px`; Mark read, Retry, Undo `font-size: 10px`, `padding: 3px 8px`; task header `width: 100%`; Shutdown `font-size: 9px`, `padding: 4px 10px`, `letter-spacing: 1px`).
7. `Open room context keeps focus while pending: aria-busy and aria-disabled, no disabled; a second activation sends no second read`.
8. `Pre-clear and Undo are pending while busy and enabled after`.
9. `every control in the fully expanded Bridge is a shared primitive or a named native field` (all stations and feed sections expanded; no `button` without `data-hxi-focus` and inline 24 px minimums; no `input`/`select`/`textarea` without a name; none placeholder-only).

### 6.6 `convertedAreas.guard.test.ts` (additions, 3)
1. `the seven Bridge files scan clean with exactly six field entries` (and every entry matches one token).
2. `self-test: a raw control in a controlFree file fails`.
3. `self-test: an allowlist entry that matches two tokens fails`.

### 6.7 Pins (enumerated; commands in section 20)

| Pin | Reads | After 1b |
|---|---|---|
| `__tests__/BridgeEnvironment.test.tsx:44-46,61-66` | `[data-testid="wake-word-toggle"]`, its `svg` `stroke` `#8888aa` | holds: testid kept on the `Toggle`; the glyph is still its direct child |
| same `:71-73,:82-84,:93-95` | `[title="Enable ambient sounds"]`, `[title="Enable voice output"]`, `[title="Toggle visual legend"]` (off states) | holds: off-state titles unchanged |
| same `:101-106` | no emoji | holds: option suffixes are text |
| `bridge/FullSystem.test.tsx:246-248,266,302,325` | `getByRole('button', { name: 'Refresh service status' })`, `toBeDisabled()` | holds: `aria-label` from `label`; native `disabled` kept (D19) |
| `bridge/__tests__/BridgeFaults.test.tsx:22-23,73,309,313` | row by summary name; `Refresh fault reports`; `Faults (1)` parent; `toBeDisabled` | holds: names unchanged; native `disabled` kept |
| `bridge/__tests__/stations.test.tsx:147,162,183`, `__tests__/WorkStateReconciliation.issue1375.test.tsx:785,913`, `approvals/__tests__/ApprovalsInBridge.test.tsx:199` | `findByText(/SHUTDOWN/i)` must find exactly one element | holds: the label is "Reason (optional)" and the group name is an attribute (D20) |
| `WorkStateReconciliation.issue1375.test.tsx:813-826,1214-1220` | Kanban testids and groups; `Open room context: …`, one `status` | holds: Kanban untouched; name and status unchanged |
| `bridge/__tests__/BridgeNotifications.test.tsx` (whole), `.preClear.test.tsx:76,150,186`, `.issue1414.test.tsx` | names, testids, one `status`, `toBeEnabled`, click propagation, `?raw` emoji (`:11,112`) | holds: no `disabled` is asserted on the pending controls; `toBeEnabled` passes (pending sets no `disabled`); handlers byte-identical. Since AD-1308 slice 1 these suites are also the proof of the notification's `navigate({ kind: 'room' })` path (`navigationPaths.ad1308.test.tsx:4-5`), so they pass unedited |
| `navigation/__tests__/singleEntry.guard.ad1308.test.ts:9-12,34-50` (AD-1308 slice 1) | every non-test `src` file by `?raw`, the seven Bridge files and the new primitives included; fails on `.openAgentProfile`, `.openGroupChatThread` or a bare call outside `useStore.ts` and `destinations.ts`; its premise lists `bridge/BridgeNotifications.tsx` (`:41`) | holds: 1b adds no reader or caller and moves no file; runs in M3's gate |
| 1a `bridge/__tests__/BridgeShell.ad1202.test.tsx:408-428` | Open is a button whose `parentElement` is the card; `hidden: true` status | holds: Section 7's "must not change" |
| `e2e/fault-visibility.spec.ts:135-189` | names, parent walk, row geometry, amber ring on the link | holds |
| 1a `e2e/ad1202-bridge-shell.spec.ts` | its named controls | holds; runs under the widened config |
| `App.bf710.test.tsx`, `bf724`, `bf725` | `BridgePanel.tsx` source and shell styles | hold; only comments change (Section 9) |

No test queries a Bridge body control by role while the Bridge is closed (1a fixed the one that did, `BridgeFaults.test.tsx:139`), and no role query targets a control whose role 1b changes (the four switches are queried by `title`/testid only). Zero assertion edits; one constant edit (`tokens.test.ts`, D25).

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (isolated) |
|---|---|---|
| Names, roles, `aria-checked`, `aria-busy`, `aria-controls` | yes | yes (scan) |
| `pending` blocks activation and keeps focus | yes | yes (Shutdown, held fixture) |
| Escape: armed disarms, unarmed closes | yes | yes |
| 24x24 hit size, computed face, computed `text-align` | no | **yes** |
| The #1373 cancellation through real `inert` with the converted card | `aria-hidden` branch only | **yes** (spec 5) |
| Native select popup and Escape | no | not asserted (R7) |

---

## 8. The `inert`, Escape and #1373 mechanics

- **Escape.** The Bridge's `onKeyDown` returns when `event.defaultPrevented` (1a `overlay.ts`). Only the armed Shutdown handles Escape in 1b; no other body control does (absence: section 20). A native `<select>` with its popup open consumes Escape in Chromium on Windows before the page sees it; with the popup closed, Escape on a focused select bubbles and closes the Bridge, as on any other control. Not asserted (R7).
- **#1373.** The observer (`BridgeNotifications.tsx:100-154`) walks and observes the card root and its **ancestors**. 1b changes only descendants of the card root (the buttons). `pending` attributes on the Open control are not observed. Closing the Bridge still changes `inert`, `aria-hidden` and `pointer-events` on the panel root in one commit. Spec 5 proves the cancellation in Chromium, where `inert` is real.
- **Focus on disable.** `pending` replaces native `disabled` on controls that are focused when they go busy, so focus no longer falls to `body` there (D19). Controls that unmount on activation still lose focus (F41).

---

## 9. The browser spec (`ui/e2e/ad1202-bridge-stations.spec.ts`)

Setup as 1a's spec (`installIssue1369Isolation`, `page.goto('/#desktop')`, its fixtures, the hearing fixture of D14), plus exact keys: `GET /api/faults?limit=50&offset=0` → `ad1207-faults.json` `pending.list` (and its detail key); `GET /api/wardroom/activity?limit=10&sort=recent` → one thread; `GET /api/system/communications/settings` → `{ "dm_min_rank": "ensign", "recreation_min_rank": "ensign" }`; `GET /api/system/services` and the work-item reads as `evidence.deniedHttp` names them on a first run (valid empty answers, never a prefix). A fixture may return a promise (`_helpers.ts:107,197`): **held** fixtures are a deferred that the test resolves. Tasks and notifications are placed through `window.__store.setState` as in 1a. Do not turn on Ambient sound or Wake-word in the browser: the helper denies `AudioContext` and speech recognition (`_helpers.ts:153-172`), which would put an error in `browserErrors`. After every test: `escapedHttp`, `escapedSockets`, `browserErrors` all `[]`.

1. **`every 1b control is at least 24x24 and keeps the intended face`.** Bridge open; Communications, Operations, Engineering expanded; the task card expanded. Measure Shutdown, the reason field, Refresh service status, the thread lock, both rank selects, the search box and Search, the four switches, the volume range, the voice select, the task header, Approve, Reject, Open room context, Pre-clear, Mark read, Accept, Refresh fault reports, the fault row, Previous/Next faults. Width and height at least 24. Computed `font-family` starts with `"JetBrains Mono"` for every text-bearing `Button`; equals `monospace` for the four switches (their inline generic, unchanged). Computed `text-align` is `center` for Approve, Reject, Refresh service status and the lock.
2. **`Shutdown: Escape takes back an armed confirm; one confirmed request, busy while it runs`.** Focus Shutdown, Enter: text `CONFIRM`. Escape: text `SHUTDOWN`, the Bridge still open (`#bridge-panel` has no `inert`). Type a reason into the reason field, focus Shutdown, press Enter (arms) and Enter (posts): while the held `POST /api/system/shutdown` fixture is unresolved, the button has `aria-busy="true"` and focus, and a further Enter adds no request. Release: exactly one delivery with body `{ "reason": "<typed>" }`. Escape now closes the Bridge.
3. **`Environment: switches, range and select are named and operable`.** `getByRole('group', { name: 'Environment' })` holds four switches named by their labels; Space on Visual legend flips `aria-checked` and the store's `showLegend`. The range named `Ambient volume`: ArrowRight raises `aria-valuetext`. The select named `Voice`: enabled with at least one option, or disabled with `No browser voices` (headless Chromium may expose none; record which).
4. **`no field in the open Bridge is unnamed or placeholder-only`.** All stations and feed sections expanded: every `input`, `select`, `textarea`, `button`, `[role="switch"]` inside `#bridge-panel` has a non-empty accessible name; none named by placeholder alone. Report-only, as 1a's spec 4: the document-wide count of placeholder-only fields (the Shutdown reason leaves it).
5. **`a pending room open still cancels when the Bridge closes`.** `GET /api/notifications/<64 hex>/context` held. Activate `Open room context: …`, see `Opening room context...`, press Escape (focus is on the pending Open control inside the Bridge): the panel gets `inert`; the card's status text (locate by text, it is now hidden) reads `cancelled`; `notificationNavigation` is `null` (`window.__store`).

Screenshots of the expanded Bridge per project under `test-results/ad1202/`, not committed, not asserted.

---

## 10. Proof that nothing else moved, and what changes on screen

**Pre-1b values (read from the source at `be749176`; unchanged at `570c7446`, where the `BridgeNotifications.tsx` lines below are re-anchored) and what the reset does to each.** "UA face" means the browser's own button font (`font: -webkit-small-control`, 13.33 px; Arial in Chromium on Windows, per 1a's BF-724 comment): it applies wherever a plain button set no `fontFamily`. `index.html:14` already zeroes every button's padding and margin.

| Control (line) | Pre-1b inline font, alignment, size | After 1b | Override needed |
|---|---|---|---|
| Refresh service status (`BridgeSystem.tsx:63-67`) | no text; UA centring; 28x28 | 28x28, glyph centred | `textAlign: 'center'` |
| Shutdown (`:119-134`) | JetBrains Mono 9/700 inline; 70x20 (1a re-take) | same face; 24 px tall | none |
| Reason (`:106-118`) | Mono 10; about 22 px tall; placeholder only | named field, ring, 24 px | `minHeight` |
| Thread lock (`:190-200`) | glyph; fontSize 11; about 15x15 | 24x24, glyph centred | `textAlign: 'center'` |
| Rank selects (`BridgeCommunications.tsx:52,74`) | Mono 11; about 21 px | 24 px, named, ring | via `FIELD_SELECT_STYLE` |
| Search box (`:95`) / Search (`:108`) | Mono 11 / Mono 10 inline; row-stretched about 22 px | 24 px | `minHeight` on the box |
| Four Environment buttons (`BridgeEnvironment.tsx:50-55`) | generic `monospace` 11 inline; about 32x21 | switches, same face and look, 24 px tall | none |
| Volume (`:109-124`) | 60x4, only after right-click | always visible, up to 240x24, labelled, percentage shown | new style |
| Voice picker (`:147-196`) | right-click popup of `div`s (Inter 12, glyph markers) | always-visible dropdown, labelled, text markers "(natural)"/"(online)" | new |
| Task card (`BridgeCards.tsx:108-121`) | whole card clickable | header (two rows) is the button; collapsed progress line and expanded body are not; pointer cursor only on the header | none |
| Approve/Reject (`:188-207`) | **UA face**, 10/600, UA centring, `flex: 1`, about 20 px | panel face, centred, 24 px | `textAlign: 'center'` |
| Open room context (`BridgeNotifications.tsx:254-261`) | `font: inherit`, `textAlign: left` | identical | none |
| Pre-clear, Accept (`:299-328`, `:357-382`) | **UA face**, 10/600, inline-flex, about 19 px | panel face, 24 px | none |
| Undo, Mark read, Retry (`:331,:347,:352`) | **UA face 13.33 px, no padding** | panel face, 10 px, padding 3px 8px, 24 px | D24 `CARD_SECONDARY` |
| Fault buttons (`BridgeFaults.tsx:6-10`) | `font: inherit`, left, padding 6px 8px | identical | none |

**What changes on screen in 1b:**
1. Shutdown footer: a `REASON (OPTIONAL)` label above the reason box; the box and the SHUTDOWN button are 24 px tall (were about 22 and 20); the footer is about 16 px taller, so the scrolling area above is that much shorter.
2. Shutdown behaviour: Escape takes back CONFIRM; leaving the button takes it back at once (was after 200 ms); the cursor shows "wait" while the request runs.
3. Thread rows grow to fit 24x24 lock icons (each row about 9 px taller).
4. Communications: the selects, search box and Search are 24 px tall (2 to 3 px taller); nothing else moves.
5. Engineering, Environment: the volume slider and the voice dropdown are always shown under their switches; right-click on Sound or Voice opens the browser's own menu now; voice names show "(natural)" or "(online)" in text instead of glyphs.
6. Task cards: Approve and Reject in the panel's monospace face (were the browser's face), still centred, 24 px tall; clicking a collapsed card's progress line no longer expands it.
7. Notification cards: Pre-clear and Accept in the panel face; Mark read, Retry and Undo smaller (10 px, were 13.3 px) and padded like their siblings; all 24 px tall. Open room context looks the same and keeps the focus ring while loading.
8. Focus ring: every converted control, the native fields included, shows the amber 1 px ring (the Faults buttons already did).
9. Not visible: the switches report on/off; the fields are named; the fault row names its evidence only while it is shown.

**How the Builder shows everything else is unchanged:** the footprint (section 13 files only); 6.5-6 and the 1a pins for inline styles; spec 1 for computed face, alignment and size at three viewports; the request-shape cases (6.4-4, 6.5-5) for Shutdown and the build queue; the #1373 cases (1a 6.7-11/12, spec 5).

---

## 11. What does not change (do not build)

- Requests: `/api/system/shutdown`, `/api/build/queue/{approve,reject}`, `/api/notifications/{id}/{ack,accept,context}`, `/api/decision-pre-clearances`, `/api/wardroom/threads/{id}`, `/api/system/communications/settings`, `/api/wardroom/dms/archive`. Their handlers' error handling too (F37, F39).
- `BridgeNotifications.tsx:1-239` (section 7), `BridgeKanban.tsx`, `stations.tsx`, `BridgePanel.tsx` apart from Section 9's comments, `FullSystem.tsx`, `FullKanban.tsx`, `ConnectPhoneCard.tsx`, `ShipsLockerPanel.tsx`.
- `audio/voice.ts`, `audio/soundEngine.ts`, the store and its persisted keys (`hxi_sound_volume`, `hxi_voice_name` and the toggles' keys are written by the same calls as before).
- Any server voice list (`getServerPiperVoices`, or `getServerVoiceCatalogue` after AD-738f S2). Server voices are chosen per crew member in the profile (S2 D9), never in this select.
- 1a's primitives other than `Button`'s additive `pending` and the `color.label` token.

---

## 12. Not used in 1b: `useOverlayLifecycle`

1b adds no surface that opens and closes (D23). The removed voice popup had a document `mousedown` listener and no focus handling; the native select needs neither. Anything 1b adds inside the Bridge must not assume Escape reaches it after the Bridge's handler: the Bridge handles Escape on the panel root in the bubble phase, so a control that wants Escape must handle it on itself and `preventDefault` (as Shutdown does).

---

## 13. Milestones (each a bounded Builder delegation)

Commands from `ui/` in the **build worktree** only, Node 22.23.5, Vitest with `--maxWorkers=2`. Never `npm run build` in `D:\ProbOS\ui`, never `--outDir`, never `playwright.config.ts`, never `npm run dev` without `--config`, never restart the vessel. No `npm`, `npx`, Vitest or Playwright command runs until the orchestrator says the host is free.

| M | Files | Focused gate (workers; wall limit) | Exit | Budget |
|---|---|---|---|---|
| **M0** drift (fail closed) | none | the five checks below | all hold, else stop and return to the Architect | 15 calls |
| **M1** primitives | Changed: `components/ui/Button.tsx`, `components/ui/tokens.ts`, `components/ui/__tests__/Button.test.tsx` (additions), `components/ui/__tests__/tokens.test.ts` (D25). New: `components/ui/Toggle.tsx`, `components/ui/Field.tsx`, `components/ui/__tests__/Toggle.test.tsx`, `components/ui/__tests__/Field.test.tsx`. | `npx vitest run src/components/ui src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx src/components/approvals src/components/__tests__/StationRowsKeyboard.bf725.test.tsx src/__tests__/App.bf710.test.tsx --maxWorkers=2` (10 min); `npx tsc -b` (5 min) | green | 90 calls |
| **M2** System, Communications, Faults | Changed: `components/bridge/BridgeSystem.tsx`, `BridgeCommunications.tsx`, `BridgeFaults.tsx`. New: `components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`. | `npx vitest run src/components/bridge src/components/ui src/__tests__/WorkStateReconciliation.issue1375.test.tsx --maxWorkers=2` (15 min: `BridgeFaults.test.tsx:503` spawns the owned Python backend, `D:\ProbOS\.venv\Scripts\python.exe`, no vessel); `npx tsc -b` | green; 0 pin edits | 110 calls |
| **M3** Environment, cards, notifications | Changed: `components/bridge/BridgeEnvironment.tsx`, `BridgeCards.tsx`, `BridgeNotifications.tsx`. New: `components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`. | `npx vitest run src/components/bridge src/components/ui src/__tests__/BridgeEnvironment.test.tsx src/__tests__/WorkStateReconciliation.issue1375.test.tsx src/__tests__/BuildQueueApprove.bf937.test.tsx src/__tests__/IntentSurface. src/components/profile/__tests__/ProfileChatTab.crewSession.test.tsx src/navigation/__tests__/singleEntry.guard.ad1308.test.ts --maxWorkers=2` (20 min); `npx tsc -b` | green; 0 pin edits | 130 calls |
| **M4** guard, comments, browser | Changed: `components/ui/__tests__/convertedAreas.guard.test.ts`, `ui/playwright.ad1202.config.ts` (one line), `components/BridgePanel.tsx`, `components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx`, `components/__tests__/StationRowsKeyboard.bf725.test.tsx` (comments only). New: `ui/e2e/ad1202-bridge-stations.spec.ts`. | `npx vitest run src/components/ui/__tests__/convertedAreas.guard.test.ts src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx src/components/__tests__/StationRowsKeyboard.bf725.test.tsx src/__tests__/App.bf710.test.tsx --maxWorkers=2` (5 min); `npx playwright test -c playwright.ad1202.config.ts` (workers 1; 20 min; 1a's 15 runs plus 15); `npx playwright test -c playwright.ad1207.config.ts` (15 min); `npx playwright test -c playwright.issue1369.config.ts` (15 min); then `npm run build` once (10 min) | green; escapes and browser errors empty; the build writes only the worktree's `ui/dist` | 140 calls |
| **M5** mutations, audit, trackers | Changed: `PROGRESS.md`, `DECISIONS.md`; the ledger pair via `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`. | section 14 against the M4 tree; section 15 | every mutant killed or explained; every audit row evidenced | 90 calls |

M4 was built and reviewed in two parts: M4a (the guard, the config line and the F5 comments) and M4b (the browser spec), committed separately.

**M0 checks (from the repository root; any failure stops the build):**
1. `<1a>` is `54505c33` (PR #2036's merge; `git log --grep "#1142"` finds only 1a's branch commits, not the merge): `git merge-base --is-ancestor 54505c33 HEAD` succeeds. `git log --oneline --merges --grep "pull request #2038" -n 1` names AD-1308 slice 1's merge (`<s1>`; for a squash merge, the commit whose subject ends `(#2038)`). No `<s1>`: stop (1b is verified against slice 1's tree).
2. `git diff --stat be749176 <1a> -- ui/src/components/bridge/BridgeSystem.tsx ui/src/components/bridge/BridgeCommunications.tsx ui/src/components/bridge/BridgeEnvironment.tsx ui/src/components/bridge/BridgeCards.tsx ui/src/components/bridge/BridgeNotifications.tsx ui/src/components/bridge/BridgeFaults.tsx ui/src/components/bridge/BridgeKanban.tsx ui/src/audio/voice.ts ui/src/audio/soundEngine.ts ui/src/__tests__/BridgeEnvironment.test.tsx ui/src/components/bridge/FullSystem.test.tsx ui/e2e/_helpers.ts ui/package.json ui/package-lock.json` is **empty**.
3. `git diff --stat <1a> HEAD --` on the same paths lists two files (plus the S2 Part B paths below, if it has merged): `BridgeNotifications.tsx`, where `git diff <1a> HEAD` shows only slice 1's `navigate` import (`:7`) and its room-open call (`:195`, replacing `current.openGroupChatThread(hostId, thread.id)`); and `ui/package-lock.json`, whose only hunk is `641b16dc`'s `cross-spawn` 7.0.6 -> 7.1.2 (#2029 S1). Anything else stops. Section 7's lines are anchored at `570c7446`; re-grep them if `HEAD` differs. **AD-738f S2 Part B exception (checks 2 and 3):** when `ui/src/audio/voice.ts` at `HEAD` exports `getServerVoiceCatalogue`, S2 Part B has merged and two paths may differ by S2's change only: in `git diff be749176 HEAD -- ui/src/audio/voice.ts` every hunk is the `getServerPiperVoices` -> `getServerVoiceCatalogue` rename, its types and its parse helpers (S2 9.1), and `getAvailableVoices`, `setPreferredVoiceName`, `getCurrentVoiceName`, `speakResponse` and `findPreferredVoice` are untouched; in `ui/src/__tests__/BridgeEnvironment.test.tsx` the only change is the mock key `getServerPiperVoices` -> `getServerVoiceCatalogue`. Anything else stops. Re-anchor this prompt's `voice.ts` line citations by grep.
4. Grep the 1a interfaces this prompt extends: `export type ButtonProps = Omit<React.ComponentPropsWithRef<'button'>, 'type'> & { type?: 'button' | 'submit' };` and `export function Button({ type = 'button', style, ref, ...rest }: ButtonProps)` in `Button.tsx`; `export function useField(options: { hasDescription: boolean; hasError: boolean }): FieldA11y` in `useField.ts`; `event.defaultPrevented` in `overlay.ts`'s `onKeyDown`; `COLOURS_ALREADY_IN_THE_TREE` in `tokens.test.ts`; in `convertedAreas.guard.test.ts` an `ALLOWLIST` of `{ file, snippet, reason }`, the stale-entry rule, the vacuous-import rule and the self-test (1a section 7); in `playwright.ad1202.config.ts` port `5193`, `strictPort`, `proxy: {}` (in `vite.ad1202.config.ts`) and `testMatch: 'ad1202-bridge-shell.spec.ts'`. A different shape that still expresses D22 is re-anchored and reported; one that cannot is a stop.
5. When the host is free: `npm ci`, then `npx vitest run src/components/ui --maxWorkers=2` green.

Commit per milestone with explicit paths (`git add <paths>`; never `git add -A`); `git add -p` for `PROGRESS.md` and `DECISIONS.md`; `git diff --cached --stat` before each commit, stop on an unexpected file with more than 200 deletions.

---

## 14. Mutation table (run once against the M4 tree; the campaign of record)

Record the base tree and each file's sha256. A later candidate whose files match does not repeat it; if a file differs, rerun only its rows.

| # | File | Mutant | Must fail |
|---|---|---|---|
| 1 | `Button.tsx` | `pending` still calls `onClick` | 6.1-2, 6.4-4, spec 2 |
| 2 | `Button.tsx` | `pending` renders native `disabled` | 6.1-1, 6.4-4, 6.5-7 |
| 3 | `Button.tsx` | no `aria-busy` when pending | 6.1-1, 6.5-7, spec 2 |
| 4 | `Toggle.tsx` | `aria-pressed` instead of `role="switch"`/`aria-checked` | 6.2-1, 6.2-8, 6.5-1, spec 3 |
| 5 | `Toggle.tsx` | `onCheckedChange(checked)` | 6.2-2, 6.5-1 |
| 6 | `Field.tsx` | drop `htmlFor` and `aria-labelledby` | 6.3-1, 6.3-2, 6.4-1, spec 4 |
| 7 | `Field.tsx` | drop `aria-describedby` | 6.3-3, 6.5-3 |
| 8 | `Field.tsx` | label rendered after the control | 6.3-5 |
| 9 | `BridgeSystem.tsx` | Escape while armed not `preventDefault`ed | 6.4-3 |
| 10 | `BridgeSystem.tsx` | Escape handled while unarmed | 6.4-3 |
| 11 | `BridgeSystem.tsx` | blur no longer disarms | 6.4-2 |
| 12 | `BridgeSystem.tsx` | `pending={false}` | 6.4-4, spec 2 |
| 13 | `BridgeSystem.tsx` | body without `reason` | 6.4-4, spec 2 |
| 14 | `BridgeSystem.tsx` | the reason label says "Shutdown reason" | `stations.test.tsx:147`, `WorkStateReconciliation…:785` |
| 15 | `BridgeCommunications.tsx` | drop `dmRank.controlProps` | 6.4-6, 6.4-8, spec 4 |
| 16 | `BridgeFaults.tsx` | row `controls` omitted | 6.4-7 |
| 17 | `BridgeEnvironment.tsx` | volume back behind a `showVolume` flag | 6.5-2, spec 3 |
| 18 | `BridgeEnvironment.tsx` | `voiceschanged` listener not removed | 6.5-4 |
| 19 | `BridgeEnvironment.tsx` | `speakResponse` called with voice output off | 6.5-3 |
| 20 | `BridgeCards.tsx` | Approve without `textAlign: 'center'` | 6.5-6, spec 1 |
| 21 | `BridgeCards.tsx` | body without `id={bodyId}` | 6.5-5 |
| 22 | `BridgeNotifications.tsx` | Open uses `disabled={loading}` | 6.5-7 |
| 23 | `BridgeNotifications.tsx` | `CARD_SECONDARY` without `fontSize` | 6.5-6, spec 1 |
| 24 | `BridgeNotifications.tsx` | wrap the Open control in a `div` | 1a 6.7-11, spec 5 |
| 25 | guard | `controlFree` check skipped | 6.6-2 |
| 26 | guard | one-token rule skipped | 6.6-3 |
| 27 | `tokens.ts` | `label: '#8888a1'` | `tokens.test.ts` set test |

Notes. Row 9: browser test 2 does not kill it, so its cell now names 6.4-3 only. `BridgeSystem.tsx` calls `event.stopPropagation()` as well as `event.preventDefault()` on the armed Escape, and the Bridge's `onKeyDown` is a bubbling React handler, so with `preventDefault` removed the key still never reaches it and the Bridge stays open in Chromium; the converse mutant (`stopPropagation` removed, `preventDefault` kept) is equivalent for the mirror reason, because the Bridge reads `defaultPrevented`. Only case 6.4-3, which reads `defaultPrevented` itself, tells the two apart. Row 6 in the browser: the first whole-file run was killed by the runner's wall (the mutant makes tests 2 and 3 wait out their 60 s timeouts in every project) and was not counted; the row was re-run on test 4 alone and fails there, at the accessible-name assertion, in all three projects. The build-time campaigns (each milestone's own rows plus extras; 122 mutant runs in all) left six survivors besides row 9, all recorded: the `Field` label's `fontSize` is pinned by no case (three runs of one mutant; follow-up F57(b)); a `div` around the `Toggle`'s button changes no case (F57(a)); `stopPropagation` removed from the armed Escape (the equivalent above); and Retry never pending, which cannot be observed because Retry unmounts on activation (F41).

**Campaign of record (2026-12-03).** Run on the final tree of slice 1b, in clean exports with a copied install: the Vitest rows on `refs/review/hxi1b-m4b-r1` and the browser rows on `refs/review/hxi1b-m4b-r2`. The two differ only in the browser spec (r2 is the reviewed spec of M4b's commit `9a207193`, root tree `52501fdc4e818809cfc8bebf28c06734a8b593bf`, parent `4a04bdf3`); the product files and unit tests of both are byte-equal to those of the M4a commit `4a04bdf3`. Every row is one or two exact-string edits applied to the export, run through the capped runner, and restored and hash-verified afterwards (0 restore failures). The Vitest rows ran with `--maxWorkers=1`: the M1 rows over `src/components/ui` plus the two new Bridge test files, the others over the file or files that carry the named cases. The browser rows ran `npx playwright test -c playwright.ad1202.config.ts --workers=1` on the spec, in all three projects (390, 768 and 1440 px; row 6 on test 4 alone, because its mutant makes tests 2 and 3 wait out their 60 s timeouts in every project and a whole-file run hit the runner's 300 s wall). A row is killed when the named command fails; a run killed by a limit is never counted.

| # | Mutant (contract row) | Vitest killers | Browser killers (3 projects each) |
|---|---|---|---|
| 1 | `Button.tsx`: `pending` still calls `onClick` | 6.1-2, 6.1-3, 6.4-4, 6.4-6, 6.5-7, 6.5-8 | spec 2 |
| 2 | `Button.tsx`: `pending` renders native `disabled` | 6.1-1, 6.4-4, 6.4-6, 6.5-7, 6.5-8 | n/a |
| 3 | `Button.tsx`: no `aria-busy` when pending | 6.1-1, 6.1-4, 6.4-4, 6.4-6, 6.5-7, 6.5-8 | spec 2, spec 5 |
| 4 | `Toggle.tsx`: `aria-pressed` instead of `role="switch"` and `aria-checked` | 6.2-1 to 6.2-8, 6.5-1 to 6.5-3, 6.5-9 | spec 1, spec 3 |
| 5 | `Toggle.tsx`: `onCheckedChange(checked)` | 6.2-2, 6.5-1, 6.5-3 | n/a |
| 6 | `Field.tsx`: drop `htmlFor` and `aria-labelledby` | 6.3-1 to 6.3-4, 6.3-7, 6.4-1, 6.4-4, 6.4-8, 6.5-2 to 6.5-4, 6.5-9 | spec 4 |
| 7 | `Field.tsx`: drop `aria-describedby` | 6.3-3, 6.3-6, 6.5-3 | n/a |
| 8 | `Field.tsx`: label rendered after the control | 6.3-5 | n/a |
| 9 | `BridgeSystem.tsx`: Escape while armed not `preventDefault`ed | 6.4-3 | SURVIVED: no test fails (see the notes) |
| 10 | `BridgeSystem.tsx`: Escape handled while unarmed | 6.4-3 | n/a |
| 11 | `BridgeSystem.tsx`: blur no longer disarms | 6.4-2 | n/a |
| 12 | `BridgeSystem.tsx`: `pending={false}` | 6.4-4 | spec 2 |
| 13 | `BridgeSystem.tsx`: body without `reason` | 6.4-4 | spec 2 |
| 14 | `BridgeSystem.tsx`: the reason label says "Shutdown reason" | 6.4-1, 6.4-4, the `SHUTDOWN` pins in `stations.test.tsx` and `WorkStateReconciliation.issue1375.test.tsx` | n/a |
| 15 | `BridgeCommunications.tsx`: drop `dmRank.controlProps` | 6.4-6, 6.4-8 | spec 1, spec 4 |
| 16 | `BridgeFaults.tsx`: row `controls` omitted | 6.4-7 | n/a |
| 17 | `BridgeEnvironment.tsx`: volume back behind a `showVolume` flag | 6.5-2, 6.5-9 | spec 1, spec 3, spec 4 |
| 18 | `BridgeEnvironment.tsx`: `voiceschanged` listener not removed | 6.5-4 | n/a |
| 19 | `BridgeEnvironment.tsx`: `speakResponse` called with voice output off | 6.5-3 | n/a |
| 20 | `BridgeCards.tsx`: Approve without `textAlign: 'center'` | 6.5-6 | spec 1 |
| 21 | `BridgeCards.tsx`: body without `id={bodyId}` | 6.5-5 | n/a |
| 22 | `BridgeNotifications.tsx`: Open uses `disabled={loading}` | 6.5-7 | n/a |
| 23 | `BridgeNotifications.tsx`: `CARD_SECONDARY` without `fontSize` | 6.5-6 | spec 1 |
| 24 | `BridgeNotifications.tsx`: the Open control wrapped in a `div` | 6.5-7, 1a's `BridgeShell.ad1202.test.tsx` #1373 source check | spec 5 |
| 25 | guard: `controlFree` check skipped | 6.6-2 | n/a |
| 26 | guard: one-token rule skipped | 6.6-3 | n/a |
| 27 | `tokens.ts`: `label: '#8888a1'` | the `tokens.test.ts` set test | n/a |

Result: 27 contract rows, 27 killed by at least one Vitest case, and in every row the Vitest cases that section 14 names failed. 12 of those rows were also run in the browser: 11 killed, 1 survived. Every one of the 27 rows is killed by at least one named test.

SHA-256 of each mutated file at the final tree:

| File | sha256 |
|---|---|
| `ui/src/components/bridge/BridgeCards.tsx` | `a5c01e2fbefc4625e69ba4489f4689c2be54b9847c259bf154d33633bd994e6a` |
| `ui/src/components/bridge/BridgeCommunications.tsx` | `068ec2a429345a101e9145bf640d16cc8f8817b065cd683cd396d80302530e93` |
| `ui/src/components/bridge/BridgeEnvironment.tsx` | `a9cec2993942b0fc2db93076c687dfe5ff193eb9a37fa01c17042f7cb1c9b759` |
| `ui/src/components/bridge/BridgeFaults.tsx` | `453b13268588aa3b1aa8c49a638f7794f69a83ce93259165233c375a0ed7ce65` |
| `ui/src/components/bridge/BridgeNotifications.tsx` | `80f71214d44480bb0cfa0e28fcc340f77845fa3d6383f126d107c59e22914e88` |
| `ui/src/components/bridge/BridgeSystem.tsx` | `7c3425717b515fc633c1a277036b995977aa49beb5086a532ff5c93593d6482f` |
| `ui/src/components/ui/Button.tsx` | `d3401c0b2be111f0d205515c0cf0bb43e84b982dc3cdc3ea264af70e1289437f` |
| `ui/src/components/ui/Field.tsx` | `f2ba1a32c2670c9a7407093a44b65763626f52b9f0ce93a7de4af2ba7005f76a` |
| `ui/src/components/ui/Toggle.tsx` | `23f0c94234ebad8b62d5f5ccd591bec8e2be4871c94208903803f9a02ce5feaf` |
| `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` | `8f38a792ed4c57e551c0cb4f0c77e92dee67428a1c6e5d7e287d6449188266c4` |
| `ui/src/components/ui/tokens.ts` | `e9a1439bce4f25327e1fe8f85865d6ddbc13112abbf216ee048efdb3abd68062` |

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Delivered by | Proven by |
|---|---|---|
| 1 primitives | M1 | 6.1 (6 cases added to `Button.test.tsx`), 6.2 (8, `Toggle.test.tsx`), 6.3 (7, `Field.test.tsx`), the tokens set test (D25), `tsc -b` clean; mutation rows 1 to 8 and 27 |
| 2 System | M2 | 6.4-1 to 6.4-5 and 6.4-8, browser test 2 (Shutdown); the six `SHUTDOWN` pins unchanged; mutation rows 9 to 14 |
| 3 Communications | M2 | 6.4-6, 6.4-8, browser test 4 (the field-name scan); mutation row 15 |
| 4 Faults | M2 | 6.4-7, `BridgeFaults.test.tsx`, `fault-visibility.spec.ts` (the ad1207 config: 4 passed); mutation row 16 |
| 5 Environment | M3 | 6.5-1 to 6.5-4, `BridgeEnvironment.test.tsx`, browser test 3; mutation rows 17 to 19 |
| 6 Cards | M3 | 6.5-5, 6.5-6, `BuildQueueApprove.bf937.test.tsx`, browser test 1; mutation rows 20 and 21 |
| 7 Notifications | M3 | 6.5-7, 6.5-8, the three notification suites, 1a's 6.7-11 and 6.7-12, browser test 5; mutation rows 22 to 24 |
| 8 guard | M4a | 6.6 (3 cases; 43 in the file); mutation rows 25 and 26 |
| 9 F5 comments | M4a | `ApprovalsKeyboard.bf724`, `StationRowsKeyboard.bf725` and `App.bf710` pass with their assertions unchanged (comment-only edits; 80 passed with the guard) |
| 10 browser | M4b | `npx playwright test -c playwright.ad1202.config.ts`: 30 passed (1a's 15 plus 15); the unchanged `ad1207` (4 passed) and `issue1369` (70 passed, 1 failed: the base's known `conversation-viewport.spec.ts:72`, follow-up F35a); escapes, sockets and browser errors empty after every test; `npm run build` exit 0 |

---

## 16. Order and parallel work

- **Needs merged first:** AD-1202 1a (merged 2026-12-03 as `54505c33`, PR #2036).
- **AD-1308 slice 1:** nothing functional; **it merges first** (PR #2038) and 1b builds on its tree (`570c7446`), so there is no merge conflict to resolve. Shared file: `BridgeNotifications.tsx` (slice 1 added the `navigate` import, `:7`, and the room-open call, `:195`, both inside section 7's untouched `:1-239`; 1b edits the controls at `:254-383`). Its guard `singleEntry.guard.ad1308.test.ts` scans 1b's files and runs in M3's gate (6.7). Merge `origin/main` into 1b before its gate as usual.
- **AD-1308 slices 2a and 2b:** edit none of 1b's files (`ad-1308-s2a` lines 719, 767; `ad-1308-s2b` line 424).
- **AD-738f S2** does not build on D21's select (S2 D9): its per-agent server-voice picker is the profile's, and the Bridge select keeps its browser-voice source. Either merge order works. S2's only touch on 1b's files is a comment step (S2 9.6) that finds D21's marker already in its D9 wording and changes nothing. If S2 Part B merges first, M0 check 3's exception admits its `voice.ts` rename; if 1b merges first, S2's M0 re-enumeration of `getServerPiperVoices` mock keys picks up 1b's new `BridgeEnvironmentFeed.ad1202.test.tsx`.

---

## 17. Tracking

**`PROGRESS.md`** (top, in the file's style):

```markdown
**AD-1202 slice 1b (2026-MM-DD), #1142 -- the Bridge stations on the shared controls; slice 1 complete; UI only.**
- **Primitives.** `Toggle` (a switch with a required name), the stacked `Field` (label, control, description, error), and `Button`'s `pending` state (focusable, busy, not activatable).
- **Bridge.** Every control in the seven station bodies and cards is a shared primitive or a named native field: Shutdown has a labelled reason, Escape takes back an armed confirm, and a confirmed request cannot be sent twice; the Environment toggles are switches; the volume and voice picker are visible, labelled controls (no right-click); task cards expand from a real button.
- **Guard.** The seven files are under the converted-area guard (Kanban as control-free; six named native fields allowlisted).
- **Measured.** Every 1b control at least 24x24 px at 390, 768 and 1440 px; no unnamed or placeholder-only field in the open Bridge; a pending room open still cancels when the Bridge closes in Chromium.
- **Not claimed.** Screen readers and touch were not tested; Input/Select primitives (F36) are later; the Bridge voice select lists browser voices only (server voices are chosen per crew member in the profile, AD-738f S2).
```

**`DECISIONS.md`** (Era V, in the file's style):

```markdown
### AD-1202 slice 1b -- Toggle, Field and pending; the Bridge exemplar complete (2026-MM-DD, #1142)

- *Scope.* `components/ui/{Toggle,Field}.tsx` (new), `Button.tsx` (`pending`), the seven `bridge/*` bodies, the guard, the stations spec. Contract `prompts/ad-1202-s1b-the-bridge-stations.md`.
- *D17.* On/off settings are switches (`role="switch"`, `aria-checked`), named by their visible label.
- *D18.* One labelled-field primitive: stacked `Field`; inline rows use `useField` so no layout moves.
- *D19.* An in-flight action stays focusable (`aria-disabled`, `aria-busy`) instead of native `disabled`, except where a test reads native `disabled`.
- *D20.* Shutdown confirms in place; Escape takes back an armed confirm without closing the Bridge.
- *D21.* The Bridge voice picker is a native select over browser voices, for browser speech; per-agent server voices are chosen in the profile (AD-738f S2 D9), not here.
```

The ledger pair is regenerated by `scripts/gen_ad_ledger.py`, then `--check`. `docs/development/roadmap.md`: nothing (no BF).

---

## 18. Acceptance criteria (a Builder can run every line)

0. M0's five checks hold.
1. Each milestone's `npx vitest run … --maxWorkers=2` is green and `npx tsc -b` is clean.
2. No existing assertion changes; the only existing-test edits are the `tokens.test.ts` constant (D25) and Section 9's comments.
3. `npx playwright test -c playwright.ad1202.config.ts` passes both specs in all three projects; `escapedHttp`, `escapedSockets`, `browserErrors` empty.
4. `-c playwright.ad1207.config.ts` passes (4) and `-c playwright.issue1369.config.ts` passes unchanged but for the base's one known failure: 70 passed, 1 failed, `conversation-viewport.spec.ts:72` (follow-up F35a; AD-1308 slice 1's record shows the same result at the base).
5. Every 1b control is at least 24x24 CSS px; text-bearing `Button`s compute JetBrains Mono; the four overrides compute `text-align: center`.
6. No `button`, `input`, `select`, `textarea` or switch in the open, fully expanded Bridge is unnamed or placeholder-only.
7. Shutdown: one activation arms, Escape disarms and the Bridge stays open, a confirmed request is sent once with the typed reason, and the button is busy and focused while it runs.
8. `BridgeNotifications.tsx:1-239` is byte-identical to `570c7446` (slice 1's change included); its three suites and 1a's 6.7-11/12 pass; spec 5 passes.
9. The guard passes on the nine converted files with exactly six allowlist entries and fails its three self-tests' synthetic inputs.
10. `npm run build` in the build worktree writes only that worktree's `ui/dist`.
11. Every mutant in section 14 fails a named test, or its survival is explained. Row 9's survival in the browser is explained in section 14's notes.
12. `scripts/gen_ad_ledger.py --check` passes.
13. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1202 slice 1b, UI only: `Button` gains `pending`; new `Toggle` and stacked `Field`; the seven Bridge station bodies and cards migrated onto the shared controls; the Shutdown reason named and its confirm given Escape and an in-flight guard; the voice picker and volume made visible labelled native controls; the seven files under the converted-area guard. Contract `prompts/ad-1202-s1b-the-bridge-stations.md`.
>
> **Properties to verify.**
> 1. `pending` keeps the button focusable and in the Tab order, sets `aria-disabled` and `aria-busy`, never renders `disabled`, and no activation path reaches `onClick`.
> 2. Every `Toggle` has exactly one name source and reports `aria-checked`; no `aria-pressed`.
> 3. Every `Field` control is named by its visible label; descriptions and errors are linked in that order.
> 4. Shutdown: the request is byte-identical; it can be sent at most once per confirm; Escape is handled only while armed; the Bridge's own Escape still works when unarmed.
> 5. `BridgeNotifications.tsx:1-239` is unchanged (AD-1308 slice 1's `navigate` call at `:195` included; nothing in 1b reads or calls `openAgentProfile`/`openGroupChatThread`); the Open control's parent is still the card root; nothing is inserted between the card root and its section.
> 6. Every pre-1b plain button that shows text now renders in the panel face, and each alignment or size override in section 10's table is present; nothing else changed in any style object.
> 7. No request, persisted key, store field or backend call is added or changed; no server voice list is called (`getServerPiperVoices`, or `getServerVoiceCatalogue` after AD-738f S2).
> 8. The guard cannot pass vacuously: `BridgeKanban` is control-free, each allowlist entry matches exactly one token, stale entries fail.
> 9. The browser config still cannot reach a backend (`proxy: {}`, `strictPort`, port 5193) and the new spec asserts escapes empty.
>
> **Consumers that must accept it.** `BridgePanel.tsx` (mounts `BridgeShutdown`, `TaskCard`, `NotificationCard`, `BridgeFaults`); `stations.tsx` (mounts `BridgeSystem`, `BridgeThreads`, `BridgeKanban`, `BridgeCommunications`, `BridgeEnvironment`); `FullSystem.tsx:66` (`ServiceReadiness`, outside the Bridge); `BridgeKanban.tsx:8` and `BridgeNotifications.tsx:9` (`BridgeCards` exports); every `Button`/`IconButton`/`Disclosure` consumer from 1a (`pending` is additive); the #1373 observer; AD-738f S2 (its 9.6 comment step expects D21's marker in the D9 wording).
>
> **Tests that must not change:** the pins in 6.7.
>
> **Live probes.** None. The live vessel and `D:\ProbOS\ui\dist` are out of bounds.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about four minutes)

**Do not press Enter twice on SHUTDOWN: the second press shuts the vessel down.**

1. Hard-refresh (Ctrl+F5). Open the Bridge. At the bottom, a small `REASON (OPTIONAL)` label sits above the reason box.
2. Tab to **SHUTDOWN** and press Enter once: it turns red and reads **CONFIRM**. Press **Escape**: it reads SHUTDOWN again and the Bridge stays open. Press Escape again: now the Bridge closes.
3. Open the Bridge, expand **Engineering**. Under Ambient sound there is a volume slider with a percentage; under Voice output a **Voice** dropdown listing the browser's voices. Right-clicking either button now shows the browser's menu, not a popup.
4. With Narrator on (Win+Ctrl+Enter), Tab to the Visual legend button: Narrator says "Visual legend, switch, off" (or "on"). Press Space: the legend toggles and Narrator reports the new state. Turn Narrator off.
5. If a task or notification card is showing: its buttons (Approve, Mark read, Accept) are in the panel's monospace face and a little taller. Tab to a notification's title and press Enter: the focus ring stays on it while it loads.

---

## 21. PR text rules (the orchestrator applies them)

- Subject without an `AD-` or `BF-` token and without close, fix or resolve; for example: `HXI Bridge stations on the shared controls (slice 1b)`.
- Body: UI only; the Captain rebuilds `ui/dist` after the merge; no vessel restart; the review rounds and `Size findings: <n>`.
- Ends with `Refs #1142.`

---

## 22. Follow-ups (with evidence; the orchestrator files one consolidated issue after a duplicate search)

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F36 | No `Input`, `Select` or `Range` primitive; six native Bridge fields are named but allowlisted | D22's allowlist | AD-1202 later slice, with AD-1312's Settings migration |
| F37 | A failed shutdown request is invisible: no `resp.ok` check, errors swallowed, the button returns to SHUTDOWN as if it worked | `BridgeSystem.tsx:94-101` | AD-1202 error-state slice |
| F38 | Arming Shutdown is announced only by the focused button's name changing to CONFIRM | `BridgeSystem.tsx:133` | AD-1202 later slice (status messages) |
| F39 | Bridge writes that ignore their result: thread lock flips without `resp.ok`; Approve/Reject, Mark read and Accept swallow failures; rank changes too | `BridgeSystem.tsx:162-173`; `BridgeCards.tsx:97-105`; `BridgeNotifications.tsx:206-217`; `useStore.ts:2837` | triage into a BF (not filed here) |
| F40 | The working-task pulse ignores reduced motion | `BridgeCards.tsx:126`, `BridgeKanban.tsx:29` (`neural-pulse`) | AD-1313 |
| F41 | Focus falls to `body` when a card control replaces itself: Pre-clear becomes Undo, Retry unmounts on activation, Mark read unmounts after the ack | `BridgeNotifications.tsx:298-340,346-355` | AD-1202 later slice |
| F42 | The notification Open control holds block `div`s inside a button; left as is to keep the #1373 card stable | `BridgeNotifications.tsx:262-291` | with F41 |
| F43 | Enter in the DM search box starts a second search while one runs (the button is pending; the box is not) | `BridgeCommunications.tsx:100` | AD-1202 later slice |
| F57 | Seven test-pin gaps and nits found in review and by the campaigns: (a) no case pins `Toggle`'s "no wrapper" (a `div` around the button passes); (b) no case pins `FIELD_LABEL_STYLE` (`fontSize` 10 to 11 survives three runs); (c) no guard case needs a `Field`-only import; (d) the guard's scan-set pin names the seven `BRIDGE_FILES`, not all nine `CONVERTED` keys; (e) browser test 2 does not pin `preventDefault` on the armed Escape (`stopPropagation` already keeps the Bridge open; 6.4-3 kills it); (f) the `tokens.test.ts:24` comment cites pre-1b lines (`BridgeEnvironment.tsx:67`, `BridgeCommunications.tsx:41`; the section-label style that carries the colour is now at `BridgeEnvironment.tsx:83` and `BridgeCommunications.tsx:49`); (g) the comment at `ad1202-bridge-stations.spec.ts:525` narrates the next statements | the campaign rows r29, x23, p57b, r17 and b09; the M1, M4a and M4b review reports; `Toggle.test.tsx`, `Field.test.tsx`, `convertedAreas.guard.test.ts`, `ad1202-bridge-stations.spec.ts` | AD-1202 later slice |
| F58 | The default `ui/playwright.config.ts` (`testDir ./e2e`, no `testMatch` or `testIgnore`) collects every isolated spec, and each fails in its setup there (`installIssue1369Isolation` wants an explicit `127.0.0.1` port). Pre-existing; no workflow runs it | `ui/playwright.config.ts`; `ui/e2e/_helpers.ts:125-128`; `ad1202-bridge-shell.spec.ts:159-161`; `ad1308-crew-room.spec.ts:137-141` | whoever next edits the config or adds an isolated spec |

---

## 23. Prior Art and Blind Spots

Date used for overdue checks: **2026-12-02**. `docs/research/reference-projects.md` rows for agent UIs (AG-UI, *never*; MCP Apps, overdue) were considered and deferred, as in 1a: they concern agent-to-frontend streaming and embedded apps, not controls. No row examined, so no row update.

| Source | Decision | Reason |
|---|---|---|
| Internal: 1a's contract and built primitives (`refs/review/hxi1a-m2-r2`) | **Absorb** | `Button`'s reset, `useField`, `Disclosure`, `IconButton` and the guard are extended, not duplicated. |
| Internal: the #1373 observer (`BridgeNotifications.tsx:100-163`) and 1a's 6.7-11/12 | **Absorb** | Section 7's "must not change" list and spec 5. |
| [WAI-ARIA APG switch](https://www.w3.org/WAI/ARIA/apg/patterns/switch/) | **Adopt** | Role `switch`, `aria-checked`, Space (Enter optional), a label that does not change with state, a group with `aria-labelledby` for a labelled set (the Environment group). |
| [React Aria Button `isPending`](https://react-aria.adobe.com/Button) | **Adapt** | "Pending buttons remain focusable, but are otherwise disabled." React Aria also announces the change; 1b sets `aria-busy` and `aria-disabled` explicitly and leaves a live announcement to F38. No dependency (D2). |
| React Aria `useField` (1a's adaptation) | **Absorb** | `Field` composes 1a's `useField`. |
| WCAG 2.2 SC 2.5.8 (24x24), 2.5.3 (label in name), 3.3.2 (labels or instructions), 4.1.2 (name, role, value) | **Adopt** | The 24 px minimums, the visible-label names, the switches' state. |
| Native `<select>` and `<input type="range">` with `aria-valuetext` | **Adopt** | #1142: established behaviour over a hand-rolled engine. |
| Server voice catalogues (`getServerPiperVoices`, renamed `getServerVoiceCatalogue` by AD-738f S2) | **Rejected for this select** | A different setting: server voices are chosen per crew member in the profile (S2 D9); a server id here would break the browser fallback (D21). |

**Blind spots named.**
1. Browser voices load asynchronously; the select listens for `voiceschanged` and starts from whatever `getAvailableVoices()` returns.
2. Headless Chromium may expose no voices; spec 3 accepts and records either state.
3. On a closed select, arrow keys change the value in Chromium on Windows, so each press can speak "Voice selected" when voice output is on. Accepted; today's click did the same once.
4. Safari and Firefox on macOS do not focus a button on click, so blur never disarms an armed Shutdown there; the same as today, and Escape now works whenever it has focus.
5. `aria-disabled` does not stop `user-event` clicks; the tests assert that `onClick` is not reached, not that the click is refused.
6. A converted file's comment containing the literal opening of a raw control would trip the guard (Section 5's rule).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R7 | Escape while a native select's popup is open: not asserted in any browser (Playwright cannot drive the OS popup reliably). If a browser delivers it to the page, the Bridge closes with the popup. | Reported here; the Captain's check 3 can try it by hand. |
| R8 | 1a's guard and spec pair are unbuilt at drafting time; their final shape may differ from 1a's section 7 and 8. | M0 check 4 (fail closed on a shape that cannot express D22). Closed 2026-12-03: built at `54505c33` in a shape that expresses D22 and D28 (25b). |
| R9 | Slice 1's `BridgeNotifications.tsx` edit may move lines. | Closed 2026-12-03: it moved every line after `:6` by one; re-anchored at `570c7446` (25b); M0 check 3 stops on anything further. |
| R10 | Screen readers and touch were not tested. | PROGRESS "Not claimed"; the Captain's Narrator step covers one reader. |

---

## 25. Verified Against Codebase (2026-12-03, `570c74468ecefbfc6a180d15cc3b384d632244fe`; 1a merged at `54505c33`)

First verified 2026-12-02 at `be749176` with 1a at `c42edbe4` (the block below). Re-verified 2026-12-03 in a checkout of `570c7446` (main `cf87ede8` plus AD-1308 slice 1): every row below was re-read there; rows that moved are corrected in place and listed, with the evidence, in 25b; the `refs/review/hxi1a-m2-r2` rows were re-read in the merged 1a files and hold. Commands were run with `git` and the Grep tool (ripgrep).

```
git rev-parse origin/main refs/review/hxi1a-m2-r2 refs/review/hxi1a-docs-r1
  be749176…  c42edbe4…  5a77c9c1…
git diff --stat be749176 refs/review/hxi1a-m2-r2
  1a touches BridgePanel.tsx, IntentSurface.tsx, HxiApprovalFocus.tsx, bridge/BridgeLauncher.tsx, components/ui/*, three tests; none of the seven bodies
git show refs/review/hxi1a-m2-r2:ui/src/components/ui/Button.tsx
  BARE_BUTTON: fontFamily/fontSize/fontWeight/fontStyle/lineHeight 'inherit', textAlign 'left', alignItems 'stretch', justifyContent 'flex-start'
  export type ButtonProps = Omit<React.ComponentPropsWithRef<'button'>, 'type'> & { type?: 'button' | 'submit' };
  export function Button({ type = 'button', style, ref, ...rest }: ButtonProps) — minimums applied last; no pending
git show …:ui/src/components/ui/Disclosure.tsx   expanded, onToggle, controls?; aria-controls only when expanded
git show …:ui/src/components/ui/IconButton.tsx   label required → aria-label; glyph in aria-hidden display:contents span
git show …:ui/src/components/ui/useField.ts      useField({hasDescription, hasError}) → labelId, descriptionId, errorId, controlProps, groupProps
git show …:ui/src/components/ui/overlay.ts       onKeyDown: if (!open || !closeOnEscape || event.key !== 'Escape' || event.defaultPrevented) return;
git show …:ui/src/components/ui/tokens.ts        color.{amber,textMuted,textDim,textFaint,text,panel,panelEdge,hairline,station}; size.minTarget 24
git show …:ui/src/components/ui/__tests__/tokens.test.ts  COLOURS_ALREADY_IN_THE_TREE, set equality
git show …:ui/src/components/BridgePanel.tsx     footer <BridgeShutdown />; TaskCard/NotificationCard in feed sections; panel fontFamily JetBrains Mono, no fontSize; comments ":143" and ":216" say "no global border-box"
git show …:ui/src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx | grep -n "it(…"
  :408 the #1373 source check… (card.parentElement at :425); :430 the same cancellation from inert and aria-hidden alone
Read ui/src/components/bridge/BridgeSystem.tsx   :63-67 refresh (28x28, disabled); :85-137 ShutdownControl; :95-99 request; :106-118 input placeholder; :119-134 button; :121 setTimeout 200; :190-200 lock (title only)
Read ui/src/components/bridge/BridgeCommunications.tsx  :51-52, :73-74 span + select; :56-58 select style; :93-107 label + search input; :108-118 Search disabled={searching}
Read ui/src/components/bridge/BridgeEnvironment.tsx     :27-48 popup state and document mousedown; :50-55 btnStyle fontFamily 'monospace'; :65-68 labelStyle #8888a0; :85-243 four buttons, :87/:131 onContextMenu, :108-125 range 60x4, :147-196 picker divs
Read ui/src/components/bridge/BridgeCards.tsx           :108-121 div onClick; :162 stopPropagation div; :188-207 Approve/Reject (no fontFamily)
Read ui/src/components/bridge/BridgeNotifications.tsx   (570c7446) :7 navigate import; :100-154 observer; :195 navigate({ kind: 'room', … }); :241-253 card root (cardRef :242); :254-261 Open disabled/aria-busy; :299-383 Pre-clear, Undo, Mark read, Retry, Accept (no fontFamily; Undo/Mark read/Retry no fontSize)
Read ui/src/components/bridge/BridgeFaults.tsx          :6-10 BUTTON; :64-67 refresh; :76-81 row aria-controls always; :99-105 prev/next disabled
Read ui/src/components/bridge/BridgeKanban.tsx          no button, input, select, textarea or onClick
Read ui/src/components/bridge/stations.tsx              (54505c33) :106 BridgeThreads; :117 BridgeCommunications; :156 BridgeKanban; :168 BridgeSystem; :203 BridgeEnvironment
Grep ui/index.html "box-sizing"                         :14 * { margin: 0; padding: 0; box-sizing: border-box; }
Read ui/src/audio/voice.ts                              :1249-1252 getAvailableVoices (en only); :1266-1281 getServerPiperVoices null unless 'piper'; :1283-1290 setPreferredVoiceName; :1292-1295 getCurrentVoiceName; :1184-1186 browser path uses findPreferredVoice
Grep ui/src/audio/soundEngine.ts "setVolume"            :33-38 safe without init; writes hxi_sound_volume
Grep ui/src/store/useStore.ts "set(SoundEnabled|…): ("  :890,903,904,912 (v: boolean) => void; :2828-2836 GET /api/system/communications/settings
Grep ui/src/hooks/useServiceStatus.ts "/api/"           :51 '/api/system/services'
Grep ui/src/hooks/useFaultReports.ts "select"           :265-267 select toggles (same id → null)
Grep ui/src/components/sidebar/threadApi.ts             :97 notification id must match ^[0-9a-f]{64}$
Read ui/e2e/_helpers.ts                                  :107 fixtures may return a promise; :191 key "METHOD path?search"; :193 body recorded; :207-208 deliveries; :153-172 speech and AudioContext denied
Read ui/src/__tests__/BridgeEnvironment.test.tsx        :15-22 voice mock; :44-46,:61-66,:71-73,:82-84,:93-95 queries by testid/title
Read ui/src/components/bridge/__tests__/stations.test.tsx :147,:162,:183 findByText(/SHUTDOWN/i)
Grep WorkStateReconciliation.issue1375.test.tsx          :785,:913 findByText(/SHUTDOWN/i); :813-826 Kanban testids; :1214 Open room context
Read ui/src/components/bridge/__tests__/BridgeFaults.test.tsx  (54505c33) :22-23 names; :139 hidden:true (1a); :309,:313 toBeDisabled; :503 owned Python backend
Grep FullSystem.test.tsx "Refresh service status"        :246,:248 toBeDisabled,:266,:302,:325
WebFetch APG switch; React Aria Button (isPending)       quoted in section 23
```

### Absence verified (2026-12-02)

```
CLAIM: 1b's primitives do not exist yet (no Toggle, no Field, no pending)
RUN:   git ls-tree -r --name-only refs/review/hxi1a-m2-r2 -- ui/src/components/ui ; git show …:ui/src/components/ui/Button.tsx
FOUND: Button, Disclosure, FocusRingStyle, IconButton, overlay, tokens, useField and six tests; Button has no `pending`
HOLDS: yes

CLAIM: no bridge body uses a portal or handles Escape
RUN:   Grep "createPortal|'Escape'|\"Escape\"|onKeyDown|addEventListener\('keydown" in the seven files
FOUND: BridgeCommunications.tsx:100 onKeyDown (Enter only)
HOLDS: yes

CLAIM: no test queries the Environment controls by role, or reads their on-state titles
RUN:   Grep -i "wake-word-toggle|ambient sound|Enable voice output|Toggle visual legend|Disable voice|Mute ambient|wake-word listening" in ui/ (excluding node_modules)
FOUND: BridgeEnvironment.test.tsx:45,62,72,83,94 (testid and off-state titles); source and comments only otherwise
HOLDS: yes

CLAIM: no test asserts native disabled on a control 1b moves to `pending`
RUN:   Grep "toBeDisabled|toBeEnabled|aria-disabled|aria-controls|aria-busy" in ui/src/components/bridge ; Grep "aria-controls|toBeDisabled|SHUTDOWN|Shutdown" in ui/e2e
FOUND: FullSystem.test.tsx:248 (Refresh service status: kept native); BridgeFaults.test.tsx:306,310 (Previous/Next: kept native); preClear.test.tsx:76,150 toBeEnabled (holds under pending); e2e: approval-ui.spec.ts only (not Bridge bodies)
HOLDS: yes

CLAIM: no test that renders the Bridge seeds a task card
RUN:   Grep "agentTasks: \[\s*\{|agentTasks: \[[a-zA-Z]|requires_action: true" in ui/src
FOUND: GlassAdaptive, GlassBridgeState, GlassLayer (render glass components, not BridgePanel), useStore.test.ts (store only)
HOLDS: yes

CLAIM: BridgeEnvironment does not read the server voice catalogue
RUN:   Grep "getServerPiperVoices|getAvailableVoices|voiceschanged" in ui/src
FOUND: BridgeEnvironment.tsx:14,35 getAvailableVoices only; getServerPiperVoices used by ProfileInfoTab.tsx:92 and mocks
HOLDS: yes

CLAIM: the only `?raw` scan of a 1b file is the BridgeNotifications emoji guard
RUN:   Grep "\?raw|readFileSync" in ui/src
FOUND: BridgeNotifications.test.tsx:11 (used at :112, emoji only); App.bf710.test.tsx:45 reads BridgePanel.tsx (1b changes comments only)
HOLDS: yes at be749176; NO at 570c7446 (re-run in 25b): AD-1308 slice 1's singleEntry.guard.ad1308.test.ts:9-12 also scans every 1b file (initializer reads and calls only; 1b adds none), and 1a's convertedAreas.guard.test.ts:22-23 scans BridgePanel.tsx (Section 9's comments must not contain a raw control's opening)
```

### Drift against 1a's prompt and the built tree

| 1a anchor reused | 1a says | Built / now | Status |
|---|---|---|---|
| 4.3 `Button` | no `pending`; reset; minimums last | as said (`Button.tsx`) | held; 1b extends additively |
| 10 item 3a | reset changes a plain UA button's face and centring | `Button.tsx` comment says so | held; section 10's table applies it to 1b |
| 4.5 `Disclosure` | `aria-controls` only when expanded | as said | held |
| 4.6 `useField` | signature and ids | as said | held |
| 4.7 `onKeyDown` ignores `defaultPrevented` | yes | as said | held (D20 relies on it) |
| 6.1-3 colour set test | fixed list, set equality | `COLOURS_ALREADY_IN_THE_TREE` | held; D25 appends one value |
| 6.7-11 `card.parentElement` | the Open control's parent is the card | `BridgeShell.ad1202.test.tsx:425` | held; section 7 keeps it |
| 6.10 `BridgeFaults.test.tsx:136` `hidden: true` | 1a's edit | in `c42edbe4` | held; 1b adds no closed-state query |
| 7 the guard | allowlist, stale, vacuous, self-test; "1b appends the seven `bridge/*` files" | **not built** at `c42edbe4` (M4 pending) | M0 check 4 |
| 8 config pair, port 5193 | `testMatch: 'ad1202-bridge-shell.spec.ts'` | **not built** | M0 check 4; D28 widens it |
| 11 "`BridgeNotifications.tsx` not edited" | 1a | not in 1a's diff stat | held |
| 12 Shutdown reason placeholder-only, owner 1b | `BridgeSystem.tsx:106-108` | same lines at `be749176` | held; D20 closes it |
| 22 F5, owner "with 1b" | `BridgePanel.tsx:173-177,252-256` | moved to `:143`, `:216` in `c42edbe4` | re-anchored; Section 9 greps |
| D14 hearing fixture | spec setup | 1a contract | reused in section 9 |

### 25a. Amendment (2026-12-03): AD-738f S2 D9 and D8

Cause: the AD-738f S2 contract (`prompts/ad-738f-s2-the-voice-catalogue-and-picker.md`) decided D9 (the Bridge select is the browser voice, not S2's control; it "replaces 1b's section 16 note") and D8 (`getServerPiperVoices` renamed `getServerVoiceCatalogue`, every mock key renamed). Edited: the header, the rejected-designs row (section 2), D21, section 5's marker comment, the harness line in 6.5, section 11, M0 check 3, section 16, the PROGRESS and DECISIONS text (17), review property 7 and the consumers line (19), and the server-catalogue row in section 23. No number, decision ID, test case, mutation row, acceptance line, allowlist entry or follow-up changed. The seam is gone: nothing in 1b is shaped for S2 to replace.

```
Read prompts/ad-738f-s2-the-voice-catalogue-and-picker.md
  :60   D8  getServerPiperVoices becomes getServerVoiceCatalogue ... Every test mock key ... is renamed
  :61   D9  Not the Bridge control ... This replaces 1b's section 16 note
  :512  voice.ts  getServerPiperVoices -> getServerVoiceCatalogue + types (9.1)
  :829  9.6 replacement comment text (adopted verbatim in section 5)
  :864  mock-key rename; re-enumerate at M0, since 1b and AD-1308 may add files
  :1071 recommends 1b ships the D9 wording so 9.6 finds nothing to change
grep -n "findPreferredVoice|setPreferredVoiceName|getServerPiperVoices|hxi_voice_name" ui/src/audio/voice.ts
  :129 function findPreferredVoice   :137 localStorage.getItem('hxi_voice_name')
  :1186 const voice = named ?? langMatch ?? findPreferredVoice();
  :1266 export async function getServerPiperVoices   :1283 export function setPreferredVoiceName
grep -n "getServerPiperVoices" ui/src/__tests__/BridgeEnvironment.test.tsx
  :17 getServerPiperVoices: vi.fn(async () => null),
grep -n "getServerPiperVoices|setPreferredVoiceName" ui/src/components (*.tsx)
  BridgeEnvironment.tsx:14,173 setPreferredVoiceName only; ProfileInfoTab.tsx:6,92 the only production getServerPiperVoices caller
```

### 25b. Drift against 1a as merged and AD-1308 slice 1 (2026-12-03)

Cause: 1a merged as `54505c33` (PR #2036); AD-1308 slice 1 (PR #2038) is the tree `570c7446`. Re-read in that checkout. **No decision, milestone file list, test count, mutation row or follow-up number changed.** M0 checks 1 and 3 were corrected (they were no longer true); M3's gate gained one existing test file (the slice 1 guard).

| File | Old anchor or statement | New anchor or statement | Decision or count |
|---|---|---|---|
| `bridge/BridgeNotifications.tsx` (slice 1) | import block; room open `:194` `current.openGroupChatThread(hostId, thread.id)` | `+import { navigate }` at `:7`; `:195` `navigate({ kind: 'room', hostId, threadId: thread.id })`; every later line +1 | none |
| same | must-not-change `:1-238`; observer `:99-153`/`:99-162`; Open `:253-260`; Pre-clear `:298-327`; Undo `:330-338`; Mark read `:346-348`; Retry `:351-353`; Accept `:356-381`; D24 `:309,314`; F39 `:205-216`; F41 `:297-339,345-354`; F42 `:261-290` | `:1-239`; `:100-154`/`:100-163`; `:254-261`; `:299-328`; `:331-339`; `:347-349`; `:352-354`; `:357-382`; `:310,315`; `:206-217`; `:298-340,346-355`; `:262-291` (sections 1, 3, 7, 8, 10, 11, 16, 18, 19, 22, 23, 26) | none (D24 anchor only) |
| `navigation/__tests__/singleEntry.guard.ad1308.test.ts` (slice 1, new) | absent | `?raw` glob of every non-test `src` file (`:9-12`), 1b's files included; a new 6.7 pin and in M3's gate | none; 0 new cases |
| `BridgeNotifications*.test.tsx` | 1b pins | unchanged files; also slice 1's proof of the `room` path (`navigationPaths.ad1308.test.tsx:4-5`) | none |
| `__tests__/IntentSurface.*` (M3 gate prefix) | 11 files | 12: `IntentSurface.crewPalette.ad1308.test.tsx` joins the prefix; it touches no 1b control | none |
| `ui/package-lock.json` | M0 check 3: empty `<1a>..HEAD` | `641b16dc` (#2029 S1): `cross-spawn` 7.0.6 -> 7.1.2, landed on main after 1a | M0 check 3 admits it |
| M0 check 1 | `git log --grep "#1142"` names 1a's merge | it names 1a's branch commits only; `<1a>` = `54505c33`; `<s1>` = the PR #2038 merge, now required | none |
| `bridge/__tests__/BridgeFaults.test.tsx` (1a) | `:136`, `:306,310`, `:500` | `:139`, `:309,313`, `:503` (D19, 6.7, M2) | none (D19 anchor only) |
| `bridge/stations.tsx` (1a) | `:98,109,148,160,195` | `:106,117,156,168,203` | none |
| `approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx` (1a) | "about `:509`" | `:516-520` | none |
| `components/ui/Button.tsx`, `useField.ts`, `overlay.ts`, `tokens.ts`, `tokens.test.ts` (1a merged) | read at `c42edbe4` | M0 check 4's quotes hold (`Button.tsx:44,49`; `useField.ts:20`; `overlay.ts:106`; `tokens.test.ts:20,49`); no `pending`, no `color.label` | none |
| `components/ui/__tests__/convertedAreas.guard.test.ts` (1a, built) | not built (R8) | `ALLOWLIST` of `{ file, snippet, reason }` (`:26,30`), keys under `src/components` (`:33-36`), stale rule (`:105`), vacuous-import rule (`:42,109-111,122-124`), self-tests (`:127-205`); snippet matched in the opening tag (`:83,98`) | none; D22 expressible |
| `playwright.ad1202.config.ts` / `vite.ad1202.config.ts` (1a, built) | not built (R8) | `testMatch: 'ad1202-bridge-shell.spec.ts'` (`:11`), port `PROBOS_AD1202_PORT ?? '5193'` (`:3`), `outputDir './test-results/ad1202'`; vite `strictPort` `:14`, `proxy: {}` `:15` | none; D28 expressible |
| `e2e/ad1202-bridge-shell.spec.ts` (1a, built) | not built | 5 tests (`:280,327,358,456,507`); `openApp` `'#desktop'` (`:177-178`); hearing fixture `:143`; escapes `:172-174`; report-only `outsideSettings` `:492-494` | none; 15 runs as M4 assumes |
| `BridgeShell.ad1202.test.tsx` (1a) | `:408-428`, `:425`, `:430` | unchanged | none |

Collisions (B): 1b's new files (`components/ui/{Toggle,Field}.tsx`, their tests, `BridgeSystemComms.ad1202.test.tsx`, `BridgeEnvironmentFeed.ad1202.test.tsx`, `e2e/ad1202-bridge-stations.spec.ts`) do not exist and match no slice 1 name; 1b adds no config pair (D28 widens 1a's on 5193; slice 1's is 5195, `playwright.ad1308.config.ts:3`); slice 1's contract uses no F36 to F43. 1b opens no room or thread: its only path is `handleOpen`, unchanged, which already calls `navigate`.

```
git diff --stat be749176 54505c33 -- ui/package-lock.json ui/package.json ui/src/components/bridge ui/src/audio ui/src/__tests__/BridgeEnvironment.test.tsx ui/e2e/_helpers.ts
  BridgeLauncher.tsx, BridgeFaults.test.tsx, BridgeShell.ad1202.test.tsx, stations.test.tsx, stations.tsx   (none of M0 check 2's paths)
git diff --stat 54505c33 HEAD -- <M0 check 2's paths>
  ui/package-lock.json 6 +++---; ui/src/components/bridge/BridgeNotifications.tsx 3 ++-
git log --oneline 54505c33..HEAD -- ui/package-lock.json      641b16dc #2029 S1: ui/ locks cross-spawn 7.1.2
git show -s 54505c33      parents f87a132b 62c12ba9; "Merge pull request #2036 … (slice 1a)"
git log --oneline --grep "#1142" -n 5      62c12ba9, fd24c9ff, 0c8921f5, 5961f295, 182a255f (branch commits, no merge)
grep voice.ts             :1266 getServerPiperVoices (AD-738f S2 Part B not merged; check 3's exception not in play)
grep stations.test.tsx, WorkStateReconciliation.issue1375.test.tsx "SHUTDOWN"   :147,162,183; :785,913 (held)
```

Absence re-run (2026-12-03, at `570c7446`):

```
CLAIM 1 (no Toggle, Field or pending): ls ui/src/components/ui ui/src/components/ui/__tests__
  Button, Disclosure, FocusRingStyle, IconButton, overlay, tokens, useField; eight tests (closedSurfaces.ad1202 and convertedAreas.guard added); Button.tsx has no pending   HOLDS
CLAIM 2 (no portal or Escape in the seven files): Grep "createPortal|'Escape'|\"Escape\"|onKeyDown|addEventListener\('keydown"
  BridgeCommunications.tsx:100 (Enter only)   HOLDS
CLAIM 3 (Environment controls queried by testid/title only): Grep -i the same terms in ui/
  BridgeEnvironment.test.tsx:45,62,72,83,94; source and comments otherwise   HOLDS
CLAIM 4 (no native-disabled assertion on a control 1b makes pending): Grep in ui/src/components/bridge; Grep in ui/e2e
  FullSystem.test.tsx:248; BridgeFaults.test.tsx:309,313; preClear.test.tsx:76,150 toBeEnabled; BridgeShell.ad1202.test.tsx:183-195,319-324 (launcher and section aria-controls, 1a); e2e: approval-ui.spec.ts only   HOLDS
CLAIM 5 (no Bridge test seeds a task card): Grep in ui/src
  GlassAdaptive, GlassBridgeState, GlassLayer, useStore.test.ts   HOLDS
CLAIM 6 (BridgeEnvironment reads no server catalogue): Grep "getServerPiperVoices|getAvailableVoices|voiceschanged" in ui/src
  BridgeEnvironment.tsx:14,35 getAvailableVoices; ProfileInfoTab.tsx:92 the only production caller; mocks (+ navigationPaths.ad1308.test.tsx:51, slice 1)   HOLDS
CLAIM 7 (the only ?raw scan of a 1b file is the emoji guard): Grep "\?raw|readFileSync|import\.meta\.glob" in ui/src
  BridgeNotifications.test.tsx:11; singleEntry.guard.ad1308.test.ts:9-12 (all non-test src); convertedAreas.guard.test.ts:22-23 (BridgePanel, BridgeLauncher)   NO: corrected in place and in 6.7
CLAIM (new) no slice 1 test touches a 1b control: Grep "SHUTDOWN|Shutdown|Refresh service status|Open room context|notification-pre-clear|Mark read|wake-word|Approve|Ambient|Voice output|Faults \(" in *ad1308* and paletteCommands.test.ts; "Shutdown|Open room context|bridge-panel|Bridge" in ad1308-crew-room.spec.ts
  rank fields in two fixtures; ad1308-crew-room.spec.ts:189 'Bridge commands' listbox   HOLDS
CLAIM (new) no production file in 1b's scope names the room initializers: Grep "openAgentProfile|openGroupChatThread|navigate\(" in ui/src/components/bridge, ui/src/components/ui, BridgePanel.tsx
  BridgeNotifications.tsx:195 navigate( only; BridgeNotifications.test.tsx:236-237 (a test; the guard excludes tests)   HOLDS
```

### 25c. Amendments after the build and its reviews (2026-12-03)

1. D19 and 6.5: Retry's `pending` can never show: `handleOpen` runs `setLoading(true); setMessage(null)` (`BridgeNotifications.tsx`), so Retry unmounts on activation (F41). 6.5 has no Retry-pending case; the campaign extra "Retry is never pending" is an unreachable-path equivalent.
2. D20 and 6.7: six pins, not five, find the Shutdown button with `findByText(/SHUTDOWN/i)`; `ApprovalsInBridge.test.tsx:199` was missing from the list. `stations.test.tsx:162` uses `getByText`; the other five use `findByText`.
3. 6.4-8: "the footer" is the `BridgeShutdown` group mounted by `BridgePanel.tsx`, not a separate element.
4. Section 5: the Voice select calls `getAvailableVoices()` at mount; before 1b it ran only after a right-click had opened the picker. It is guarded by `voice.ts` returning `[]` without `speechSynthesis`.
5. Section 14 row 9: browser test 2 does not kill it (`stopPropagation` keeps the Bridge open); the cell names 6.4-3 only.
6. Section 18 item 4: the issue1369 config is 70 passed, 1 failed, the base's known failure (F35a); the ad1207 config is 4 passed.
7. Section 13: M4 was built as M4a and M4b.
8. D25: the `tokens.test.ts:24` comment cites pre-1b lines (F57(f)).
9. Section 9, test 4: "a non-empty accessible name" is asserted with Playwright's own computation (`toHaveAccessibleName`), after review showed that the first version's DOM-text scan also counted `aria-hidden` text; the scan stays for the report, the named-control list and the placeholder-only restriction, because Playwright's computation accepts a placeholder.
10. 4.2: `Toggle` clears a caller's `aria-pressed` at runtime, because omitting it from the props type cannot stop a hyphenated JSX attribute.
11. Follow-ups F57 and F58 are in section 22.

---

## 26. Execution instructions (the highest-risk constraints, restated)

1. M0 is fail-closed. A guard or config shape that cannot express D22/D28 is a stop, not an improvisation.
2. `BridgeNotifications.tsx:1-239` does not change (it holds AD-1308 slice 1's `navigate` call). The Open control stays the card root's direct child.
3. The Shutdown request does not change. The reason label must not contain "shutdown".
4. Keep native `disabled` on Refresh service status and Previous/Next faults.
5. Every allowlisted field keeps its snippet on the token's line; no comment in a converted file contains a raw control's opening.
6. Never `playwright.config.ts`, never `D:\ProbOS\ui`, never a vessel restart; no command runs until the host is free.
