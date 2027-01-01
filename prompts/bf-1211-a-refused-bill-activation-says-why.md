# BF-1211 -- A refused bill activation says why

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in three rounds of the contract review and three rounds of the code review. Revision 1 (43 hunks) after round 1 (thirteen findings: two P2, six P3 and five P4, each held true by the orchestrator and against the tree by the Architect): the list read that follows an accepted activation waited for the answer's body, so a body that hangs would have kept the list back (the regression: the answer's headers now start the read, and only the body's read waits); a request that cannot be built is a result and not a rejection; the new activation gives only the validated id; every held case releases and drains in a `finally`; one killer label matched two runs (`[500:]`); and the fallback wording, the reach of BILLS, the limit of ten active instances, the description of the vessel, the count of URL lines and the optional check were corrected to say what the code does. Revision 2 (7 hunks, text only: the code and the tests are unchanged) after round 2 (two P3 findings): a failed or pending list read after an activation does not prove that the new instance is absent, because another read may already have supplied it, and the description of the other failures now separates the result for a request that could not be built, a recognized crew-scope refusal and an OK answer that cannot be read from the remaining HTTP and network failures. Round 3, by a fresh reviewer, found no blocker and no size finding. Revision 3 (7 hunks: one line in the new test file TB and text; the code is unchanged) after round 1 of the code review (two findings: one P3 in the text, one P4 in the test): the table of outcomes named a `?token=` that a header cannot carry as a cause for which the base does nothing, but the base does not read the token and sent the request, so the row is split in two, with the base's behaviour for each; the page's token as `Authorization` is named among what `crewScopeFetch` adds, and a new limit says that such an address can no longer activate a bill; and case B-8 now asserts first that its context is not JSON. Revision 4 (5 hunks, text only: the code, the tests and every count are unchanged) after round 2 of the code review (one P3 finding, about revision 3's text): the tokens for which the candidate cannot build its request are those that `Headers.set` refuses as an `Authorization` value (a code unit above U+00FF, a NUL, or a CR or LF that is not part of the token's trailing white space), and not every token with a character that a header cannot carry, because trailing CR, LF, tab and space are removed first and such a token is sent as the base sent it; the table's row and the limit say so, the paragraph "The request itself" now claims only that the route's own answer does not depend on a token that is sent, and section 15 holds the evidence for the class. Revision 5 (one clause of section 15, text only, by the orchestrator) after round 3 of the code review (two findings): the evidence row said that only the token's trailing white space is removed, but the separating space of the `Bearer ` prefix goes too for a token of white space only (a P4 text defect of revision 4, repaired); and the base cell of the row for an OK body without a string `id` says "nothing", although the base selects the `id` of any truthy parsed body unchecked (a P3 finding that only an injected answer reaches, recorded as a follow-up and not repaired here: by reading, the vessel's instances always carry a string `id`, `src/probos/sop/instance.py:74, 90`).

**Status:** revision 5, after round 3 of the code review
**Issue:** #2034 (F504). It stays open.
**Depends on:** batches 13 and 14 (the tree only, no behaviour).
**Tests:** 15 new runs in 1 existing file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `da53dc918bcaae0d923baa7fe4a3358e42a4188e` (read at `003475975abb94fa543f584d6a7762ee4511a016`). Blobs: US `508d3f4dcebd5ecd61e19ec03c78166cc55094fa`, BD `266a9892347b7d6059434df6c5832a7833ddb25d`, TB `8bdfdacd60424acf7410055577fbdc4d256f70b8`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of every file.

## 0. Scope

What BILLS says after SET CONDITION. UI only.

**Short names:** **US** `ui/src/store/useStore.ts`; **BA** `ui/src/store/billActivation.ts` (new); **BD** `ui/src/components/BillDashboard.tsx`; **BW** `ui/src/components/bridge/bridgeWrites.ts` (read only); **TB** `ui/src/tests/BillDashboard.test.tsx`.

**Other changes**
- BF-1207 (`CompactApp.tsx` and its test): no shared changed production or test file.
- BF-1208: shares US. Its snapshot hunk is at US:3572-3583 in `speech-hxi-f223`. `activateBill` is at US:3322-3336 in both trees, 236 lines above it. Its other files (`WorkBoard.tsx`, `ProfileWorkTab.tsx` and its tests) are not touched.
- BF-1212 (`GroupChatHeader.tsx`) and BF-1213 (`ProfileChatTab.tsx`): no shared changed production or test file.
- The trackers `DECISIONS.md` and `PROGRESS.md` are shared: every change edits them.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| US-1 to US-3, BA (new file), BD-1 to BD-4, TB-1, TB-2 | 15 | 14 fail, 1 passes | 1 to 17 | 631 files, 7,870 passed, 1 skipped (predicted) |

## 1. Problem

`activateBill` returns `null` for a refusal and for a request that fails (US:3329-3335). Its one production caller then does nothing (BD:192-195). The Captain presses SET CONDITION and sees nothing.

**Reach.** Ordinary, by reading, not measured in a browser. In the full HXI, the BILLS tab (`ui/src/components/ViewSwitcher.tsx:39, 53`) needs a stage that is not CANVAS (`:32`). In a window of 900 px or more it then stands in the navigation band. In a narrower one it is under Navigate, once that list is open (`ui/src/components/shell/ShipNav.tsx:18, 49, 54-55, 162-166, 181-198`). It opens the dashboard at `ui/src/App.tsx:133`, its only mount. A healthy vessel can refuse:

| Answer of `POST /api/bills/activate` | Cause | Line, by reading |
|---|---|---|
| 503 `{error: "Bill System not available"}` | no bill runtime | `src/probos/routers/bills.py:165-167` |
| 404 `{error: "Bill '<id>' not found"}` | unknown bill | `bills.py:168-172` |
| 400 `{error: "Max concurrent bill instances (10) reached"}` | ten instances are active at that moment | `src/probos/sop/runtime.py:119-126`; `config/system.yaml:2311` |
| 400 `{error: "Cannot assign roles: <ids>. Bill '<id>' requires all roles filled."}` | nobody fills a role | `sop/runtime.py:161-165`; `config/system.yaml:2313` |
| 500 `{error: "Activation failed"}` | any other exception of the activation call itself | `bills.py:173-181` |
| 200, the instance | `instance.to_dict()` | `bills.py:182`; `src/probos/sop/instance.py:87-119` |

The route has no crew-scope check, so it sends no 401 or 403 of its own. A 422 (`detail` is a list) needs a body that is not JSON, has no string `bill_id`, or has a `context` that is not an object (`bills.py:27-31`). The page sends none of these. An exception in the lookup of the bill or in `to_dict()` is outside the route's guard, so that 500 does not carry this `error`.

**The 500 does not prove that nothing happened.** The instance is stored at `sop/runtime.py:173-174`, before the events at `:177-195`. `_emit` has no guard (`:638-641`), so an exception there gives a 500 for an active bill.

## 2. Solution

`activateBill` sends with `jsonPost` (`ui/src/utils/crewScopeFetch.ts:27-33`). At the headers of an OK answer it asks for the list, without waiting for it, and then it reads the body. It gives the new instance's `id`, or a note, and does not reject. `BillCard` holds its button until the answer is read and draws the note as an alert at the bottom of its own card.

| Outcome | On the base | Now: the note | Selected | List read |
|---|---|---|---|---|
| OK with an instance | selected after the list read has ended | none | yes, without waiting for the list | yes |
| OK, body `null`, not JSON, or without a string `id` | nothing. An object without an `id` selects `undefined` | "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated." | no | yes |
| 400, 404 or 503 with a nonempty string in `error` | nothing | "The vessel did not activate this bill: " and that string | no | no |
| 401 or 403 with a code of the crew-scope check; this route has no such check | nothing | the text of `crewScopeRefusal` for that code, which ends "Nothing was sent." | no | no |
| any other status, or one of these five without that `error` or code | nothing | "The vessel did not confirm SET CONDITION (500). The bill may still have been activated.", with the status that came. If `detail` is a nonempty string, or an object with a nonempty string `code`, the note is "The vessel did not confirm SET CONDITION (500: <that string>)." and has no second sentence | no | no |
| no answer | nothing | "SET CONDITION got no answer from the vessel. The bill may still have been activated." | no | no |
| the request cannot be built: a `context` that is not JSON. The page passes no `context` | nothing | "The HXI could not send SET CONDITION. Nothing was activated." | no | no |
| `Headers.set` refuses the page's `?token=` (decoded) as `Authorization`, so the request cannot be built now: the token has a code unit above U+00FF, a NUL, or a CR or LF that is not part of its trailing white space. Trailing CR, LF, tab and space are removed first, so a token with no other fault is sent, and the row of its answer applies | no failure: the base does not read the token. The request goes out, and the row of its answer applies | "The HXI could not send SET CONDITION. Nothing was activated." | no | no |
| none yet: the request runs | nothing | none yet | no | no |
| OK headers, and a body that has not ended | the list is read, nothing is selected | none yet | not yet | yes, at the headers |
| the headers of any other status, and a body that has not ended | nothing | none yet | no | no |

In the last three rows the button is held. In the others it is free again when the note or the selection is there. On the base it is never held.

**Decisions**
- **The note lives in its card.** One consumer reads it, and the card's key is the bill (BD:205). It goes with the next press on that bill, or when he leaves BILLS. A success on another bill and a read of the list leave it: it still tells what became of that press.
- **The `error` field is shown only for 400, 404 and 503.** The route sends these before it activates and stores the instance, so "did not activate" is true. The 500's fixed text names no cause.
- **One card's button is held, not all.** A second press would send a second activation. It carries `aria-disabled` and `aria-busy` and looks faded. It is not natively `disabled`, because Chromium takes the focus from a control that becomes so (measured in BF-1064). Two real presses are two tasks, and React renders between them (by reading).
- **The list is asked for at the OK headers, as on the base, and nothing waits for it.** An answer whose body hangs still has the list read (B-7). A list read that fails or hangs holds back neither the selection nor the button (B-4). The list can land first: then the new instance shows unselected until the body is read.
- **`sendWrite` (BW:21-29) is not used here.** It reads the body before it returns (BW:28), so the list would wait for the body.
- **`role="alert"`.** The press removes the old note and the answer inserts a new one, so the same text twice is two insertions. Nothing moves the focus.
- **Existing tokens:** `#d05050` and 12 px, as a failed step uses the colour (BD:120). No shared primitive is adopted here.

**The request itself** is the same but for what `crewScopeFetch` adds (`ui/src/utils/crewScopeFetch.ts:20-25`): same origin, no redirect, no cache, and the page's token as `Authorization` when its address has one. The base sets none of these. This route reads no token (by reading), so its own answer does not depend on a token that is sent. Whether the vessel's HTTP server takes every such token was not checked.

### Limits

- The note goes when he leaves BILLS. If he leaves while a request runs, nobody is told of a refusal, and the button is free when he comes back.
- A request that never ends holds that one button until he leaves BILLS. So does an answer of any status whose body never ends. No note comes then, and the page does not select the new instance, though the list may show it. On the base the button stayed free.
- The list read after an accepted activation can fail or hang. A read that fails keeps the list as it was (US:3311-3320). The new instance is then selected, and its detail shows only if the current list contains the selected id. If it does not, nothing says so. Another read may already have supplied it: the mount's, or one that any of the eight Bill events starts (US:4359-4367) while the event stream is up. On the base the same held after a failed read, and a hung one selected nothing.
- Under the COMPLETED filter the new instance does not show while it is active, even when the list contains it, as on the base (BD:185-190).
- A page whose `?token=` is refused by `Headers.set` (the table above; for example, a character above U+00FF) cannot activate a bill, and the note says that the HXI could not send it. On the base that activation went out, because the base does not read the token. With such a token every request that goes through `crewScopeFetch` fails before it is sent, because the header is set before each `fetch`. A token whose only fault is trailing CR, LF, tab or space is not refused: these are removed, and the request goes out.
- The note has a contrast of about 4 to 1 on the card, by calculation: the dashboard's own error colour.

### Rejected

- **A note in the store.** More state for one reader.
- **One note for the whole dashboard.** It would not say which bill.
- **`unconfirmedNote` changed to read `error`.** Its other callers would change their texts.
- **The new instance put into the list from the answer.** The list has its own read and its own events.

## 3. The change

Each SEARCH occurs once.

**US-1.** The imports.

```
<<<<<<< SEARCH
import { EMPTY_WORK_TAB_FORMS, postWorkItem, type WorkItemOutcome, type WorkTabForms } from './workTabForms';
=======
import { EMPTY_WORK_TAB_FORMS, postWorkItem, type WorkItemOutcome, type WorkTabForms } from './workTabForms';
import { jsonPost, readJson } from '../utils/crewScopeFetch';
import { BILL_NOT_SENT, billActivation, type BillActivation } from './billActivation';
>>>>>>> REPLACE
```

**US-2.** The type.

```
<<<<<<< SEARCH
  activateBill: (billId: string, context?: Record<string, unknown>) => Promise<any>;
=======
  activateBill: (billId: string, context?: Record<string, unknown>) => Promise<BillActivation>;
>>>>>>> REPLACE
```

**US-3.** The action.

```
<<<<<<< SEARCH
  activateBill: async (billId: string, context?: Record<string, unknown>) => {
    try {
      const res = await fetch('/api/bills/activate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bill_id: billId, context: context ?? {} }),
      });
      if (res.ok) {
        await get().fetchBillInstances();
        const instance = await res.json();
        return instance;
      }
    } catch { /* log-and-degrade */ }
    return null;
  },
=======
  // BF-1211 (#2034 F504): gives the new instance's id, or the text that the bill's card shows, and does not reject. The headers
  // of an OK answer start the list read, before the body is read: a body that hangs does not keep the list back. The list is
  // not awaited: one that fails or hangs does not hold back the answer.
  activateBill: async (billId: string, context?: Record<string, unknown>) => {
    let sending: Promise<Response>;
    try {
      sending = jsonPost('/api/bills/activate', { bill_id: billId, context: context ?? {} });
    } catch {
      return BILL_NOT_SENT; // thrown before the request, as for a `context` that is not JSON
    }
    let response: Response;
    try {
      response = await sending;
    } catch {
      return billActivation({ ok: false, status: null, body: null });
    }
    if (response.ok) void get().fetchBillInstances();
    return billActivation({ ok: response.ok, status: response.status, body: await readJson(response) });
  },
>>>>>>> REPLACE
```

**BA-1.** New file `ui/src/store/billActivation.ts`:

```ts
/* BF-1211 (#2034 F504): what SET CONDITION gives back: the id of the vessel's new instance, or the text that the bill's card
 * shows. Only the id is checked, so only the id is given. */
import { unconfirmedNote } from '../components/bridge/bridgeWrites';
import type { BillInstanceView } from './types';

export type BillActivation = { instance: Pick<BillInstanceView, 'id'>; note: null } | { instance: null; note: string };

/** For a request that could not be built. */
export const BILL_NOT_SENT: BillActivation = {
  instance: null, note: 'The HXI could not send SET CONDITION. Nothing was activated.',
};

const UNCERTAIN = 'The bill may still have been activated.';

/** The route sends these with its reason in `error`, before it activates and stores the instance (`src/probos/routers/bills.py:165-178`).
 *  Its 500 is not one of them: the vessel stores the instance before it sends its events (`src/probos/sop/runtime.py:173-195`). */
const REFUSALS = [400, 404, 503];

export function billActivation(answer: Parameters<typeof unconfirmedNote>[0]): BillActivation {
  const body = (answer.body ?? {}) as Record<string, unknown>;
  if (answer.ok) {
    if (typeof body.id === 'string') return { instance: { id: body.id }, note: null };
    return { instance: null, note: `The vessel's answer to SET CONDITION could not be read. ${UNCERTAIN}` };
  }
  if (REFUSALS.includes(answer.status ?? 0) && typeof body.error === 'string' && body.error) {
    return { instance: null, note: `The vessel did not activate this bill: ${body.error}` };
  }
  return { instance: null, note: unconfirmedNote(answer, 'SET CONDITION', UNCERTAIN) };
}
```

**BD-1.** The card's state and its press.

```
<<<<<<< SEARCH
  defn: BillDefinitionView;
  onActivate: (billId: string) => void;
}) {
  return (
=======
  defn: BillDefinitionView;
  onActivate: (billId: string) => Promise<string | null>;
}) {
  // BF-1211 (#2034 F504): while this bill's request runs, a press sends nothing. Then the card shows the note, if there is one.
  const [sending, setSending] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const press = async () => {
    if (sending) return;
    setSending(true);
    setNote(null);
    setNote(await onActivate(defn.bill_id));
    setSending(false);
  };

  return (
>>>>>>> REPLACE
```

**BD-2.** The button.

```
<<<<<<< SEARCH
          onClick={(e) => { e.stopPropagation(); onActivate(defn.bill_id); }}
          style={{
            background: '#304060', border: '1px solid #5090d0', borderRadius: 4,
            color: '#5090d0', padding: '4px 12px', cursor: 'pointer', fontSize: 12,
          }}
=======
          onClick={(e) => { e.stopPropagation(); void press(); }}
          aria-disabled={sending || undefined} // not `disabled`: the button keeps the focus
          aria-busy={sending || undefined}
          style={{
            background: '#304060', border: '1px solid #5090d0', borderRadius: 4,
            color: '#5090d0', padding: '4px 12px', fontSize: 12,
            cursor: sending ? 'default' : 'pointer', opacity: sending ? 0.5 : 1,
          }}
>>>>>>> REPLACE
```

**BD-3.** The note.

```
<<<<<<< SEARCH
        {defn.activation?.trigger ? ` · trigger: ${defn.activation.trigger}` : ''}
      </div>
=======
        {defn.activation?.trigger ? ` · trigger: ${defn.activation.trigger}` : ''}
      </div>
      {note && (
        <div role="alert" style={{ color: '#d05050', fontSize: 12, marginTop: 8 }}>{note}</div>
      )}
>>>>>>> REPLACE
```

**BD-4.** The handler.

```
<<<<<<< SEARCH
  const handleActivate = async (billId: string) => {
    const inst = await activate(billId);
    if (inst) selectInstance(inst.id);
  };
=======
  const handleActivate = async (billId: string): Promise<string | null> => {
    const { instance, note } = await activate(billId);
    if (instance) selectInstance(instance.id);
    return note;
  };
>>>>>>> REPLACE
```

## 4. Tests

**Why TB.** It is the dashboard's own test file, it is a `.tsx`, and Vitest collects it: `ui/vitest.config.ts` sets no `include`, so the default pattern applies. Its three cases drive the store only. The store's new return has one consumer, so the new cases test it through the page. Only B-8 calls the store, with an input that the page never gives.

**TB-1.** The header and the imports.

```
<<<<<<< SEARCH
import { describe, it, expect, beforeEach } from 'vitest';
import { useStore } from '../store/useStore';
=======
/* The BILLS dashboard: its store actions (AD-618d), and what it says after SET CONDITION (BF-1211, #2034 F504).
 *
 * The only double is `fetch`. The first two cases assign their own and do not put it back; the third sends nothing. In the
 * BF-1211 describe, one stub answers the dashboard's three requests and throws for any other; each case compares all its
 * requests. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import BillDashboard from '../components/BillDashboard';
import type { BillDefinitionView, BillInstanceView } from '../store/types';
import { useStore } from '../store/useStore';
>>>>>>> REPLACE
```

**TB-2.** The new cases.

```
<<<<<<< SEARCH
    useStore.getState().selectBillInstance(null);
    expect(useStore.getState().billSelectedInstanceId).toBeNull();
  });
});
=======
    useStore.getState().selectBillInstance(null);
    expect(useStore.getState().billSelectedInstanceId).toBeNull();
  });
});

describe('BILLS says what became of SET CONDITION (BF-1211)', () => {
  const READ_BILLS = 'GET /api/bills/definitions';
  const READ_LIST = 'GET /api/bills/instances';
  const ACTIVATE = 'POST /api/bills/activate';
  const MOUNT = [READ_BILLS, READ_LIST];

  type Reply = () => Response | Promise<Response>;
  const json = (body: unknown, status = 200): Response =>
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

  /** One bill in the shape of `_serialize_definition` (`src/probos/routers/bills.py:212-259`). */
  const bill = (bill_id: string, title: string, description: string, role_id: string, department: string): BillDefinitionView => ({
    bill_id, title, description, version: 1,
    activation: { trigger: 'manual', authority: 'captain' },
    roles: [{ role_id, department, count: '1', qualifications: [] }],
    steps: [{ step_id: 'report', name: 'Report', role: role_id, action: 'cognitive_skill', gateway_type: 'none', timeout: 300 }],
    step_count: 1, role_count: 1,
  });
  /** One activation of it in the shape of `BillInstance.to_dict` (`src/probos/sop/instance.py:87-119`). */
  const activated = (id: string, of: BillDefinitionView): BillInstanceView => ({
    id, bill_id: of.bill_id, bill_title: of.title, bill_version: of.version,
    status: 'active', activated_by: 'captain', activated_at: 1798761600, completed_at: null,
    role_assignments: {
      [of.roles[0].role_id]: { agent_id: 'agent-1', agent_type: 'officer', callsign: 'Bones', department: of.roles[0].department },
    },
    step_states: {
      report: {
        status: 'pending', assigned_agent_id: null, assigned_agent_callsign: null, started_at: null, completed_at: null, error: null,
      },
    },
    activation_data: {},
  });

  const QUARTERS = bill('general_quarters', 'General Quarters', 'All-hands battle stations.', 'medical_chief', 'medical');
  const RESEARCH = bill('research_consultation', 'Research Consultation', 'A structured investigation.', 'data_analyst', 'science');
  const EARLIER = activated('0e0e0e0e0e0e', RESEARCH);
  const NEW = activated('0a1b2c3d4e5f', QUARTERS);
  const NO_ROLE = "Cannot assign roles: medical_chief. Bill 'general_quarters' requires all roles filled.";
  const TOO_MANY = 'Max concurrent bill instances (10) reached';

  let requests: string[];
  let sent: Array<{ body: unknown; type: string | null }>;
  /** What the vessel lists, and how it answers the list read and the activation. */
  let listed: BillInstanceView[];
  let list: Reply;
  let answer: Reply;

  beforeEach(() => {
    requests = [];
    sent = [];
    listed = [EARLIER];
    list = () => json({ instances: listed, count: listed.length });
    answer = () => { throw new Error('This case plans no activation'); };
    useStore.setState({ billDefinitions: [], billInstances: [], billSelectedInstanceId: null });
    vi.stubGlobal('fetch', async (input: string, init: RequestInit = {}): Promise<Response> => {
      const key = `${init.method ?? 'GET'} ${input}`;
      requests.push(key);
      if (key === READ_BILLS) return json({ definitions: [QUARTERS, RESEARCH], count: 2 });
      if (key === READ_LIST) return list();
      if (key === ACTIVATE) {
        sent.push({ body: JSON.parse(String(init.body)), type: new Headers(init.headers).get('Content-Type') });
        return answer();
      }
      throw new Error(`Not expected: ${key}`);
    });
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  const card = (of: BillDefinitionView): HTMLElement => screen.getByText(of.description).parentElement as HTMLElement;
  const button = (of: BillDefinitionView): HTMLElement => within(card(of)).getByRole('button', { name: 'SET CONDITION' });
  const held = (of: BillDefinitionView): boolean => button(of).getAttribute('aria-disabled') === 'true';
  const selected = (): string | null => useStore.getState().billSelectedInstanceId;
  /** The open detail of an instance: its id and its status. */
  const detail = (of: BillInstanceView): string => `${of.id} · active`;

  /** Lets the page finish what an answer starts: the body, the list read and the selection. It waits for no state. */
  async function drain(): Promise<void> {
    await act(async () => {
      for (let turn = 0; turn < 10; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
    });
  }

  /** Holds a reply until `release`, which also drains, so that no work outlives the case. */
  function hold(reply: Reply): { reply: Reply; release: () => Promise<void> } {
    let give: () => void = () => {};
    const gate = new Promise<void>((resolve) => { give = resolve; });
    return { reply: () => gate.then(reply), release: async () => { give(); await drain(); } };
  }

  /** One reply whose headers come at once and whose body ends at `release`, which also drains. */
  function holdBody(body: unknown, status: number): { reply: Reply; release: () => Promise<void> } {
    let end: () => void = () => {};
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        end = () => {
          controller.enqueue(new TextEncoder().encode(JSON.stringify(body)));
          controller.close();
        };
      },
    });
    return {
      reply: () => new Response(stream, { status, headers: { 'Content-Type': 'application/json' } }),
      release: async () => { end(); await drain(); },
    };
  }

  async function open(): Promise<void> {
    render(<BillDashboard />);
    await screen.findByText('BILL CATALOG (2)');
    await screen.findByText('INSTANCES (1)');
    expect(requests, 'premise: the two reads of the mount').toEqual(MOUNT);
    expect(selected(), 'premise: nothing is selected').toBeNull();
    expect(screen.queryByRole('alert'), 'premise: no note').toBeNull();
    expect(held(QUARTERS) || held(RESEARCH), 'premise: both buttons are free').toBe(false);
  }

  it("B-1 a refusal shows the vessel's reason under its own bill, selects nothing and frees the button", async () => {
    await open();
    answer = () => json({ error: NO_ROLE }, 400);
    fireEvent.click(button(QUARTERS));

    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(`The vessel did not activate this bill: ${NO_ROLE}`);
    expect(card(QUARTERS).contains(alert)).toBe(true);
    expect(held(QUARTERS)).toBe(false);
    expect(selected()).toBeNull();
    expect(requests).toEqual([...MOUNT, ACTIVATE]);
  });

  // The vessel sends neither the empty reason nor an OK answer without an instance: those rows guard the page.
  it.each<[string, Reply, string, boolean]>([
    ['no answer', () => Promise.reject(new TypeError('Failed to fetch')),
      'SET CONDITION got no answer from the vessel. The bill may still have been activated.', false],
    ['500', () => json({ error: 'Activation failed' }, 500),
      'The vessel did not confirm SET CONDITION (500). The bill may still have been activated.', false],
    ['500 as text', () => new Response('Internal Server Error', { status: 500 }),
      'The vessel did not confirm SET CONDITION (500). The bill may still have been activated.', false],
    ['empty reason', () => json({ error: '' }, 400),
      'The vessel did not confirm SET CONDITION (400). The bill may still have been activated.', false],
    ['OK null', () => json(null),
      "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", true],
    ['OK not JSON', () => new Response('<html></html>'),
      "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", true],
    ['OK no id', () => json({}),
      "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", true],
  ])('B-2 %s: the note says that the bill may still have been activated', async (_label, reply, text, listRead) => {
    await open();
    listed = [EARLIER, NEW];
    answer = reply;
    fireEvent.click(button(QUARTERS));

    expect((await screen.findByRole('alert')).textContent).toBe(text);
    await screen.findByText(listRead ? 'INSTANCES (2)' : 'INSTANCES (1)');
    expect(held(QUARTERS)).toBe(false);
    expect(selected()).toBeNull();
    expect(requests).toEqual(listRead ? [...MOUNT, ACTIVATE, READ_LIST] : [...MOUNT, ACTIVATE]);
  });

  it("B-3 while the request runs, that bill's button is held, keeps the focus and sends nothing more", async () => {
    await open();
    listed = [EARLIER, NEW];
    const waiting = hold(() => json(NEW));
    answer = waiting.reply;
    try {
      button(QUARTERS).focus();
      fireEvent.click(button(QUARTERS));
      expect(requests, 'premise: the request runs').toEqual([...MOUNT, ACTIVATE]);

      expect(held(QUARTERS)).toBe(true);
      expect(button(QUARTERS).getAttribute('aria-busy')).toBe('true');
      expect(button(QUARTERS).style.opacity).toBe('0.5');
      expect(button(QUARTERS).hasAttribute('disabled')).toBe(false);
      expect(document.activeElement).toBe(button(QUARTERS));
      expect(held(RESEARCH), 'the other bill is free').toBe(false);

      fireEvent.click(button(QUARTERS));
      expect(requests, 'the second press sent nothing').toEqual([...MOUNT, ACTIVATE]);
    } finally {
      await waiting.release();
    }
    await screen.findByText(detail(NEW));
    await waitFor(() => expect(held(QUARTERS)).toBe(false));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(requests).toEqual([...MOUNT, ACTIVATE, READ_LIST]);
  });

  it('B-4 a list read that hangs holds back neither the selection nor the button', async () => {
    await open();
    listed = [EARLIER, NEW];
    const waiting = hold(list);
    list = waiting.reply;
    answer = () => json(NEW);
    try {
      fireEvent.click(button(QUARTERS));
      await waitFor(() => expect(selected()).toBe(NEW.id));
      await waitFor(() => expect(held(QUARTERS)).toBe(false));
      expect(screen.getByText('INSTANCES (1)'), 'premise: the list has not answered').toBeTruthy();
      expect(requests).toEqual([...MOUNT, ACTIVATE, READ_LIST]);
    } finally {
      await waiting.release();
    }
    await screen.findByText(detail(NEW));
  });

  it('B-5 an accepted activation shows its instance, and sends what it sent before', async () => {
    await open();
    listed = [EARLIER, NEW];
    answer = () => json(NEW);
    fireEvent.click(button(QUARTERS));

    await screen.findByText(detail(NEW));
    expect(screen.getByText('INSTANCES (2)')).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
    expect(sent).toEqual([{ body: { bill_id: 'general_quarters', context: {} }, type: 'application/json' }]);
    expect(requests).toEqual([...MOUNT, ACTIVATE, READ_LIST]);
  });

  it('B-6 a note stays when another bill is activated, and goes with the next press on its own bill', async () => {
    await open();
    answer = () => json({ error: TOO_MANY }, 400);
    fireEvent.click(button(QUARTERS));
    await screen.findByRole('alert');

    const other = activated('0b0b0b0b0b0b', RESEARCH);
    listed = [EARLIER, other];
    answer = () => json(other);
    fireEvent.click(button(RESEARCH));
    await screen.findByText(detail(other));
    expect(within(card(QUARTERS)).getByRole('alert').textContent).toBe(`The vessel did not activate this bill: ${TOO_MANY}`);

    const waiting = hold(() => json({ error: TOO_MANY }, 400));
    answer = waiting.reply;
    try {
      fireEvent.click(button(QUARTERS));
      expect(requests, 'premise: the request runs').toEqual([...MOUNT, ACTIVATE, ACTIVATE, READ_LIST, ACTIVATE]);
      expect(screen.queryByRole('alert')).toBeNull();
    } finally {
      await waiting.release();
    }
    expect((await screen.findByRole('alert')).textContent).toBe(`The vessel did not activate this bill: ${TOO_MANY}`);
    expect(requests).toEqual([...MOUNT, ACTIVATE, ACTIVATE, READ_LIST, ACTIVATE]);
  });

  // An OK answer has the list read at its headers, as before BF-1211; any other answer does not.
  it.each<[string, unknown, number, string[], string, string | null, string | null]>([
    ['accepted', NEW, 200, [...MOUNT, ACTIVATE, READ_LIST], 'INSTANCES (2)', NEW.id, null],
    ['refused', { error: NO_ROLE }, 400, [...MOUNT, ACTIVATE], 'INSTANCES (1)', null, `The vessel did not activate this bill: ${NO_ROLE}`],
  ])('B-7 %s: the button is held until the body of the answer ends', async (_label, body, status, ledger, count, id, text) => {
    await open();
    listed = [EARLIER, NEW];
    const waiting = holdBody(body, status);
    answer = waiting.reply;
    try {
      fireEvent.click(button(QUARTERS));
      await drain();
      expect(requests, 'the list read does not wait for the body').toEqual(ledger);
      expect(screen.getByText(count)).toBeTruthy();
      expect(held(QUARTERS)).toBe(true);
      expect(selected()).toBeNull();
      expect(screen.queryByRole('alert')).toBeNull();
    } finally {
      await waiting.release();
    }
    expect(held(QUARTERS)).toBe(false);
    expect(selected()).toBe(id);
    expect(screen.queryByRole('alert')?.textContent ?? null).toBe(text);
    expect(requests).toEqual(ledger);
  });

  it('B-8 a context that is not JSON gives a note, sends nothing and does not reject', async () => {
    const loop: Record<string, unknown> = {};
    loop.self = loop;
    expect(() => JSON.stringify({ bill_id: 'general_quarters', context: loop }), 'premise: the context is not JSON').toThrow(TypeError);
    await expect(useStore.getState().activateBill('general_quarters', loop)).resolves.toEqual({
      instance: null, note: 'The HXI could not send SET CONDITION. Nothing was activated.',
    });
    expect(requests).toEqual([]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| B-1, B-2 (seven runs), B-6 | the first `findByRole('alert')`: no alert comes within its second |
| B-3, B-7 (two runs) | `expect(held(QUARTERS)).toBe(true)`: it receives `false`. In B-7 [accepted] the base passes the ledger and the count before it: it reads the list at the headers too |
| B-4 | `expect(selected()).toBe(NEW.id)`: it stays `null` for a second, because the base awaits the list |
| B-5 | none: it passes, and guards today's behaviour |
| B-8 | `resolves.toEqual`: it receives `null` |

- **Held answers.** In the new runs, only B-3, B-4, B-6 and B-7 hold one. Each releases it and drains the page's remaining work in a `finally` that also runs when an assertion throws. The drain waits for no state, because row 11 takes one away.
- **Timers.** The code under test starts none, and no request here has a deadline. The tests' only timers are those of `findBy` and `waitFor`, one second at most each, and the ten zero-delay ones of each `drain`.
- **The crew-scope texts and the `detail` texts** have no run here: they are `unconfirmedNote`'s, which does not change, and this route sends neither for what the page sends.
- **jsdom keeps the focus on a natively disabled button too,** so B-3's focus line guards the re-render only. The missing `disabled` attribute is what it pins for Chromium.

**No browser row.** The alert is a text block in normal flow at the end of a card, with no popup, overlay or focus change near it. In `ui/e2e`, a search for `bills`, `bill` and `activate` finds no spec that opens BILLS or sends an activation. Three read the tab's name in their lists of stage tabs: `ad1308s2b-band.spec.ts:35`, `ad1308s3a-lifecycle.spec.ts:39, 585` and `ad1308s3c-layout.spec.ts:47, 1148`. This change does not touch the tab, so they need no run of their own here.

## 5. Enumeration

**The class:** a request of the bill system whose failure the page does not show. **Search:** `rg -n '/api/bills' ui/src ui/e2e`: 3 lines with 4 occurrences, all in US, for 3 requests. US:3313 holds two.

| Request | Verdict |
|---|---|
| `POST /api/bills/activate` (US:3324) | the defect, repaired here |
| `GET /api/bills/definitions` (US:3303), `GET /api/bills/instances` (US:3313) | reads that are silent too: section 9 |

**Callers of `activateBill`:** a search over `ui/src` gives 3 lines: its type (US:1125), its definition (US:3322) and BD:175. No test calls it.

**Test files that name the component:** two. TB, and `App.unload.bf1126.test.tsx:19`, which stubs it.

## 6. Mutation table

17 rows. Each `old` occurs once in its final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A label selects every run of its case whose title holds it, so `500:` with its colon leaves out "500 as text". A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | BD | `{note && (` | `{note === '' && (` | B-1, B-2, B-6 |
| 2 | BA | `typeof body.error === 'string'` | `typeof body.error === 'number'` | B-1, B-6 |
| 3 | BA | `[400, 404, 503]` | `[400, 404, 500, 503]` | B-2 [500:] |
| 4 | BA | `'string' && body.error` | `'string'` | B-2 [empty reason] |
| 5 | BA | `(answer.body ?? {}) as Record<string, unknown>` | `answer.body as Record<string, unknown>` | B-2 [OK null], B-2 [OK not JSON] |
| 6 | BA | `if (typeof body.id === 'string') return { instance: { id: body.id }, note: null };` | `if (answer.body !== null) return { instance: { id: String(body.id) }, note: null };` | B-2 [OK no id] |
| 7 | BA | `'The bill may still have been activated.'` | `''` | B-2 |
| 8 | BD | `if (sending) return;` | `void 0;` | B-3 |
| 9 | BD | `aria-disabled={sending` | `disabled={sending` | B-3 |
| 10 | BD | `setNote(null);` | `void 0;` | B-6 |
| 11 | BD | `setSending(false);` | `void 0;` | B-1, B-3, B-4, B-6 |
| 12 | BD | `if (instance) selectInstance(instance.id);` | `selectInstance(instance?.id ?? 'none');` | B-1, B-2 |
| 13 | US | `if (response.ok) void get().fetchBillInstances();` | `if (response.ok) await get().fetchBillInstances();` | B-4 |
| 14 | US | `if (response.ok) void get().fetchBillInstances();` | `void response.ok;` | B-2 [OK null], B-3, B-5, B-7 [accepted] |
| 15 | US | `if (response.ok) void get().fetchBillInstances();` | `void get().fetchBillInstances();` | B-1, B-2 [500:], B-7 [refused] |
| 16 | US | `if (response.ok) void get().fetchBillInstances();` | `if (response.ok) void readJson(response.clone()).then(() => get().fetchBillInstances());` | B-7 [accepted] |
| 17 | US | `return BILL_NOT_SENT;` | `throw BILL_NOT_SENT;` | B-8 |

- **Row 13** is the base's whole order: the list is asked for at the headers, and the body waits for the list.
- **Row 16** asks for the list only when the body has ended, as `sendWrite` would.
- **Bounded.** Every row runs TB only. No row changes the dependencies of an effect or the identity of a function that an effect depends on, and a request starts only at the mount or at a press. So none can loop. Every wait ends within one second. In row 5 the press also leaves an unhandled rejection, which Vitest reports.

The campaign runs once, on the reviewed tree. Its baseline is TB (18 runs). Record the base tree and the sha256 of US, BA, BD and TB.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in BD, TB, BW or the bill actions of US since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of the four files, and runs `npx tsc -b` and the two tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TB (3 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TB |
| B (4) | `App.unload.bf1126`, `ViewSwitcher.targets.ad1308s3a`, `singleEntry.guard.ad1308`, `writesSettle.bf1130` |

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TB-1 and TB-2 on the base; Run A | 18 run, 14 fail and 4 pass, each fail at the assertion of section 4, no hang |
| M2 | BA, US-1 to US-3, BD-1 to BD-4; Runs A and B | A 18 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 17 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The activation's URL, method, body and `Content-Type`, and the vessel. Section 2 names what the request gains.
- The two reads of BILLS, its filter, its instance cards and their selection by hand.
- `unconfirmedNote`, `sendWrite` and their other callers.
- The reads that the event stream starts.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F504 on #2034.

**New rows for #2034:**

- **(P3, ordinary reach: an activation while ten instances are still active; pre-existing; by reading; size: needs a decision.)** **A bill that is activated in BILLS has no ordinary way to complete, and BILLS cannot end it.** An instance completes when each of its steps is completed or skipped (`src/probos/sop/runtime.py:594-617`), and a step completes only after `start_step` (`:335-337`). A search for `start_step` and `skip_step` over `src/probos` finds their definitions (`:210`, `:400`) and no caller.
  - **What ends one:** `POST /api/bills/instances/{id}/cancel` (`src/probos/routers/bills.py:185-206`), which the HXI never sends (section 5); a process chain that fails a step of it (`sop/runtime.py:361-398`); or a restart, because the instances are in memory (`:63`).
  - **Effect:** the vessel counts the instances that are active at the press (`sop/runtime.py:119-126`). With the shipped limit of ten (`config/system.yaml:2311`), an activation while ten are active is refused with "Max concurrent bill instances (10) reached", which the card now shows. Cancelling one or failing a step of one makes room again, but BILLS offers neither.
  - **Owner:** the HXI lane for a cancel control; the main lane for what should start a step.
  - **Searched in the dump, without case:** `Max concurrent`, `cancel_bill`, `bills/instances`, `max_concurrent_instances`, `cancel a bill`, `bill instance`, `start_step`, `skip_step`: 0 each.
- **(P4, ordinary reach: a read of BILLS fails; pre-existing; by reading; size: small.)** **BILLS does not say that a read failed, and may show an empty list instead.** Both reads drop an error status and an exception and keep the list as it was (US:3301-3320), so a first read that fails may leave "No bills loaded" or "No instances" (BD:208, 246). After an accepted activation, a failed list read may leave the new instance out without a word: that happens if the current list does not contain the selected id. Another read, such as one that a Bill event starts, may already have supplied it.
  - **Owner:** the HXI lane.
  - **Searched in the dump, without case:** `No bills loaded`, `billDefinitions`, `fetchBillDefinitions`, `BILL CATALOG`: 0 each.

**Amendments:** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, the page does what the row says, on the base and on the candidate.
2. "The vessel did not activate this bill" shows only for an answer that the route sends before it activates and stores the instance.
3. No body of an answer makes `billActivation` throw, and no input makes `activateBill` reject.
4. Until the answer is read, a second press on that bill sends nothing, and the button keeps the focus. Every answer whose body ends frees it.
5. The headers of an OK answer start the list read, as on the base. The selection and the button wait for the body and not for the list. No order of the answer, the list and the events is worse than on the base, but for the button that a request or a body without an end holds (Limits).
6. Fourteen of the fifteen runs of section 4 fail on the base at the named assertion, and B-5 passes there. No run makes a request that its ledger does not list, and none leaves work behind when an assertion throws while it holds an answer.
7. The files compile under `strict`, and each `old` of section 6 occurs once in its final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1211, claimed on #2173 (`8278480317`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1211 -- A refused bill activation says why (<date>, #2034 F504)
- **The rule.** After SET CONDITION, the bill's own card shows an alert when the vessel refuses, does not confirm, does not answer, or answers something that the page cannot read. It also shows one when the HXI could not build the request: that one says that nothing was activated.
- **Which words.** The route's `error` text shows for its 400, 404 and 503, which it sends before it activates and stores the instance. A request that the HXI could not build says that it could not be sent and that nothing was activated. A recognized crew-scope refusal shows its own text, which says that nothing was sent. An OK answer that the page cannot read says so, and that the bill may still have been activated. The remaining HTTP and network failures say that the vessel did not confirm it or did not answer, and that the bill may still have been activated. That holds for the 500 too: the vessel stores the instance before it sends its events. Among these, an answer that names a reason in `detail` shows that reason in place of the last sentence. This route sends neither a crew-scope refusal nor such a reason for what the page sends.
- **One request at a time.** That bill's button sends nothing until the answer is read. It keeps the focus.
- **The answer does not wait for the list.** An accepted answer has the list read as soon as its headers are there, as before. The new instance is selected and the button is free as soon as the body is read, whatever the list does.
- **What it does not cover.** The note goes when the Captain leaves BILLS. A request or an answer that never ends holds its one button until then. A failed read of the bills or of the instances is still silent. BILLS has no control to end an active bill, and with the shipped limit the vessel refuses an activation while ten are active.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1211 (<date>), #2034 -- A refused bill activation says why.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the two new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a refused bill activation says why`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1211: a refused bill activation says why (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1211 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In BILLS, SET CONDITION said nothing when the vessel refused the activation or did not answer.
  - Now the bill's card shows the vessel's reason, such as a role that nobody can fill. A request that the HXI could not build says that nothing was activated. A recognized crew-scope refusal shows its own text, which says that nothing was sent; this route has no such check of its own. An accepted answer that the page cannot read says so, and that the bill may still have been activated. The remaining HTTP and network failures say that the vessel did not confirm it or did not answer, and that the bill may still have been activated; an answer that names a reason shows it in place of that last sentence.
  - Until the answer is read, that button sends nothing more. Selecting the new instance no longer waits for the list to be read.
  - What it does not do: the note goes when he leaves BILLS, a failed read of the two lists is still silent, and BILLS cannot end an active bill.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **631** files, **7,870** passed, 1 skipped (the measured base: 631 files, 7,855 passed). On batch 14's predicted 7,870, add 15 passed and no file: 7,885. The orchestrator measures the base again on the batch tree.

**The Captain's optional check:** a refusal depends on the vessel's state, so there is no step that always shows one. In BILLS, choose ALL and press SET CONDITION on a bill.

- **While the button is faded,** the answer has not come or has not ended. There is no red line yet, and the page has not selected the new instance, though the list may already show it.
- **When the button is free again with a red line under that bill,** the line says what became of the press.
- **When it is free again without one,** the vessel accepted, and the new instance is selected. It opens on the right if the current list contains it; another read may already have supplied it. If the list does not contain it, because the read after the press is pending or has failed, the instance does not show and nothing says so.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 17 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: `jsonPost` and `readJson` (AD-1378), `unconfirmedNote` (BF-1121), a mapping file per kind of write (`ui/src/store/chatCardRequests.ts`), and the held button that keeps its focus (BF-1157, BF-1171). Not adopted: `sendWrite` (BF-1116), for its order (section 2). **External.** None searched: this is one button's answer in our own page.

**Blind spots that the row does not name**

- The vessel sends a reason, in a field that the shared helper does not read.
- A 500 can follow an activation that took effect.
- A second press sends a second activation.
- The list read stood between the answer and the page.

## 15. Verified Against Codebase (2027-01-01, tree `003475975`)

| Claim | Line |
|---|---|
| the type, the initial state, the three actions | US:1125, 1855-1857, 3301-3336 |
| the events that read the list | US:4359-4367; `src/probos/event_registry/cognition_training.py:24, 31` |
| the card, its button, the error colour, the handler, the key | BD:19-47, 30-38, 120, 192-195, 205 |
| the tab and its mount | `ViewSwitcher.tsx:32, 39, 53`; `ui/src/components/shell/ShipNav.tsx:165, 196`; `App.tsx:133` |
| `sendWrite` reads the body before it returns; the unconfirmed text | BW:28; 85-95 |
| `jsonPost` serialises before it sends; `readJson` gives `null` for a body that is not JSON | `crewScopeFetch.ts:27-33; 35-42` |
| `Headers.set` refuses a code unit above U+00FF, removes white space (CR, LF, tab, space) from both ends, then refuses a NUL, CR or LF that is left; the prefixed value begins with `B`, so the removal trims only its end, and a token of white space only leaves `Bearer` | `crewScopeFetch.ts:23`; the installed undici 7.30.2, under `ui/node_modules/undici/lib/web/`: `webidl/index.js:625-651`, `fetch/headers.js:29-39, 563-589`, `fetch/util.js:146-158`. Not read in Chromium's source |
| the base asks for the list at the OK headers, before it reads the body | US:3329-3331 |
| only `detail` is read, as a string or its `code`; the crew-scope texts | `crewScopeFetch.ts:44-59; 65-79` |
| US already loads `crewScopeFetch.ts`, through the work forms | US:49; `ui/src/store/workTabForms.ts:4` |
| a test builds a `Response` on a held stream | `ui/src/hooks/useConsultedTrace.test.ts:236-253` |
| US already loads BW, through the communications settings | US:45-48; `ui/src/store/communicationsSettings.ts:4` |
| the view types | `ui/src/store/types.ts:1122-1181` |
| the bodies of a definition and of an instance | `bills.py:212-259`; `instance.py:87-119` |
| `aria-disabled` and `aria-busy` on a plain button | `ui/src/components/skill/SkillRequestPanel.tsx:190, 202` |
| `strict` is on, and the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no test calls `activateBill` or renders the dashboard | `activateBill` and `BillDashboard` over `ui` | US:1125, 3322; BD:169, 175; `App.tsx:13, 133`; `App.unload.bf1126.test.tsx:19` (a stub); TB:4 (a title) |
| no test mocks BW or `crewScopeFetch` as a module | `vi\.mock\(.*(bridgeWrites\|crewScopeFetch)` over `ui/src` (`\|` stands for the bar) | 0 |
| no test reads US or BD as text, but one guard that reads the sources for other names | `useStore(\.ts)?\?raw`, `import\.meta\.glob` and `readdirSync` over the tests of `ui/src` | `singleEntry.guard.ad1308.test.ts:9`, in Run B |
| nothing starts a step | `start_step` over `src/probos` | `sop/runtime.py:210`, the definition |
| the base's activation does not read the page's token, and the route reads none (read at `4f4917299e7a`) | `Authorization`, `pageToken`, `crewScopeFetch` and `jsonPost` over the whole of US at that commit; `token` and `header`, in either case, over `src/probos/routers/bills.py` | 0; 0 |
| BF-1208 changes none of these regions | the bill names in US of `speech-hxi-f223`, and its lines 3318-3341 and 3560-3589 | the same lines up to 3336; the events four lines lower |
| the number is not used | `BF-1211` and `bf1211` over `prompts`, `ui/src`, `docs/development` and the two trackers; `git log --all --grep=BF-1211` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The sha256 of the batch-14 candidate of US was not computed; the orchestrator records it.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f229` on the branch `fix/bf-1211-a-refused-bill-activation-says-why-20270101`, cut from `1b96902d80ca4973815372260250ed6360a296ae` (`1b96902d8`: batch 14's head when this contract was committed; its `ui` tree is `475844b7cc86e4200344dc5fef8d83300fc7e302`, the tree that batch 14's pull request #2369 carried into `origin/main` as the merge `051e2eae731e6ba8bfc387bdfd3fec5b6f053701`), and merged, with the batch's other two slices (BF-1211, BF-1212 and BF-1213 are its three), into the batch branch `fix/bf-1211-bf-1212-bf-1213-the-hxi-batch-15-20270101`, cut from `051e2eae731e6ba8bfc387bdfd3fec5b6f053701` (`origin/main` after my pull request #2369, batch 14, merged on 2027-01-01 at 14:34:18Z; its `ui` tree is `475844b7cc86e4200344dc5fef8d83300fc7e302`, the same as the slices' base, because the merge commit carries batch 14's head `1b96902d8`) by three merge commits (`76d336369` for BF-1211, `e9d343c9c` for BF-1212 and `79a5e1adf` for BF-1213; the batch's `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, which differs from `475844b7cc86` only by the 9 `ui/` paths of the three items; no merge conflict arose). The branch then took `origin/main` `9face592abba4494143e0fe1adebd77ea6799612` (the main lane's pull request #2370, merged on 2027-01-01 at 16:16:43Z; it changes 27 paths, none under `ui/`: 13 under `src/probos/`, 5 under `tests/`, `scripts/check_store_traces.py`, 2 build contracts, 4 under `docs/`, `PROGRESS.md` and `DECISIONS.md`) by a fourth merge, `0445d0b8341091c542d8a4ffac56e92d355a1b74` (16:22:08Z; tree `6d502515e2346265e21b8600e1c45a62709854d6`), before this batch's documents were added, so that no shared document conflicted; the branch's `ui` tree is still `94ab162caa42830ff4288a648efa22d431a512b3`. One change for #2034 (F504): **BF-1211**: a refused bill activation says why. UI and documents only; no new AD number, no vessel change. The number BF-1211 was claimed on #2173 (`8278480317`, 2027-01-01 10:00:41Z, which names the range BF-1211 to BF-1216), and the main lane confirmed the range (`8279204662` at 10:45:02Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 16:33Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b15-1633z.txt` in the lane's files, and `bf-enum-b15-1633z-commits.txt` and `bf-enum-b15-1633z-notes.txt` list the commits and the notes of #2173 that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1211, BF-1212 and BF-1213 only for this batch's own changes (thirteen commits by their subjects: for BF-1211 the contract commit, three repairs of its contract, the code commit and the merge commit; for BF-1212 the contract commit, one repair, the code commit and the merge commit; for BF-1213 the contract commit, the code commit and the merge commit; and the three contracts; `bf-enum-b15-1633z-commits.txt` searches whole messages and lists a fourteenth, the merge of `origin/main` into this branch, whose body, not its subject, names the three), and the highest number in each of these two sources is BF-1213; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers (six of this lane and three of the main lane: its confirmation `8279204662`, its START note `8283786566` and its MERGED note `8285348840`, which name them as this lane's), none giving one to another work item (the range BF-1211 to BF-1216 was claimed for the lane in `8278480317` and confirmed in `8279204662`; the highest number named on #2173 is BF-1217, in this lane's claim, with BF-1210 and BF-1217 and higher left to the main lane). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1211-a-refused-bill-activation-says-why.md`: drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in three rounds of the contract review and three rounds of the code review (its provenance line says so). Revision 1 (43 hunks) followed round 1 (thirteen findings: two P2, six P3 and five P4, each held true by the orchestrator and against the tree by the Architect): the list read that follows an accepted activation waited for the answer's body, so a body that hangs would have kept the list back (a regression against the base: the answer's headers now start the read, and only the body's read waits); a request that cannot be built is a result and not a rejection; the new activation gives only the validated id; every held case releases and drains in a `finally`; one killer label matched two runs (`[500:]`); and the fallback wording, the reach of BILLS, the limit of ten active instances, the description of the vessel, the count of URL lines and the optional check were corrected to say what the code does. Revision 2 (7 hunks, text only: the code and the tests are unchanged) followed round 2 (two P3 findings): a failed or pending list read after an activation does not prove that the new instance is absent, because another read may already have supplied it, and the description of the other failures now separates the result for a request that could not be built, a recognized crew-scope refusal and an OK answer that cannot be read from the remaining HTTP and network failures. Round 3, by a fresh reviewer, found no blocker and no size finding (its only finding was a line count in the orchestrator's brief), and no edit followed. Revision 3 (7 hunks: one line of the new test file TB and text; the code is unchanged) followed round 1 of the code review (two findings, one P3 in the text and one P4 in the test: see Review). Revision 4 (5 hunks, text only: the code, the tests and every count are unchanged) followed round 2 of the code review (one P3 finding, about revision 3's text): the tokens for which the candidate cannot build its request are those that `Headers.set` refuses as an `Authorization` value (a code unit above U+00FF, a NUL, or a CR or LF that is not part of the token's trailing white space), and not every token with a character that a header cannot carry, because trailing CR, LF, tab and space are removed first and such a token is sent as the base sent it; the table's row and the limit say so, the paragraph "The request itself" now claims only that the route's own answer does not depend on a token that is sent, and section 15 holds the evidence for the class. Revision 5 (one clause of section 15, text only, by the orchestrator) followed round 3 of the code review (two findings: a P4 text defect of revision 4, repaired, and a P3 finding that only an injected answer reaches, recorded as a follow-up; see Review, which also tells of the round-three brake). The contract was committed before the code, as `8b8b9317aad455799e695fbe496bacda29a60691` at 14:23:33Z, its revision 3 as `2bfab0f4dc537ca6fb8be1696a0dc8b47007f836` at 15:05:43Z, its revision 4 as `988c0d5b07327b9bd47f8532585e1e51839bd594` at 15:22:22Z and its revision 5 as `98d64b048eb8bab665adb9d5ea14787ae7a852d3` at 15:44:53Z. The DECISIONS entry is the contract's own (section 11); the orchestrator pastes it with the build's date. The roadmap gets no row, and no file changes but those of the contract's sections 3, 4 and 11 (its acceptance criterion 4).
- **BF-1211: a refused bill activation says why.** On the base, `activateBill` (`ui/src/store/useStore.ts`, US) returned `null` for a refusal and for a request that failed (US:3329-3335), and its one production caller, `handleActivate` in `ui/src/components/BillDashboard.tsx` (BD:192-195), then did nothing: the Captain pressed SET CONDITION in BILLS and saw nothing, although a healthy vessel can refuse (no bill runtime: 503; an unknown bill: 404; ten instances already active: 400; a role that nobody fills: 400), and a 500 does not prove that nothing happened, because the vessel stores the instance before it sends its events. Now `activateBill` sends with `jsonPost` (`ui/src/utils/crewScopeFetch.ts`), gives a `BillActivation` and does not reject: the validated `id` of the new instance (only the id is checked, so only the id is given), or the text that the bill's card shows. At the headers of an OK answer it asks for the list (`void get().fetchBillInstances()`) as the base did, but no longer waits for it, and then reads the body with `readJson`: a body that hangs does not keep the list back, and a list read that fails or hangs holds back neither the selection nor the button; `sendWrite` is not used, because it reads the body before it returns. The mapping from an answer to a result is the new file `ui/src/store/billActivation.ts` (BA). `BillCard` holds its button until the answer is read (`aria-disabled` and `aria-busy`, faded, and not a native `disabled`, because Chromium takes the focus from a control that becomes disabled, as BF-1064 measured) and draws the note as an alert (`role="alert"`, in the dashboard's own error colour `#d05050` at 12 px) at the bottom of its own card; the note goes with the next press on that bill, or when he leaves BILLS, and a success on another bill and a read of the list leave it. `handleActivate` selects the new instance when the result has one and gives the note back. The request itself is the same but for what `crewScopeFetch` adds: same origin, no redirect, no cache, and the page's token as `Authorization` when its address has one; the base sets none of these, and this route reads no token (by reading), so its own answer does not depend on a token that is sent (whether the vessel's HTTP server takes every such token was not checked). **What the card says** (the contract's table of outcomes, section 2): for a 400, 404 or 503 with a nonempty string in `error` (the route sends these before it activates and stores the instance): "The vessel did not activate this bill: " and that string; for an OK answer whose body is `null`, is not JSON or has no string `id`: "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", with the list read and nothing selected; for a 401 or 403 with a code of the crew-scope check (this route has no such check): the text of `crewScopeRefusal` for that code, which ends "Nothing was sent."; for any other status, or a 400, 404, 503, 401 or 403 without its `error` or code: "The vessel did not confirm SET CONDITION (500). The bill may still have been activated." with the status that came, or, when `detail` is a nonempty string or an object with a nonempty string `code`, "The vessel did not confirm SET CONDITION (500: <that string>)." without a second sentence; for no answer: "SET CONDITION got no answer from the vessel. The bill may still have been activated."; and for a request that cannot be built (a `context` that is not JSON, which the page never passes, or a page address whose `?token=` (decoded) `Headers.set` refuses as an `Authorization` value: a code unit above U+00FF, a NUL, or a CR or LF that is not part of the token's trailing white space; trailing CR, LF, tab and space are removed first, so a token with no other fault is sent, and the row of its answer applies; the class is the contract's reading of the installed undici 7.30.2, and Chromium's source was not read): "The HXI could not send SET CONDITION. Nothing was activated." The base did nothing for the first of these two, and the second is not a failure there: the base does not read the token, so its request goes out and the row of its answer applies. Reach: ordinary; by reading, not measured in a browser: in the full HXI the BILLS tab (`ui/src/components/ViewSwitcher.tsx`) needs a stage that is not CANVAS, and it stands in the navigation band in a window of 900 px or more and under Navigate, once that list is open, in a narrower one; it opens the dashboard at `ui/src/App.tsx:133`, its only mount. Limits, as the contract states them: the note goes when he leaves BILLS, and if he leaves while a request runs nobody is told of a refusal, and the button is free when he comes back; a request that never ends holds that one button until he leaves BILLS, and so does an answer of any status whose body never ends, with no note then and the new instance not selected by the page, though the list may show it (on the base the button stayed free); the list read after an accepted activation can fail or hang, and then the new instance is selected, but its detail shows only if the current list contains the selected id, and if it does not, nothing says so (another read may already have supplied it: the mount's, or one that any of the eight Bill events starts while the event stream is up; on the base the same held after a failed read, and a hung one selected nothing); under the COMPLETED filter the new instance does not show while it is active, even when the list contains it, as on the base; a page whose `?token=` is refused by `Headers.set` (for example, a character above U+00FF) can no longer activate a bill, because with such a token every request that goes through `crewScopeFetch` fails before it is sent, and the note says that the HXI could not send it (on the base that activation went out, because the base does not read the token), while a token whose only fault is trailing CR, LF, tab or space is not refused: these are removed, and the request goes out; and the note has a contrast of about 4 to 1 on the card, by calculation (the dashboard's own error colour).
- **The files.** Production (3): `ui/src/store/billActivation.ts` (BA, new, 29 lines: BA-1, the mapping of an answer to what the card shows), `ui/src/store/useStore.ts` (US, 4,432 to 4,438 lines, +19 and -13: US-1 to US-3, the two imports, the type of `activateBill` and its body) and `ui/src/components/BillDashboard.tsx` (BD, 251 to 269 lines, +24 and -6: BD-1 to BD-4, the card's state and press, the button, the note and the handler). Tests: 1 existing file changed, `ui/src/tests/BillDashboard.test.tsx` (TB, 66 to 354 lines, +289 and -1: TB-1 the header and the imports, TB-2 a new describe of fifteen runs after the existing one, B-1 to B-8, of which B-2 is a table of seven and B-7 of two): 18 runs in the file, from 3; no existing case changes and none is retired. Four paths in all, 361 insertions and 20 deletions (the slice commit).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; in one delegation it applied the contract's blocks by hash as they stood at `8b8b9317a` (revision 2), as its brief ordered them: M1 (TB-1 and TB-2), then M2 (BA-1, US-1 to US-3 and BD-1 to BD-4). The orchestrator compared the sha256 of every file with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`) and staged by path. After the repair of round 1 of the code review (revision 3), the orchestrator placed the repaired TB with the lane's tool and compared the work-tree copy and the staged copy with the oracle's `final` of revision 3; US, BA and BD are unchanged by that repair, and the TB of revision 2 (`79060D0C80149C3CFD27496E7A0D458AD7742834564AB19BDEA75985425BC24D`) differs from the final TB by one added line. Revisions 4 and 5 change no code, test or oracle file: the oracles of revisions 4 and 5 equal that of revision 3 in every `base` and `final` hash. The final files: US `AB366FEAA99BDC53CFDD8ECC3FC08A14A65E5F1C2C3CBB210AA61F1B97817B1C` (the base's is `5E286465C62346B9B28C0C118774ABA049DE4CC18023BB5014880D6D575EAE0D`), BD `047C8C4598C64485E2CA2DAA36063EFA6CDFDBD8745D1126C0A00EE23AE6464A` (`100CA6B4AB5063F7782C25FEE0A1A0EC1F036A8B9AC174B80386A9A80ED3B863`), BA `C51789C11F791CC302211A8DA45D214D87A38EA581A16607B25E76CFB76675CC` (a new file) and TB `8A62891F4AD10281223C03EAB8E7A34D457D3DAC7A6BB443AC1F4CD1B6C6137D` (the base's is `AF0E7E6E363B04B6FA970C201A9B79856133DE8E9A724A9573E9E107AD5B55BD`). The block checker read the committed contract CLEAN on this branch's `ui` tree (8 production blocks, 2 test blocks, 1 tracker block, 10 SEARCH/REPLACE pairs, 1 new file, 17 mutation rows), and read revisions 3, 4 and 5 CLEAN again with the same counts. The index tree at the pre-commit check was 03f9ef1f3935b9683319570a47a608e443cf799d, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the activation's URL, method, body and `Content-Type`, and the vessel (section 2 names what the request gains); the two reads of BILLS, its filter, its instance cards and their selection by hand; `unconfirmedNote`, `sendWrite` and their other callers; and the reads that the event stream starts.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TB, `BillDashboard.test.tsx` (18 runs: the 3 that the file held and B-1 to B-8, 15 new runs); **B** = the four files of the contract's section 7 (`App.unload.bf1126.test.tsx`, `ViewSwitcher.targets.ad1308s3a.test.tsx`, `singleEntry.guard.ad1308.test.ts` and `writesSettle.bf1130.test.tsx`). **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `1b96902d8`, whose `ui` tree `475844b7cc86` is this branch's base; the candidate's TB was copied over its tracked file for the red table, and restored by `git checkout` afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1211` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** US, BA, BD and TB equal the oracle's `final` by sha256 (the oracle of revisions 3 and 4 is the same; the orchestrator compared all four itself, as the bullet above says). The first measurements of the type check, of Run A (the red table and the green run) and of Run B were made before the repair of round 1 of the code review, with TB as revision 2's blocks emit it (`79060D0C80149C3CFD27496E7A0D458AD7742834564AB19BDEA75985425BC24D`); they were made again on the final files, and only the second measurements are cited.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (15:57:42Z) | exit 0 (25.9 s, peak 1,458 MB) |
| The red table (TB over the base's code, 15:58:24Z) | **A: 18 runs, 14 failed and 4 passed**, exit 1 (15.5 s, peak 413 MB), with no hang, no `stderr \|` header and no `not wrapped in act` line; the 14 that fail are B-1, the seven runs of B-2, B-3, B-4, B-6, the two runs of B-7 and B-8, and the 4 that pass on the base are the 3 cases that the file held and the control B-5 (an accepted activation shows its instance and sends what it sent before); B-8's premise (its context cannot be serialized) passes on the base, and it fails at its result, `expected null to deeply equal { instance: null, ... }`, because the base returns `null` |
| Green on the candidate (15:58:59Z) | **A 18 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (5.4 s, peak 427 MB) |
| B on the base (15:59:15Z) | **13 passed** (4 files; 14.1 s, peak 452 MB), 0 `stderr \|` headers and 0 `not wrapped in act` lines |
| B on the candidate (15:59:40Z) | **13 passed** (4 files; 14.0 s, peak 442 MB), each file's passed, failed and skipped counts equal to the base's (`App.unload.bf1126` 1, `ViewSwitcher.targets.ad1308s3a` 3, `writesSettle.bf1130` 5 and `singleEntry.guard.ad1308` 4 passed; none failed or skipped), with no header and no act line on either side |

### Campaign of record

The mutation campaign is the 17 rows of the contract's section 6 (each a one-line `old` to `new` change, six of BA, six of BD and five of US) over a baseline of 18 runs (TB; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f229`, at the contract's commit `98d64b048` (revision 5) with the candidate's four files staged: the runner checks the files of its specification against the oracle's `final` when it starts, and the restored file after each row; its dry pass, with nothing run, read the 17 rows and found every `old` once in its file, every killer id in its cell with runs in the list of cases, and the hashes right), each row a one-line `old` to `new` change of BA, BD or US that the cases its cell names are to kill, each row preceded by a read of the coordination issue. **It ran as 18 runs (the baseline and 17 rows), the wrapper's processes starting from 16:00:43Z (the baseline) to 16:06:10Z (row 17) by the stamps in the names of their logs: the baseline passed 18 of 18, and every row failed the cases its cell names and no named case passed, with 0 restore failures and no run killed by the cap; but the first run of row 1 did not complete: the wrapper returned with exit 1 and no log of that run was found, and the record has none of the wrapper's own figures (its seconds, its peak memory and the path of its log), only the runner's wall time for the whole attempt, 10.1 s, which also counts the runner's read of the coordination issue, the change to the file and its restore (the file was restored to its hash), so that the runner counted it as not as expected, and row 1 was run again alone, straight after the chain, by the same runner (`--only R1`, its log stamped 16:06:49Z): it failed B-1, B-2, B-6 and B-7.** The records are `campaign-bf1211.json` (the chain's, with the incomplete first run of row 1), `campaign-bf1211-R1rerun.json` (the second run of row 1) and `campaign-bf1211-merged.json` (the chain's record with that one record replaced, made by the lane's `merge_campaign_rerun.py`, and the file that the table is made from) in the lane's files; the runner's logs are `campaign-run.log` and `campaign-run-R1rerun.log`. The last column names cases, and a case can stand for several failed runs (B-2 is a table of seven and B-7 one of two). Row 1 never shows the alert (`{note && (` to `{note === '' && (`): B-1, B-2 and B-6, and it fails B-7 too; row 2 reads no reason from the answer (`typeof body.error === 'string'` to `'number'`): B-1 and B-6; row 3 adds 500 to the statuses whose reason shows: B-2 [500:]; row 4 lets an empty reason show: B-2 [empty reason]; row 5 no longer defaults a null body to an empty object: B-2 [OK null] and [OK not JSON]; row 6 selects an instance from any OK body (`String(body.id)`): B-2 [OK no id]; row 7 drops the fallback's sentence that the bill may still have been activated: B-2, all seven runs; rows 8 to 12 are the card: row 8 lets a second press send (`if (sending) return;` made a no-op): B-3; row 9 holds the button with a native `disabled` in place of `aria-disabled`: B-3 (and B-7); row 10 keeps the old note at the next press: B-6; row 11 never frees the button: B-1, B-3, B-4 and B-6; row 12 selects even without an instance: B-1 and B-2; rows 13 to 16 are the list read in the store: row 13 waits for the list before it reads the body (the base's whole order): B-4; row 14 never asks for the list: B-2 [OK null], B-3, B-5 and B-7 [accepted]; row 15 asks for it after every answer: B-1, B-2 [500:] and B-7 [refused]; row 16 asks for it only when the body has ended, as `sendWrite` would: B-7 [accepted]; row 17 rejects a request that cannot be built (`throw BILL_NOT_SENT`): B-8.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TB 18 runs | none (baseline) | none | 18 passed (18) | none |
| 1 | `ui/src/components/BillDashboard.tsx` | B-1, B-2, B-6 | 10 failed, 8 passed (18) | **B-1**, **B-2**, **B-6**, B-7 |
| 2 | `ui/src/store/billActivation.ts` | B-1, B-6 | 3 failed, 15 passed (18) | **B-1**, **B-6**, B-7 |
| 3 | `ui/src/store/billActivation.ts` | B-2 [500:] | 1 failed, 17 passed (18) | **B-2** |
| 4 | `ui/src/store/billActivation.ts` | B-2 [empty reason] | 1 failed, 17 passed (18) | **B-2** |
| 5 | `ui/src/store/billActivation.ts` | B-2 [OK null], B-2 [OK not JSON] | 2 failed, 16 passed (18) | **B-2** |
| 6 | `ui/src/store/billActivation.ts` | B-2 [OK no id] | 1 failed, 17 passed (18) | **B-2** |
| 7 | `ui/src/store/billActivation.ts` | B-2 | 7 failed, 11 passed (18) | **B-2** |
| 8 | `ui/src/components/BillDashboard.tsx` | B-3 | 1 failed, 17 passed (18) | **B-3** |
| 9 | `ui/src/components/BillDashboard.tsx` | B-3 | 3 failed, 15 passed (18) | **B-3**, B-7 |
| 10 | `ui/src/components/BillDashboard.tsx` | B-6 | 1 failed, 17 passed (18) | **B-6** |
| 11 | `ui/src/components/BillDashboard.tsx` | B-1, B-3, B-4, B-6 | 13 failed, 5 passed (18) | **B-1**, B-2, **B-3**, **B-4**, **B-6**, B-7 |
| 12 | `ui/src/components/BillDashboard.tsx` | B-1, B-2 | 9 failed, 9 passed (18) | **B-1**, **B-2**, B-7 |
| 13 | `ui/src/store/useStore.ts` | B-4 | 1 failed, 17 passed (18) | **B-4** |
| 14 | `ui/src/store/useStore.ts` | B-2 [OK null], B-3, B-5, B-7 [accepted] | 8 failed, 10 passed (18) | **B-2**, **B-3**, B-4, **B-5**, B-6, **B-7** |
| 15 | `ui/src/store/useStore.ts` | B-1, B-2 [500:], B-7 [refused] | 6 failed, 12 passed (18) | **B-1**, **B-2**, B-6, **B-7** |
| 16 | `ui/src/store/useStore.ts` | B-7 [accepted] | 1 failed, 17 passed (18) | **B-7** |
| 17 | `ui/src/store/useStore.ts` | B-8 | 1 failed, 17 passed (18) | **B-8** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53165286798`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2371 (opened at 16:17:04Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1211-bf-1212-bf-1213-the-hxi-batch-15-20270101` at `0445d0b8341091c542d8a4ffac56e92d355a1b74` (its `ui` subtree is `94ab162caa42830ff4288a648efa22d431a512b3`; against `origin/main` `9face592abba4494143e0fe1adebd77ea6799612` and its `ui` subtree `475844b7cc86e4200344dc5fef8d83300fc7e302`, nine `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`8f80007799de777179a216b4927abf1ba2eddc71`, made at 16:22Z over `9face592a`; its tree `6d502515e2346265e21b8600e1c45a62709854d6` is the head's own). **`npm run test` read 632 test files passed and 7,916 tests passed with 1 skipped (7,917 in all) in 412.71 s (Vitest's `Start at` 16:23:24), and `npm run build` ran its type check and the Vite build to the end (`built in 33.19s`): the job's conclusion is success (16:22:35Z to 16:31:15Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`475844b7cc86`, the CI run of pull request #2369 at its final head: 631 files, 7,870 passed and 1 skipped); this batch adds 46 runs (BF-1211 15 runs in an existing file, BF-1212 20 runs in one new file, and BF-1213 11 runs in an existing file) and one file, and 631 + 1 files and 7,870 + 46 passed are the measured 632 and 7,916. No test failed. The retained record is `ci-ui-tests-b15.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row: the alert is a text block in normal flow at the end of a card, with no popup, overlay or focus change near it, and a search of `ui/e2e` for `bills`, `bill` and `activate` finds no spec that opens BILLS or sends an activation (three read the tab's name in their lists of stage tabs, `ad1308s2b-band.spec.ts`, `ad1308s3a-lifecycle.spec.ts` and `ad1308s3c-layout.spec.ts`; this change does not touch the tab, so the contract gives them no run of their own). The new cases were tested in jsdom only, where a natively disabled button keeps the focus too: B-3's focus line guards the re-render only, and its check that the `disabled` attribute is absent is what pins, for Chromium, that the button is not natively disabled.

### Review

- **Contract:** three rounds, as the first bullet says: round 1 (thirteen findings, two P2, six P3 and five P4, all held true and adopted as revision 1), round 2 (a delta review of revision 1: two P3 text findings, adopted as revision 2) and round 3 (a fresh reviewer: no blocker and no size finding, and no edit); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run; the drafting and the revisions by `claude-architect` (Opus 5.6) and the orchestrator.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 8,903 bytes), run on the staged diff (index tree `a569d6ed559c9575fcbcb81884edf460710bd409`, the candidate before the repair below; no test, build, browser or server was started by it): **NOT READY with two findings, both of ordinary reach and neither a regression, and `Size findings` 0.** By reading and counting it found the four staged files equal to the oracle's `final` of that time, with a clean `git diff --cached --check`; the one production consumer of `activateBill` is `BillDashboard.tsx` (its only mount is `App.tsx:133`), which reads only `instance.id` and `note`; properties 2, 3 and 5 of the contract's section 10 hold (the route's 400, 404 and 503 precede the activation while its 500 is outside the refusal set; the mapper does not throw and the action does not reject, at the ordinary native-`Response` and JSON boundary, with arbitrary injected objects not checked; the list read starts at the headers, before the body is read, and is not awaited, and the eight event reads stay independent); properties 1 and 8 did not hold as written, because of F1; the 17 mutation rows (6 in BA, 6 in BD and 5 in US) have each `old` once; the new runs are 15 in a file of 18 (3 before); the 4 held answers of the new runs are each released in a `finally` (covering 5 runs); no test mocks `bridgeWrites.ts` or `crewScopeFetch.ts` as a module; the raw-source scan of `singleEntry.guard.ad1308` finds no governed initializer in BA or BD; and BA imports `bridgeWrites.ts`, which imports `crewScopeFetch.ts` and not the store. Not checked by it: the red and green results, the mutation kills, the act lines, the compilation (property 7), the repeat suppression and the focus (property 4), the runs' first failures on the base, the ledgers and the cleanup (property 6: read from the source, not measured), and the rendering; no activation was submitted to a live vessel. **F1 (P3, the contract's text):** the row of section 2's table of outcomes for a request that cannot be built gave the base's result as "nothing" for two causes, a `context` that is not JSON and a `?token=` in the page's address with a character that a header cannot carry; but the base `activateBill` (its 16 lines hold 1 `fetch` call site and 0 references to `Authorization`, `pageToken`, `crewScopeFetch` or `jsonPost`) never reads the token, so for that input the base sends the request and the row of its answer applies, and only the candidate, whose `crewScopeFetch` throws at `Headers.set` before it sends, cannot build it. **F2 (P4, the new test file):** case B-8 did not assert its premise first: it began with `resolves.toEqual`, while 14 of the 15 new runs reach the premise assertions of `open()` first, so that its not-sent result and empty ledger could also be satisfied by another synchronous construction failure.
- **The repair of round 1 (revision 3, `2bfab0f4d`):** the orchestrator verified both findings by reading, the Architect verified them again and wrote the repair (7 hunks, all text but one test line), and the orchestrator reworded two places of his text after checking them against the code: the last clause of the new limit (it says that no header can carry such a token to the vessel, where his text said that the vessel can accept none, which is more than the code shows, because the token is an operator's setting) and the scope of the new absence row (it names the whole of the base's store file at that commit). The table's row is split in two, each with its base cell; section 2 says that the page's token is added as `Authorization` and that this route reads no token; a new limit says that such an address can no longer activate a bill; section 8 names `Content-Type` and points to section 2; section 15 holds the absence (0 and 0); and B-8 begins with `expect(() => JSON.stringify({ bill_id: 'general_quarters', context: loop }), 'premise: the context is not JSON').toThrow(TypeError);`, a line that the contract reads to pass on the base too, so that B-8 is still to fail there first at its result. The code (US, BA and BD) and the DECISIONS block are byte-identical to revision 2, only TB changes (353 to 354 lines, with a new digest), and no count of the contract changes. Revision 4 narrows the class of tokens that this repair named (the next two bullets). The delta of this repair went to round 2 of the code review (next bullet).
- **Code, round 2 (the delta of revision 3):** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code2-brief.md`, 10,207 bytes), run on the staged candidate (index tree `e862f5be8d53406365929f214b3b6591d1d90904`, HEAD `2bfab0f4d`; no test, build, browser or server was started by it): **NOT READY with one P3 finding, of ordinary reach and not a regression (an incomplete repair of F1), and `Size findings` 0.** By reading it found F1's base cells true (a `context` that is not JSON: the base catches `JSON.stringify` and returns `null`, the candidate catches the construction and returns `BILL_NOT_SENT`; an `Authorization` value that `Headers.set` refuses: the base ignores the token and sends, the candidate catches the refusal before it sends and gives the note), the other rows of the table unchanged (former rows 1 to 6 and 8 to 10, now 1 to 6 and 9 to 11 of 11) and "the last three rows" still denoting the three pending-request and body outcomes; that the route reads no token (at the base commit `4f4917299e7a`, `Authorization`, `pageToken`, `crewScopeFetch` and `jsonPost` over `useStore.ts`: 0; `token` and `header`, in either case, over `bills.py`: 0; the dependency and middleware declarations that would read one, over `api.py` and `bills.py`: 0; the token verification at `api.py:421` belongs to `/ws/events`); that F2 is resolved (B-8's premise serializes the same body shape as the action, establishes the `TypeError` before any result or ledger assertion, moves no other premise, passes on the base too, uses the form of the repo's other premise messages, and no tracked lint or formatter configuration imposes a line length); and that nothing else changed (US, BA and BD by hash equal to the index that round 1 reviewed, TB equal to the oracle of revision 3, the DECISIONS block unchanged; the delta was the prompt, +9 and -5, and TB, +1; the 17 mutation rows have each `old` once in its file and none in TB). **The finding (P3):** section 2's new table row and the new limit said that a page whose `?token=` has a character that a header cannot carry cannot build its request and cannot activate a bill. But `crewScopeFetch.ts:23` builds `Bearer ${token}` with `Headers.set`, and the installed Fetch implementation (undici 7.30.2) removes trailing CR, LF, tab and space before it validates the value, and refuses only a code unit above U+00FF and a NUL, CR or LF that remains; so a decoded token `crew` followed by a line feed gives `Authorization: Bearer crew`, the construction succeeds, `fetch` is reached, the base also sends that request, and the candidate follows the row of the answer, not "The HXI could not send SET CONDITION"; the limit's "cannot activate" and "fails every request" were false for such a token. Not checked by it: tests, the build, the type check, the mutation kills, act warnings, timers, geometry, browser behaviour, header-length limits and live-vessel traffic.
- **The repair of round 2 (revision 4, `988c0d5b0`):** the orchestrator verified the finding by reading the installed implementation (undici 7.30.2: `webidl/index.js:625-651`, `fetch/headers.js:29-39, 563-589` and `fetch/util.js:146-158`), the Architect verified those lines again and wrote the repair (5 hunks, text only), which was applied unchanged but for the provenance line, the orchestrator's only edit. The table's row and the limit now name the class that `Headers.set` refuses as an `Authorization` value (a code unit above U+00FF, a NUL, or a CR or LF that is not part of the token's trailing white space) and say that trailing CR, LF, tab and space are removed first, so that such a token is sent; the paragraph "The request itself" claims only that the route's own answer does not depend on a token that is sent, and says that whether the vessel's HTTP server takes every such token was not checked (the Architect's reading differs from the orchestrator's there: the server reads the header before the route does); section 15 holds the evidence row for the class, with the installed ranges and the limit "Not read in Chromium's source"; the Status line and the provenance line name revision 4. The prompt's diff is 6 insertions and 5 deletions; no code, test or oracle file changes (US, BA, BD, TB and the DECISIONS block are byte-identical to revision 3), and no count or mutation row changes. The delta of this repair goes to round 3 of the code review, below.
- **Code, round 3 (the delta of revision 4):** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code3-brief.md`, 9,780 bytes), run on the staged candidate (index tree `00cf1388c707c4ecdce2a51252c35153abe7d55d`, HEAD `988c0d5b0`; no test, build, browser or server was started by it): **NOT READY with two findings and `Size findings` 0; the finding of round 2 is resolved.** By reading and counting it found: the class of tokens that `Headers.set` refuses exact for the fixed `Authorization` name (a code unit above U+00FF, a NUL, or a CR or LF that is not part of the trailing white space are refused; trailing CR, LF, tab and space are removed and the request is sent; every token of the refused class stops each `crewScopeFetch` call before `fetch`); the route reading no token (0, 0 and 0 in the three enumerations, and five registrations, the one middleware being CORS); the ranges that section 15's new row cites in the installed files; the 28 other lines of the prompt that hold `token`, `Headers.set`, `header`, `cannot be built` or `could not send` accounted for; and nothing else changed (the five oracle files by hash, the four staged files, the repair delta one prompt path, +6 and -5; Run A 18 runs of which 15 are new; Run B 13 cases; 7,870 and 7,885; 17 mutation rows, each `old` once). **N1 (P3, only an injected answer reaches it, not a regression):** the table's base cell for an OK body without a string `id` says "nothing", but the base selects the `id` of any truthy parsed body unchecked (`BillDashboard.tsx:194`; `useStore.ts:3338-3340`), and the vessel always sends a string (`sop/runtime.py:128-134`; `sop/instance.py:74, 90`). **N2 (P4, a text defect that revision 4 introduced):** section 15's row said that only the token's trailing white space goes, but a token of white space only also loses the separating space of the `Bearer ` prefix (the value `Bearer` followed by a space, a tab, a CR and an LF becomes `Bearer`, which the validator at `util.js:146-158` accepts). Not checked by it: tests, the build, the type check, the mutation kills, act warnings, timers, geometry, browser behaviour, Chromium's source, header-length limits and live-vessel traffic.
- **The round-three brake** (the lane's rule forbids a fourth round on my own): I called the Architect (read-only) with every finding of the three rounds. The decision, recorded on #2034 as comment `8284662208` (15:44:31Z), is `Design: holds` (no finding in three rounds needed a change to production code, and the two later findings are defects in sentences that earlier repairs wrote about a token that no ordinary path reaches) and **rescope**: the candidate lands with its code and test unchanged; N2 is repaired in the text as revision 5 (the prefixed value begins with `B`, so the removal trims only its end, and a token of white space only leaves `Bearer`; the Architect checked the clause against the installed code; committed as `98d64b048eb8bab665adb9d5ea14787ae7a852d3`; the Status line names revision 5 and the provenance line counts three rounds of the code review); N1 is recorded for the follow-ups below; there is no fourth round; and the decision asks that the documents audit read the three lines of revision 5 (the provenance line, the Status line and section 15's row), which have no second-model review of their own.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): **two new rows** (the contract's section 9), **one more row from round 3 of the code review** (the last one below) and no amendment. **(P3, ordinary reach: an activation while ten instances are still active; size: needs a decision.)** A bill that is activated in BILLS has no ordinary way to complete, and BILLS cannot end it: an instance completes when each of its steps is completed or skipped (`src/probos/sop/runtime.py:594-617`), and a step completes only after `start_step` (`:335-337`); a search for `start_step` and `skip_step` over `src/probos` finds their definitions (`:210`, `:400`) and no caller; what ends one is `POST /api/bills/instances/{id}/cancel` (`src/probos/routers/bills.py:185-206`), which the HXI never sends, a process chain that fails a step of it (`sop/runtime.py:361-398`), or a restart, because the instances are in memory (`:63`); the vessel counts the instances that are active at the press (`sop/runtime.py:119-126`), so with the shipped limit of ten (`config/system.yaml:2311`) an activation while ten are active is refused with "Max concurrent bill instances (10) reached", which the card now shows, and cancelling one or failing a step of one makes room again, but BILLS offers neither; owner: the HXI lane for a cancel control, and the main lane for what should start a step. **(P4, ordinary reach: a read of BILLS fails; size: small.)** BILLS does not say that a read failed, and may show an empty list instead: both reads drop an error status and an exception and keep the list as it was (`ui/src/store/useStore.ts:3301-3320` on the base), so a first read that fails may leave "No bills loaded" or "No instances" (`BillDashboard.tsx:208, 246` on the base); after an accepted activation, a failed list read may leave the new instance out without a word, which happens if the current list does not contain the selected id (another read, such as one that a Bill event starts, may already have supplied it); owner: the HXI lane. **(P3, only an injected answer reaches it; size: text only.)** The contract's table of outcomes says "nothing" for the base when an OK answer's body has no string `id`; after the list read has ended the base selects the `id` of any truthy parsed body unchecked (`BillDashboard.tsx:194` is `if (inst) selectInstance(inst.id);` and `useStore.ts:3338-3340` sets `billSelectedInstanceId` from it), so a body `{"id":7}` selects `7` and a truthy non-object body selects `undefined`; the vessel always sends a string `id` (`src/probos/sop/runtime.py:128-134`, `sop/instance.py:74, 90`), so only an injected answer reaches it, and the candidate removes the behaviour (`billActivation.ts` reads an `id` only when `typeof body.id === 'string'`); the round-three brake decided to record it (comment `8284662208` on #2034) as one checklist item, text only, with the wording "nothing for an unreadable or falsy body; a truthy parsed body has its `id` selected unchecked, after the list read has ended"; owner: the HXI lane. The contract's search of the dump of #2034, without case, found none of the terms of either row (0 matches each). Row F504 is repaired by this change, and its tick on #2034 follows the merge (the contract's section 9). No amendment. #2034 stays open.
