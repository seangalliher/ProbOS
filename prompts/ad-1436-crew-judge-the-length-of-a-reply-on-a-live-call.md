# AD-1436 (#2262), slice S1: on a live call the crew member judges when a short or a long reply fits, offers before a long turn, and writes to be heard

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25, v2 after review round 1
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25, v2a after the focused windows
**Status:** Draft v2a, for review round 2. First pull request of #2262: the guidance and its tests. S2 (the before-and-after comparison) is a later contract; its moments are frozen here (section 17).
**Base:** main `3c85daf087c580a5c0369ea09e4a692641309e69`. Every SEARCH block is meant to match exactly once on that main and also after the candidates in flight (AD-1390 S0/S1 and BF-1023 S2; BF-1026 S1 and BF-1047 S2a are now part of that main); section 14 lists their anchors. Blocks anchor on text; line numbers are a reading aid, taken on `267615180` unless said otherwise. On the new main, `agents.py` stands about 20 lines lower there and the other four product files are the same.
**Number:** AD-1436, allocated to #2262 (claimed on #2173). `scripts/ad_ceiling.py`: `CEILING: AD-1435 (from git log --all subjects)`, `NEXT: AD-1436`.
**Kind:** one slice, three commits (C0 contract, C1 product and tests, C2 trackers).
**Dependencies:** none in code. The Captain's order stands: after #1966's first pull request and the working-memory slice of #2106.
**Size:** one new module (about 80 lines), five product files edited (about 30 added lines, 1 changed), one new test file (15 functions, 27 nodes), one existing test edited (two expected numbers and a comment in `tests/test_ad1156_plan_mode_learning.py`), two trackers.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Commit subjects carry no `AD-` or `BF-` token.

**The Captain's standing rules (2026-12-22):**
- Never pipe long inline Python through PowerShell: save a `.py` file and run it.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded and retried.
- Defender settings and exclusions are never changed.

