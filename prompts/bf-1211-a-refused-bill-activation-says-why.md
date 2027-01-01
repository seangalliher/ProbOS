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
  - Heading: `**BF-1211 (<date>), #2034 -- a refused bill activation says why.**`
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