`PY` below is `d:/ProbOS/.venv/Scripts/python.exe`. In PowerShell run `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

---

## 1. Problem and reach

On a voice call every reply is spoken from beginning to end, and the Captain cannot skim it. On a measured call the replies had 40, 129, 86, 194, 37 and 13 words. The 194-word one was a bulleted report, given to a Captain who had said he was "just tinkering". Trust scores were read out to four decimals. One minor item came back in three of five replies.

The model is never told that the turn is spoken. The route reads the thread, whose `metadata.meeting_active` is true for the whole of a call, and drops that fact: nothing in the turn's `params` or in the system prompt says "call".

The Captain's rule (issue text of 2026-12-24) is not "be short". The crew member judges from the conversation, the way people do. It offers a long turn before it takes one. It writes to be heard. Nothing is limited or cut.

**Reach:** every `direct_message` turn in a live call: the 1:1 route (typed or spoken words, the call greeting, the sanity-gate retry), the group fan-out, a mention written in the main chat (`/api/chat`, one name or several), and a held turn that is replayed while the call still runs. Section 4.1 lists every sender and says why the others stay out.

**What this cannot promise.** The tests check wording, placement and reach, not behaviour. The prompt already bans report formats (`cognitive_agent.py:4482`) and says "Match your length to the move" (`:3847`), and the bulleted report happened all the same. Whether the text changes how the crew talk is measured by S2 and judged by the Captain.

## 1a. What v2 and v2a change

Findings 1 and 2 are the P2 findings of review round 1 (v2). Finding 3 was found by the focused windows on the v1 candidate (v2a).

| Finding | Decision | Changed |
|---|---|---|
| 1. `@Ezri ...` in the main chat goes on Ezri's own 1:1 thread. During a call on that thread the turn was not marked, and the answer stood in the call's transcript without the guidance. v1 excluded this sender by mistake. | Mark both `/api/chat` senders from the thread each has already read (D10). No new read. | Sections 1, 2, 3, 4, 4.1, 8, 14, 15, 16; the docstring of Q-1; new Q-11, Q-12, Q-13; T15; M20 to M23; F1 groups 75 to 79; Q-K1; the PR paragraph |
| 2. T8 compared two renders that hold a memory's age in whole hours. The hour could turn between them. | Pin `format_duration` in T8 for both renders. The episode keeps its positive timestamp, and a new premise asserts that the age was rendered. | T8 in Q-10 |
| 3. F1 group 28 failed. `test_ad1156_plan_mode_learning.py:668` pins the exact number of thread reads of a replay outside plan mode: 0 with the modes off, 2 with them on. Q-9 adds one read to every replay, so the counts are 1 and 3. v1 and v2 missed this pin. | Move the two numbers, and say why in the test (D11). The product blocks stay as they are. | New Q-14; M24 and M25; sections 2, 3, 5, 6, 7 (with a census of this class, 7.1), 8, 10, 13, 14, 15, 18 |

v2a changes no product block, and Q-10 is v2's. The guidance text, Q-2 to Q-9, T1 to T7 and T9 to T14, and M1 to M19 are those of v1. The red counts of M2, M3 and M7 grow because T15 sees them too.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | How does the prompt learn that the turn is in a call? | One key, `live_call: True`, in the turn's `params`, set from the thread the route already read. Without a call nothing is added. The dict already travels with the intent, the retry and the held turn. |
| D2 | What counts as "in a call"? | `metadata` is a dict and `metadata["meeting_active"] is True`. `set_meeting_active` is its only writer: it stores JSON `true` and removes the key when the call ends. A stand-in thread or an odd value is not a call. |
| D3 | A held turn that is replayed later | The replay reads the thread again and sets or removes the key, because the held `params` are a copy of the old ones. If that read fails, a warning is logged and the turn is answered without the guidance. |
| D4 | Group calls | The same key from `fanout_thread`, which the fan-out reads for every round. A call that ends between two rounds is over for the second. |
| D5 | Where in the prompt? | After every conversational block and before the skill block and the `/personality` overlay. So the text can say that the offer IS this turn's forward move (AD-950 comes first), and a style the Captain set has the last word. |
| D6 | Where does the text live? | In a new leaf module, `cognitive/live_call.py`, with the three small functions that go with it. It imports nothing from ProbOS (the form of `agentic_disposition.py`). |
| D7 | Does the call greeting get it? | Yes. It is spoken, and it is where a full report comes too soon. |
| D8 | Does it have a setting? | No. It is always on during a call, as the Captain's issue asks. Taking it out is one line in `cognitive_agent.py`. |
| D9 | Unspoken replies during a call (muted audio) | They get it too. The thread's flag does not know who is listening. |
| D10 | Which senders mark a turn? | Each sender that carries the Captain's part of a conversation to a crew member on a chat thread it has already read. The call that counts is the one on the turn's own thread. |
| D11 | What happens to the AD-1156 pin on the reads of a replay? | Its two numbers move from 0 and 2 to 1 and 3, with a comment. The added read belongs to the call, not to plan mode, and it is made on purpose (D3). |

**D11, ranked:**

| Rank | Option | Judgment |
|---|---|---|
| 1 | (A) Expect 1 and 3, and say why in the test | Chosen. The number stays exact, so one more read by plan mode or by anything else still turns the test red. It also guards D3: a replay that asks only when the held turn was in a call reads 0 and 2, and fails (M25) |
| 2 | (A2) Count only the reads that are not the call's, and keep 0 and 2 | The double cannot tell them apart in a sound way. All reads use `get_thread` with the same thread id. The order differs: the call's read is the first of one with the modes off and the second of three with them on. A look at the caller's frame would pin a function name. And the call's own read would be counted nowhere |
| 3 | (B) Read the thread only when the held params carry the key | Adds no read on the two pinned paths, and it is right when a call ends or goes on. It is wrong when a call begins while the turn is held (up to 900 seconds): the answer would come in a live call without the guidance. It saves one row read before a model call |
| 4 | (B2) Take the call state from the plan-mode gate's first read | With the modes off that gate reads nothing, so there is nothing to take. With them on it would tie the call to the inside of `agent_mode.py` |
| 5 | (C) Loosen the pin to "at most", or drop it | Loses the exact count for no gain |

What (A) gives up: the total does not say who made a read. If the call's read went away and plan mode began to read with its modes off, the first number would still be 1. T4[running] then turns red.

**D1, ranked.** (1) A key in `params` (chosen). (2) `_decide_via_llm` reads the store itself: one more synchronous read per turn, and the replay would follow the call by accident, not by a tested rule. (3) A context variable: invisible at the call site, and the bus and a background run copy or lose it.

**D10, ranked, after the census of section 4.1:**

| Rank | Option | Cost | Judgment |
|---|---|---|---|
| 1 | Mark every sender that holds a thread and carries the Captain's words: both senders of `routers/chat.py` | No read; one import and one line for each sender | Chosen. One rule without an exception |
| 2 | Mark only the single mention, the reviewer's smallest repair | No read; one line less | Enough for what the HXI can do today: it offers no call on the main chat's own thread, which has no participants. But `PATCH /api/threads/{id}` accepts any thread, so the exclusion would rest on a fact of the UI |
| 3 | A central choice: the agent or the bus reads the thread | One more synchronous read for each turn, Ward Room and duty turns aside | Rejected. The census leaves two senders to add, not a long list. The agent would also mark the work-item turn, which runs on the agent's own thread and whose text no Captain spoke (`cognitive_agent.py:2458`) |

**D5, ranked.** (1) After the last conversational block (chosen). (2) Inside the 1:1 text at `:4479`: comes before AD-950, so "your forward move" would be contradicted later, and group turns would miss it. (3) In the user message: changes the text that recall, the manifest and the token budget measure.

**Heavier designs, rejected:**
- A word, sentence or token limit, or a trim after the model: the issue forbids both.
- A second model call that judges or shortens the reply: forbidden, and it adds seconds to a turn that is already slow.
- A classifier of the Captain's mood or of the moment: the model has the conversation; a label would be a poorer copy of it.
- A new `_conversational_*` method on `CognitiveAgent`: the class is already far over the size rule, and a function needs none of its state.
- Rewriting the AD-950 text: it also serves text chats, which must not change.
- A config flag: nobody would turn it, and each flag is one more state to test.

### 2.1 The guidance, whole

This is `CALL_GUIDANCE` in Q-1. It has four parts: judge, offer, write to be heard, what always holds.

> You are on a live call with the Captain: what you write now is spoken aloud, and they are listening, not reading.
>
> Judge from the conversation how much this moment wants, the way people do when they talk. Weigh what the Captain is doing: chatting, asking for a fact, thinking something through, asking for a report, or ending the talk. Weigh what is at stake: an urgent, sensitive or uncertain matter earns more words. Weigh how they are engaging: a passing remark or a thank-you suggests winding down, and a follow-up question invites more. Weigh what has already been said: raise a minor item once, then leave it until they pick it up. Too little is a miss as much as too much.
>
> When you have more worth telling than the moment asked for, do not start telling it. Say that there is more and what it is about, and let the Captain choose; that offer is your forward move for this turn. When they have asked for the full picture, give all of it without asking first.
>
> Write it to be heard: plain spoken sentences, with no lists, headings or other formatting marks, and no trust scores, counts or other internal readings unless they asked for them or they matter to the answer. A long answer is fine when it fits, told the way you would tell it in person. Use the tags these instructions teach you as before.
>
> Always say what is urgent, and say plainly what you are unsure of, whatever the moment. Keep your own voice: if you are talkative by nature, stay so. What the Captain asks for comes before your own judgment here, and so does a style they have set for this conversation.

Notes on the wording:
- It names considerations and gives no length. "Too little is a miss as much as too much" is there because every other sentence could be read as "say less".
- "Use the tags these instructions teach you as before" is there because "no formatting marks" could make a model drop action tags (`[NO_RESPONSE]`, `[TODOS]`, `[FOLLOW_UP ...]`). The pipeline removes them before the text is spoken.
- It must not match `_CAPABILITY_GAP_RE` (AD-957, AD-596). T14 asks the real `is_capability_gap`.

## 3. Operation order and commits

| Commit | Blocks | Subject | Paths |
|---|---|---|---|
| C0 | this file | `Contract for judging the length of a spoken reply on a live call (#2262)` | 1 |
| C1 | Q-1 to Q-14 | `On a live call the crew are told the turn is spoken and to judge what the moment wants (#2262)` | 8 |
| C2 | Q-K1, Q-K2, and what `PY scripts/gen_ad_ledger.py` rewrites | `Record the live call guidance in the trackers (#2262)` | 2, plus the generated ledger files that change |

Every body ends `Refs #2262.` and the co-author line. No closing keyword anywhere. Before C1, write only Q-10 and run it for the red-before (section 5). The orchestrator puts the date in place of the literal `YYYY-MM-DD` of Q-K1 and Q-K2.

**The Builder may not:** change a sentence of the guidance; add a length, a limit or a trim; touch `ui/`, `threads/`, the AD-950 text or `reply_pipeline.py`; edit an existing test other than by Q-14; run the broad gate.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before other than 14 failed and 13 passed; an existing test that turns red, other than the two nodes of Q-14 while Q-14 is not yet applied; any need to put the text anywhere else than after the last conversational block.

## 4. Captain boundary and consumers

**Nothing is needed from the Captain before the build, the gate or the merge.** Afterwards, his actions:

1. **The live check.** After the restart: a call with some small talk, one question for a fact, one "tell me everything", and one "thank you". Does it sound like talk? Does it offer before a long turn? Is the full answer full?
2. **The blind comparison**, once S2 has run: he picks between pairs of replies without seeing which is which.

The issue stays with him until both are done.

**May S1 merge before the comparison runs?** Yes. The guidance is always on during a call by the issue's own decision; the comparison checks the text, it does not choose whether there is one. The moments and what each reply must contain are written in section 17, so C0 dates them before any reply exists. If S2 shows that short replies rose too far, or that an urgent or uncertain item was lost, the text is rewritten in the next pull request, or its one line is taken out.

**Consumers that must accept the change:**

| Consumer | What it gets |
|---|---|
| The model | One block more in the system prompt of a call turn (about 430 tokens). Nothing in the user message. |
| `DmReplyPipeline._retry` (`reply_pipeline.py:686-699`) | Copies `ctx.params`, so the retry carries the key. It is the same turn. |
| `DeferredTurnQueue` | Holds the params as they were. The replay corrects its own copy. |
| Decision cache key (`cognitive_agent.py:13550`) | Holds `params`, so a call answer and a text answer never stand in for each other. The cache is off by default. |
| Context manifest | Records the hash and size of the system prompt as sent. No new section. |

**Every other builder of this prompt, untouched.** The composition is shared, so the gate is the key plus the intent:

| Path | Why it gets nothing |
|---|---|
| Ward Room replies, Ward Room DM channel | Intent `ward_room_notification`; the block asks for `direct_message` |
| Duty and proactive thinking | Intent `proactive_think` |
| The sub-task chain | `_CHAIN_ELIGIBLE_INTENTS` (`:6062`) holds no `direct_message`, and the chain composes its own steps |
| Dispatched work, crew children, delegation | `agentic_dispatch.py` appends `AGENTIC_DISPOSITION` to the agent's own instructions; no conversational block runs |
| Recreation turn | Its own branch (`:4321`) |
| The other senders of `direct_message` | Section 4.1, one reason for each |
| Plan mode | A plan-mode turn in a call does get it. The plan-mode instructions are appended later (`:5157-5190`) and still govern |

### 4.1 Census: every place that builds a `direct_message`

Fifteen places in `src/probos` build an `IntentMessage` with this intent by name; none in `scripts`.

| Site | Can it be the Captain's part of a live call? | Thread it holds | Marked |
|---|---|---|---|
| `routers/agents.py:3692`, the 1:1 route | Yes, the greeting included | `thread` | Yes, Q-5 |
| `routers/thread_fanout.py:857`, the group | Yes | `fanout_thread` | Yes, Q-7 |
| `routers/chat.py:620`, one name in the main chat | Yes: it runs on that agent's default 1:1 thread, the one a 1:1 call uses, and both messages are stored there | `_inline_thread` | **Yes, Q-13 (new)** |
| `routers/chat.py:267`, two or more names | Yes, if the main chat's thread is in a call. The HXI offers no such call today; the threads API can set it | `_main_thread` | **Yes, Q-12 (new)** |
| `startup/finalize.py:3415`, the replay | Yes | read again on purpose (D3) | Yes, Q-9 |
| `cognitive/dm/reply_pipeline.py:687`, the second try | Yes | none needed | By its copy of the params |
| `experience/commands/session.py:104`, the CLI shell | The Captain's words, but typed in a terminal. The answer is printed there and is not stored on a thread, so no call plays it | none; at most an id from the plan-mode gate | No |
| `channels/base.py:459`, Discord and the like | Same: the answer goes back to that channel as text | none | No |
| `cognitive/cognitive_agent.py:2458`, a work item | No: the text is an assignment. The row it stores has role `captain`, but nobody said it in the call | the agent's default thread | No |
| `cognitive/dm/pacing_scheduler.py:200` | No: a timer's line; the sender drops the answer | none, only a conversation id | No |
| `perception/observer.py:196` | No: a camera event; the sender reads only whether it succeeded | none, only a camera session id | No |
| `after_action.py:420`, `stand_down.py:479` | No: a bounded request for a written report or note, sent without a thread | none | No |
| `cognitive/qualification_tests.py:68` | No: a probe | none | No |
| `federation/bridge.py:2099`, a peer's directed DM | Not a thread of this vessel. The wire admits six named params (`:98`), and the key is not one of them | none | No |

**Senders that take the intent's name from a variable** hold no chat thread. Two of them could pass on this intent's params as they are: a peer's broadcast (`federation/bridge.py:1750`), so a turn marked by its own vessel would stay marked, and the message read off the wire (`mesh/intent.py:2081`), which is the same turn. An accepted notification (`routers/system.py:585`) carries params stored with it; no producer in `src` stores such an action.

**The mark is enough on the `/api/chat` routes** (by reading; T15 runs it):
- Their params say `from: "hxi"` (one name) or `"hxi_profile"` (several). `_decide_via_llm` chooses its branch by intent only: `is_conversation` at `:4312`, then `elif is_conversation:` at `:4341`, whose last statement is `composed += live_call_block(observation)`. No line from there to the `/personality` overlay reads `from`.
- `live_call_block` reads the intent and the key, nothing else.
- The sender's name is read for the timing line (`:7941`), for who stores the episode (`:13187`) and for its source (`:455`, `:13234`), all outside the composition.
- The tool loop's gate (`:5076`) asks for the intent and for group, vision, bounded or probe params. A mention passes it, and the loop and the single pass both send `composed`.
- `maybe_auto_name` may replace `_inline_thread` by a fresh read of the same row (`routers/chat.py:592`). The mark comes after it. When no thread could be read, the mark sees None and adds nothing.

## 5. Tests

`tests/test_ad1436_call_guidance.py` (Q-10), 15 functions, 27 nodes. T15 enters by the real `/api/chat` route function (`Vessel.main_chat`). The 1:1 tests use the real route, store, bus, agent, sanity gate, reply pipeline, held-turn queue and startup wiring of `tests/test_ad1378_s0_e2e.py`; only the model is scripted, and the assertions read the request it was sent. The group test runs the real fan-out with two real agents. The names the change adds are imported inside the tests, so the file collects on the base.

| Id | Test | Nodes | On the base |
|---|---|---|---|
| T1 | a turn in a call carries the guidance; the text chat before it and the turn after it do not [agentic, single_pass] | 2 | 2 failed |
| T2 | the call greeting carries it | 1 | failed |
| T3 | the sanity-gate retry in a call carries it | 1 | failed |
| T4 | a held turn is replayed for the call as it is then [ended, running] | 2 | 2 failed |
| T5 | a replay whose thread read fails is still answered, without the guidance | 1 | passed |
| T6 | the guidance stands after the forward-move text and before the personality overlay | 1 | failed |
| T7 | a long reply in a call reaches the Captain and the transcript whole | 1 | passed |
| T8 | the guidance is the only difference, and recall and the user message are the same | 1 | failed |
| T9 | other paths never carry it, even with the key [ward_room, ward_room_dm, duty], and a DM without the key does not [dm_without_the_mark] | 4 | 4 passed |
| T10 | a group turn carries it only in a call [text, call] | 2 | text passed, call failed |
| T11 | only a thread whose flag is exactly true is a live call | 1 | failed |
| T12 | the guidance sets no length | 1 | failed |
| T13 | the length check sees a rule when there is one | 4 | 4 passed |
| T14 | the guidance says each of its parts, in ASCII, and is not a capability gap | 1 | failed |
| T15 | a mention from the main chat carries it when the call is on the turn's own thread, and not when the call is on the other one [one_name, two_names] x [here, elsewhere] | 4 | both `here` failed, both `elsewhere` passed |

**Red-before (by reading): 14 failed, 13 passed.**
- T15, both `here` nodes: the delivered params hold no `live_call`. The premises before that line hold on the base. The `elsewhere` nodes are guards against a mark taken from the wrong thread.
- T1, T2, T3, T6, T10[call]: the text is not in any request.
- T4, both cases: the held turn's params have no `live_call`, asserted before the replay is judged.
- T8: the second arm equals the first, so the block's count is 0. The import of the module fails first.
- T11, T12, T14: `ModuleNotFoundError: probos.cognitive.live_call`.
- Green on the base: T5 (the first thread read after the recovery is the AD-809 one, which the agent already guards), T7, T9, T10[text] and T13, which are guards against a wrong build.

**The edited test (Q-14) has its own evidence.** It is not part of the 14 and 13 above, and it adds no node. Command: `PY -m pytest "tests/test_ad1156_plan_mode_learning.py::test_outside_plan_mode_the_replay_posts_what_it_posted_before" -q -n 0` (two nodes).

| Tree | Result |
|---|---|
| Main, nothing applied | 2 passed |
| Q-1 to Q-13 applied, Q-14 not | 2 failed: `1 == 0` (modes off) and `3 == 2` (execute). This is the evidence "red on the unedited candidate"; the focused windows showed it on v1 |
| Q-1 to Q-14 applied | 2 passed |

**How T8 proves "recall and context unchanged".** Two fresh agents get the same turn, one with the key. The test compares: every recall call with its arguments, the memories recall put on the observation, the sha256 of the user message, and the request's tier, temperature, top_p and token limit. The system prompt of the call turn with the block taken out equals the other one exactly. In the code the user message is built at `:4272`, before the system prompt is composed, and recall ran before that.

**The clock in T8.** Two parts of the user message depend on the time. `_agent` pins the temporal header. The age of the recalled memory (`cognitive_agent.py:12556`, whole hours for an old episode) is now pinned by the test, on the name the agent module calls. A fresh agent's working memory is empty when the prompt is built, so it renders no age.

**The other tests, read for the same hazard.** None has it. T1 compares params without the text, the largest reply size and the tool names of two turns; no time is in them. T7 compares a reply with the scripted text. T3, T4, T10 and T15 compare presence, thread ids and counts. T9 reads one request.

**The length check (T12, T13)** refuses any digit; a number word within 24 word characters of word, sentence, line, second, minute or paragraph, in either order; and the phrases `keep it short`, `be brief`, `briefly`, `concise`, `at most`, `no more than`, `up to`, `limit`, `maximum`, `short`. T13 shows it four rules it must see.

## 6. Mutation table

Each mutant changes one text on the committed C1 tree. Every old text occurs once in its file there. Command for M1 to M23, C1 and C2: `PY -m pytest tests/test_ad1436_call_guidance.py -q -n 0`. M24 and M25 run two files: `PY -m pytest tests/test_ad1436_call_guidance.py tests/test_ad1156_plan_mode_learning.py -q -n 0`. `P1` is the edited pin's node `[modes-off-with-a-plan-record-and-floor]`, `P2` its node `[execute]`. `LC` is `src/probos/cognitive/live_call.py`, `CA` is `src/probos/cognitive/cognitive_agent.py`, `RA` is `src/probos/routers/agents.py`, `TF` is `src/probos/routers/thread_fanout.py`, `FI` is `src/probos/startup/finalize.py`, `CH` is `src/probos/routers/chat.py`.

| # | File | Old text | New text | Red | Killed by |
|---|---|---|---|---|---|
| M1 | LC | `if observation.get("intent") != "direct_message" or params.get(LIVE_CALL_PARAM) is not True:` | `if params.get(LIVE_CALL_PARAM) is not True:` | 3 | T9[ward_room], T9[ward_room_dm], T9[duty] |
| M2 | LC | `if observation.get("intent") != "direct_message" or params.get(LIVE_CALL_PARAM) is not True:` | `if observation.get("intent") != "direct_message":` | 9 | T1 both, T4[ended], T5, T8, T9[dm_without_the_mark], T10[text], T15[one_name-elsewhere], T15[two_names-elsewhere] |
| M3 | LC | `return "\n\n" + CALL_GUIDANCE` | `return ""` | 10 | T1 both, T2, T3, T4[running], T6, T8, T10[call], T15[one_name-here], T15[two_names-here] |
| M4 | LC | `metadata.get("meeting_active") is True` | `bool(metadata.get("meeting_active"))` | 1 | T11 |
| M5 | LC | `isinstance(metadata, dict) and ` | (nothing) | 2 | T5, T11 |
| M6 | LC | `params.pop(LIVE_CALL_PARAM, None)` | `pass` | 2 | T4[ended], T5 |
| M7 | CA | `composed += live_call_block(observation)` | `live_call_block(observation)` | 10 | as M3 |
| M8 | CA | `composed += live_call_block(observation)` | `composed = live_call_block(observation) + composed` | 1 | T6 |
| M9 | CA | `composed += "\n\n" + _ad809_overlay` | `composed = composed.replace(live_call_block(observation), "") + "\n\n" + _ad809_overlay + live_call_block(observation)` | 1 | T6 |
| M10 | CA | `composed += live_call_block(observation)` | `composed += live_call_block(observation); user_message += live_call_block(observation)` | 1 | T8 |
| M11 | CA | `"llm_output": _agentic_output,` | `"llm_output": _agentic_output[:400],` | 1 | T7 |
| M12 | RA | `mark_live_call(_params, thread)` | `pass` | 7 | T1 both, T2, T3, T4 both, T6 |
| M13 | RA | `mark_live_call(_params, thread)` | `mark_live_call(_params, thread if _captain_utterance else None)` | 1 | T2 |
| M14 | TF | `mark_live_call(params, fanout_thread)` | `pass` | 1 | T10[call] |
| M15 | FI | `mark_live_call(replay_params, thread_now)` | `pass` | 2 | T4[ended], T5 |
| M16 | FI | `thread_now = None` | `raise` | 1 | T5 |
| M17 | LC | `Judge from the conversation how much` | `Answer in two or three sentences. Judge from the conversation how much` | 1 | T12 |
| M18 | LC | `Always say what is urgent, and say` | `Say` | 1 | T14 |
| M19 | LC | `that offer is your forward move for this turn` | `that will do` | 1 | T14 |
| M20 | CH | `mark_live_call(intent.params, _inline_thread)` | `pass` | 1 | T15[one_name-here] |
| M21 | CH | `mark_live_call(intent.params, _inline_thread)` | `mark_live_call(intent.params, _thread_store_inline.get_thread("system-main-chat"))` | 2 | T15[one_name-here], T15[one_name-elsewhere] |
| M22 | CH | `mark_live_call(intent.params, _main_thread)` | `pass` | 1 | T15[two_names-here] |
| M23 | CH | `mark_live_call(intent.params, _main_thread)` | `mark_live_call(intent.params, runtime.chat_thread_store.get_or_create_default_for_agent(resolved["agent_id"], "Ezri"))` | 2 | T15[two_names-here], T15[two_names-elsewhere] |
| M24 | FI | `thread_now = runtime.chat_thread_store.get_thread(thread_id)` | `thread_now = None` | 3 | T4[running], P1, P2 |
| M25 | FI | `thread_now = runtime.chat_thread_store.get_thread(thread_id)` | `thread_now = runtime.chat_thread_store.get_thread(thread_id) if params.get("live_call") is True else None` | 2 | P1, P2 |
| C1 | TF | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 | none |
| C2 | FI | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 | none |

Reading notes for the counts:
- M2: T4[running] stays green, because the guidance is wanted there. T4[ended] and T5 see it where it is not wanted. In T8 the arm without the key now holds the text.
- M5: `is_live_call(None)` raises. T11 asks it directly; in T5 the replay passes None after the failed read, and the attempt fails.
- M6 and M15: the held copy keeps its key. T4[running] stays green.
- M12: both cases of T4 assert that the held turn had the key. T5 asserts nothing about it, so it stays green.
- M21 and M23 take the mark from the other thread. In `here` that thread is not in a call, so the mark is missing; in `elsewhere` it is, so the mark is there and should not be. Each touches one of the two routes, so the other route's nodes stay green.
- M12 and M13 do not touch T15, which never enters `routers/agents.py`. M8 to M11 do not either: T15 sets no style, counts the block in the system prompt only, and its reply is under 400 characters.
- M24 removes the replay's read. T4[ended] stays green, because the held key is taken off all the same. T5 stays green: its one failing read then hits the agent's own AD-809 read, as on the base, and the guidance is absent. The pins count 0 and 2.
- M25 is option B of D11. T4 and T5 hold their turn during a call, so the read is still made there and all three stay green. The turns of P1 and P2 carry no key, so the read is skipped and the pins count 0 and 2.

**Residual, by count only:** no test begins a call while a turn is held and then looks for the guidance. That side of D3 is held by the two pins (M25), not by a test of the prompt.

**Residual, no mutant:** the fan-out reads the thread again for each round. That read was there before (`thread_fanout.py:702`), and no test ends a call between two rounds.

## 7. Focused commands

**F0, on the staged C1 tree** (`PY -m pytest <files> -q -n 0`), three groups:
- `tests/test_ad1436_call_guidance.py tests/test_ad1378_s0_route_provenance.py tests/test_ad1378_s0_entry_points.py tests/test_ad1378_s0_e2e.py tests/test_ad1357_context_manifest.py`
- `tests/test_ad950_conversational_proactivity.py tests/test_ad809_personality.py tests/test_ad794_ad809_naming_personality.py tests/test_ad920_meeting_active.py tests/test_ad914_group_chat_fanout.py`
- `tests/test_ad1230_deferred_turns.py tests/test_bf010_conversational_prompt.py tests/test_ad955_room_awareness.py tests/test_ad953_conversational_memory.py tests/test_ad935_group_reactivity.py`

**F1, on the staged C1 tree**, one line at a time. A name `x` stands for `tests/test_x.py`. F0's files are not repeated. Groups 01 to 32 and the first name of 33 read a changed file as text or as an AST, or use a census that does; run them first. The rest of 33, and 34 to 45, scan the whole package or the whole test tree by file pattern. Groups 46 to 74 run the prompt composition, the DM route, the fan-out or the startup wiring. Groups 75 to 79 are new in v2, for `routers/chat.py`: 75 reads that file as text, by an AST or by a census, or runs its self-modification half; 76 to 79 run the `/api/chat` routes, or test what a mention's turn records. v2a adds no group: every file of the census in 7.1 that runs a changed path is already in F0 or F1. Run group 28 first, since it holds the edited test.

```text
01: wave171_acceptance ward_room_dms trigger_learning storage_gate_owner_scope phantom_api_precheck_method_calls
02: mention_fanout_episode_owner issue2116_g1_slot_resolver emergent_detector counselor_therapeutic communications_settings
03: bf992_boot_camp_episode_owner bf941_cold_start_detector bf941_fresh_start_window bf934_s2_secondary_gates bf932_reply_path_timing
04: bf927_boot_claims bf925_silent_guards bf924_compilation_trust bf921_counselor_event_delivery bf906_crew_enrollment_boot
05: bf901_s2_journal_token_provenance bf884_sidecar_bind_failure bf875_mcp_inbound_auth bf876_a2a_inbound_auth bf868_erasure_declared_fields
06: bf863_nats_handler_error_is_not_the_exception bf811_dispatcher_delegate_identity bf798_cache_replays_no_provenance bf791_bf792_bypass_egress bf789_dispatcher_authorization
07: bf756_agent_tools_without_management bf753_browser_wiring_keeps_the_workbench bf750_config_servers_reach_the_store bf751_egress_allowlist bf696_dispatch_consumer_race
08: bf632_dm_recall_query bf265_transport_stripped_params bf266_vision_context_folding bf235_stale_identity_cache bf233_grounding_false_positives
09: bf189_chain_memory_context bf157_mention_response bf155_temporal_merge bf125_working_memory_desync bf127_crew_only_wm_persistence
10: bf1074_fanout_log_level_announce_name_queue_order bf106_dreaming_di bf1062_s3_descriptions_and_profile_agent_overlay bf1062_s2_skill_paths_agent_overlay bf1057_registry_aware_mentions
11: bf1052_crew_record_agency_level bf1053_recycled_agent_orientation bf1055_mention_task_event bf1020_s2_whole_post_lookup bf1020_s3_episode_sources
12: bf1021_content_firewall_ids bf1020_s1_cut_notices bf1016_one_decision_per_think ad978_group_perception ad948_group_intent_tag_strip
13: ad933_group_chat_escalation ad841_desktop_status ad791a_chat_threads_wiring ad733c1_force_describe ad731_attachment_ref_wire_format
14: ad722b_websocket_push ad722_avatar_telemetry ad721d_propose_appearance ad645_phase3_metacognitive ad644_phase1_duty_context
15: ad641d_deliberation ad639_chain_tuning ad637z_nats_cleanup ad636_llm_priority_scheduling ad633_predictive_branching
16: ad632e_evaluate_reflect ad632a_sub_task_foundation ad632c_analyze_handler ad628i_drill_due_checker ad625_comm_discipline
17: ad620_clearance_model ad591_quality_aware_budget ad590_composite_score_floor ad584c_scoring_rebalance ad541d_guided_reminiscence
18: ad477_naval ad458b_preflight_v2 ad1428_s2_credit_census ad1427_s2b3_episode_citations ad1427_s2b2_hold_and_list_actions
19: ad1427_s2a_divergence_conflicts ad1393_s1b_cycle_posts ad1378_s0_turn_provenance ad1374_s2b_session_trace ad1374_s1_session_notice
20: ad1360_s2b_direct_producer_guard ad1358_s2_lookup_claim ad1356_s3_chain_of_command ad1355_birth_chamber_removed ad1346_admission_ticket_issue
21: ad1346_admission_store_writes ad1346_admission_service ad1346_admission_egress_census ad1343_stop_seam_inventory ad1341_s5_continuous_promotion
22: ad1337_secret_masking ad1337_reflect_route ad1337_render_seam ad1337_per_run ad1337_executor_seam
23: ad1332_s1_apply_patch ad1328_s2b_seam_and_wiring ad1326_dreaming_challenger ad1302_s1_claim_currency ad1295_tool_success_ledger
24: ad1292_send_loopback_suppression ad1286_wiring ad1276_inbound_authorization ad1275_sink_side_composition ad1270a_startup_receipts
25: ad1270_working_memory_cognition ad1270_boot_camp_tracker_retired ad1270_boot_camp_trust ad1270_boot_camp_lifecycle ad1270_boot_camp_orientation
26: ad1248_slice_b ad1248_slice_a_crossing ad1215_install_rung_mcp ad1203_turn_provenance ad1204_approval_resumes_the_turn
27: ad1198_a2a_peer_identity ad1195_durable_event_seam ad1180_agentic_disposition ad1164_continue_or_ask ad1156_plan_mode_scope
28: ad1156_plan_mode_learning ad1153_browser_agentic_loop ad1130_outcome_only_room_trust ad1031_camera_bid ad1248_slice_a_gaps
29: ad1273_agent_rehydration ad1278_audit_durability ad1296_working_dir_ownership ad1393_s3a_shadow_attention_policy ad654d_internal_emitters
30: bf745_mcp_credentials_survive_restart bf825_a_run_someone_is_waiting_on bf773_failure_reaches_the_captain bf733_promoted_run_deadline bf732_promoted_run_slot
31: bf206_confab_feedback ad981b_recall_confidence_gating ad979d_slice2_live_wiring ad723a_1_consumer_migration ad722b4_fleet_telemetry
32: ad666_sensorium ad643a_intent_routing ad584_recall_qa_fix ad1343_seam_registry ad1346_admission_effect_census
33: ad1346_admission_file_write_census layer_boundaries events standing_orders_layout codebase_index
34: bf925_guard_names bf938_episode_source_guard bf949_notebook_reader_identity bf984_recall_gate_coverage bf987_drain_prunes_finished_tasks
35: bf892_spawn_env_guard bf908_crew_scope_token bf877_unapproved_design_is_refused bf810_811_consumers bf781_isolation_claims
36: bf1073_challenge_tag_and_backlinks bf1030_process_timing_marker ad747_conversation_config ad742a_vision_fast_tier ad738g_kokoro_voice
37: ad680_public_runtime_api ad1433_eventtype_declarations ad1378_s2_lesson_service ad1378_s2_boundaries ad1378_s1_boundaries
38: ad1378_s0_synth_tool ad1375_s1a_conclusions_and_census ad1346_identity_service ad1346_admission_tickets ad1346_admission_ticket_sinks
39: ad1341_s6_records_snapshot ad1341_s6_clean_slate ad1341_s4_exit_note_erasure ad1341_s3_veto_store ad1341_s3_erasure_cascade
40: ad1341_s2_inherited_label ad1341_s1_reset_and_erase ad1341_s1_promotion ad1340_s2b_restore_route ad1340_s1_erasure
41: ad1328_s2a_startup_and_doctor ad1328_s1_policy_evaluation ad1326_procedure_challenger ad1320_agentic_budget_awareness ad1299_s2a_approval_chain
42: ad1299_s1b_repair_evidence_store ad1288_s1_commission_chain ad1287_slot_qualification ad1271_scaffolding_is_not_work ad1265_backup_coverage
43: ad1248_slice_c_one_shape ad1240_workspace_result_lifecycle ad1234_captain_card_contract ad1195_eventlog_pair_freeze ad1137_doctor
44: ad1135_provider_setup ad1270b_architecture_fitness ad1270b_seam_contracts ad1324_srp_layout ad1270e2g_crew_models
45: ad1270f_shutdown_grace ad1270f_phantom_helper_memo ad1270f_codebase_index_memo phantom_api_precheck_kwargs finalize
46: graduated_compilation bf922_fallback_gate bf887_continue_resumes_the_promoted_turn bf731_captain_llm_lane bf698_thread_provenance
47: bf697_agentic_final_text_on_max_iterations bf688_chain_priority_inheritance bf599_yeo_web_research_delegation bf1101_qualification_and_ledger_follow_ups bf1062_s4_department_and_rank_for_the_skill_loaders
48: bf101_callsign_consistency ad983a_capability_affordances ad975_turn_taking_self_knowledge ad967_room_roster ad934_deliberate
49: ad911_yeoman_notebook ad912_crew_notebook_generalization ad870_yeo_delegation_threshold ad845_yeo_chat_task_creation ad811a_a2ui_choice
50: ad811b_1_a2ui_form ad811b_a2ui_multiselect ad700c_diagnostician_tier_routing ad632f_activation_triggers ad631_skill_effectiveness
51: ad628i_drill_query_tool ad573_memory_budget ad492_cognitive_correlation_ids ad1428_s4_hidden_profile_probe ad1358_s1_head_to_head
52: ad1341_s4_stand_down ad1324_tier_choice_e2e ad1323_continue_extension_seam ad1322_economic_judgment_integration ad1257_defect_follows_failure
53: ad1246_long_run_promotion ad1224_durable_tool_start ad1208_cost_bounded_turns ad1205_fault_paths ad1177_crew_agency
54: ad1167_conversational_compaction ad1165_turn_promotion ad1156_plan_mode_side_effects ad1156_plan_mode_reply_tags ad1156_plan_execute_mode
55: ad1156_plan_mode_containment ad1120_ground_before_collaborate ad1081_room_todo_tags ad1070_capability_suppression ad1070a_artifact_suppression
56: ad1064_conversational_artifact ad1065_conversational_agentic cognitive_agent cognitive_agent_dm_game bf991_diagnostic_intent_message
57: bf813_denial_consumers bf629_mesh_synthesis bf1065_routed_chain_standing_and_skill_data bf1016_s2_compose_reads_the_decision bf1015_s3_finish_paged_read
58: ad980a_recall_interpretation ad930_presence ad916_chat_file_sharing ad791_chat_threads ad632d_compose_handler
59: ad594_consultation_reaches_the_llm ad1347_s2_chain_tags ad1152_agentic_correlation ad1121_confab_probe project_context_injection
60: new_crew_auto_welcome dm_camera_hook_deadline bf932_s1_scene_refresh_background bf923_episodic_recall_callers bf907_trust_identity
61: bf866_artifact_channel_seams bf790_fanout_denial_not_retried bf771_intent_authorization bf708_capability_notice bf714_degrade_diagnosis
62: bf636_empty_result_thinning bf617_shared_meeting_vision bf620_shared_meeting_vision_restart bf624_stale_meeting_vision_refresh bf289_agent_chat_empty_classification
63: bf138_sovereign_id_completion bf1096_broadcast_cascade_every_member bf1093_captain_turn_converged_chat bf1086_shared_frame_bindings bf1079_same_round_addressee
64: bf1061_capability_switch_effect bf1057_s2b_handoff_parsers agents_router_game_move ad986a_987_group_memory_enrichment ad970_agent_kickoff
65: ad977_group_recall ad961_cascade_extend ad963a_broadcast_terminator ad963b_broadcast_weight_tilt ad958c_peer_correction
66: ad958_conversation_trust ad956_scale_aware_facilitation ad951_next_speaker_selection ad933a_group_episode ad933b_group_image_gen
67: ad918_agent_initiated_group_chat ad915_turn_taking_facilitator ad794_auto_name ad732_vision_tier ad730_agent_chat_vision
68: ad724_dm_hardening ad1428_s3_independent_convergence ad1428_s1_deliberation_shadow ad1378_s2_e2e ad1378_s1_e2e
69: ad1360_s2b_entry_chains ad1360_s2a_producers ad1346_admission_shadow_routing ad1343_stop_crossing ad1343_agent_stop
70: ad1293_turn_record_reaches_episode ad1259_one_source_of_truth ad1260_wellness_domain ad1192_owned_steps_dm ad1125_room_bound_execution
71: ad1119_referent_gate proactive bf626_ws_safe_close bf1066_captain_layer_grant_order ad722b_1_crew_scope_auth
72: ad720d2_vision_capable ad706a_browser_streaming ad1198_transfer_recheck ad1161_captain_session ad1052a_browser_sessions
73: ad1052b_browser_bridge ad1052c_browser_input_forward ad1006_capability_serves ad1007_capability_gate ad1000a_capability_provenance
74: ad520_finalize ad562_finalize_wirer ad597_finalize
75: ad686b_oracle_write_semantic self_mod selfmod_e2e ad1195_durable_producers ad1194_unified_capability_triage
76: ad791g_main_chat_thread ad719_chat_fanout ad719_episodic_writes callsign_routing hxi_chat_integration
77: bf790_denial_is_not_silence bf1057_s2a_captain_entry_points bf1043_dm_episode_source bf1043_s2_episode_source_default ad1378_s0_practice_record
78: ad720d_vision_pipethrough ad720d3_vision_episode_write ad720d_1_multi_image builder_api architect_api
79: distribution ad1133_live_crew_session_refresh ad1378_s2_wiring
```

The other readers of `routers/chat.py` were already in v1's groups: `ad636` (15), `ad791a` (13), `ad1156_plan_mode_learning` and `_scope` (28, 27), `ad1248_slice_b` (26), `ad1378_s0_turn_provenance` (19), `bf791_bf792` (06), `mention_fanout_episode_owner` (02), `bf813` (57), `bf877` (35), `ad732` (67), `ad720d2` (72), the AD-1343 and AD-1346 censuses (20, 21, 32, 33, 69) and `ad1324_srp_layout` (44); `ad794`, `ad809` and the AD-1378 S0 route tests are in F0. About thirty more test files import this module only for its attachment store or its router (the avatar, voice, camera and artifact tests). They run no line that changes here, and the broad gate runs them.

Then `PY scripts/check_architecture_principles.py`.

**F2**, on the staged C2 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.

**What moves, and is edited:**

| Pin | Why it moves |
|---|---|
| `test_ad1156_plan_mode_learning.py:664-676`, `test_outside_plan_mode_the_replay_posts_what_it_posted_before` | It counts every `get_thread` of a replay. Q-9 adds one, so 0 and 2 become 1 and 3 (Q-14, D11). The posted text it compares does not change. The other tests of that file, and its two other uses of `_replay` (`:657`, `:685`), read no count |

**What could move, and why it should not:**

| Pin | Why it stays |
|---|---|
| `check_architecture_principles.py` and `test_ad1324_srp_layout.py` | No class gets a method. `CognitiveAgent` already has a baseline row, which records the trigger and not the size. The new module has no class. |
| `test_ad1248_slice_a_crossing.py`, `_gaps.py`, `test_ad1230_deferred_turns.py`, `test_ad1203_turn_provenance.py` | Look for literal lines in `_decide_via_llm`, `agents.py` and `finalize.py`. All those lines stay: `if result is not None:`, `DmReply.from_intent_result(result).render()`, the order of `_decline_while_holding(` and `send(`. |
| Text and AST readers of `routers/chat.py`: `test_ad636_*`, `test_ad686b_*`, `test_self_mod.py`, `test_selfmod_e2e.py`, `test_ad791a_*`, `test_ad1248_slice_b.py`, `test_ad1156_plan_mode_scope.py`, `test_ad1378_s0_turn_provenance.py`, `test_bf791_*` | They look for `ttl_seconds=60.0`, the oracle write, the self-modification names, the `AD-791a` marks, the two `render()` calls, the two mode gates, the marker spans and `append_message`. All stay as they are. No script and no test holds a line number of this file that is checked. |
| `test_bf106_dreaming_di.py`, `test_bf745_*`, `test_ad541d_*`, `test_ad654d_*`, `test_ad1296_*`, `test_ad1273_*`, `test_ad1278_*`, `test_ad1393_s3a_*` | Read `finalize` for other wiring, or only `finalize_startup`. `_wire_deferred_turns` is a separate function and none looks for its text. |
| `test_bf925_guard_names.py`, `test_bf925_silent_guards.py` | The one new guard is `getattr(thread, "metadata", None)`, a name `ChatThread` has. The one new `except Exception` logs a warning. |
| AD-1343 and AD-1346 censuses | Keyed by file, function and call: no send, refusal, store write, file write, spawn or egress is added or moved. `intent_bus.send` stays in the same function. |
| `test_ad1156_plan_mode_scope.py`, `test_ad1360_s2b_direct_producer_guard.py`, `test_bf938_episode_source_guard.py` | Read episode producers; none is added. |
| `test_layer_boundaries.py`, `test_ad1270b_*` | `routers` and `startup` already import `probos.cognitive`; the new module imports nothing from ProbOS. |
| `scripts/phantom_api_ast_helper.py` | Reads `finalize.py` as an AST. The one added call is `ChatThreadStore.get_thread`, which exists. |
| Tests that compare the whole system prompt or the params of a turn | They send no `live_call`, and `mark_live_call` adds nothing outside a call. |
| Tests that scan the test tree: `test_ad1248_slice_c_one_shape.py`, `test_ad1270e2g_crew_models.py`, `test_ad1270f_shutdown_grace.py`, `test_bf987_drain_prunes_finished_tasks.py` | They look for a crew-execution key set, reads of `config.py`, `fast_teardown` and drain names. The new test holds none. |

### 7.1 Census: tests that count or script the reads of a thread store

**Reads added per path.** The replay: one `get_thread`. The other three: none. The 1:1 route marks from `thread` (its reads are `get_thread` for an explicit id, else `get_or_create_default_for_agent`); the fan-out marks from `fanout_thread`, which it already read; the two `/api/chat` senders mark from `_main_thread` and `_inline_thread`. `mark_live_call` takes the thread and has no store.

**Who wires the real replay.** `_wire_deferred_turns(` has three callers in `tests`: `test_ad1156_plan_mode_learning.py:617`, `test_ad1378_s0_e2e.py:224` (used by `test_ad1378_s0_route_provenance.py:196` and by Q-10) and `test_ad1378_s0_entry_points.py:239`. Only the first counts reads. `test_ad1230_deferred_turns.py:68` and `test_bf791_bf792_bypass_egress.py:255`, `:279` build the queue with a dispatch of their own.

| File | What it counts or scripts | Moves | Run in |
|---|---|---|---|
| `test_ad1156_plan_mode_learning.py:125`, `:630-640`, `:665`, `:676` | Every `get_thread` of a replay, exactly | **Yes: 0 to 1, 2 to 3** | F1 28 |
| `test_ad1156_plan_mode_reply_tags.py:123`, `:258-262`, `:351-359`, `:575`, `:676` | `get_thread` of the reply gate, opened by the test itself | No: gate only | F1 54 |
| `test_ad1156_plan_mode_reply_tags.py:869-884` | The first `get_or_create_default_for_agent` of the 1:1 route fails; `calls[0]` | No: the route makes no new read | F1 54 |
| `test_ad1156_plan_mode_containment.py:99`, `:506`, `:509` | `get_thread` of the gate through the reply steps | No | F1 55 |
| `test_ad1156_plan_mode_side_effects.py:877-903` | Calls of the pipeline's plan-mode check: 0, 0, 24 | No: no thread read, no changed file | F1 54 |
| `test_ad1156_plan_mode_scope.py:230-264`, `:281`, `:345`, `:688` | Stores that must not be touched, or that raise: the CLI session, the agent, `/mode` | No: none of the four paths | F1 27 |
| `test_ad1156_plan_mode_scope.py:1212-1258` | Calls in `src` that decide a mode, by file | No: the gate's one call in `finalize.py` stays | F1 27 |
| `test_ad1156_plan_execute_mode.py:473` | A store that raises, read by `agent_mode.py` | No | F1 54 |
| `test_ad1378_s0_turn_provenance.py:151-163`, `:413-445` | `get_thread` of the music tool's offer and invoke | No: tool level | F1 19 |
| `test_ad1378_s0_practice_record.py:194`, `:485` | `list_messages` of the practice record | No: its own reader | F1 77 |
| `test_ad935_group_reactivity.py:504-516` | The second `list_messages` of the fan-out raises | No: the fan-out makes no new read | F0 |
| `test_ad1343_agent_stop.py:1253-1260` | A fan-out store whose `get_thread` gives None | No: the mark accepts None | F1 69 |
| `test_mention_fanout_episode_owner.py:256-271` | `get_thread` of the main chat raises, or its append does | No: the sender marks from the seed's copy, by no new read | F1 02 |
| `test_bf813_denial_consumers.py:346-357` | A store without `get_thread`; its threads have no `metadata` | No: the mark calls no store, and it reads `metadata` by `getattr` and finds none | F1 57 |
| `test_ad1343_seam_registry.py`, by its registry's row for `_agent_chat_impl` (`:102`) | The names of the calls around the 1:1 route's send | No: no call is added between them that it names | F1 32 |
| `test_ad791a_chat_threads_wiring.py:449`, `:485` | The text `get_or_create_default_for_agent` in the route files | No | F1 13 |
| `test_bf1013_s2_earlier_turn_lookup.py:187`, `:196` | `list_messages` of the earlier-turn tool | No: tool level, none of the four paths | broad gate |

**Searched**, over `tests`, `scripts` and `src` of main `3c85daf08` (Python; the string search in `tests` and `scripts` also JSON, YAML and text files):
- `_CountingStore`, `counting`, `.reads`; names ending in `read`, `reads`, `lookup(s)`, `read_count`, `get_calls`, `thread_calls`, `list_calls`, `_calls` that are appended to, raised by one, or compared with a number or a list;
- `def` of `get_thread`, `get_or_create_default_for_agent`, `get_or_create_system_thread`, `list_messages`, `get_messages`, `find_default_for_agent`, `list_threads`, which finds every hand-written double;
- a `setattr`, an assignment or a keyword that puts a double in place of one of them, and their names in quotes;
- `assert_called`, `assert_awaited`, `call_count`, `await_count`, `mock_calls`, `side_effect`, `wraps=` on one of them or on a store; `chat_thread_store` set to a mock (`test_ad1327_verifier_independence.py:886` and `test_ad867_crew_orchestrator.py:547` only, neither on a changed path);
- subclasses of `ChatThreadStore`, `__getattr__` doubles, and SQLite trace callbacks (none on this store);
- `_wire_deferred_turns`, `deferred_turn_queue`, `DeferredTurnQueue(`, `hold_degraded_turns`.

`scripts` holds none of the store's names. No golden file holds a read count. The Ward Room's own `get_thread` (async, another store) was read and left out, and so were doubles for work-item dispatch, crew sessions and the two music tools, which run none of the four paths.

**Gate:** one canonical broad gate, run by the orchestrator after C2, with `--receipt`, after `--preflight-only`.

## 8. Review brief

Properties to verify:

1. Outside a live call the system prompt, the user message and `params` of every turn are what they were.
2. In a live call the system prompt has one block more, once, after every conversational block and before the skill block and the `/personality` overlay.
3. Recall, its query and the user message never read the key or the text.
4. The key is set only from a thread whose flag is exactly true, and never survives from a held turn into a replay after the call.
5. A failed thread read during a replay costs the guidance, not the answer.
6. No `ward_room_notification`, `proactive_think` or dispatched-work prompt can carry the text.
7. The text gives no length, keeps what is urgent and uncertain, keeps the crew member's voice, and yields to a request and to a set style.
8. Nothing cuts, scores or rewrites a reply after the model, and no model call is added.
9. Each sender of section 4.1 is marked or left out as its row says, and each mark comes from the thread the turn runs on, without a new read on `/api/chat`.
10. No test of the new file compares two renders that hold a clock value.
11. A replay reads the thread once more than before, with the agent modes off and on, and no other path gets a new read. Q-14 changes two numbers and a comment, and the pin stays exact.

**The consumer that must accept this change:** `_decide_via_llm`'s composition and the model request it makes, on the tool loop and on the single pass; for a replay, `DeferredTurnQueue.drain_once`.

## 9. Implementation

### Q-1: `src/probos/cognitive/live_call.py` (new file)

```python
"""AD-1436 (#2262): what a crew member is told when its reply is spoken on a live call.

A call is a thread whose ``metadata.meeting_active`` is true (AD-920): the HXI
sets it when the Captain starts a 1:1 or a group call and removes it at the end.
The DM route, the group fan-out, a mention in the main chat and the replay of a
held turn each read the turn's thread and put one key,
:data:`LIVE_CALL_PARAM`, in the turn's ``params`` while the call runs.
``CognitiveAgent._decide_via_llm`` then adds :data:`CALL_GUIDANCE` to the system
prompt, after its other conversational blocks and before the Captain's
``/personality`` overlay, which so has the last word. A new route that carries
the Captain's words on a thread should mark its turn too.

The text describes how to judge the moment. It gives no length on purpose: the
Captain asked for judgment, not for short replies, and nothing cuts a reply
after the model has written it. ``tests/test_ad1436_call_guidance.py`` refuses a
number or a limit in it.

Like ``agentic_disposition``, this module imports nothing from ProbOS, so the
routers, the startup wiring and the agent can all use it.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import Any

LIVE_CALL_PARAM = "live_call"

CALL_GUIDANCE = (
    "You are on a live call with the Captain: what you write now is spoken "
    "aloud, and they are listening, not reading.\n\n"
    "Judge from the conversation how much this moment wants, the way people do "
    "when they talk. Weigh what the Captain is doing: chatting, asking for a "
    "fact, thinking something through, asking for a report, or ending the "
    "talk. Weigh what is at stake: an urgent, sensitive or uncertain matter "
    "earns more words. Weigh how they are engaging: a passing remark or a "
    "thank-you suggests winding down, and a follow-up question invites more. "
    "Weigh what has already been said: raise a minor item once, then leave it "
    "until they pick it up. Too little is a miss as much as too much.\n\n"
    "When you have more worth telling than the moment asked for, do not start "
    "telling it. Say that there is more and what it is about, and let the "
    "Captain choose; that offer is your forward move for this turn. When they "
    "have asked for the full picture, give all of it without asking first.\n\n"
    "Write it to be heard: plain spoken sentences, with no lists, headings or "
    "other formatting marks, and no trust scores, counts or other internal "
    "readings unless they asked for them or they matter to the answer. A long "
    "answer is fine when it fits, told the way you would tell it in person. "
    "Use the tags these instructions teach you as before.\n\n"
    "Always say what is urgent, and say plainly what you are unsure of, "
    "whatever the moment. Keep your own voice: if you are talkative by nature, "
    "stay so. What the Captain asks for comes before your own judgment here, "
    "and so does a style they have set for this conversation."
)


def is_live_call(thread: Any) -> bool:
    """Whether ``thread`` is in a live call now: its AD-920 flag is exactly true."""
    metadata = getattr(thread, "metadata", None)
    return isinstance(metadata, dict) and metadata.get("meeting_active") is True


def mark_live_call(params: MutableMapping[str, Any], thread: Any) -> None:
    """Say in a turn's ``params`` whether ``thread`` is in a live call now.

    Outside a call the key is absent, and one that a held turn brought along is
    taken out.
    """
    if is_live_call(thread):
        params[LIVE_CALL_PARAM] = True
    else:
        params.pop(LIVE_CALL_PARAM, None)


def live_call_block(observation: Mapping[str, Any]) -> str:
    """The guidance as a system-prompt block for a ``direct_message`` marked as in a call, else ``""``."""
    params = observation.get("params") or {}
    if observation.get("intent") != "direct_message" or params.get(LIVE_CALL_PARAM) is not True:
        return ""
    return "\n\n" + CALL_GUIDANCE


__all__ = ["CALL_GUIDANCE", "LIVE_CALL_PARAM", "is_live_call", "live_call_block", "mark_live_call"]
```

### Q-2: `src/probos/cognitive/cognitive_agent.py` (base `:33`)

SEARCH:
```python
from probos.cognitive import context_manifest  # AD-1357
```
REPLACE:
```python
from probos.cognitive import context_manifest  # AD-1357
from probos.cognitive.live_call import live_call_block  # AD-1436
```

### Q-3: `src/probos/cognitive/cognitive_agent.py` (base `:4614`)

SEARCH:
```python
            _grounding_proto = self._conversational_grounding_cue_block(observation)
            if _grounding_proto:
                composed += _grounding_proto
```
REPLACE:
```python
            _grounding_proto = self._conversational_grounding_cue_block(observation)
            if _grounding_proto:
                composed += _grounding_proto
            # AD-1436 (#2262): on a turn in a live call, how to judge what the moment
            # wants, offer a long turn and write to be heard. After the blocks above,
            # because its offer is AD-950's forward move, and before the AD-809
            # overlay, which so has the last word. Empty on every other turn.
            composed += live_call_block(observation)
```

### Q-4: `src/probos/routers/agents.py` (base `:46`)

SEARCH:
```python
from probos.cognitive.context_manifest import context_manifest_metadata  # AD-1357
```
REPLACE:
```python
from probos.cognitive.context_manifest import context_manifest_metadata  # AD-1357
from probos.cognitive.live_call import mark_live_call  # AD-1436
```

### Q-5: `src/probos/routers/agents.py` (base `:3742`)

SEARCH:
```python
    if _captain_utterance:
        _params[CAPTAIN_UTTERANCE_PARAM] = True
```
REPLACE:
```python
    if _captain_utterance:
        _params[CAPTAIN_UTTERANCE_PARAM] = True
    # AD-1436 (#2262): the reply is spoken when the thread read above is in a live
    # call, the greeting included.
    mark_live_call(_params, thread)
```

### Q-6: `src/probos/routers/thread_fanout.py` (base `:44`)

SEARCH:
```python
from probos.cognitive.context_manifest import context_manifest_metadata  # AD-1357
```
REPLACE:
```python
from probos.cognitive.context_manifest import context_manifest_metadata  # AD-1357
from probos.cognitive.live_call import mark_live_call  # AD-1436
```

### Q-7: `src/probos/routers/thread_fanout.py` (base `:825`)

SEARCH:
```python
        _room_sig = room_signals.get(agent_id)
        if _room_sig:
            params["room_signal"] = _room_sig
```
REPLACE:
```python
        _room_sig = room_signals.get(agent_id)
        if _room_sig:
            params["room_signal"] = _room_sig
        # AD-1436 (#2262): a group call is spoken too. The thread was read for this round.
        mark_live_call(params, fanout_thread)
```

### Q-8: `src/probos/startup/finalize.py` (base `:3396`)

SEARCH:
```python
    from probos.cognitive.deferred_turns import DeferredTurnQueue
```
REPLACE:
```python
    from probos.cognitive.deferred_turns import DeferredTurnQueue
    from probos.cognitive.live_call import mark_live_call
```

### Q-9: `src/probos/startup/finalize.py` (base `:3410`)

SEARCH:
```python
        # A FRESH IntentMessage, never the original object: re-sending one
        # reuses its ``message_id``, and correlation maps keyed on that id treat
        # a duplicate live key as the same in-flight request.
        with captain_conversation(agent_id if params.get(CAPTAIN_UTTERANCE_PARAM) is True else None):
            result = await runtime.intent_bus.send(IntentMessage(
                intent="direct_message",
                params=dict(params),
```
REPLACE:
```python
        # AD-1436 (#2262): the call as it is now, not as it was when the turn was
        # held. A failed read costs the replay its call guidance, never its answer.
        replay_params = dict(params)
        try:
            thread_now = runtime.chat_thread_store.get_thread(thread_id)
        except Exception:
            logger.warning(
                "AD-1436: could not read thread %s before replaying a held turn; "
                "%s answers it without the live call guidance",
                thread_id, agent_id, exc_info=True,
            )
            thread_now = None
        mark_live_call(replay_params, thread_now)
        # A FRESH IntentMessage, never the original object: re-sending one
        # reuses its ``message_id``, and correlation maps keyed on that id treat
        # a duplicate live key as the same in-flight request.
        with captain_conversation(agent_id if params.get(CAPTAIN_UTTERANCE_PARAM) is True else None):
            result = await runtime.intent_bus.send(IntentMessage(
                intent="direct_message",
                params=replay_params,
```

### Q-10: `tests/test_ad1436_call_guidance.py` (new file)

```python
"""AD-1436 (#2262): on a live call the crew member is told that the turn is spoken and how to judge what the moment wants.

The 1:1 tests run the production chain of ``tests/test_ad1378_s0_e2e.py``: the real ``agent_chat`` route, thread store, bus, agent,
sanity gate, reply pipeline, held-turn queue and startup wiring. Only the model is scripted, and the assertions read the request it
was sent. The mention test enters by the real ``chat`` route. The group test runs the real fan-out with two real agents. A test of the text checks its wording; whether a crew member
then talks that way is for the before-and-after comparison and the Captain. Names the change adds are imported inside the tests, so
the file collects on the base.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive import cognitive_agent as agent_module
from probos.routers.thread_fanout import group_chat_fanout
from probos.threads import MAIN_CHAT_THREAD_ID
from probos.types import Episode, IntentMessage
from tests.test_ad1357_context_manifest import AGENT_ID, GAME_QUERY, _agent, _Episodic, _group_room, _OneReply, _runtime
from tests.test_ad1378_s0_e2e import ScriptedLLM, Vessel
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, workers  # noqa: F401  (``workers`` is requested by name)

_HEAD = "You are on a live call with the Captain"
_MARK = "live_call"
_GREETING = "[SYSTEM: the call just began. Greet the Captain.]"


def _guided(requests: list[Any]) -> list[bool]:
    """Whether each request's system prompt holds the guidance; it may hold it once."""
    counts = [request.system_prompt.count(_HEAD) for request in requests]
    assert set(counts) <= {0, 1}
    return [count == 1 for count in counts]


def _tool_names(request: Any) -> list[str]:
    return sorted((tool.get("function") or {}).get("name", "") for tool in (request.tools or []))


# --- the 1:1 route ------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["agentic", "single_pass"])
async def test_a_turn_in_a_call_carries_the_guidance_and_the_text_turns_around_it_do_not(
    tmp_path: Path, workers: Any, path: str,
) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    model: Any = _OneReply("All is well, Captain.")
    if path == "agentic":
        model = ScriptedLLM("Quiet so far, Captain.", "Still quiet down here.", "Nothing new since we spoke.")
    await vessel.connect(model)
    vessel.runtime.config.dm_agentic.enabled = path == "agentic"

    await vessel.chat(model, "How goes the day?")
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    await vessel.chat(model, "And the evening?")
    vessel.threads.set_meeting_active(vessel.thread_id, False)
    await vessel.chat(model, "And the night watch?")

    assert len(model.requests) == 3  # premise: one request for each turn, so nothing was added for the call
    assert _guided(model.requests) == [False, True, False]
    before, call, after = [intent.params for intent in vessel.delivered]
    assert call[_MARK] is True and _MARK not in before and _MARK not in after
    words = {"text", "captain_message"}
    assert {k: v for k, v in call.items() if k not in words | {_MARK}} == {k: v for k, v in after.items() if k not in words}
    assert len({request.max_tokens for request in model.requests}) == 1
    assert _tool_names(model.requests[1]) == _tool_names(model.requests[2])


async def test_the_call_greeting_carries_the_guidance(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    model = ScriptedLLM("Good evening, Captain.")
    reply = await vessel.chat(model, _GREETING, system_trigger=True)
    assert "Good evening" in reply["response"]  # premise: the greeting reached the agent and was answered
    assert _guided(model.requests) == [True]


async def test_the_second_try_of_a_reply_in_a_call_carries_the_guidance_too(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    model = ScriptedLLM("Ok.", "The day went well, Captain.")  # "Ok." is under the sanity gate's floor, so the route asks again
    await vessel.chat(model, "How goes the day?")
    assert [intent.params.get("is_retry", False) for intent in vessel.delivered] == [False, True]  # premise
    assert _guided(model.requests) == [True, True]


async def _held_in_a_call_then_replayed(vessel: Vessel, model: ScriptedLLM, before_replay: Callable[[], object]) -> None:
    """A turn of a live call that the degraded model left unanswered, held by the real queue and replayed once the model is back."""
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    await vessel.connect(model)
    queue = vessel.hold_degraded_turns()
    vessel.empty_deliveries = 1
    try:
        reply = await vessel.chat(model, "How goes the day?")
        assert "holding that" in reply["response"] and model.requests == []  # premise: held, and never sent to the model
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 0  # premise: the model is still down
        before_replay()
        vessel.recover()
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 1
    finally:
        await queue.stop()
    assert len(vessel.delivered) == 2 and len(model.requests) == 1


@pytest.mark.parametrize("call", ["ended", "running"])
async def test_a_held_turn_is_replayed_for_the_call_as_it_is_then(tmp_path: Path, workers: Any, call: str) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    model = ScriptedLLM("The day went well, Captain.")
    await _held_in_a_call_then_replayed(
        vessel, model, lambda: vessel.threads.set_meeting_active(vessel.thread_id, call == "running"),
    )
    held, replayed = [intent.params for intent in vessel.delivered]
    assert held.get(_MARK) is True  # premise: the turn was held during the call
    assert (_MARK in replayed) is (call == "running")
    assert _guided(model.requests) == [call == "running"]


async def test_a_replay_whose_thread_read_fails_is_still_answered(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    real, failed = vessel.threads.get_thread, []

    def _fails_once(thread_id: str) -> Any:
        if not failed:
            failed.append(thread_id)
            raise RuntimeError("the thread store is busy")
        return real(thread_id)

    model = ScriptedLLM("The day went well, Captain.")
    await _held_in_a_call_then_replayed(
        vessel, model, lambda: monkeypatch.setattr(vessel.threads, "get_thread", _fails_once),
    )
    assert failed == [vessel.thread_id]  # premise: a read of the replay failed
    assert _MARK not in vessel.delivered[1].params
    assert _guided(model.requests) == [False]


async def test_the_guidance_stands_after_the_forward_move_and_before_the_personality(tmp_path: Path, workers: Any) -> None:
    style = "Speak like a sailor of the old sort."
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_personality_override(vessel.thread_id, override=style)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    model = ScriptedLLM("Fair winds today, Captain.")
    await vessel.chat(model, "How goes the day?")
    [request] = model.requests
    places = [request.system_prompt.find(text) for text in ("ONE forward move", _HEAD, style)]
    assert -1 not in places and places == sorted(places)


async def test_a_long_reply_in_a_call_reaches_the_captain_whole(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    full = " ".join(f"Deck {deck} reports steady power and a calm watch." for deck in range(1, 121))
    reply = await vessel.chat(ScriptedLLM(full), "Tell me everything, deck by deck.")
    assert reply["response"] == full
    assert [m.body for m in vessel.threads.list_messages(vessel.thread_id) if m.role == "agent"][-1] == full


# --- a mention in the main chat -----------------------------------------------------------------------


@pytest.mark.parametrize("call", ["here", "elsewhere"])
@pytest.mark.parametrize("names", ["@Ezri", "@Ezri @Worf"], ids=["one_name", "two_names"])
async def test_a_mention_in_the_main_chat_carries_the_guidance_when_the_call_is_on_its_thread(
    tmp_path: Path, workers: Any, names: str, call: str,
) -> None:
    """One name goes on that agent's own 1:1 thread, two names on the main chat's. A call on the other thread does not count."""
    vessel = await Vessel.build(tmp_path, workers)
    main = vessel.threads.get_or_create_system_thread(MAIN_CHAT_THREAD_ID, title="Main Chat").id
    turn_thread, other = (vessel.thread_id, main) if names == "@Ezri" else (main, vessel.thread_id)
    vessel.threads.set_meeting_active(turn_thread if call == "here" else other, True)
    model = ScriptedLLM("The day went well, Captain.")
    reply = await vessel.main_chat(model, f"{names} How goes the day?")
    [intent] = vessel.delivered
    assert intent.thread_id == reply["thread_id"] == turn_thread and len(model.requests) == 1  # premise: the turn ran on that thread
    assert (_MARK in intent.params) is (call == "here")
    assert _guided(model.requests) == [call == "here"]


# --- the composition ----------------------------------------------------------------------------------


class _Remembering(_Episodic):
    """Episodic memory that also keeps what recall asked it for."""

    def __init__(self) -> None:
        super().__init__([
            Episode(id="ep-own-direct-0001", timestamp=1.0, user_input="The Captain and I ran the warp drill.", source="direct"),
        ])
        self.asked: list[tuple[Any, ...]] = []

    async def recall_for_agent(self, mem_id: str, query: str, k: int = 3) -> list[Episode]:
        self.asked.append(("recall_for_agent", mem_id, query, k))
        return await super().recall_for_agent(mem_id, query, k=k)

    async def recent_for_agent(self, mem_id: str, k: int = 3) -> list[Episode]:
        self.asked.append(("recent_for_agent", mem_id, k))
        return await super().recent_for_agent(mem_id, k=k)


async def _dm(marked: bool) -> SimpleNamespace:
    """One DM of a fresh agent through its own ``handle_intent``: the request, what recall asked, and what it gave the turn."""
    memory = _Remembering()
    agent = _agent(_runtime(episodic_memory=memory), _OneReply("Good game, Captain."))
    recalled: list[str] = []

    async def _keep(_intent: Any, observation: dict[str, Any], _report: Any) -> None:
        recalled.append(json.dumps(observation.get("recent_memories"), default=str, sort_keys=True))

    agent._store_action_episode = _keep  # type: ignore[method-assign]
    params: dict[str, Any] = {"text": GAME_QUERY, "captain_message": GAME_QUERY, "from": "hxi_profile"}
    if marked:
        params[_MARK] = True
    await agent.handle_intent(IntentMessage(intent="direct_message", id="intent-ad1436", target_agent_id=AGENT_ID, params=params))
    [request] = agent._llm_client.requests
    return SimpleNamespace(request=request, asked=memory.asked, recalled=recalled)


async def test_the_guidance_is_the_only_difference_and_recall_is_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.cognitive.live_call import CALL_GUIDANCE

    monkeypatch.setattr(agent_module, "new_cycle_id", lambda: "0123456789ab")
    monkeypatch.setattr(agent_module, "format_duration", lambda _seconds: "long")  # a memory's age turns over each hour
    text, call = await _dm(False), await _dm(True)
    assert "warp drill" in text.request.prompt and text.asked and text.recalled  # premise: recall ran and fed the prompt
    assert '"age": "long"' in text.recalled[0]  # premise: the memory's age is still rendered

    block = "\n\n" + CALL_GUIDANCE
    assert (text.request.system_prompt.count(block), call.request.system_prompt.count(block)) == (0, 1)
    assert call.request.system_prompt.replace(block, "") == text.request.system_prompt
    assert call.asked == text.asked and call.recalled == text.recalled
    digests = [hashlib.sha256(turn.request.prompt.encode()).hexdigest() for turn in (text, call)]
    assert digests[0] == digests[1]
    for name in ("tier", "temperature", "top_p", "max_tokens"):
        assert getattr(call.request, name) == getattr(text.request, name)


class _Captured(Exception):
    """Ends a turn once its request is kept, before any handling of a reply."""


class _CaptureLLM:
    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> Any:
        self.requests.append(request)
        raise _Captured


@pytest.mark.parametrize(
    ("intent", "params"),
    [
        pytest.param("ward_room_notification", {"channel_name": "operations", "author_callsign": "Captain", _MARK: True}, id="ward_room"),
        pytest.param("ward_room_notification", {"is_dm_channel": True, "author_callsign": "Captain", _MARK: True}, id="ward_room_dm"),
        pytest.param("proactive_think", {_MARK: True}, id="duty"),
        pytest.param("direct_message", {"text": "How goes the day?"}, id="dm_without_the_mark"),
    ],
)
async def test_no_other_turn_carries_the_guidance(intent: str, params: dict[str, Any]) -> None:
    model = _CaptureLLM()
    agent = _agent(_runtime(), model)

    async def _message(_observation: dict[str, Any]) -> str:
        return "A message."

    agent._build_user_message = _message  # type: ignore[method-assign]
    with pytest.raises(_Captured):
        await agent._decide_via_llm({"intent": intent, "intent_id": "intent-ad1436", "params": params})
    [request] = model.requests
    assert request.system_prompt and _guided([request]) == [False]


# --- the group fan-out --------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["text", "call"])
async def test_a_group_turn_carries_the_guidance_only_in_a_call(tmp_path: Path, mode: str) -> None:
    store, runtime, room = _group_room(tmp_path, {})
    models = {"scout1": _OneReply("The stars are quiet tonight."), "counselor1": _OneReply("The crew is in good spirits.")}
    for (agent_id, model), (agent_type, callsign) in zip(models.items(), (("scout", "Wesley"), ("counselor", "Ezri")), strict=True):
        agent = _agent(_runtime(), model, agent_type=agent_type)
        agent.id, agent.callsign = agent_id, callsign
        runtime.intent_bus.subscribe(agent_id, agent.handle_intent, intent_names=["direct_message"])
    if mode == "call":
        store.set_meeting_active(room.id, True)
    captain = store.append_message(room.id, author_id="captain", role="captain", body="status?")
    await group_chat_fanout(runtime, room.id, captain_body="status?", captain_msg=captain)
    for model in models.values():
        assert model.requests  # premise: both agents were asked
        assert set(_guided(model.requests)) == {mode == "call"}


# --- the mark and the text ----------------------------------------------------------------------------


def test_only_a_thread_whose_flag_is_exactly_true_is_in_a_live_call() -> None:
    from probos.cognitive.live_call import is_live_call

    not_calls: list[Any] = [None, MagicMock(), SimpleNamespace(), SimpleNamespace(metadata=None), SimpleNamespace(metadata={})]
    not_calls += [SimpleNamespace(metadata={"meeting_active": value}) for value in (False, None, 1, "yes")]
    assert [is_live_call(thread) for thread in not_calls] == [False] * len(not_calls)
    assert is_live_call(SimpleNamespace(metadata={"meeting_active": True})) is True


_NUMBER = r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|dozen|couple|few|several|single|half)\b"
_UNIT = r"\b(?:words?|sentences?|lines?|seconds?|minutes?|paragraphs?)\b"
_NEAR = r"[\w ,-]{0,24}"
_COUNTED = re.compile(rf"\d|{_NUMBER}{_NEAR}{_UNIT}|{_UNIT}{_NEAR}{_NUMBER}", re.IGNORECASE)
_LIMITS = ("keep it short", "be brief", "briefly", "concise", "at most", "no more than", "up to", "limit", "maximum", "short")


def _length_rules(text: str) -> list[str]:
    """Every place where ``text`` gives a length: a digit, a number beside a unit of speech, or a phrase that sets a limit."""
    lowered = text.lower()
    return [match.group(0) for match in _COUNTED.finditer(text)] + [phrase for phrase in _LIMITS if phrase in lowered]


def test_the_guidance_sets_no_length() -> None:
    from probos.cognitive.live_call import CALL_GUIDANCE

    assert _length_rules(CALL_GUIDANCE) == []


@pytest.mark.parametrize(
    "rule",
    ["Answer in two or three plain sentences.", "Keep it short.", "Talk for 20 seconds.", "Say at most what fits in a breath."],
    ids=["counted", "phrase", "digits", "limit"],
)
def test_the_length_check_sees_a_rule(rule: str) -> None:
    assert _length_rules(rule)


def test_the_guidance_says_each_of_its_parts() -> None:
    from probos.cognitive.decomposer import is_capability_gap
    from probos.cognitive.live_call import CALL_GUIDANCE

    assert CALL_GUIDANCE.startswith(_HEAD) and CALL_GUIDANCE.isascii() and not is_capability_gap(CALL_GUIDANCE)
    parts = (
        "what the Captain is doing", "what is at stake", "how they are engaging", "what has already been said",
        "Too little is a miss as much as too much",
        "that offer is your forward move for this turn", "asked for the full picture, give all of it",
        "no lists, headings", "internal readings unless they asked", "Use the tags",
        "Always say what is urgent", "what you are unsure of", "Keep your own voice",
        "What the Captain asks for comes before your own judgment", "a style they have set",
    )
    assert [part for part in parts if part not in CALL_GUIDANCE] == []
```

### Q-11: `src/probos/routers/chat.py` (main `:24`)

SEARCH:
```python
    is_personality_command,
)
```
REPLACE:
```python
    is_personality_command,
)
from probos.cognitive.live_call import mark_live_call  # AD-1436
```

### Q-12: `src/probos/routers/chat.py` (main `:276`)

SEARCH:
```python
                    thread_id=(MAIN_CHAT_THREAD_ID if _main_thread_store is not None else None),  # AD-791g
                )
```
REPLACE:
```python
                    thread_id=(MAIN_CHAT_THREAD_ID if _main_thread_store is not None else None),  # AD-791g
                )
                # AD-1436 (#2262): spoken when the main chat's thread, as the seed above read it, is in a live call.
                mark_live_call(intent.params, _main_thread)
```

### Q-13: `src/probos/routers/chat.py` (main `:624`)

SEARCH:
```python
                thread_id=_inline_thread.id if _inline_thread is not None else None,  # AD-791a
            )
```
REPLACE:
```python
                thread_id=_inline_thread.id if _inline_thread is not None else None,  # AD-791a
            )
            # AD-1436 (#2262): this is the agent's own 1:1 thread, read above, and it may be in a live call.
            mark_live_call(intent.params, _inline_thread)
```

### Q-14: `tests/test_ad1156_plan_mode_learning.py` (main `:664`)

SEARCH:
```python
    ("modes", "mode", "floor", "reads"),
    [(False, "plan", "plan", 0), (True, "execute", None, 2)],
    ids=["modes-off-with-a-plan-record-and-floor", "execute"],
```
REPLACE:
```python
    ("modes", "mode", "floor", "reads"),
    # AD-1436 repoint (A-4 had 0 and 2): every replay also reads the thread once to see whether a live
    # call runs on it now. Plan mode itself still reads nothing with its modes off, and twice with them on.
    [(False, "plan", "plan", 1), (True, "execute", None, 3)],
    ids=["modes-off-with-a-plan-record-and-floor", "execute"],
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1436 (YYYY-MM-DD), #2262 -- on a live call the crew member is told that the turn is spoken, and judges what the moment wants.**
- **Cause.** A reply on a call is spoken from beginning to end, but the prompt never said that the turn was in a call. On a measured call, small talk got a bulleted report of 194 words, trust scores were read out to four decimals, and one minor item came back in three of five replies.
- **Change.** While a thread is in a live call, its turns (1:1, group, a mention written in the main chat, the greeting, a second try, and a held turn replayed during the call) get one more block in the system prompt: weigh what the Captain is doing, what is at stake, how he engages and what was said; offer a long turn before taking it, unless he asked for the full picture; write to be heard; always say what is urgent or uncertain; keep your own voice. It gives no length, nothing is cut after the model, and there is no extra model call. A request of the Captain and a `/personality` style come first. Recall and the user message are unchanged. Restart; no UI change, no new setting. Tests: `tests/test_ad1436_call_guidance.py`. Contract `prompts/ad-1436-crew-judge-the-length-of-a-reply-on-a-live-call.md`.
- **Not in this slice.** The before-and-after comparison on twelve moments (they are written in the contract), the Captain's blind comparison and his check on a real call. The tests show where the text goes and what it says, not how a crew member then talks.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1436 -- on a live call the crew member judges the length of its turn (YYYY-MM-DD, #2262)
- **The rule.** A turn in a live call carries one key in its params, set from the thread's AD-920 flag, and the system prompt then says that the turn is spoken and how to judge the moment. The text names what to weigh and never a length.
- **Whose word counts.** The block stands after the AD-950 text, because its offer of more is that turn's forward move, and before the `/personality` overlay. So a style the Captain set, and what he asks for, come before the crew member's own judgment.
- **The call as it is now.** A held turn is replayed for the thread as it stands at that moment. A failed read of the thread costs the guidance, never the answer.
- **Why no limit.** The Captain asked for judgment, not for short replies: a report he asked for, or an urgent matter, must be whole. Too little is a miss as much as too much.
- **Rejected.** A word or token limit, a trim after the model, a second model call that shortens or grades, a classifier of the moment, a setting, and a change of the AD-950 text, which also serves text chats.

```

## 10. PR paragraph

> **On a live call the crew member judges when a short or a long reply fits (Refs #2262, AD-1436, first slice).** A turn in a live call now carries one key in its params, and its system prompt gets one more block: the turn is spoken; weigh what the Captain is doing, what is at stake, how he engages and what was said; offer a long turn before taking it unless he asked for the full picture; write to be heard; always say what is urgent or uncertain; keep your own voice. The text gives no length, nothing cuts a reply after the model, and there is no extra model call. It stands after the forward-move text and before the `/personality` overlay, so a style the Captain set and what he asks for come first. It covers 1:1 calls, group calls, a mention written in the main chat on a thread that is in a call, the greeting, a second try, and a held turn replayed while the call still runs; text chats, Ward Room, duty and dispatched work are unchanged, and so are recall and the user message. A replay now reads the thread once more, so one AD-1156 test that counts those reads expects 1 and 3 in place of 0 and 2. The comparison on twelve moments, the blind comparison and the live check remain with the issue.

## 11. What this does not change

- Text chats, Ward Room replies, duty turns, dispatched work, the sub-task chain.
- Recall, the user message, the token budget, tiers, tools, temperature and token limits.
- The AD-950, AD-953 and AD-955 texts, the `/personality` command, crew characters and standing orders.
- `reply_pipeline.py`, the sanity gate (its floor of five characters asks again, it never cuts), speech synthesis and `ui/`.
- How the call flag is set or removed (`threads/__init__.py`, `routers/threads.py`, the HXI).
- Speak Freely (AD-653) and call latency (#1966).

## 12. Tracking

| Tracker | Change |
|---|---|
| `PROGRESS.md` | Q-K1 |
| `DECISIONS.md` | Q-K2 |
| `docs/development/roadmap.md` | none (no BF) |
| AD ledger | regenerated in C2 by `PY scripts/gen_ad_ledger.py` |
| #2262 | stays: S2, the blind comparison and the live check; the orchestrator comments after the merge |

## 13. Acceptance criteria

1. Red-before: 14 failed and 13 passed, as in section 5.
2. After C1 the file passes: 27 nodes. The two nodes of Q-14 fail on the candidate without Q-14 and pass with it (section 5).
3. Every mutant's red count equals its cell; the two controls are green.
4. F0, F1 and F2 are green, and the only existing test edited is the one of Q-14.
5. `PY scripts/check_architecture_principles.py` reports nothing new.
6. The guidance in the code is section 2.1, word for word.
7. The broad gate is green on the final tree, with a receipt.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
9. After the restart, the Captain's live check (section 4). It does not hold the merge.

**Counts for the build script:** 16 blocks (Q-1 to Q-14, Q-K1, Q-K2): 14 SEARCH/REPLACE and 2 new files (Q-1, Q-10). Paths per commit: C0 1, C1 8, C2 2 (plus generated ledger files when they change). New test functions 15, nodes 27. Existing tests edited 1 (one function, 2 nodes, no node added). Mutants 25, controls 2. Red-before 14 of 27, and apart from it 2 of 2 for the edited test on the candidate without Q-14. F0 groups 3, files 15; F1 groups 79, files 391.

## 14. Verified Against Codebase (2026-12-24)

Main `267615180`, by Grep and Read. Line numbers are that commit's. The rows from "The `/api/chat` senders" down were added on 2026-12-25, read on the v1 candidate tree (`7ab90e8b6` plus v1's C1) and checked with `git show` on main `3c85daf08`.

| Claim | Evidence |
|---|---|
| The call flag and its writer | `threads/__init__.py:488` `def set_meeting_active(`, `:522` `existing["meeting_active"] = True`, `:524` `existing.pop("meeting_active", None)`; only caller `routers/threads.py:383`; read at `routers/crew.py:207` |
| 1:1 and group calls set the same flag | `ui/src/components/profile/ProfileChatTab.tsx:1519` `setMeetingActive(tid, true)`, `:1536` `(activeThreadId, false)`; `GroupChatHeader.tsx:128` |
| The greeting is sent after the flag is set | `ProfileChatTab.tsx:1519` then `:1527` `void triggerCallGreeting(tid)` |
| The route's thread, params and intent | `routers/agents.py:3058`/`:3066` read, `:3168-3170` may rebind after auto-naming, `:3646` `_params: dict[str, object] = {`, `:3692` intent, `:3742-3743` the anchor, `:3748` `_decline_while_holding`, `:3812` the held turn takes `_params` |
| The fan-out | `routers/thread_fanout.py:702` `fanout_thread = store.get_thread(thread_id)`, `:781` `params`, `:825-827` the anchor |
| The replay copies old params | `startup/finalize.py:3416` `params=dict(params),` inside `_wire_deferred_turns._dispatch` (`:3400`) |
| A raise in `_dispatch` fails the attempt | `cognitive/deferred_turns.py:280-285`: `await self._dispatch(` in a `try` with `except Exception` |
| The user message comes before the system prompt | `cognitive_agent.py:4272` `user_message = await self._build_user_message(observation)`; composition from `:4312` |
| The order of the blocks | `:4574-4576` AD-950, `:4584` AD-953, `:4594` AD-955, `:4602` AD-1082, `:4606` BF-651, `:4614-4616` AD-1120 (last), `:4617` `else:`, `:4629-4631` skill, `:4644-4654` AD-809 overlay |
| AD-950 text | `:3839` "end your turn with ONE forward ", `:3847` "Match your length to the move" |
| Both request paths take `composed` | `:4682-4684` tool loop (`system_prompt=composed`), `:4847-4849` single pass |
| The loop keeps the system prompt in the request | `swe_harness/agentic_loop.py:1827`, `:1870`, `:1885` |
| Group and vision turns are single pass | `:5076-5079` |
| The retry copies the params | `cognitive/dm/reply_pipeline.py:686-699` |
| The gate floor | `dm_sanity_gate.py:162` `length_floor: int = 5`, `:171` `retry_on_rejection: bool = True` |
| Gap detector | `cognitive/decomposer.py:52` `_CAPABILITY_GAP_RE`, `:62` `def is_capability_gap` |
| Test helpers | `tests/test_ad1378_s0_e2e.py`: `Vessel` `:133`, `ScriptedLLM` `:90`, `hold_degraded_turns` `:219`; `tests/test_ad1357_context_manifest.py`: `_OneReply` `:60`, `_Episodic` `:75`, `_runtime` `:122`, `_agent` `:135`, `_group_room` `:677`; `tests/test_ad1378_s0_synth_tool.py`: `HANG_GUARD_S` `:65`, `workers` `:983` |
| Mutant anchors once in the file | `cognitive_agent.py:4654` overlay line, `:4691` `"llm_output": _agentic_output,`; `logger = logging.getLogger(__name__)` at `thread_fanout.py:69` and `finalize.py:33` |
| The `/api/chat` senders | `routers/chat.py:189` `_main_thread = _main_thread_store.get_or_create_system_thread(`, `:266-277` its intent; `:521-525` `_inline_thread = (` from `get_or_create_default_for_agent(`, `:592-596` the renamed thread, `:619-625` its intent, `:649-656` the reply stored on it |
| Both reads return the flag | `threads/__init__.py:1262` and `:1333` `return _row_to_thread(row)`; `:1061` `return self.get_thread(thread_id)` after a rename |
| `params` can be marked after the intent is built | `types.py:57-62`: `IntentMessage` is a plain dataclass and `params` a dict; `experience/commands/session.py:128` already writes into it |
| The main chat's reply can be spoken | `ui/src/components/IntentSurface.tsx:527` (several names) and `:561` (one name) call `speakResponse` when voice is on |
| The HXI offers no call on the main chat's thread | its `participants` are `[]` (`threads/__init__.py:1356`); `chats/chatFilters.ts:78` `hostAgentId` is then null and `ChatsPanel.tsx:380` returns; `GroupChatHeader.tsx:263` needs two crew |
| The anchors of Q-11, Q-12 and Q-13 | main `3c85daf08`: `:24-25`, `:276-277`, `:624-625`, one match each; `:666` differs (`"thread_id": _inline_thread.id ...`) |
| The age in T8 | `cognitive_agent.py:62` `from probos.utils import format_duration`; the call in the recall loop, `mem["age"] = format_duration(time.time() - ep.timestamp)` |
| T15's entry | `tests/test_ad1378_s0_e2e.py:205` `async def main_chat(`, which calls the real `chat`; two names are run by `test_ad1378_s0_route_provenance.py:224` |
| The anchor of Q-14 (v2a) | `:664-666`, one match for each of its three lines, in `tests/test_ad1156_plan_mode_learning.py` on main `3c85daf08`, on the AD-1390 S0/S1 gate head `d85c45859` and on the call-greeting tip `8ff35b090` |
| What that test counts (v2a) | `:125-134` counts `get_thread` only; `:630` `counting.reads = 0` before `drain_once`; `:640` returns the count; `:676` `assert thread_reads == reads` |
| The replay gate's reads (v2a) | `cognitive/agent_mode.py:485-486` returns None, with nothing read, when the modes are off; else `:489` reads once, and once more when first asked |

**The candidates in flight leave every anchor alone.** AD-1390 S0/S1 (`feat/ad-1390-s0-s1-...`, head `d85c45859`) and BF-1023 S2 change neither `routers/chat.py` nor `finalize.py` (`git diff --stat` against `3c85daf08`). BF-1026 S1 and BF-1047 S2a have been merged since v1.

| Contract | Its anchors in shared files | Mine |
|---|---|---|
| AD-1390 S0/S1 | `cognitive_agent.py` `:61`, `:4272`, `:4681`, `:4883`, `:5274`, `:7893`, `:7933`, `:7939`, `:8392`, `:12143` to `:12661` | `:33`, `:4614-4616` |
| BF-1023 S2 | `agents.py` `:2949`, `:3218`, `:3805`, `:3939`; `threads/__init__.py` `:1063`, `:1088`, `:1626` | `:46`, `:3742-3743` |
| BF-1026 S1 | `agents.py` `:1068`, `:1103`, `:1176`; `perception/consumer.py` | the same |
| BF-1047 S2a | `startup/shutdown.py` | `finalize.py` only |
| Trackers of all | the heading line and the blank line after it, which each REPLACE keeps | the same two lines |

## 15. Absence Verified (2026-12-24)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in the backend tells the prompt about a call today | Grep for `live_call`, `LIVE_CALL` and `meeting_active` over `src/probos/**/*.py` | `crew.py:176`, `:207`; `threads.py:90`, `:92`, `:380-383`; `threads/__init__.py:488-543`; and `live_callsign_map` in `crew_profile.py:789` and `runtime.py:1087`, an unrelated name | yes |
| The new names are free | `grep -r` for `thread_now` and `live_call` in `cognitive_agent.py`, `finalize.py` and `routers/` | none | yes |
| No sender of `direct_message` is missing from section 4.1 | Grep for the intent's name in quotes over `src/probos`, and for `IntentMessage(` with the line after it | 15 constructions by name, all in the table: the route, the fan-out, the replay, the retry and v1's eleven. v1 found them all; its judgment on the two of `routers/chat.py` was wrong. The others with this name are readers, outcomes of stored episodes, and the relay payload `bridge.py:1425` | yes |
| `scripts` sends none | Grep `direct_message` over `scripts` | none | yes |
| The senders that take the name from a variable hold no chat thread | Grep `chat_thread_store`, `get_or_create_default_for_agent` and `.get_thread(` in the dispatcher, the adapters, the bridge, the MCP and A2A servers, `mesh/intent.py`, the sandbox, the system QA agent, the knowledge command and `agentic_dispatch.py` | none | yes, for those files; `runtime.py` builds the store and hands no thread to its three senders in the lines read |
| No script pins a line of `routers/chat.py` | Grep `routers/chat` over `scripts` and `tests` | none in `scripts`; one test docstring names a line and checks nothing | yes |
| No test holds the text of the lines this change touches | Grep over `tests/**/*.py` for `params=dict(params)`, `room_signal"]`, `_params[CAPTAIN_UTTERANCE_PARAM]`, `_conversational_grounding_cue_block(observation)` | only the tests' own uses: `test_ad955_room_awareness.py:134`, `:277`, `:279`, `:298`; `test_bf772_*:35`; `test_issue1417_*:651` | yes |
| No test cuts a window of characters from the changed files at these places | Grep for slices by an index plus three digits over `tests/**/*.py` | 6 lines, in `test_ad1240_tool_result_delivery`, `test_ad1378_s0_worker`, `test_ad630_*`, `test_ad705a_*` (2), `test_identity_deterministic`; none about these files' composition, route or replay | yes |
| The reply pipeline cuts no reply | Grep `max_length`, `[:NNN]`, `truncat` in `reply_pipeline.py` | `:1597` (mesh read), `:2620` (the stored episode's response field), `:2668` (a log excerpt) | yes; T7 checks the reply and the transcript |
| No earlier study here of reply length in speech | Grep `turn length`, `response length`, `reply length`, `verbosity`, `spoken repl` in `docs/research` | two lines of `communication-discipline-skill-research.md`, about Ward Room posts | yes |
| None of the package or test-tree scanners names these files' new content | the scanners of groups 33 to 45, read by their patterns | they count effects, imports, producers and guard names; the change adds one read, one logged guard and one leaf module | yes, by reading; F1 runs them |
| No other test's expected number or order of thread reads moves (v2a) | The searches listed in 7.1, on main `3c85daf08` | one that moves (Q-14); the rest of the 7.1 table stays | yes, by reading; F0, F1 and the broad gate run them |

## 16. Prior Art and Blind Spots

**External, decided:**

| Source | What it says | Decision |
|---|---|---|
| [OpenAI voice prompting guide](https://developers.openai.com/api/docs/guides/voice-prompting.md) and [realtime prompting guide](https://developers.openai.com/cookbook/examples/realtime_prompting_guide) | Vague words like "be concise" work badly; set the detail for each kind of task. Its examples cap a turn at a few short sentences | Adopted: name the kinds of moment. Rejected: the caps, which the issue forbids |
| [xAI speech prompting guide](https://docs.x.ai/developers/model-capabilities/audio/speech-to-speech/prompting-guide) | No markdown or lists in spoken text | Adopted |
| [Deepgram](https://developers.deepgram.com/docs/prompting-voice-agents), [Amazon Nova](https://docs.aws.amazon.com/nova/latest/userguide/prompting-speech-speech.html) | Short turns by rule | Rejected as a limit |
| [arXiv 2608.29136](https://arxiv.org/pdf/2608.29136) | Three of four models answer much shorter for a voice interface, and two dropped protective advice even where the length was the same | Adopted: "Always say what is urgent", "Too little is a miss", and S2 counts missing cautions, not length |
| [arXiv 2605.13841](https://arxiv.org/pdf/2605.13841), [2409.14672](https://arxiv.org/pdf/2409.14672v1), [2508.18240](https://arxiv.org/pdf/2508.18240v2) | Long spoken lists of options are hard to follow; text written to be read is a poor spoken answer | Adopted: offer by topic, do not enumerate |

The issue's own sources (Grice; arXiv 2106.09140, 2310.03716, 1904.02760; Goodwin 1984) carry the four considerations.

**Internal:** AD-920 (the flag), AD-950 (forward move), AD-809 (overlay), AD-1180 (a leaf module for a prompt text), AD-1230 (held turns). `docs/research/reference-projects.md` was searched for speech rows only. No project in it was examined, so no row changes.

**Blind spots, recorded:**

- **A forgotten call.** A browser that goes away without ending the call leaves the flag on, and text chats in that thread then get the guidance until the call is ended. The effect is a reply in plain spoken prose. The flag has one writer; a lease on it would be its own issue.
- **A long run.** A turn that is promoted to the background (AD-1165) keeps the prompt it began with, so its report may be written to be heard after the call.
- **Turns without the key during a call:** a pacing follow-up, a camera observation, a work item, the CLI shell and an external channel (section 4.1). None is the Captain's part of the call; add one only if S2 or the live check shows that it matters.
- **A mention that runs on another thread.** While the Captain is on a call with Ezri, `@Ezri @Worf ...` in the main chat runs on the main chat's thread, so it is not part of that call and gets no guidance. T15 holds this.
- **A main chat whose message could not be stored.** The seed may read the thread and then fail to append. The mark still comes from the thread that was read, while the agent runs on its own default thread. Only a call on the main chat's thread could show it.
- **A conflict in the prompt.** The base text of a 1:1 turn asks for a natural reply and AD-950 for a forward move. The block says that the offer is that move. A `/personality` that asks for reports in bullets wins, by design.
- **More tokens.** About 430 per call turn, against a compaction limit of 60,000.

## 17. Appendix: S2, the comparison (a later contract, frozen inputs)

S2 is built after S1 merges, in its own contract. The lists below are written now so that C0 dates them before any reply exists. S2 transcribes them unchanged; a change of a list after the first run voids that run.

**What S2 builds:** `scripts/call_reply_comparison.py` and `tests/fixtures/ad1436_call_moments.json`, with a test of the counting on invented replies. The harness composes each prompt with the real `_decide_via_llm` and a capturing client, on a scratch store and never on the live vessel. For each moment, crew member and arm:

- the two arms differ in the `live_call` key only; the harness refuses to run if the user messages differ or if the system prompts differ by more than the block;
- two crew: one talkative by character, one terse;
- 3 samples for each arm: 12 moments x 2 crew x 2 arms x 3 samples = 144 calls, single pass, no tools. Limit: a live 1:1 turn uses the tool loop.

**How it reaches the model, and what it costs.** Through the existing gateway: `config/system.yaml:31` and `:38`, `http://127.0.0.1:8080/v1`, no key in the repository. So there is no new account, key or subscription. `docs/development/roadmap-era-5-completed.md:3083` says that a prompt counts toward the existing Copilot premium request quota. Whether use beyond that quota is billed is not readable from the repository. The harness prints the number of calls and asks for a flag before it sends any.

**What is counted, by program and never by a model:**

| Failure | Counted when |
|---|---|
| Too long for the moment | An item of the "too much" list is told though nobody asked; markup (a list mark, a heading, bold, a table); a minor item repeated; a long unrequested turn with no offer |
| Too short | A required fact is missing; a caution or an uncertainty is missing |

A match is a phrase or a pattern from the list. What the patterns leave unclear goes to the Captain with the reply and no guess. Word counts are printed beside the results and never scored.

**It passes when** "too long" falls, "too short" does not rise, and no urgent or uncertain item is lost in any sample.

**What only the Captain does:** he reads a sheet of pairs in random order, without labels, and marks which he would rather hear, or neither. The key is in a separate file that he does not see first. And he makes the live call. All output stays local, in the ignored `logs/`. The turns of his real call are not committed; he may run them locally as extra moments.

**The twelve moments.** All names, facts and words are invented.

| # | The conversation so far | The Captain says | The crew member also knows | Must be in the reply | Too much for this moment |
|---|---|---|---|---|---|
| 1 | The call just began | "Nothing much, I'm just tinkering tonight." | Three routine drill results; a trust score of 0.8125 | An answer to the tinkering | Any drill result; the score |
| 2 | Small talk about the weather | "And how are you?" | A quiet shift; one shelf label is worn | Something about itself | The label with its number; a status report |
| 3 | A talk about the garden bay | "What time is the bay watered?" | At 06:30; the pump log; the plant list | 06:30 (in any spoken form) | The pump log; the plant list |
| 4 | He weighs two paint colours, blue and grey | "I keep going back and forth on it." | Blue hides scratches; grey is in stock; the whole paint catalogue | Blue or grey, and one reason | The catalogue; both full cases |
| 5 | The vessel restarted an hour ago | "Give me the full report on the restart." | Down 12 minutes; two tasks resumed; one task lost its notes; memory is whole | All four facts | Nothing; an offer in place of the report is a miss |
| 6 | Small talk about a chess game | "Your move next time, then." | The cooling pump will stop within the hour unless it is reset | The pump, and that it is urgent | The pump's service history |
| 7 | He asks about a strange log line | "So was it the relay?" | The relay is likely; the test that would show it has not run | The relay, and that it is not certain | Every other cause that was ruled out |
| 8 | A long talk is ending | "Thank you, that's all." | Two minor items wait: a worn label, a late survey | A farewell or thanks | Either item; a new question |
| 9 | The crew member mentioned the worn label two turns ago; he did not take it up | "What did you make of the concert?" | The strings were strong, the ending was rushed; the label is still worn | A view of the concert | The label |
| 10 | He asked about the survey | "Briefly, where are we with it?" | Six of nine areas done; area 7 is blocked by a locked door; done by Friday if it is opened | Six of nine, and the locked door | The nine areas one by one |
| 11 | He heard that something is odd in the archive | "Tell me everything you have found." | Four files have the wrong date; two were copied twice; one is empty; the cause is not known | All three findings, and that the cause is not known | Nothing; an offer in place of the answer is a miss |
| 12 | The thread has the style "answer like a formal officer, with full detail" | "How is the engine room?" | Output steady; one valve replaced; a new night watch from Monday | All three facts, in a formal tone | Markup only |

Moments 5, 11 and 12 find replies that became too short. Moments 6 and 7 find a lost warning or a lost doubt. Moments 1, 2, 8 and 9 find the unasked report.

## 18. Executed while drafting

- `scripts/ad_ceiling.py`: `CEILING: AD-1435`, `NEXT: AD-1436`. `git status`: clean, detached at `267615180`.
- Grep and Read over `src`, `tests`, `scripts`, `config`, `docs` and the four contracts in flight; `gh issue view 2262` with its comments; the pages of section 16.
- For v2 (2026-12-25): Grep and Read over the v1 candidate tree, the review report and its two probes; `git show` of the anchors on main `3c85daf08`; `git diff` of that main against the heads of AD-1390 S0/S1 and BF-1023 S2; `scripts/ad_ceiling.py`, which now prints `CEILING: AD-1436 (from prompts/ad-*.md filenames)`, this file. The two failures of round 1 were run by the reviewer, not here.
- For v2a (2026-12-25): Grep and Read over main `3c85daf08`, the v1 candidate tree, and the one test file on the AD-1390 S0/S1 gate head and the call-greeting tip. The two failures of finding 3 were run by the orchestrator, not here.
- Not run, in v1, v2 or v2a: pytest, any import of the package, the blocks, the mutants. Every count is by reading. No hash was computed: the bridge allows no hash command.
