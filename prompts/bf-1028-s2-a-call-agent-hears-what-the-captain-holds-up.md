# BF-1028 slice 2 (#1963): a call agent hears what the Captain holds up

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 (v2 after review round 1; v3 after review round 2; v4 after review round 3 and the round-three brake decision; v5 after review round 4 and the second brake decision; v6, the redesign of the call boundary, after review round 5 and the round-five brake decision; v7 after review round 6 and the round-six brake decision)
**Status:** v7, ready to build. Nothing was executed: every count here comes from reading. **Owning issue:** #1963 (BF-1028), which stays with the backlog after this slice for the vision-health alert. The authored part of each commit body ends with `Refs #1963.`; only the repository's standing attribution trailer follows it.
**Dependencies:** slice 1 (#2252), the call marker of #2262 and #2268, all in the base.
**Base:** main `d679306bda64e5ef38d645ae3523419f8e047a9d` (it holds #2272), read at `G:\tmp\read-main-d679`. Against v6's main `e79f9eee6382c8d02090921bbd4bcb20767c6300` none of the five product files changed, so every SEARCH matches once on both. The candidate is built from these blocks on the new main, not patched from v6's candidate. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** BF-1028, existing. This is slice 2 of #1963: part 2 of the issue, inside the limits of the Captain's comment of 2026-11-29. No new BF, AD or issue.
**Decision:** one follow-through decision in the DM route, passed to the agent; plus a scene that stands beside the attention budget in a call.
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** product `cognitive/salience.py`, `cognitive/live_call.py`, `threads/__init__.py`, `routers/agents.py`, `cognitive/cognitive_agent.py`; one new test file. No existing test changes. Estimated tests: 67 nodes. All counts stand once, at the end of section 13.
**Text:** all new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**What v7 changes against v6 (review round 6, one finding, N13). The round-six brake decided: `Design: holds:` N13 is the same in v5 (dates) and v6 (rows), and one more condition on the same row order answers it; continue, for N13 only.**
- **Why.** v6 read his messages up to the thread's newest. A message that waits for its attachment to be read is answered after later ones, so it counted a question asked after it, or lost its own place among the three.
- **The read (Q-11).** `messages_after` takes `through`, the id of a message, and returns nothing stored after that message.
- **The route (Q-12, new; Q-14, Q-16).** It keeps the message it stores for this turn and hands it to `_visual_ask_still_counts`. A turn that stored no message of his has no follow-through and does not read the thread for one.
- **Text:** D3, D4, D5, D10, section 4, the trackers and the PR paragraph.
- Tests: 64 nodes became 67 (T19, T20). Mutants: 44 became 48 (M48 to M51). Blocks: 25 became 26, and one new file; the new block takes the free number Q-12, and no other block changes its number.

**What v6 changed against v5 (review round 5, four findings). The round-five brake decided: `Design: suspect:` a wall-clock date used as the call boundary and message order (D4, D11); redesign to append order. This is the contract's first redesign, and it allows no second. N6, N7, N9 and N10 all came from that date, and N7 and N9 together show why no repair of it can hold: no date tells a last-call question at `T` from a new-call one at `T-110`.**
- **The mark (Q-9, Q-10).** When a call begins, the thread's metadata gets `meeting_started_after`: the row number of the thread's newest message. v5's `meeting_started_at`, a time, is gone.
- **The read (Q-11, Q-14).** A new store method, `messages_after`, returns the Captain's rows after that number in the order they were stored. A date answers one question only: whether a question is at most ten minutes old.
- **Gone:** the start computed from the last message's date (N7's repair), its bound on finite dates, the guard that stopped the whole call while a row was dated ahead (N6's repair), and the two arguments v5 gave `list_messages`, which is the base's again.
- **N9 and N10** are answered by the design. **N11** needs no code: D10 now claims less. **N12** is text: a group room's mark does have a reader (section 4, D11, the trackers).
- **Kept:** F1 to F5, N1 to N5, N8's `try`, the scene bid at no cost, the False key after the call, and the tests of N6 and N7.
- Tests: 61 nodes became 64. Mutants: 41 became 44 (3 dropped, 6 new). Blocks: 25 and one new file.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

On 2026-11-29, in a 1:1 video call with Ezri, the Captain held a drink can up to the camera and asked her to describe it, three times. Each time she said she had no observation of a can (#1963). The descriptions named the can from 17:02:09. His "Try it now." came at 17:02:44, and her reply at 17:03:05 still did not see it. When he then asked "tell me what you see in my hand again and read the description", she answered from the latest observation.

- **The route most likely removed the scene before the agent saw it.** `suppress_visual_injection` (`salience.py:204-232`, called at `routers/agents.py:3668`) sends no camera text when four things hold: the message names nothing visual, there is no image, the latest novelty is under 0.3, and the decayed novelty is under 0.15 (`config/system.yaml:133`). "Try it now." names nothing visual, and the can frames scored 0.06 to 0.08.
- **The budget is most likely not the cause.** `attention.enabled` is False by default (`config_models/cognition.py:28`) and `system.yaml:124-133` does not set it, so the agent assembles its prompt with an unbounded budget (`cognitive_agent.py:10972-10974`).
- **The agent would also have made it one quiet line.** It scores the message again by itself (`cognitive_agent.py:11437`), so sending the scene is not enough: it has to know why.
- **The first question may have failed too.** On the base, "What am I holding in my hand?" and "Describe it for me." name nothing visual: `_VISUAL_REFERENCE_WORDS` and `_PHRASES` (`salience.py:148-171`) hold neither `hold`, `hand` nor `describe`. A follow-through that starts from the present word list would not start there.
- **The present word list cannot start a follow-through.** It also holds `see`, `look`, `looks`, `watch`. "I see what you mean" and "looks good" are ordinary talk. If each made the scene prominent for the next three turns, nearly every call turn would carry it, which the Captain ruled out.

**Reach:** ordinary. Any 1:1 video call in which the Captain shows something and follows up in plain words.
**What the live log would show, and was not read:** the DM turn's `context_manifest` lists its sections by name. The turn of 17:03:05 would have neither `camera_scene` nor `camera_scene_ambient` if the first point is right, and `camera_scene_ambient` if the issue's own guess is right. Either way this slice puts the full scene there.

**What review round 1 found (each stays repaired in v6)**

| Finding | What the code shows | Where it is held |
|---|---|---|
| F1 | A pinned bid is counted first (`attention.py:112`), so a pinned scene of 21 leaves 979 for a message of 990. The **full** block displaces the message on the base too, by its salience of 1,000,000 (`cognitive_agent.py:524`). | D8: the scene costs nothing, in both shapes; T8, T15 `fits` |
| F2 | `set_meeting_active` wrote one boolean; nothing said when a call began. | D4, D11; T11, T14 |
| F3 | `list_messages` counted rows of every author before the route could leave any out. | D5; T10 |
| F4 | `mark_live_call` took out its own key only (`live_call.py:71`). Every route that marks a turn goes through it. | D12; T12, T13 |
| F5 | The PR paragraph had no date. | section 10 |

**What review round 2 found, checked by reading the code and the probes**

| Finding | Verdict | What the code shows |
|---|---|---|
| N1 | Confirmed. On the base the same turn does the same, so it is a false claim of v2 and not a regression. | The agent makes a scene prominent for novelty or an image without asking whether the follow-through is over (`cognitive_agent.py:11443-11449`). v2 took the key out, so the agent could not tell such a turn from any other. The replayed block calls itself "Current Visual Context", up to fifteen minutes later. |
| N2 | Confirmed, with one correction: without the pin the request loses the project text **and** the Captain's words, on the base as well (the probe's control asserts both). | The route puts the project text and the recall block before his words and attachment text after them, in one string (`routers/agents.py:3497-3551`, `vision_dispatch.py:350-356`); the agent makes one bid of it (`:11404-11409`). |
| N3 | Confirmed. | The fan-out marks its turns as in a call too (`thread_fanout.py:830`), a Captain's round and a cascade alike (`:1747-1761`, `:1892-1894`), and v2's pin asked for that mark alone. The scene's own bid never reaches a group turn: only the DM route sets `_visual_scene` (A12). |

**What review round 3 found (each run by the reviewer, and again by the orchestrator)**

| Finding | Verdict | What the code shows |
|---|---|---|
| N4 | An overstated claim, not a regression: the base does the same. | With `camera_scene_bid_enabled` off the route puts the scene in front of his text (`routers/agents.py:3693-3695`), so both share one bid and D8 never reaches it. |
| N5 | A regression, injected-only. | `startup/finalize.py:3414-3423` hands `mark_live_call` a `None` thread when the read fails, and v3 took that for a call that ended. |
| N6 | A regression, injected-only. | `list_messages` sorts by `created_at` (`threads/__init__.py:1623`). After a backward step his new messages sort before the question, so the window never moves past it. |

**What review round 4 found (run by the reviewer, and again by the orchestrator, on v4 and on the base)**

| Finding | Verdict | What the code shows |
|---|---|---|
| N7 | A regression, injected-only; there since v2. | `threads/__init__.py:525` of v4 stored the clock's time as the start. A clock set back between End and Start put the last call's question after it. |
| N8 | A regression, injected-only; it came with N6's guard. | `routers/agents.py:2999` of v4 compared a row's date outside the `try`. SQLite returns a text put in that column as `str`; the comparison raised, and the route's outer handler (`:3734`) dropped the scene. |

**What review round 5 found (N9, N11 and N12 run by the reviewer and again by the orchestrator)**

| Finding | Verdict | What the code shows | What v6 does |
|---|---|---|---|
| N9 | A regression against v4, injected-only; it came with N7's repair. | A call begun while the clock was behind got a start later than the clock (`threads/__init__.py:533` of v5), so a question of that call was left out for the whole call. | The call's mark is a row number (D4, D11). T11 `behind` |
| N10 | Injected-only. | `created_at < 1e308` left out finite dates the store accepts, and Start then stored the plain clock. | Start reads no date (D11) |
| N11 | Injected-only; no regression. | A row dated `+Infinity` stopped the follow-through with no WARNING (`routers/agents.py:2992` of v5). | It rules out its own row only, for at most three turns, and raises nothing. D10 says so |
| N12 | A false claim, of ordinary reach. | A direct message can name a room's thread (`routers/agents.py:3109` on the base), and then it reads that room's call. | Text: section 4, D11, the trackers |

**What review round 6 found (run by the reviewer on v6, v5 and the base, and again by the orchestrator on v6 and the base; N9 to N12 were judged answered)**

| Finding | Verdict | What the code shows | What v7 does |
|---|---|---|---|
| N13 | Confirmed, of ordinary but narrow reach; the same in v5. **A regression** for the earlier message that gets the full scene: the base shows it none. **Not a regression** for the first follow-up that loses its scene: the base never showed that one either, but it breaks D3. | The route threw away what `append_message` returned (`routers/agents.py:3266` of v6) and counted back from the thread's newest message (`:2989`). Between the two it can wait: for the targeted lookup (`:3272` on the base; off by default) and for attachments (`:3305-3504` on the base). | The read ends at the message being answered (D3 to D5, D10). T19, T20 |

**Reach of N13.** The page sends one message at a time and holds speech while a reply is pending (`ProfileChatTab.tsx:2005`, `:2560`), so two turns of one thread overlap only from a second tab or another client. A turn whose image goes to the vision tier shows the full scene anyway (`cognitive_agent.py:11456` of v6), so the visible case is a text or PDF attachment.

**A useful check before C1 (the orchestrator, read-only, not a gate):** read the Captain's own messages of 2026-11-29, 16:55 to 17:05 MST, in thread `e879c64b` of the live thread store, and compare them with Q-2's pattern. If none of the first asks matches, send the wording to the Architect: one phrase is added, nothing else changes.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Where the decision is made | **Once, in the DM route**, where the scene is suppressed today. The agent gets it as `params["_visual_follow_through"]`, present only when true. |
| D2 | What starts it | **`visual_ask(text)`, a new narrow test**: the Captain asks what is seen, or says he shows, holds or wears something. The broad word list still makes its own turn prominent, as today, and starts nothing. |
| D3 | How long | **The next three messages the Captain sends in the call** (his example), and never longer than ten minutes after the question. A plain follow-up does not extend it; a new visual question starts it again. A slash command is a message of his and takes one of the three places; the scene is then quiet one message sooner, which is harmless. The three are counted at the message being answered, in the order he sent them, whatever finishes first (N13). |
| D4 | Which questions count | **Only those stored after the newest message the thread held when the running call began, and not after the message being answered (N13)**, and not older than ten minutes when the route decides. Which call a message belongs to, the order of his messages and which four are the last come from the order they were stored in (`rowid`), and from no date (F2, N6, N7, N9). The ship's clock says one thing: how old a question is. One dated ahead of the clock does not count until the clock has passed it, and his turns use it up meanwhile. So after a backward step the ten minutes can run longer, by at most the size of the step; that is intended. |
| D5 | Where the earlier turns come from | **The thread store.** The query itself selects the rows of role `captain` after the call's mark, up to and including the message being answered, in the order they were stored, with no row limit (F3) and no date. That message is known by the id its own append returned, never by being the newest (N13). A work item is stored under his role too (AD-839, `cognitive_agent.py:2443-2447`) and is left out before his last four messages are taken. |
| D6 | When it applies | **Only in a live call whose start is known**, and only when the scene is fresh and the message itself names nothing visual. So at most one extra read a turn, in a call. |
| D7 | New visual questions on their own turn | **They count as a visual reference everywhere**, also in a text chat with a live camera: "What am I holding in my hand?" now shows the scene for that turn. |
| D8 | The budget | **In a live 1:1 call, with the camera scene bid on (the default), the scene stands beside the attention budget:** it is always kept and costs the other context nothing, in both shapes. That is his third line ("never the item cut when the context is over budget"), and nothing else can lose its place to it (F1). Everything else is what the base would keep with no camera: the Captain's message, the project text (N2) and every group turn (N3). It has no effect while `attention.enabled` is False. The quiet line stays quiet and last. With that bid off, the legacy prepend keeps the base's behaviour (N4). |
| D9 | The quiet default | **Unchanged.** An unchanged scene on ordinary call turns is still suppressed, or one quiet line where suppression is off. T2 holds it (the BF-632 guard he asked for). |
| D10 | A failed read of the thread, or a row whose use raises | **One WARNING, and the turn is weighed on its own message.** The reply goes out and no scene the base would show is lost (N8). Only the date of a visual question among his last four messages is looked at, so a text in that place costs at most three turns. An infinite date raises nothing: it rules out its own row, without a WARNING (N11). **A turn that stored no message of his** (a system trigger, an append that failed, a thread that is gone) is weighed on its own message too: no read, no follow-through and no BF-1028 WARNING. AD-791a already warns when an append raises. If the stored message is gone by the time of the read, there are no rows, and no WARNING either. |
| D11 | The stored fact | **`metadata.meeting_started_after`, a whole number**: the row number (`rowid`) of the thread's newest message when the call begins, 0 for an empty thread. `set_meeting_active` writes it in its own transaction and removes it at the end; a second Start on a running call does not move it. No date is read (N7, N9, N10). It is the thread's own maximum: SQLite can give the numbers of another thread's deleted rows out again. A room gets one too, and a direct message sent with the id of that room's thread reads it (N12). The name `meeting_started_at` stays free for a call's start time, which `DECISIONS.md:8047` leaves to AD-923-2. |
| D12 | A held follow-up whose call ended | **`mark_live_call` turns the key to False, and the agent then shows the scene as one quiet line** (F4, N1), whatever its novelty and also beside an uploaded image, which stays. True counts only on a turn marked as in a call. A held turn that was in no follow-through is weighed as on the base, and so is one whose thread cannot be read, or is gone, at the replay: the key is then taken out (N5). |

**Options for the follow-through, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | The route reads his last turns from the thread | the server's own record; no client change; survives a page reload |
| 2 | Read `req.history` | the page puts seed memories in front of a first message (`ProfileChatTab.tsx:2039`), the call controller's entries use `content`, not `text` (`:2538-2541`), and the entries carry no time |
| 3 | A counter in memory or in the thread's metadata | a write on every turn, and new state to reset |
| 4 | Prominent on every call turn (the issue's first wording) | the Captain ruled it out in his comment |
| 5 | Let the model ask for the scene with a tool | a new tool and one more model round on a spoken turn; section 16 |

**Options for the budget (F1, N2, N3), ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | The scene beside the budget: always kept, at no cost | his third line holds, and all three findings are ruled out by construction: no other bid is touched. The prompt may pass the budget by the size of the scene and by nothing else |
| 2 | Keep v2's message pin and narrow it: his raw words as a bid of their own, and no pin in a group round | his words would survive any size. But the route joins project text, recall, his words and attachment text into one string, "Captain says:" stands before the project text, and two bids would have to join to exactly today's text. It is worth doing for every DM, before anyone turns the budget on, not for calls alone (section 11) |
| 3 | Pin the message only when the route added nothing to it | small, but whether his words can be lost would then hang on whether the thread has a project |
| 4 | Raise the budget by the scene's cost | the same result, but an alert halves the budget afterwards (`attention_faculty.py:543`), so half the scene's cost would fall on the others again |
| 5 | A rank just below the message, and no pin | the scene is cut beside a long message, against his third line |

**Options for the start of the call (F2), ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen in v6 | The row number of the thread's newest message, beside the flag | one value, one writer; the order rows were stored in does not depend on a clock; no schema change; gone with the flag |
| 2 | The number of his messages when the call began (as BF-1023 counts them) | does not depend on the clock either, but the read then has to skip by position |
| 3 | The start time, beside the flag (v2 to v5) | a date cannot satisfy N7 and N9 together, and each repair of it gave the next finding |
| 4 | A stamp or a number on each of his messages | a write on every turn, to store what the row number already says |
| 5 | A map in the route's memory | another route starts the call, and a restart loses it |
| 6 | Take the call greeting as the start | it can fail, and a call soon after the last message opens without one (BF-1023) |

**Options for the ended call (F4, N1), ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | The key says False, and the agent keeps the scene quiet | one place marks, one place decides; the scene's own numbers and the image stay as they were taken |
| 2 | Take the scene out of the held turn | simpler, but the agent then answers "Try it now." with nothing at all to go on |
| 3 | Set the novelty to zero and the image flag to false in the replay | that flag also says that the turn carries a picture, and the numbers would no longer be what the camera gave |
| 4 | Keep every scene quiet after a call, also for a turn that asks about it itself | "what do you see?" would be answered from one line |
| 5 | Correct the claim and leave the behaviour, as on the base | a scene from the call would still be called current minutes after it |
| 6 | The same rule in `startup/finalize.py` | a second place that must know it, in a larger file |

Heavier designs rejected, one line each:
- **Extend the broad word list with `hold`, `hand`, `describe`:** "how is the hull holding up", "describe the warp core" would count.
- **A setting for three turns and ten minutes:** nobody has asked to tune them; two named constants.
- **A classifier or an embedding for "is this about what he shows":** latency and a model on a path that needs neither.
- **Turn suppression off in calls:** that brings back a camera line on every turn.
- **Redesign novelty so that an object in the foreground counts:** a separate change in `perception/`.
- **A call record with an id, a start and an end:** one number is all this needs.
- **Decide before the route waits for anything (N13):** also right, but it either reads the thread before a fresh scene is known, against D6, or moves four guards up.
- **A lock, so that the turns of one thread wait for each other (N13):** it would hold every later answer back behind one slow attachment.
- **A newest-four read that leaves the work items out in SQL:** it puts the work-item rule in the store. It is the amendment if the plain read proves too slow (section 7).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Get-Item .\src).FullName` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for the scene following a visual question in a call (#1963)`. Path: this file.
1. **C1, the change.** Start from the base, not from an earlier candidate. Create Q-25's file first and run it on the unchanged product (F0): 47 nodes fail and 20 pass. Then apply Q-1 to Q-24, stage, and run F1. Subject: `In a call the scene stays with the agent after a visual question (#1963)`. Paths: `src/probos/cognitive/salience.py`, `src/probos/cognitive/live_call.py`, `src/probos/threads/__init__.py`, `src/probos/routers/agents.py`, `src/probos/cognitive/cognitive_agent.py`, `tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1, removed afterwards. In the same way, once: Q-25's file on v6's candidate (tree `bdfc7218b85c2067d439b454747c2f1b768a9160`), 3 failed and 64 passed (section 5 names them). Then the cost of the read (section 7), once.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: the scene follows a visual question in a call (#1963)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10). If C2 is made on a day other than 2026-12-25, put that day in the PR paragraph too.

**May not:** edit `perception/`, `routers/thread_fanout.py`, `routers/chat.py`, `routers/threads.py`, `startup/`, `cognitive/attention.py`, `cognitive/attention_faculty.py`, `cognitive/episodic.py`, `knowledge/`, a configuration file, an existing test or any file under `ui/`; change `CALL_GUIDANCE`; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- F0 gives anything but 47 failed and 20 passed, or v6's code anything but 3 failed and 64 passed.
- A mutant cell differs from section 6, or a focused test is red.
- The read of the thread takes more than 25 ms (section 7).
- An existing test needs a change.
- "Access is denied (os error 5)" before a command starts.

## 4. Captain boundary and licence posture

- **No Captain decision is needed.** His comment on #1963 chose the design: quiet by default, follow-through for the next few turns, not cut for budget in a call. No authority, approval rule, setting or schema changes.
- **One new stored value.** While a call runs, its thread's metadata holds the row number of the message that was newest at Start, beside the flag that says it runs. Both go when the call ends. No table, column or migration; the thread's JSON shows it, and the page ignores it.
- **What he will notice.** In a video call, after a visual question, the agent has the full scene for his next three messages. In any chat with a live camera, a message such as "what am I holding" now shows the scene for that turn (D7). A call with no visual question behaves as before. A question he asked just before pressing Start does not count: he asks again in the call. When he sends more messages while one of his still waits for its attachment to be read, each counts where he sent it. **Intended:** a question's age is taken when the route decides, so a slow attachment can carry it past ten minutes; that turn then has no scene.
- **What he sees with the attention budget off (today):** D8 changes nothing. After a call that ended before a held follow-up was answered, the agent has one line of what the camera showed, not the full scene (N1).
- **What he would see with the budget on:** in a 1:1 call, with the camera scene bid on (the default), the scene is always there and costs nothing else its place. A long project description (N2), a long message and a group call (N3) are treated as without this slice.
- **His to do:** restart the vessel, **end any call that was running then and start a new one** (an older call has no stored start, so it has no follow-through), hold something up, ask "what am I holding in my hand?", and follow with "try again". Then talk about something else for four turns and hear that the scene is not mentioned.
- **It would need the Captain** to make the scene prominent on every call turn, to turn the attention budget on, or to reload his vision model.
- **License posture.** No new dependency. Nothing crosses the OSS/commercial boundary.

**Consumer trace**

| Consumer | What it gets |
|---|---|
| 1:1 route in a call (`_agent_chat_impl`) | decides, sends the scene and the one new key |
| The agent, agentic path | `_build_user_message` is called at `cognitive_agent.py:4276`; its text goes in as `user_message` at `:4693-4696`. Tested (T1 `agentic`) |
| The agent, single pass | the same text in the request. Tested (T1 `single_pass`) |
| `ContextAssembler`, `AttentionFaculty` | one bid with `pin` True and a cost of 0. The assembler reads the cost only to choose (`attention.py:112-120`), the faculty narrows by `pin` (`:542-545`), and its audit measures the rendered text (`:326`), so the audit stays true. Tested (T8, T18) |
| A long project description in a call | shares one bid with his words, as on the base: kept when it fits, scene or no scene; dropped together with them when it does not. Tested (T15) |
| A group round in a call, the Captain's or a cascade | nothing new: no scene bid, no pin, the same guidance. Tested (T16) |
| The call guidance of #2262 | reads its own key, `live_call`; its text, tools and token limit are as before |
| The call greeting | its trigger text names seeing, so it scores by itself, as before; it is not stored, so it starts no follow-through |
| A slash command in a call | answered by the route, not by the agent; stored under his role (`routers/agents.py:3153`), so it takes one of the three places |
| 1:1 text chat | no follow-through, no thread read (T4), nothing beside the budget; only D7 |
| `set_meeting_active`, one caller: the PATCH route `routers/threads.py:383`, for 1:1 threads and rooms | the same signature and return; a Start on a thread with no call reads one number more in its own transaction, and no date. The number is an int, so the route's answer stays plain JSON |
| `live_call_started_after` (new), one caller: `_visual_ask_still_counts` | an int, or None: outside a call, for a call with no mark, and for any value that is not exactly an int. Tested (T14) |
| **Changed in v7:** the DM route's append of his message (Q-12, `routers/agents.py:3265-3268` of the candidate, `:3236` on the base) | the same call with the same arguments; its result, a `ChatThreadMessage` or None, is now kept in `_captain_row` for this turn alone. None too when nothing was appended or the append raised. No other statement reads it but the decision |
| **Changed in v7:** `messages_after` (new in this slice), one caller: `_visual_ask_still_counts` (`:2990` of the candidate) | one SELECT on one connection through the store's own helper, now with the required `through`; a message id the table does not hold gives no rows. The one new reader; `list_messages` and its readers are the base's. Tested (T19) |
| **Changed in v7:** `_visual_ask_still_counts`, one caller: the DM route's decision (Q-16, `routers/agents.py:3703` of the candidate) | a third argument, the message being answered or None; it raises nothing. Tested (T7, T19, T20) |
| A turn that waits for its attachment while later ones are answered | counts back from its own message; the later ones count it in its place. Tested (T19, both orders) |
| A system trigger, or a turn whose append failed | no thread read for this, no key. Tested for the failed append (T20) |
| A call ended and started again | the new call has a new mark; a question of the last one does not count, also when the clock was set back in between, and one of the new call does. Tested (T11) |
| A second Start on a running call (another tab) | the start stays. Tested (T14) |
| A held turn replayed in a running call | copies `params`, so the scene and the key travel together. Tested (T12 `running`) |
| A held follow-up replayed after its call ended | the key says False; the scene it carried is one quiet line, also when the scene was new. Tested (T12 `ended`, `ended_new_scene`) |
| The same with an uploaded image | the image goes to the model, the camera scene is one quiet line. Tested (T17) |
| A held follow-up whose thread cannot be read, or is gone, at the replay | no key and no call mark: the scene is weighed as on the base, and the one warning of `finalize.py:3417` stands. Tested (T12 `unreadable`) |
| A held turn with no follow-through, replayed after its call | as on the base: a new scene, an image or his own visual words still show the full scene |
| The five callers of `mark_live_call` | `routers/agents.py:3843` (`:3803` on the base) sets the second key just before, only beside a scene and only in a call, so here the call only marks the turn. `startup/finalize.py:3423` is the replay: the one caller where the key can turn to False or be taken out. `routers/chat.py:280` and `:630` and `routers/thread_fanout.py:830` never carry the key, so the new lines do nothing there |
| The route with `camera_scene_bid_enabled` off | unchanged: the scene stands in front of his text, in one bid, and no key is set (N4) |
| The sanity gate's second try | copies `params`, the same turn |
| Group route (`thread_fanout.py:807-809`) | unchanged: it puts the full scene before the text on every turn. Normal group fan-out is as before |
| A direct message sent with the id of a room's thread (`routers/agents.py:3109` on the base, `:3140` of the candidate) | reads that room's call and gets the follow-through (N12). The route accepts it for an agent on the room's roster |
| A mention in the main chat (`chat.py`) | unchanged: it carries no scene at all (section 11) |
| The page | gets one more value in the thread's metadata; it reads `meeting_active` only, and no file under `ui/src` names a call's start (A18) |
| `delete_untouched_crew_session_thread` (`threads/__init__.py:942`) | compares a room's metadata keys exactly, so the start must leave with the flag. Tested (T14) |
| A federated DM | the wire keeps `text` alone (`test_ad730_4...py:1171`), so the key never leaves the ship |

## 5. Tests

New file `tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py` (Q-25). T1 to T8, T10 to T12, T15 and T18 to T20 run the real route, thread store, bus, agent, sanity gate and reply pipeline (`Vessel` of `tests/test_ad1378_s0_e2e.py`, which `tests/test_ad1436_call_guidance.py` uses too); T12 adds the real held-turn queue and its startup wiring; T15 the real project store; T16 the real group round; T8, T15, T16 and T18 the real `AttentionFaculty` with a budget the configuration accepts. The camera is stood in for by two observations put in the agent's real working memory, novelty 0.08 and 0.06. The assertions read the request the model was sent. The thread store gets a clock that always moves forward, so no order depends on the timer; it starts one second behind the ship's, so its ticks do not date a row ahead of it. In T5 `set_back` and T11 `behind` the ship's clock (`time.time`) is set back and forward together with it, as the round 5 probes did; the other nodes move the store's clock alone, to write an earlier or a later date. T7 `undated` writes a text in the date column of a stored row by SQL, and the store's own reader returns it. In T12 `unreadable` the store fails its first `get_thread` after the hold: with agent modes off (the default) that is the replay's own read, and the one AD-1436 warning proves it. T19 uses the real `FilesystemAttachmentStore`, the one the route itself asks for, with a text attachment; its `read` waits for an `asyncio.Event` and then reads the real bytes. The wait comes after the route stored the message, so the order of the rows is the order he sent them, on a steady clock. In T20 the store refuses his row alone; the reply is stored as usual.

| Id | Node(s) | Claim | On the base | On v6's code |
|---|---|---|---|---|
| T1 (2) | `test_plain_follow_ups_to_a_visual_question_carry_the_full_scene[agentic]`, `[single_pass]` | D1 to D3: the question and the next three turns get the full scene, the fifth none; the key is there for exactly the three | 2 fail | 2 pass |
| T2 (2) | `test_an_unchanged_scene_on_ordinary_call_turns_stays_quiet[suppressed]`, `[one_line]` | D9: four ordinary turns, never the full scene | 2 pass | 2 pass |
| T3 (1) | `test_an_ordinary_see_does_not_start_a_follow_through` | D2: "I see what you mean." is prominent itself, as today; the next turn is quiet | passes | passes |
| T4 (2) | `test_a_text_chat_has_no_follow_through[suppressed]`, `[one_line]` | D6: no key, and the thread is not read for one; the scene is what the base shows, in both settings | 2 pass | 2 pass |
| T5 (4) | `test_a_visual_question_counts_for_ten_minutes[five_minutes_ago]`, `[past_ten_minutes]`, `[ahead_of_the_clock]`; `test_a_clock_set_back_in_a_call_gives_no_extra_turn` (`set_back`) | D4: the ten minutes; a question dated two minutes ahead of the clock does not count. **N6**: asked, then the clock set back by fifteen minutes, three plain turns, the clock put right: the next turn is quiet, because the three used the question up | first fails, the others pass | 4 pass |
| T6 (2) | `test_only_the_captains_own_words_start_a_follow_through[work_item]`, `[agent]` | D5 | 2 pass | 2 pass |
| T7 (2) | `test_a_thread_that_cannot_be_read_costs_the_follow_through_only[busy]`, `[undated]` | D10: reply sent, one WARNING, the quiet line still shown; **N8**: also when a visual question of this call has a text for a date | 2 fail (no WARNING) | 2 pass |
| T8 (5) | `test_a_tight_budget_keeps_the_scene_and_the_captains_words_in_a_call[line-agentic]`, `[line-single_pass]`, `[block-agentic]`, `[block-single_pass]`, `[line-text_chat]` | **F1**, D8: budget 1,000, a message of 990; in a call both are there; in a text chat the line is cut and the message stays | first 4 fail, last passes | 5 pass |
| T9 (20) | `test_what_asks_about_what_the_captain_shows` (10), `test_what_does_not` (10) | D2, D7 | 20 fail (`visual_ask` does not exist) | 20 pass |
| T10 (2) | `test_rows_of_others_do_not_use_up_the_follow_through[work_items]`, `[agent_rows]` | **F3**, D5: 20 work items (40 rows), or 45 agent rows, between the question and "Try it now." | 2 fail | 2 pass |
| T11 (4) | `test_a_visual_question_from_before_the_call_does_not_count[text_chat]`, `[last_call]`, `[last_call_clock_set_back]`; `test_a_question_asked_while_the_clock_is_behind_counts_in_its_own_call` (`behind`) | **F2**, D4: the first ordinary turn of the new call is quiet and has no key, although his last message before Start was a visual question; **N7**: also when the call was started with the clock two minutes back. **N9**: a call begun with the clock back; the question asked in it speaks for exactly three turns, one before the clock is put right and two after | first 3 pass, `behind` fails | 4 pass |
| T12 (6) | `test_a_held_follow_up_is_replayed_for_the_call_as_it_is_then[running]`, `[ended]`, `[ended_new_scene-agentic]`, `[ended_new_scene-single_pass]`, `[unreadable-agentic]`, `[unreadable-single_pass]` | **F4, N1**, D12: full scene and key while the call runs; one quiet line and a False key after it ended, also with a stored novelty of 0.8. **N5**: the call runs on and the replay's read fails once: no key, the new scene in full, one AD-1436 warning, the reply sent | 6 fail (no key on the held turn) | 6 pass |
| T13 (2) | `test_the_agent_heeds_the_key_only_in_a_live_call[call]`, `[text]` | **F4**, D12: the same turn with and without the call's mark | first fails, second passes | 2 pass |
| T14 (2) | `test_a_call_keeps_its_start_until_it_ends` (`keeps`); `test_a_thread_deleted_during_the_call_changes_nothing` (`deleted`) | D11: 0 for an empty thread; a second Start keeps the mark although a message came in between; the end removes both values; the next call has a larger one; a flag with no mark, or with a value that is not an int, gives none. Second node: another thread held the newest rows at Start and is deleted then, so its numbers are given out again; the next question still counts | 2 fail | 2 pass |
| T15 (4) | `test_a_project_description_competes_as_before_beside_the_scene[fits-agentic]`, `[fits-single_pass]`, `[too_long-agentic]`, `[too_long-single_pass]` | **N2**, D8, budget 1,000: a description that makes the turn 990 stays, with his words and the scene; one that makes it 1,900 does not reach the model, and the scene does | the 2 of `fits` fail (the line is cut), the 2 of `too_long` pass | 4 pass |
| T16 (2) | `test_a_group_round_in_a_call_keeps_its_budget[captains_turn]`, `[cascade]` | **N3**: a room message of 1,665 is dropped from a budget of 1,000, as before; the turn is still marked as in a call | 2 pass | 2 pass |
| T17 (1) | `test_an_uploaded_image_does_not_bring_back_the_scene_of_an_ended_call` | **N1**, D12: the production mark, then the production prompt; one quiet line, and the image and its flag still on the turn | fails | passes |
| T18 (1) | `test_an_alert_does_not_cut_the_scene_in_a_call` | D8: a red alert halves the budget and drops ambient context; the quiet line stays in a call | fails | passes |
| T19 (2) | `test_a_turn_answered_late_keeps_its_place_among_the_captains_messages[later_question]`, `[first_follow_up]` (`overlap`) | **N13**, D3 to D5, five turns, one answered last. `later_question`: an ordinary message waits; a question and three follow-ups are sent and answered; in the order of delivery the scenes are full, full, full, full, none and the keys None, True, True, True, None. `first_follow_up`: a question is answered; its first follow-up waits; three more messages are answered; scenes full, full, full, none, full and keys None, True, True, None, True | 2 fail (only the question has the scene) | 2 fail (`later_question`: the late turn has the full scene and a fourth key; `first_follow_up`: the late turn has neither) |
| T20 (1) | `test_a_turn_whose_message_was_not_stored_has_no_follow_through` (`not_stored`) | **N13**, D10: a question and three plain messages are stored, then this turn's own append raises; no scene, no key, no BF-1028 WARNING, the reply sent, the one AD-791a warning there | passes | fails (a fourth follow-up has the full scene) |

**On the base: 47 failed** (T1 2, T5 1, T7 2, T8 4, T9 20, T10 2, T11 1, T12 6, T13 1, T14 2, T15 2, T17 1, T18 1, T19 2), **20 passed** (T2 2, T3 1, T4 2, T5 3, T6 2, T8 1, T11 3, T13 1, T15 2, T16 2, T20 1). **On v6's code: 3 failed** (T19 2, T20 1, each for what that code does), 64 passed. T2 is the regression guard the Captain asked for. The nodes that pass on the base are guards on purpose: they hold what the base does right.

**Two readings to keep apart.** T15 `too_long` and T16 say what does **not** reach the model. In T15 the Captain's short words share the bid with the project text and go with it, as on the base; the node says nothing about them and does not make that a promise (section 11).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once; the script asserts the count before writing. `\n` is a line break as the file has it (the read tree has CRLF, so M17, M18, M25, M41 and the SEARCH blocks of several lines must be matched with the file's own line ending); every other backslash is literal. Tags: **SAL** `src/probos/cognitive/salience.py`, **LIV** `src/probos/cognitive/live_call.py`, **THR** `src/probos/threads/__init__.py`, **RTE** `src/probos/routers/agents.py`, **AGT** `src/probos/cognitive/cognitive_agent.py`. One command for every row and for F0:

`PY -m pytest tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py -q -n 0`

It collects 67 nodes. In the cells `T5 set_back`, `T11 behind`, `T14 keeps`, `T14 deleted`, `T19 later_question`, `T19 first_follow_up` and `T20 not_stored` are the nodes section 5 names so, `T11 before (3)` is the three parametrized ones, and `T19 (2)` is both of T19.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 no follow-through | RTE | `if after is None:` | `if True:` | T1 (2), T5 five, T7 (2), T10 (2), T11 behind, T12 (6), T14 deleted, T19 (2): 17 |
| M2 any thread, any time (F2) | RTE | `after = live_call_started_after(thread)` | `after = 0` | T4 (2), T11 before (3): 5 |
| M3 a missing start is not handled | RTE | `if after is None:` | `if False:` | T4 (2), T20 not_stored: 3 |
| M4 any visual word starts it | RTE | `VISUAL_FOLLOW_THROUGH_TURNS, visual_ask` | `VISUAL_FOLLOW_THROUGH_TURNS, visual_reference_score as visual_ask` | T3: 1 |
| M5 one turn less | RTE | `said[-(VISUAL_FOLLOW_THROUGH_TURNS + 1):]` | `said[-VISUAL_FOLLOW_THROUGH_TURNS:]` | T1 (2), T11 behind, T19 (2): 5 |
| M6 one turn more | RTE | `said[-(VISUAL_FOLLOW_THROUGH_TURNS + 1):]` | `said[-(VISUAL_FOLLOW_THROUGH_TURNS + 2):]` | T1 (2), T5 set_back, T11 behind, T19 first_follow_up: 5 |
| M7 no upper time limit | RTE | `0 <= now - row.created_at <= VISUAL_FOLLOW_THROUGH_SECONDS` | `0 <= now - row.created_at` | T5 past: 1 |
| M8 the call's start does not count (F2) | RTE | `thread.id, after, role="captain"` | `thread.id, 0, role="captain"` | T11 before (3): 3 |
| M9 a work item counts | RTE | ` if (row.metadata or {}).get("source") != "work_item_dispatch"` | (nothing) | T6 work_item, T10 work_items: 2 |
| M10 the last four are taken before the work items leave (F3) | RTE | `for row in rows if (row.metadata` | `for row in rows[-4:] if (row.metadata` | T10 work_items: 1 |
| M11 a row limit again | THR | `AND rowid > ? ORDER BY rowid"` | `AND rowid > ? ORDER BY rowid LIMIT 1"` | T1 (2), T5 set_back, T11 behind, T19 (2): 6 |
| M12 anyone's words count (F3) | THR | `role = ? AND rowid > ?` | `? IS NOT NULL AND rowid > ?` | T1 (2), T6 agent, T10 (2), T11 behind, T19 (2): 8 |
| M13 the query has no lower bound (F2) | THR | `AND rowid > ? ORDER BY rowid"` | `AND ? IS NOT NULL ORDER BY rowid"` | T11 before (3): 3 |
| M14 the agent is not told | RTE | `if _visual_follow_through:` | `if False:` | T1 (2), T5 five, T10 (2), T11 behind, T12 (6), T14 deleted, T19 (2): 15 |
| M15 the agent does not listen | AGT | `(_on_call and params.get(VISUAL_FOLLOW_THROUGH_PARAM) is True) or visual_reference_score(` | `visual_reference_score(` | T1 (2), T5 five, T10 (2), T11 behind, T12 running, T13 call, T14 deleted, T19 (2): 11 |
| M16 the route still suppresses | RTE | `referenced=_visual_referenced or _visual_follow_through,` | `referenced=_visual_referenced,` | T1 (2), T5 five, T10 (2), T11 behind, T12 running and ended, T14 deleted, T19 (2): 11 |
| M17 the line is back in the budget | AGT | `zone_floor=_CAMERA_RECESSIVE_ZONE_FLOOR,\n                        beside_budget=_on_call,` | `zone_floor=_CAMERA_RECESSIVE_ZONE_FLOOR,` | T8 line-agentic, line-single_pass, T15 fits (2), T18: 5 |
| M18 the block is back in the budget | AGT | `zone_floor=_CAMERA_PROMINENT_ZONE_FLOOR,\n                        beside_budget=_on_call,` | `zone_floor=_CAMERA_PROMINENT_ZONE_FLOOR,` | T8 block-agentic, block-single_pass: 2 |
| M19 the scene is kept but paid from the budget (F1) | AGT | `token_cost=0 if beside_budget else estimate_tokens(text),` | `token_cost=estimate_tokens(text),` | T8, the 4 in a call, T15 fits (2): 6 |
| M20 every turn counts as a call | AGT | `_on_call = params.get(LIVE_CALL_PARAM) is True` | `_on_call = True` | T8 line-text_chat, T13 text: 2 |
| M21 costs nothing, but can be cut | AGT | `pin=beside_budget,` | `pin=False,` | T18: 1 |
| M22 prominent on every call turn | AGT | `_on_call and params.get(VISUAL_FOLLOW_THROUGH_PARAM) is True` | `_on_call` | T2 one_line, T7 (2), T8 line-agentic, line-single_pass, T15 (4), T18: 10 |
| M23 follow-through on every turn | RTE | `not _visual_referenced and _visual_ask_still_counts(` | `not _visual_referenced or _visual_ask_still_counts(` | T1 (2), T2 (2), T3, T4 (2), T5 past, ahead and set_back, T6 (2), T7 (2), T8 line-agentic, line-single_pass, T11 (4), T15 (4), T18, T19 (2), T20 not_stored: 28 |
| M24 a question is not a reference on its own turn | SAL | `if visual_ask(lowered):` | `if False:` | T1 (2, the key on the first turn), T9 asks 1, 3, 4, 7, 8: 7 |
| M25 a failed read drops the scene | RTE | `        return False\n\n\ndef _unheard_greeting(` | `        raise\n\n\ndef _unheard_greeting(` | T7 (2): 2 |
| M26 a curly apostrophe is missed | SAL | `i['\u2019]?m` | `i'm` | T9 ask 4: 1 |
| M27 one minute | SAL | `VISUAL_FOLLOW_THROUGH_SECONDS = 600.0` | `VISUAL_FOLLOW_THROUGH_SECONDS = 60.0` | T5 five, T11 behind: 2 |
| M28 the key stays true after the call (F4, N1) | LIV | `params[VISUAL_FOLLOW_THROUGH_PARAM] = False` | `pass` | T12 ended and the 2 of a new scene, T17: 4 |
| M29 the agent heeds it without a call (F4) | AGT | `_on_call and params.get(VISUAL_FOLLOW_THROUGH_PARAM) is True` | `params.get(VISUAL_FOLLOW_THROUGH_PARAM) is True` | T13 text: 1 |
| M30 a second Start moves the start | THR | `if existing.get("meeting_active") is not True:` | `if True:` | T14 keeps: 1 |
| M31 the start outlives the call | THR | `existing.pop("meeting_started_after", None)` | `pass` | T14 keeps: 1 |
| M32 no start is written | THR | `existing["meeting_started_after"] = conn.execute(` | `_unused = conn.execute(` | T1 (2), T5 five, T7 (2), T10 (2), T11 behind, T12 (6), T14 (2), T19 (2): 18 |
| M33 novelty or an image outranks the ended call (N1) | AGT | `not _after_call and (_referenced or _changed or _visual_task)` | `(_referenced or _changed or _visual_task)` | T12, the 2 of a new scene, T17: 3 |
| M34 the message is kept at any size in a 1:1 call (N2) | AGT | `_emit("captain_message", [_trigger])` | `_emit("captain_message", [_trigger], beside_budget=LIVE_CALL_PARAM in params and "is_group_chat" not in params)` | T15 too_long (2): 2 |
| M35 the message is kept at any size in a group round (N3) | AGT | `_emit("captain_message", [_trigger])` | `_emit("captain_message", [_trigger], beside_budget="is_group_chat" in params)` | T16 (2): 2 |
| M36 a failed read counts as an ended call (N5) | LIV | `if thread is None:` | `if False:` | T12 unreadable (2): 2 |
| M37 a question dated ahead counts (N6) | RTE | `0 <= now - row.created_at <= VISUAL_FOLLOW_THROUGH_SECONDS` | `now - row.created_at <= VISUAL_FOLLOW_THROUGH_SECONDS` | T5 ahead and set_back: 2 |
| M41 only a failed read is caught (N8) | RTE | `+ 1):]\n        )\n    except Exception:` | `+ 1):]\n        )\n    except RuntimeError:` | T7 undated: 1 |
| M42 the dates give the order (N6) | THR | `AND rowid > ? ORDER BY rowid"` | `AND rowid > ? ORDER BY created_at"` | T5 set_back: 1 |
| M43 the mark is the whole table's (D11) | THR | `COALESCE(MAX(rowid), 0) FROM chat_thread_messages WHERE thread_id = ?` | `COALESCE(MAX(rowid), 0) FROM chat_thread_messages WHERE ? IS NOT NULL` | T14 deleted: 1 |
| M44 the message at the mark counts (F2) | THR | `rowid > ?` | `rowid >= ?` | T11 before (3): 3 |
| M45 no age check | RTE | ` and 0 <= now - row.created_at <= VISUAL_FOLLOW_THROUGH_SECONDS` | (nothing) | T5 past, ahead and set_back, T7 undated: 4 |
| M46 the age check moves into the query (N6) | THR | `AND rowid > ? ORDER BY rowid"` | `AND rowid > ? AND created_at >= strftime('%s', 'now') - 600 ORDER BY rowid"` | T5 set_back: 1 |
| M47 any value is taken for a mark | LIV | `after if type(after) is int else None` | `after` | T14 keeps: 1 |
| M48 the read has no upper end (N13) | THR | `rowid <= (SELECT rowid FROM chat_thread_messages WHERE id = ?)` | `? IS NOT NULL` | T19 (2): 2 |
| M49 the message being answered is left out (N13) | THR | `rowid <= (` | `rowid < (` | T1 (2), T5 set_back, T11 behind, T19 first_follow_up: 5 |
| M50 a turn that stored nothing is not handled (N13) | RTE | ` if current is not None else None` | (nothing) | T20 not_stored: 1 |
| M51 the newest row stands for the message being answered (N13) | RTE | `_thread_store, thread, _captain_row` | `_thread_store, thread, _thread_store.list_messages(thread.id, limit=1, newest=True)[-1]` | T11 behind, T19 (2), T20 not_stored: 4 |
| N1 no-op control | SAL | `_VISUAL_TOKEN_RE = re.compile(r"[a-z]+")` | the same with `  # control` after it | 0 |
| N2 no-op control | RTE | `logger = logging.getLogger(__name__)` | the same with `  # control` after it | 0 |

(The two controls keep the names N1 and N2 of v2's script; they are not the findings of round 2. The numbers M38, M39 and M40 are not used: their code is gone.)

**Why some cells hold what they hold.**
- **M2 and M3:** in the text chat the thread is then read. T4 puts a recorder in place of the read and asks for none. With M3 the scene would not change (no row number is larger than NULL), so the recorder is the only thing in T4 that sees it. In T20 M3 asks None for its id inside the `try`, and the BF-1028 WARNING shows it; M50 does the same by another way. M2 leaves T20 green, because the turn that stored nothing still gets None.
- **M8, M13 and M44:** the last row before Start is a visual question of his that no reply followed, so `>=` alone lets it in. M8 is the route's half of the bound and M13 the query's.
- **M10:** the store already gave only his role, so the agent rows cannot show it.
- **M11:** the one row read stays the question for ever, so the fifth turn of T1 and of T11 `behind`, and the last of T5 `set_back`, still have the scene.
- **M12:** replies take places in the window; in T1 and T11 `behind` the question is gone by the second follow-up, "Try it now.". T5 `five` has two rows, T12 and T14 `deleted` three, so they stay green.
- **M14 and M16 in T12:** the node asks for the key on the held turn before the replay. The key is put on only beside a scene. A new scene (novelty 0.8) is never suppressed, so M16 leaves the four nodes with one green. The same scene is prominent by itself, so M15, M20, M22 and M33 leave T12 `unreadable` green.
- **M17 and T15 `too_long`:** the turn's own bid is gone there, so the line fits and stays.
- **M18:** the block's salience puts it ahead of the message, as on the base, and 990 no longer fits.
- **M19 and T18:** the short turn fits even half the budget with the line paid.
- **M20 and the ended call:** there the key says False, so the mutated condition is still false.
- **M21:** a bid that costs nothing always fits, so only the narrowing of an alert can cut it.
- **M22:** on a suppressed turn the route sends nothing, so only the nodes that keep the quiet line can see it.
- **M23:** the first turn of T1, T3 and T4 names something visual, so the mutated `or` asks the helper there and only the later turns go wrong; in T7 the helper is not asked, so there is no WARNING either. In T4 the key is on the second turn, as False. T8 line-text_chat stays green: without a call's mark the scene is one line, and it is cut as before.
- **M24:** the route still reads the question back from the thread, so the scene in T1 stays right, and T1 is red on the key.
- **M28:** T12 `ended` is red on the key (its scene would be quiet anyway); the other three are red on the scene. M33 is the other half. In T12 `unreadable` the key is taken out on another line, so M28 leaves it green.
- **M27 and T11 `behind`:** once the clock is put right the question is two minutes old.
- **M32:** the call has the flag and no mark, so nothing counts; T5 `set_back` and T11 before (3) ask for quiet turns and stay green.
- **T5 `set_back`:** while the clock is behind, the question is dated ahead of it (M37 and M45 let it count then). With the clock right again it is in the past, and only its place among his last four keeps it out: M6 and M11 widen or freeze that window, M42 sorts the question behind the three turns, and M46 drops those three as too old. That is why the step is fifteen minutes, longer than the ten.
- **M46** reads SQLite's own clock, which the test does not move; the three turns are dated fifteen minutes before it.
- **T7 `undated`:** the subtraction is what raises. M7 and M37 keep it; M45 takes it away, and the question then counts with no WARNING.
- **T14 `deleted`:** the mutated mark is 9, and the question and "Try it now." get the numbers 1 and 3.
- **T19 and the window:** M5 takes the third follow-up from `later_question` and the third message of `first_follow_up`. M6 gives the fourth message of `first_follow_up` the scene; in `later_question` nothing follows the third, so it stays green. With M11 the one row read is the ordinary message in `later_question` (no scene at all) and the question for ever in `first_follow_up`. With M12 the replies take places, and the second follow-up to be answered has lost the question in both.
- **T19 and the marks:** its call began on an empty thread, so the mark is 0 and M2, M8, M13 and M44 change nothing there. Its clock is steady, so M37, M42, M45 and M46 change nothing either.
- **M49:** the four rows before the message are read, one turn more than D3 allows, so it is red where M6 is.
- **M51:** the newest row by date. In T11 `behind`, "Try again." is said with the clock back, so the newest date is on "Good evening, Ezri.", the row at the mark, and nothing is left between the two. In T5 `set_back` the scenes asked for are none on those turns, so it stays green; in T7 `undated` the text sorts last, so the question is still read and its use raises once. In T20 the newest row is the third plain message, so the question is among the four.
- **T20 and the rest:** the helper returns at its first guard, so beside M3, M50 and M51 only M23, which does not need the helper to say yes, turns it red.

**Campaign of record:** one run of the whole table on C1, with the C1 tree id and the sha256 of the five product files and the test file. If one product file differs later, rerun that file's rows; if the test file differs, all. v6's campaign does not carry over: the test file differs, so the whole table runs again.

## 7. Focused commands, gate

One process at a time on a quiet host. **Run every group before the gate.** If one group passes 10 minutes, split it by file.

- **F0 (the unchanged product plus Q-25's file):** the command of section 6. 47 failed, 20 passed.
- **F1-A, the scene, the scorer, the bid and the taper (22 files):** `PY -m pytest tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py tests/test_ad1031_camera_bid.py tests/test_ad1030_salience.py tests/test_ad1032_arousal.py tests/test_ad1028_context_assembler.py tests/test_ad1029_attention_faculty.py tests/test_ad1033_cognitive_organ_protocol.py tests/test_ad1357_context_manifest.py tests/test_ad1270e2b_cognition_models.py tests/test_ad730_4_directed_federated_vision_dm.py tests/test_ad733a_vision_consumer.py tests/test_ad733c1_force_describe.py tests/test_ad978_group_perception.py tests/test_bf632_dm_recall_query.py tests/test_bf622_strip_visual_context.py tests/test_bf932_s1_scene_refresh_background.py tests/test_bf932_reply_path_timing.py tests/test_dm_camera_hook_deadline.py tests/test_bf1026_ambient_vision_live.py tests/test_bf1028_junk_vision_output_is_discarded.py tests/test_bf1086_shared_frame_bindings.py tests/test_wave171_acceptance.py -q -n 0`
- **F1-B, the call marker, the DM route and the held turn (19 files):** `PY -m pytest tests/test_ad1436_call_guidance.py tests/test_ad920_meeting_active.py tests/test_bf1023_late_call_greeting.py tests/test_ad1230_deferred_turns.py tests/test_ad1390_call_turn_stages.py tests/test_ad1378_s0_entry_points.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1192_owned_steps_dm.py tests/test_ad1360_s2b_entry_chains.py tests/test_bf289_agent_chat_empty_classification.py tests/test_ad791a_chat_threads_wiring.py tests/test_ad794_auto_name.py tests/test_ad809_personality.py tests/test_ad730_agent_chat_vision.py tests/test_ad732_vision_tier.py tests/test_ad720d2_vision_capable.py tests/test_bf813_denial_consumers.py tests/test_bf790_denial_is_not_silence.py tests/test_project_context_injection.py -q -n 0`
- **F1-C, tests that read the source of the changed files, and the structure guards (41 files):** `PY -m pytest tests/test_ad1378_s0_turn_provenance.py tests/test_ad1156_plan_mode_scope.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1343_seam_registry.py tests/test_ad1337_render_seam.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1346_admission_ticket_sinks.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_egress_census.py tests/test_ad1203_turn_provenance.py tests/test_ad1248_slice_a_crossing.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad1360_s2b_direct_producer_guard.py tests/test_bf791_bf792_bypass_egress.py tests/test_bf863_nats_handler_error_is_not_the_exception.py tests/test_ad636_llm_priority_scheduling.py tests/test_ad722_avatar_telemetry.py tests/test_ad591_quality_aware_budget.py tests/test_ad584c_scoring_rebalance.py tests/test_ad590_composite_score_floor.py tests/test_ad1164_continue_or_ask.py tests/test_ad1180_agentic_disposition.py tests/test_ad1195_durable_event_seam.py tests/test_ad1302_s1_claim_currency.py tests/test_ad1374_s1_session_notice.py tests/test_ad1374_s2b_session_trace.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1428_s2_credit_census.py tests/test_bf798_cache_replays_no_provenance.py tests/test_bf901_s2_journal_token_provenance.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1270b_seam_contracts.py tests/test_ad1324_srp_layout.py tests/test_bf925_guard_names.py tests/test_bf714_degrade_diagnosis.py tests/test_ad722b4_fleet_telemetry.py -q -n 0`
- **F1-D, the thread store and its readers (25 files):** `PY -m pytest tests/test_ad791_chat_threads.py tests/test_ad791g_main_chat_thread.py tests/test_ad792_sidebar.py tests/test_ad913_participant_management.py tests/test_ad914_group_chat_fanout.py tests/test_ad915_turn_taking_facilitator.py tests/test_ad916_chat_file_sharing.py tests/test_ad918_agent_initiated_group_chat.py tests/test_ad928_show_your_work.py tests/test_ad930_presence.py tests/test_ad933_group_chat_escalation.py tests/test_ad935_group_reactivity.py tests/test_ad986b_transcript_grounding.py tests/test_ad986d_transcript_retention.py tests/test_ad1156_plan_mode_containment.py tests/test_ad1275_sink_side_composition.py tests/test_ad1378_s0_practice_record.py tests/test_ad1378_s0_route_provenance.py tests/test_ad1378_s0_e2e.py tests/test_bf625_transcript_ranking.py tests/test_bf802_adapter_egress.py tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_bf1085_thread_store_handles.py tests/test_project_crud.py tests/test_layer_boundaries.py -q -n 0`
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

v7 touches the same five product files as v6, and changes the text of two of them (`threads/__init__.py`, `routers/agents.py`). The groups are v6's, file for file, and all four run again.

**The cost of the read (the orchestrator, once, after the mutants).** A script file in the scratch folder, a fresh folder for the database, the real `ChatThreadStore` of C1, nothing of the live vessel.
- **The property.** A turn makes at most one more connection and one more SELECT, and only when it is in a call, a fresh scene is there and its message names nothing visual. The SELECT returns every row of his from Start to the message being answered, and looks that message's row number up by its id. It is measured again because the upper end can change the plan SQLite chooses. v6's medians, on record from the orchestrator's run, were 10.7 ms (A) and 12.0 ms (B); that run is not repeated.
- **Case A.** One thread, Start, then 2,000 rows of his and 2,000 of the agent in turn, bodies of 80 characters, all dated within the last five minutes. Time `messages_after(thread, mark, role="captain", through=last)` 30 times, with `last` the id of his newest row, and take the median. Record the number of statements and rows (one, and 2,000).
- **Case B.** The same with 20,000 older rows in the thread before Start. No index holds a thread's row numbers in order (`idx_messages_thread` is `thread_id, created_at`), so SQLite may walk all of the thread's index entries on each read (v6's plan: that index, then a temporary sort). It may now walk the row numbers between the two ends instead; then the rows other threads got during the call are walked too. Record `EXPLAIN QUERY PLAN` for A and B.
- **Unacceptable: a median above 25 ms in A or B.** The route reads the store on the event loop, so this time stops everything else. The number is this contract's choice, not a measured budget; a call with one message of his every ten seconds holds 360 in an hour.
- **Then:** stop and come back to the Architect. The amendment would let the query leave the work items out itself and return the newest four: `... AND rowid > ? AND COALESCE(json_extract(metadata, '$.source'), '') <> 'work_item_dispatch' ORDER BY rowid DESC LIMIT 4`. It still uses no date. A date in the query, or a limit that counts work items, is not a way out: that brings N6 or F3 back.
- **Where the number goes:** one sentence of the PR paragraph (section 10).

**The census behind F1 (from the test side, Grep over `tests/`, 2026-12-25).**

| Pattern | What it found |
|---|---|
| `suppress_visual_injection`, `visual_reference_score`, `_visual_scene`, `_visual_novelty`, `_visual_summary`, `camera_scene`, `camera_recessive`, `camera_novelty`, `visual_injection` | 60 lines in 5 files, all in F1-A: `test_ad1031_camera_bid.py` (the one that pins the scorer and the taper), `test_ad1032_arousal.py`, `test_ad1270e2b_cognition_models.py`, `test_ad1357_context_manifest.py`, `test_ad730_4_directed_federated_vision_dm.py` |
| `_AMBIENT_SOURCES`, `camera_scene_ambient`, `token_cost`, `.pin` (new in v3) | of 42 files the ones about attention bids are `test_ad1028_context_assembler.py`, `test_ad1029_attention_faculty.py`, `test_ad1031_camera_bid.py`, `test_ad1032_arousal.py`, `test_ad1357_context_manifest.py`, all in F1-A; the others use the words for pinned knowledge, turn costs or thread pins |
| `mark_live_call`, `_fan_one_round`, `project_store`, `_visual_scene` (new in v3) | 45 files; the group round and the project store are not touched, and their main readers are in F1-B and F1-D (`test_project_context_injection.py`, `test_ad914`, `test_ad916`, `test_ad933`, `test_ad935`, `test_project_crud.py`); the gate runs the rest |
| `Current Visual Context`, `Live camera`, `get_or_create_working_memory`, `force_describe_current_frame`, `is_live_call`, `LIVE_CALL_PARAM`, `live_call`, `cognitive.salience` | 54 files. Those that go through the DM route, the bid, the scorer or the marker are in F1-A and F1-B; the rest test the consumer, its store, the group round or the attachment store, which this diff does not touch (the gate runs them) |
| `agent_chat(`, `/api/agent/`, `routers.agents`, `_build_user_message`, `AttentionBid` | 175 files, most of them other endpoints of the router; the DM route's own are in F1-B |
| `routers/agents.py`, `cognitive_agent.py`, `salience.py` as text | F1-C holds the ones that read the two source files or a census of them. No test names `salience.py` |
| `meeting_active` | 5 files: `test_ad920_meeting_active.py`, `test_ad1436_call_guidance.py`, `test_ad1156_plan_execute_mode.py` (F1-B), `test_ad930_presence.py`, `test_ad1156_plan_mode_containment.py` (F1-D), and the store census data. Each reads one key; none compares the whole metadata after a call began |
| `live_call.py`, `cognitive/live_call` as text | none; `test_ad1436_call_guidance.py` imports the module and refuses a number in `CALL_GUIDANCE`, which stays as it is |
| `threads/__init__.py`, `src/probos/threads` as text | `test_ad1346_admission_service.py:672` (the import of the admission package), `test_ad1346_admission_store_census.py:161-162` and its data (writers by name: `set_meeting_active` is listed, and no writer is added), `test_bf791_bf792_bypass_egress.py:351-357` (the one sink), `test_ad791a_chat_threads_wiring.py:421` (the module's docstring), `test_ad933_group_chat_escalation.py:315, 746, 831` (the path of the class) |
| `list_messages` | 56 files. v6 does not touch that method; the store's own tests and the main readers stay in F1-D as neighbours of the new one |
| `camera_scene_bid_enabled`, `mark_live_call`, `metadata_readable`, `could not read thread` (new in v4, on `b4e96d1c6`) | `test_ad1031_camera_bid.py:82` and `test_ad1270e2b_cognition_models.py:84` (F1-A), `test_ad1156_plan_mode_containment.py:536, 546, 604` (F1-D). No test calls `mark_live_call` by name or pins the AD-1436 warning; no `ui/` source names `PROGRESS.md` or the ledger |
| `inspect.getsource(` with `agents`, `agent_chat`, `threads` or `ChatThreadStore`; `import agents as`; `threads_module.__file__` (new in v5, on `b4e96d1c6`) | whole source of `routers/agents.py`: `test_ad1203_turn_provenance.py:219, 281` (F1-C), `test_ad1230_deferred_turns.py:576`, `test_bf289_agent_chat_empty_classification.py:43` (F1-B), `test_bf714_degrade_diagnosis.py:214-219` (counts three texts, none of them in this diff; added to F1-C). One function of it: `test_ad791a_chat_threads_wiring.py:447`, `test_bf289...:32, 41, 98` (F1-B), `test_ad722b4_fleet_telemetry.py:261` (another function; added to F1-C). Source of `threads/__init__.py`: `test_bf1085_thread_store_handles.py:146` (every connection goes through the store's helper, as before; F1-D) |
| `set_meeting_active` (new in v5) | `test_ad920_meeting_active.py`, `test_ad1436_call_guidance.py`, `test_ad1156_plan_execute_mode.py` (F1-B) and the store census data, `ad1346_store_census.py:284`, which lists it as a writer of `chat_threads`: still its one written table |
| `metadata ==`, `metadata) ==` | work items and crew-session rooms; none after a call began |
| `list_messages(` with `role=` or `since=`, over several lines too; `messages_after`; `live_call_started`; `meeting_started` (new in v6, on `e79f9eee6`) | none in `tests/`. So no test depends on the two arguments v5 added, and Q-25's file is the only one that will name the new ones |
| `threads/__init__`, `probos/threads`, `getsource(` of the store, `routers/agents.py`, `"agents.py"`, `import agents` (again in v6, on `e79f9eee6`) | 42 files. Those that read the source of one of the two files are in F1-A to F1-D. Nine are in no group, and none of them reads the source: `test_ad948_group_intent_tag_strip.py`, `test_bf1052_crew_record_agency_level.py` and `test_bf266_vision_context_folding.py` name the path in a docstring; `test_ad724_dm_hardening.py`, `test_ad1198_transfer_recheck.py`, `test_ad1259_one_source_of_truth.py`, `test_ad1260_wellness_domain.py`, `test_ad1343_stop_crossing.py` and `test_ad1346_admission_shadow_routing.py` import the router for other functions. The gate runs them. The test file #2271 added names neither file |
| `chat_thread_messages` in `tests/` and `scripts/` (new in v6) | `test_ad1274_report_off_loop.py:94` (its own insert), `test_ad791a_chat_threads_wiring.py:198` (the column names, unchanged), `test_ad1275_sink_side_composition.py:9` (a docstring; F1-D), `test_bf918_tts_retention.py:330` (a table of its own); no script |
| `_thread_store.append_message`, `append captain message failed`, `log the captain side`, `AD-791a: append` (new in v7, on `d679306bd`) | no test names the route's append block as text (`test_project_crud.py:108` and `approval_ui_bridge.py:529` call the store itself). `test_ad791a_chat_threads_wiring.py:461` (F1-B) asks only that `append_message` stands in the route's source, and `test_bf791_bf792_bypass_egress.py:375` (F1-C) looks for `.append_message(` by module; both hold with the result kept |

No test pins that a message with `holding`, `in my hand` or `describe it` is not visual: `test_visual_reference_score_negative` and its word-boundary neighbour hold six texts, and Q-2's pattern matches none.

**Gate (main session):** one full canonical broad gate over all three commits, `PY scripts/run_test_gate.py --label bf-1028-s2 --receipt logs/gates/bf-1028-s2.receipt.json`, at the count **Gate workers** sets. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md`).

## 8. Review brief (GPT Diff Reviewer)

Round 7 is one **delta review** against v6's candidate, as the round-six decision grants it: the delta touches product code. The reviewer reports everything. The orchestrator sorts it by that decision: a P1, a regression, or anything of ordinary reach goes to a new decision; the rest is recorded on #1963. If the candidate is ready, it goes straight to the gate. No second redesign is allowed.

"Item #1963 (BF-1028), slice 2, round seven: a DELTA review of v6 to v7, over three commits (contract, change, trackers). In a 1:1 video call the DM route sends the full camera scene with the Captain's next three messages after a question about what he shows. Compare with v6's candidate, tree `bdfc7218b85c2067d439b454747c2f1b768a9160`. The base moved from main `e79f9eee6` to `d679306bd` in between; that merge (#2272: `ui/`, one architecture page, one prompt, the tracker and ledger files) is not under review. What changed: the read of his messages now ends at the message being answered, where v6 read to the newest one. The lines. `threads/__init__.py`: 1639-1653 (`messages_after` gains the required `through`, and its SELECT a second row bound). `routers/agents.py`: 2975-3003 (`_visual_ask_still_counts` gains `current`; None means that the turn stored no message), 3265-3268 (the append's result is kept in `_captain_row`), 3703-3705 (it is passed on). No other product line differs from v6. Tests: two new functions, three nodes, `test_a_turn_answered_late_keeps_its_place_among_the_captains_messages[later_question]` and `[first_follow_up]`, and `test_a_turn_whose_message_was_not_stored_has_no_follow_through`; two imports; no other test changed. Claims: the header, D3, D4, D5 and D10 and section 4 of the contract, one clause each in `PROGRESS.md`, `DECISIONS.md` and the PR paragraph. The callers: `messages_after` is called by `_visual_ask_still_counts` alone, at `routers/agents.py:2990`; that helper by the DM route's decision alone, at `:3703`, also for a direct message that names a room's thread (`:3138-3146`); the append is the route's own, for every message that is no slash command and no system trigger. Between the append and the decision the route can wait for the targeted lookup (off by default) and for attachments (`:3304-3529`). The finding this answers is N13 of round 6; N9 to N12 and all earlier findings are answered and not under review again. Report every finding you have, whatever its severity or reach; they are sorted afterwards. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, whether v6 did the same, and a size tag where it applies. Verify these properties. (a) A turn's follow-through depends only on the Captain's messages stored in the running call up to and including its own; messages stored later change nothing in it, in whatever order the turns finish. (b) In each call at most the next three messages of his after a visual question, in the order he sent them, carry the full scene because of it, and each of those three gets it whichever finishes first, if the question is at most ten minutes old when its own route decides. (c) When turns do not overlap, every scene and key is what v6 gives, on both reply paths. (d) A turn that stored no message of his (a system trigger, an append that raised, an append that returned None) reads nothing for this, carries no key, logs no BF-1028 WARNING, and is weighed and answered as on the base. (e) Keeping the append's result changes neither the append, nor its one AD-791a warning, nor anything else the route does. (f) The two row bounds, the role and the order stand in one SELECT, with its parameters in the right places; a message id the table does not hold gives no rows; no date is in the query. (g) A read that fails still costs one WARNING and the follow-through, not the reply and not a scene the base would have shown. (h) Each of the three nodes fails or passes on the base and on v6 as section 5 of the contract says, for the reason it gives, and neither overlap node depends on timing. (i) The changed text in the contract, the trackers and the PR paragraph claims no more than the diff does and carries the commit date. Intended effects: a question's age is taken when the route decides, so a slow attachment can carry it past ten minutes and that turn then has no scene; a late turn keeps the call it was sent in, because the route reads the thread when the message comes in; a later message can be answered before an earlier one, as on the base; the read returns every row of his from Start to the message being answered, and section 7 of the contract says how its cost is measured and what is too much. Out of scope: everything whose code is the same as in v6 (the call's mark, the salience test, the scene bid beside the budget, the held turn and its key, the group round, the page), the vision-health alert, the model reload, the novelty score, the group round's own scene, the main-chat mention, any file under `ui/`. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 9. Implementation

### Q-1: `src/probos/cognitive/salience.py` (base `:34-35`, `__all__`)

SEARCH:
```python
    "visual_reference_score",
]
```
REPLACE:
```python
    "visual_reference_score",
    "visual_ask",
    "VISUAL_FOLLOW_THROUGH_TURNS",
    "VISUAL_FOLLOW_THROUGH_SECONDS",
]
```

### Q-2: `src/probos/cognitive/salience.py` (base `:173`, the narrow test goes under the token pattern)

SEARCH:
```python
_VISUAL_TOKEN_RE = re.compile(r"[a-z]+")
```
REPLACE:
```python
_VISUAL_TOKEN_RE = re.compile(r"[a-z]+")

# BF-1028 S2 (#1963): in a live call, for how many of the Captain's next messages a visual question still speaks ("Try it
# now" names nothing visual), and for how long at most.
VISUAL_FOLLOW_THROUGH_TURNS = 3
VISUAL_FOLLOW_THROUGH_SECONDS = 600.0

# Asking what is seen, or saying that something is shown, held or worn. Narrower than the word list above on purpose:
# "I see", "looks good" and "how is the hull holding up" are ordinary talk and match nothing here.
_VISUAL_ASK_RE = re.compile(
    r"\b(?:"
    r"(?:do|can|could) you see"
    r"|what you (?:can )?see"
    r"|(?:see|look at) (?:this|what i)"
    r"|look at (?:me|my)"
    r"|in my (?:left |right |other )?hands?"
    r"|(?:i['\u2019]?m|i am|am i) (?:holding|wearing|showing)"
    r"|hold(?:ing)? (?:this|it|one) up"
    r"|describe (?:this|it)"
    r"|behind me"
    r"|camera"
    r"|on (?:the |my |your )?screen"
    r")\b"
)


def visual_ask(text: str) -> bool:
    """BF-1028 S2 (#1963): whether ``text`` asks about what the camera shows, so that plain follow-ups are about it too.

    Pure, like :func:`visual_reference_score`, which accepts every text this accepts and also any passing visual word.
    """
    return isinstance(text, str) and _VISUAL_ASK_RE.search(text.lower()) is not None
```

### Q-3: `src/probos/cognitive/salience.py` (base `:198`, `visual_reference_score`)

SEARCH:
```python
    tokens = set(_VISUAL_TOKEN_RE.findall(lowered))
```
REPLACE:
```python
    if visual_ask(lowered):
        return 1.0
    tokens = set(_VISUAL_TOKEN_RE.findall(lowered))
```

### Q-4: `src/probos/cognitive/live_call.py` (base `:27`, the second key)

SEARCH:
```python
LIVE_CALL_PARAM = "live_call"
```
REPLACE:
```python
LIVE_CALL_PARAM = "live_call"
# BF-1028 S2 (#1963): set beside it by the DM route. True: an earlier visual question of the call speaks for the turn.
# False: it did, and the call ended while the turn was held. Absent: no such question, or the call's state could not be read.
VISUAL_FOLLOW_THROUGH_PARAM = "_visual_follow_through"
```

### Q-5: `src/probos/cognitive/live_call.py` (base `:62`, the start of the call goes above this function)

Main text matched: the `def` line of `mark_live_call`, as in v5. v5 text it replaces: the function `live_call_started_at`, which returned a float.

SEARCH:
```python
def mark_live_call(params: MutableMapping[str, Any], thread: Any) -> None:
```
REPLACE:
```python
def live_call_started_after(thread: Any) -> int | None:
    """BF-1028 S2 (#1963): the row number of the thread's newest message when its live call began, 0 if it had none.

    None outside a call, and for a call whose start was not stored (one that was running before the store kept it).
    """
    after = thread.metadata.get("meeting_started_after") if is_live_call(thread) else None
    return after if type(after) is int else None


def mark_live_call(params: MutableMapping[str, Any], thread: Any) -> None:
```

### Q-6: `src/probos/cognitive/live_call.py` (base `:71`, a held turn whose call ended)

SEARCH:
```python
        params.pop(LIVE_CALL_PARAM, None)
```
REPLACE:
```python
        params.pop(LIVE_CALL_PARAM, None)
        # BF-1028 S2 (#1963): a question of a call that ended speaks for no turn after it. A thread that could not be read
        # does not say that the call ended, so its turn is weighed as if there had been no question.
        if thread is None:
            params.pop(VISUAL_FOLLOW_THROUGH_PARAM, None)
        elif VISUAL_FOLLOW_THROUGH_PARAM in params:
            params[VISUAL_FOLLOW_THROUGH_PARAM] = False
```

### Q-7: `src/probos/cognitive/live_call.py` (base `:82`, `__all__`)

Main text matched: the one-line `__all__`, as in v5. v5 text it replaces: the name `live_call_started_at` in it.

SEARCH:
```python
__all__ = ["CALL_GUIDANCE", "LIVE_CALL_PARAM", "is_live_call", "live_call_block", "mark_live_call"]
```
REPLACE:
```python
__all__ = [
    "CALL_GUIDANCE", "LIVE_CALL_PARAM", "VISUAL_FOLLOW_THROUGH_PARAM", "is_live_call", "live_call_block",
    "live_call_started_after", "mark_live_call",
]
```

### Q-8: `src/probos/threads/__init__.py` (base `:499`, the docstring of `set_meeting_active`)

Main text matched: the docstring line below, as in v5. v5 text it replaces: the sentence on `meeting_started_at`, "the time at Start, or just after the Captain's last message if that is later".

SEARCH:
```python
        the key entirely (clean "not in a meeting"). The read-modify-
```
REPLACE:
```python
        the key entirely (clean "not in a meeting"). BF-1028 S2 (#1963):
        ``meeting_started_after`` comes and goes with it: the row number of
        the thread's newest message at Start. The read-modify-
```

### Q-9: `src/probos/threads/__init__.py` (base `:522`, a call begins)

Main text matched: the one line that sets the flag, as in v5. v5 text it replaces: from the comment "No message the Captain stored before Start counts" to `existing["meeting_started_at"] = now if last is None else max(now, math.nextafter(last, math.inf))`: the `MAX(created_at)` query, the clock call and the clamp. The `if` around it stays.

SEARCH:
```python
                    existing["meeting_active"] = True
```
REPLACE:
```python
                    if existing.get("meeting_active") is not True:  # BF-1028 S2: a Start on a running call keeps its start
                        # The thread's newest message, by row number. Rows are only added, and removed only with their
                        # thread, so every later message has a larger number, whatever the clock says. It has to be this
                        # thread's own: SQLite can give the numbers of another thread's deleted rows out again.
                        existing["meeting_started_after"] = conn.execute(
                            "SELECT COALESCE(MAX(rowid), 0) FROM chat_thread_messages WHERE thread_id = ?",
                            (thread_id,),
                        ).fetchone()[0]
                    existing["meeting_active"] = True
```

### Q-10: `src/probos/threads/__init__.py` (base `:524`, a call ends)

Main text matched: the one line that removes the flag, as in v5. v5 text it replaces: `existing.pop("meeting_started_at", None)`.

SEARCH:
```python
                    existing.pop("meeting_active", None)
```
REPLACE:
```python
                    existing.pop("meeting_active", None)
                    existing.pop("meeting_started_after", None)
```

### Q-11: `src/probos/threads/__init__.py` (base `:1628`, the new method goes above `count_messages`)

Main text matched: the `def` line of `count_messages`, as in v6. v6 text it replaces: the signature (it gains `through`), the docstring and the SELECT (it gains the upper end, first after the thread).

SEARCH:
```python
    def count_messages(self, thread_id: str, *, role: str) -> int:
```
REPLACE:
```python
    def messages_after(self, thread_id: str, after: int, *, role: str, through: str) -> list[ChatThreadMessage]:
        """BF-1028 S2 (#1963): the messages of ``role`` stored after row ``after``, up to and including message ``through``.

        In the order they were stored; none if that message is gone. ``after`` is ``metadata.meeting_started_after`` of a
        running call. No date is read here, so a clock that was set back moves no message and leaves none out. Every one
        between the two is returned: a limit here would count work items too.
        """
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT * FROM chat_thread_messages WHERE thread_id = ? "
                "AND rowid <= (SELECT rowid FROM chat_thread_messages WHERE id = ?) "
                "AND role = ? AND rowid > ? ORDER BY rowid",
                (thread_id, through, role, after),
            ).fetchall()
        return [_row_to_message(r) for r in rows]

    def count_messages(self, thread_id: str, *, role: str) -> int:
```

### Q-12: `src/probos/routers/agents.py` (base `:3233-3236`, the turn keeps the message it stores)

Main text matched: the last comment line above the append, the `if`, the `try` and the call. New in v7; the number was free in v6.

SEARCH:
```python
    # agent's greeting reply lands in the transcript.
    if _thread_store is not None and thread is not None and not req.system_trigger:
        try:
            _thread_store.append_message(
```
REPLACE:
```python
    # agent's greeting reply lands in the transcript.
    _captain_row = None  # BF-1028 S2: the message this turn stored; later ones can be stored before this turn is answered
    if _thread_store is not None and thread is not None and not req.system_trigger:
        try:
            _captain_row = _thread_store.append_message(
```

### Q-13: `src/probos/routers/agents.py` (base `:47`, the import)

Main text matched: the import line, as in v5. v5 text it replaces: the name `live_call_started_at` in it.

SEARCH:
```python
from probos.cognitive.live_call import mark_live_call  # AD-1436
```
REPLACE:
```python
from probos.cognitive.live_call import VISUAL_FOLLOW_THROUGH_PARAM, live_call_started_after, mark_live_call  # AD-1436
```

### Q-14: `src/probos/routers/agents.py` (base `:2975`, the helper goes above this function)

Main text matched: the `def` line of `_unheard_greeting`, as in v6. v6 text it replaces: the signature (it gains `current`), the docstring's second paragraph (one line longer), the line that sets `after`, and the call of `messages_after`. The rest, with the handler and its WARNING, is v6's.

SEARCH:
```python
def _unheard_greeting(agent_id: str, callsign: str, thread: Any) -> dict[str, Any]:
```
REPLACE:
```python
def _visual_ask_still_counts(store: Any, thread: Any, current: Any) -> bool:
    """BF-1028 S2 (#1963): whether one of the Captain's last messages in this live call asked about what he shows.

    "Try again" and "Try it now" follow such a question and name nothing visual themselves. His messages are read in the
    order they were stored, from the start of the running call up to ``current``, the one being answered: what he says
    while it waits for its attachment belongs to later turns. The clock says only how old a question is. A work item an
    agent wrote is stored under his role too (AD-839) and is left out. False outside a call, for a call whose start was
    not stored, for a turn that stored no message, and when the thread or one of those questions cannot be used.
    """
    from probos.cognitive.salience import VISUAL_FOLLOW_THROUGH_SECONDS, VISUAL_FOLLOW_THROUGH_TURNS, visual_ask

    after = live_call_started_after(thread) if current is not None else None
    if after is None:
        return False
    try:
        rows = store.messages_after(thread.id, after, role="captain", through=current.id)
        said = [row for row in rows if (row.metadata or {}).get("source") != "work_item_dispatch"]
        now = time.time()
        return any(
            visual_ask(row.body) and 0 <= now - row.created_at <= VISUAL_FOLLOW_THROUGH_SECONDS
            for row in said[-(VISUAL_FOLLOW_THROUGH_TURNS + 1):]
        )
    except Exception:
        logger.warning(
            "BF-1028: could not read or use thread=%s for a visual question in the Captain's last messages; the camera scene "
            "is weighed on this message alone",
            thread.id, exc_info=True,
        )
        return False


def _unheard_greeting(agent_id: str, callsign: str, thread: Any) -> dict[str, Any]:
```

### Q-15: `src/probos/routers/agents.py` (base `:3562`, the captured values)

SEARCH:
```python
    _visual_summary_for_bid: str = ""
```
REPLACE:
```python
    _visual_summary_for_bid: str = ""
    _visual_follow_through: bool = False  # BF-1028 S2: an earlier visual question of this call speaks for this turn
```

### Q-16: `src/probos/routers/agents.py` (base `:3668-3669`, the decision)

SEARCH:
```python
                        _suppress = suppress_visual_injection(
                            referenced=visual_reference_score(req.message) > 0.0,
```
REPLACE:
```python
                        _visual_referenced = visual_reference_score(req.message) > 0.0
                        # BF-1028 S2: read only when this message names nothing visual itself.
                        _visual_follow_through = not _visual_referenced and _visual_ask_still_counts(
                            _thread_store, thread, _captain_row
                        )
                        _suppress = suppress_visual_injection(
                            referenced=_visual_referenced or _visual_follow_through,
```

### Q-17: `src/probos/routers/agents.py` (base `:3730`, the params)

SEARCH:
```python
        _params["_visual_summary"] = _visual_summary_for_bid
```
REPLACE:
```python
        _params["_visual_summary"] = _visual_summary_for_bid
        if _visual_follow_through:
            _params[VISUAL_FOLLOW_THROUGH_PARAM] = True  # BF-1028 S2: the agent scores this message alone
```

### Q-18: `src/probos/cognitive/cognitive_agent.py` (base `:34`, the import)

SEARCH:
```python
from probos.cognitive.live_call import live_call_block  # AD-1436
```
REPLACE:
```python
from probos.cognitive.live_call import LIVE_CALL_PARAM, VISUAL_FOLLOW_THROUGH_PARAM, live_call_block  # AD-1436
```

### Q-19: `src/probos/cognitive/cognitive_agent.py` (base `:11138-11139`, the DM path's `_emit`)

SEARCH:
```python
                zone_floor: int | None = None,
            ) -> None:
```
REPLACE:
```python
                zone_floor: int | None = None,
                beside_budget: bool = False,
            ) -> None:
```

### Q-20: `src/probos/cognitive/cognitive_agent.py` (base `:11149-11150`, the bid)

SEARCH:
```python
                    token_cost=estimate_tokens(text),
                    # AD-1031: an explicit zone_floor (the camera-scene bid)
```
REPLACE:
```python
                    # BF-1028 S2 (#1963): a bid beside the budget is always kept and takes nothing from the others.
                    token_cost=0 if beside_budget else estimate_tokens(text),
                    pin=beside_budget,
                    # AD-1031: an explicit zone_floor (the camera-scene bid)
```

### Q-21: `src/probos/cognitive/cognitive_agent.py` (base `:11437-11439`, the call and the reference)

SEARCH:
```python
                _referenced = visual_reference_score(
                    params.get("captain_message", "")
                ) > 0.0
```
REPLACE:
```python
                # BF-1028 S2 (#1963): in a live call a tight budget never cuts the scene, and the scene pushes nothing
                # else out, the Captain's words least of all. Only a 1:1 turn brings ``_visual_scene``, so a group
                # round competes as before.
                _on_call = params.get(LIVE_CALL_PARAM) is True
                # A visual question of the call speaks for this turn (True), or did until the call ended while the turn
                # was held (False): then the scene it carries is one quiet line, whatever it scored when it was taken.
                _after_call = params.get(VISUAL_FOLLOW_THROUGH_PARAM) is False
                _referenced = (_on_call and params.get(VISUAL_FOLLOW_THROUGH_PARAM) is True) or visual_reference_score(
                    params.get("captain_message", "")
                ) > 0.0
```

### Q-22: `src/probos/cognitive/cognitive_agent.py` (base `:11447`, what makes the scene prominent)

SEARCH:
```python
                _prominent = _referenced or _changed or _visual_task
```
REPLACE:
```python
                _prominent = not _after_call and (_referenced or _changed or _visual_task)
```

### Q-23: `src/probos/cognitive/cognitive_agent.py` (base `:11457`, the full block)

SEARCH:
```python
                        zone_floor=_CAMERA_PROMINENT_ZONE_FLOOR,
```
REPLACE:
```python
                        zone_floor=_CAMERA_PROMINENT_ZONE_FLOOR,
                        beside_budget=_on_call,
```

### Q-24: `src/probos/cognitive/cognitive_agent.py` (base `:11468`, the quiet line)

SEARCH:
```python
                        zone_floor=_CAMERA_RECESSIVE_ZONE_FLOOR,
```
REPLACE:
```python
                        zone_floor=_CAMERA_RECESSIVE_ZONE_FLOOR,
                        beside_budget=_on_call,
```

### Q-25: `tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py` (new file)

```python
"""BF-1028 slice 2 (#1963): in a call, a visual question speaks for the Captain's next few turns, and the quiet default holds.

The route tests run the production chain of ``tests/test_ad1378_s0_e2e.py``: the real ``agent_chat`` route, thread store, bus,
agent, sanity gate and reply pipeline, and for the replay the real held-turn queue and its startup wiring. Only the model is
scripted, and the assertions read the request it was sent. The camera is two observations in the agent's real working memory, with
the novelty the can frames had on 2026-11-29. The budget tests compose the real ``AttentionFaculty`` with a budget the configuration
accepts. Names the change adds are imported inside the tests, so the file collects on the base.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.attention import estimate_tokens
from probos.config_models.cognition import AttentionConfig
from probos.perception import consumer as consumer_module
from probos.perception.consumer import get_or_create_working_memory
from probos.perception.working_memory import VisionObservation
from probos.routers import chat as chat_module
from probos.routers.agents import agent_chat
from probos.routers.thread_fanout import _fan_one_round
from probos.threads import ChatThreadStore, ProjectStore
from tests.test_ad1031_camera_bid import _dm_obs, _make_on_agent, _render_scene
from tests.test_ad1357_context_manifest import _OneReply
from tests.test_ad1378_s0_e2e import ScriptedLLM, Vessel
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, workers  # noqa: F401  (``workers`` is requested by name)

_CAN = "A person holds a can of sparkling grapefruit drink up to the camera."
_BLOCK = "--- Current Visual Context ---"
_LINE = "[Live camera]"
_KEY = "_visual_follow_through"
_ASK = "What am I holding in my hand?"
_REPLIES = (
    "Quiet so far, Captain.", "Still quiet down here.", "Nothing new since we spoke.", "The crew is in good spirits.",
    "All is well tonight.",
)
_AN_HOUR = 3600.0


class _Clock:
    """The thread store's clock: always moves forward, and can be set back, or ahead, to write an earlier or a later row."""

    def __init__(self) -> None:
        self.back = 0.0
        self._start = time.time() - 1.0  # behind the ship's clock, so that its ticks do not pass it
        self._count = 0

    def __call__(self) -> float:
        self._count += 1
        return self._start - self.back + self._count * 0.001


def _one_clock(clock: _Clock, monkeypatch: pytest.MonkeyPatch) -> None:
    """From here on the ship's clock is set back and put right together with the store's."""
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() - clock.back)


def _seen(novelty: float) -> VisionObservation:
    return VisionObservation(timestamp=time.time(), attachment_ref="sha-can", description=_CAN, novelty_score=novelty)


async def _vessel(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, *, call: bool = True, suppress_below: float = 0.15,
) -> tuple[Vessel, _Clock]:
    """A vessel whose agent has just seen the can twice, in a scene that hardly changed; in a call that began an hour ago unless told otherwise."""
    monkeypatch.setattr(consumer_module, "_WORKING_MEMORIES", {})
    monkeypatch.setattr(consumer_module, "_WM_STORE", None)
    vessel = await Vessel.build(tmp_path, workers)
    clock = _Clock()
    vessel.threads = vessel.runtime.chat_thread_store = ChatThreadStore(tmp_path / "threads.db", clock=clock)
    vessel.runtime.config.perception.enabled = True
    vessel.runtime.config.memory.attention.camera_recessive_suppress_threshold = suppress_below
    clock.back = _AN_HOUR
    vessel.threads.set_meeting_active(vessel.thread_id, call)
    clock.back = 0.0
    ring = get_or_create_working_memory(vessel.agent_id)
    for novelty in (0.08, 0.06):
        ring.append(_seen(novelty))
    return vessel, clock


def _sent(request: Any) -> str:
    return (request.prompt or "") + json.dumps(request.messages or [], default=str)


def _shown(requests: list[Any]) -> list[str]:
    """What each request holds of the scene: the ``full`` block, the quiet ``line`` or ``none``."""
    found = []
    for request in requests:
        text = _sent(request)
        full, line = _BLOCK in text, _LINE in text
        assert not (full and line)
        assert (_CAN in text) is (full or line)
        found.append("full" if full else "line" if line else "none")
    return found


def _model(path: str, turns: int) -> Any:
    return ScriptedLLM(*_REPLIES[:turns]) if path == "agentic" else _OneReply(_REPLIES[0])


async def _connected(vessel: Vessel, path: str, turns: int) -> tuple[Any, Any]:
    """The model and the agent, on the agentic path or the single pass."""
    model = _model(path, turns)
    agent = await vessel.connect(model)
    vessel.runtime.config.dm_agentic.enabled = path == "agentic"
    return model, agent


async def _on_a_budget(vessel: Vessel, path: str, **options: Any) -> tuple[Any, Any]:
    """The model and the agent for one turn, with the smallest budget the configuration accepts and the real faculty deciding."""
    vessel.runtime.config.memory.attention = AttentionConfig(
        enabled=True, token_budget=1000, camera_recessive_suppress_threshold=0.0, **options,
    )
    model, agent = await _connected(vessel, path, 1)
    agent._compose_attention_organ()
    assert agent._active_attention_faculty() is not None  # premise: the real faculty decides
    return model, agent


async def _turns(vessel: Vessel, *steps: str | Callable[[], object], path: str = "agentic") -> list[str]:
    """The Captain says each text of ``steps`` through the real route, and each callable runs in its place; what the model was shown."""
    said = [step for step in steps if isinstance(step, str)]
    model, _agent = await _connected(vessel, path, len(said))
    for step in steps:
        if isinstance(step, str):
            await vessel.chat(model, step)
        else:
            step()
    assert len(model.requests) == len(said)  # premise: one request for each turn
    return _shown(model.requests)


# --- the follow-through -------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["agentic", "single_pass"])
async def test_plain_follow_ups_to_a_visual_question_carry_the_full_scene(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, path: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    shown = await _turns(
        vessel, _ASK, "Try again.", "Try it now.", "Once more, please.", "How goes the day?", path=path,
    )
    assert shown == ["full", "full", "full", "full", "none"]
    params = [intent.params for intent in vessel.delivered]
    assert [turn.get("live_call") for turn in params] == [True] * 5  # premise: every turn was in the call
    assert [turn.get(_KEY) for turn in params] == [None, True, True, True, None]


@pytest.mark.parametrize(("suppress_below", "wanted"), [(0.15, "none"), (0.0, "line")], ids=["suppressed", "one_line"])
async def test_an_unchanged_scene_on_ordinary_call_turns_stays_quiet(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, suppress_below: float, wanted: str,
) -> None:
    # The BF-632 guard the Captain asked for on #1963: a call by itself never makes the scene prominent.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, suppress_below=suppress_below)
    shown = await _turns(vessel, "How goes the day?", "And the evening?", "Any news from the crew?", "Thank you, Ezri.")
    assert shown == [wanted] * 4


async def test_an_ordinary_see_does_not_start_a_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    assert await _turns(vessel, "I see what you mean.", "How goes the day?") == ["full", "none"]


@pytest.mark.parametrize(("suppress_below", "wanted"), [(0.15, "none"), (0.0, "line")], ids=["suppressed", "one_line"])
async def test_a_text_chat_has_no_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, suppress_below: float, wanted: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, call=False, suppress_below=suppress_below)
    reads: list[str] = []

    def _read(thread_id: str, *_args: Any, **_options: Any) -> list[Any]:
        reads.append(thread_id)
        return []

    monkeypatch.setattr(vessel.threads, "messages_after", _read, raising=False)
    assert await _turns(vessel, "Can you see this?", "Try it now.") == ["full", wanted]
    assert [_KEY in intent.params for intent in vessel.delivered] == [False, False]
    assert reads == []  # outside a call the thread is not read for this


@pytest.mark.parametrize(
    ("seconds_ago", "wanted"), [(300.0, "full"), (700.0, "none"), (-120.0, "none")],
    ids=["five_minutes_ago", "past_ten_minutes", "ahead_of_the_clock"],
)
async def test_a_visual_question_counts_for_ten_minutes(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, seconds_ago: float, wanted: str,
) -> None:
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch)
    clock.back = seconds_ago
    vessel.say("captain", "Can you see this?")
    clock.back = 0.0
    assert await _turns(vessel, "Good evening, Ezri.") == [wanted]


async def test_a_clock_set_back_in_a_call_gives_no_extra_turn(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The three turns are dated before the question, and by more than ten minutes. They were still said after it, so they use
    # it up: neither their order nor their number may come from a date.
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch)
    _one_clock(clock, monkeypatch)
    shown = await _turns(
        vessel, "Can you see this?", lambda: setattr(clock, "back", 900.0), "Try again.", "Try it now.", "Once more, please.",
        lambda: setattr(clock, "back", 0.0), "How goes the day?",
    )
    assert shown == ["full", "none", "none", "none", "none"]


@pytest.mark.parametrize("before", ["text_chat", "last_call", "last_call_clock_set_back"])
async def test_a_visual_question_from_before_the_call_does_not_count(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, before: str,
) -> None:
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch, call=before != "text_chat")

    def _a_new_call() -> None:
        vessel.say("captain", "Can you see this now?")  # his last words before Start, with no reply after them
        vessel.threads.set_meeting_active(vessel.thread_id, False)
        clock.back = 120.0 if before == "last_call_clock_set_back" else 0.0
        vessel.threads.set_meeting_active(vessel.thread_id, True)
        clock.back = 0.0

    assert await _turns(vessel, "Can you see this?", _a_new_call, "Good evening, Ezri.") == ["full", "none"]
    params = vessel.delivered[-1].params
    assert params.get("live_call") is True and _KEY not in params


async def test_a_question_asked_while_the_clock_is_behind_counts_in_its_own_call(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The question is dated before the last call's last message, and it is a question of this call all the same.
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch)
    _one_clock(clock, monkeypatch)
    vessel.say("captain", "Good evening, Ezri.")

    def _a_new_call_with_the_clock_back() -> None:
        clock.back = 120.0
        vessel.threads.set_meeting_active(vessel.thread_id, False)
        vessel.threads.set_meeting_active(vessel.thread_id, True)

    shown = await _turns(
        vessel, _a_new_call_with_the_clock_back, "Can you see this?", "Try again.", lambda: setattr(clock, "back", 0.0),
        "Try it now.", "Once more, please.", "How goes the day?",
    )
    assert shown == ["full", "full", "full", "full", "none"]


@pytest.mark.parametrize(
    ("role", "metadata"), [("captain", {"source": "work_item_dispatch"}), ("agent", {})], ids=["work_item", "agent"],
)
async def test_only_the_captains_own_words_start_a_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, role: str, metadata: dict[str, Any],
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    vessel.say(role, "Look at this and describe it.", **metadata)
    assert await _turns(vessel, "How goes the day?") == ["none"]


@pytest.mark.parametrize("rows", ["work_items", "agent_rows"])
async def test_rows_of_others_do_not_use_up_the_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, rows: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)

    def _others_write() -> None:
        if rows == "agent_rows":
            for count in range(45):
                vessel.say("agent", f"Log entry {count}.")
            return
        for count in range(20):  # the two rows a dispatched work item leaves (``_handle_work_item_dispatch``)
            vessel.say("captain", f"Routine work item {count}.", source="work_item_dispatch", work_item_id=f"job-{count}")
            vessel.say("agent", f"Routine work item {count} is complete.", work_item_id=f"job-{count}")

    assert await _turns(vessel, "Can you see this?", _others_write, "Try it now.") == ["full", "full"]


@pytest.mark.parametrize(
    ("before", "slow", "later", "scenes", "keys"),
    [
        (
            [], "How goes the day?", ["Can you see this?", "Try again.", "Try it now.", "Once more, please."],
            ["full", "full", "full", "full", "none"], [None, True, True, True, None],
        ),
        (
            ["Can you see this?"], "Try again.", ["Try it now.", "Once more, please.", "How goes the day?"],
            ["full", "full", "full", "none", "full"], [None, True, True, None, True],
        ),
    ],
    ids=["later_question", "first_follow_up"],
)
async def test_a_turn_answered_late_keeps_its_place_among_the_captains_messages(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, before: list[str], slow: str, later: list[str],
    scenes: list[str], keys: list[bool | None],
) -> None:
    # One message waits for its attachment to be read, and the later ones are answered first. Each counts where he sent it.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, _agent = await _connected(vessel, "agentic", 5)
    vessel.runtime.config.attachments.attachments_dir = str(tmp_path / "attachments")
    files = chat_module._get_attachment_store(vessel.runtime)
    blob = b"Routine attachment data."
    sha = hashlib.sha256(blob).hexdigest()
    await files.write(sha, blob, "text/plain")
    read, reading, released = files.read, asyncio.Event(), asyncio.Event()

    async def _held(content_hash: str) -> bytes:
        reading.set()
        await released.wait()
        return await read(content_hash)

    monkeypatch.setattr(files, "read", _held)
    for text in before:
        await vessel.chat(model, text)
    turn = SimpleNamespace(message=slow, history=[], attachment_ids=[sha], thread_id=None, system_trigger=False)
    waiting = asyncio.create_task(agent_chat(vessel.agent_id, turn, vessel.runtime))
    try:
        await asyncio.wait_for(reading.wait(), timeout=HANG_GUARD_S)
        for text in later:
            await vessel.chat(model, text)
        released.set()
        await asyncio.wait_for(waiting, timeout=HANG_GUARD_S)
    finally:
        waiting.cancel()
        await asyncio.gather(waiting, return_exceptions=True)
    assert [intent.params["captain_message"] for intent in vessel.delivered] == [*before, *later, slow]  # premise: answered last
    assert blob.decode() in _sent(model.requests[-1])  # premise: with its attachment
    assert _shown(model.requests) == scenes
    assert [intent.params.get(_KEY) for intent in vessel.delivered] == keys


async def test_a_turn_whose_message_was_not_stored_has_no_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    # Three messages of his came after the question, so this one is the fourth, although the thread does not hold it.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    for text in ("Can you see this?", "Try again.", "Try it now.", "Once more, please."):
        vessel.say("captain", text)
    append = vessel.threads.append_message

    def _busy(thread_id: str, *, role: str, **options: Any) -> Any:
        if role == "captain":
            raise RuntimeError("the thread store is busy")
        return append(thread_id, role=role, **options)

    monkeypatch.setattr(vessel.threads, "append_message", _busy)
    model = ScriptedLLM(_REPLIES[0])
    with caplog.at_level(logging.WARNING, logger="probos.routers.agents"):
        reply = await vessel.chat(model, "How goes the day?")
    warned = [record.getMessage() for record in caplog.records]
    assert len([text for text in warned if text.startswith("AD-791a: append captain message failed")]) == 1  # premise
    assert reply["response"] == _REPLIES[0]
    assert _shown(model.requests) == ["none"] and _KEY not in vessel.delivered[-1].params
    assert [text for text in warned if text.startswith("BF-1028")] == []


@pytest.mark.parametrize("trouble", ["busy", "undated"])
async def test_a_thread_that_cannot_be_read_costs_the_follow_through_only(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any, trouble: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, suppress_below=0.0)
    if trouble == "busy":
        def _busy(*_args: Any, **_options: Any) -> Any:
            raise RuntimeError("the thread store is busy")

        monkeypatch.setattr(vessel.threads, "messages_after", _busy, raising=False)
    else:  # a visual question of this call has a text for a date
        asked = vessel.say("captain", "Can you see this?")
        with sqlite3.connect(tmp_path / "threads.db") as database:
            database.execute("UPDATE chat_thread_messages SET created_at = 'unknown' WHERE id = ?", (asked.id,))
        assert vessel.threads.list_messages(vessel.thread_id)[-1].created_at == "unknown"  # premise: the store returns it as it is
    model = ScriptedLLM(_REPLIES[0])
    with caplog.at_level(logging.WARNING, logger="probos.routers.agents"):
        reply = await vessel.chat(model, "How goes the day?")
    assert reply["response"] == _REPLIES[0]
    assert _shown(model.requests) == ["line"]  # what this message earns by itself
    assert len([record for record in caplog.records if record.getMessage().startswith("BF-1028: could not read")]) == 1


# --- a held turn, and the mark of the call ------------------------------------------------------------


@pytest.mark.parametrize(
    ("call", "novelty", "path"),
    [
        ("running", 0.06, "agentic"), ("ended", 0.06, "agentic"), ("ended", 0.8, "agentic"), ("ended", 0.8, "single_pass"),
        ("unreadable", 0.8, "agentic"), ("unreadable", 0.8, "single_pass"),
    ],
    ids=[
        "running", "ended", "ended_new_scene-agentic", "ended_new_scene-single_pass", "unreadable-agentic",
        "unreadable-single_pass",
    ],
)
async def test_a_held_follow_up_is_replayed_for_the_call_as_it_is_then(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any, call: str, novelty: float, path: str,
) -> None:
    caplog.set_level(logging.WARNING, logger="probos.startup.finalize")
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, _agent = await _connected(vessel, path, 2)
    await vessel.chat(model, "Can you see this?")
    get_or_create_working_memory(vessel.agent_id).append(_seen(novelty))
    queue = vessel.hold_degraded_turns()
    vessel.empty_deliveries = 1
    try:
        await vessel.chat(model, "Try it now.")
        assert queue.held_for(vessel.thread_id) is not None and len(model.requests) == 1  # premise: held, never sent to the model
        held = vessel.delivered[-1].params
        assert held.get(_KEY) is True and held["_visual_novelty"] == novelty  # premise: it was held in a follow-through
        vessel.threads.set_meeting_active(vessel.thread_id, call != "ended")
        if call == "unreadable":  # the call runs on, but the replay's own read of its thread fails
            real = vessel.threads.get_thread
            failed: list[str] = []

            def _busy_once(thread_id: str) -> Any:
                if not failed:
                    failed.append(thread_id)
                    raise RuntimeError("the thread store is busy")
                return real(thread_id)

            monkeypatch.setattr(vessel.threads, "get_thread", _busy_once)
        vessel.recover()
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 1  # the reply was sent
    finally:
        await queue.stop()
    warned = [record for record in caplog.records if record.getMessage().startswith("AD-1436: could not read thread")]
    assert len(warned) == (1 if call == "unreadable" else 0)  # premise: it was the replay's read that failed, and no other
    replayed = vessel.delivered[-1].params
    assert [replayed.get("live_call") is True, replayed.get(_KEY) is True] == [call == "running"] * 2
    assert (_KEY in replayed) is (call != "unreadable")  # False says that the call ended, which nobody knows here
    assert _shown(model.requests) == ["full", "line" if call == "ended" else "full"]


async def test_an_uploaded_image_does_not_bring_back_the_scene_of_an_ended_call() -> None:
    from probos.cognitive.live_call import mark_live_call

    scene, latest = _render_scene(_CAN, 0.06)
    observation = _dm_obs(
        captain_msg="Try it now.", scene=scene, novelty=latest.novelty_score, summary=latest.description, has_image=True,
    )
    params = observation["params"]
    params["vision_messages"] = image = [{"role": "user", "content": [{"type": "image", "ref": "sha-upload"}]}]
    params["live_call"] = params[_KEY] = True
    mark_live_call(params, SimpleNamespace(metadata={}))  # what the replay does once the call has ended
    prompt = await _make_on_agent()._build_user_message(observation)
    assert [mark for mark in (_BLOCK, _LINE) if mark in prompt] == [_LINE]
    assert params["has_image_attachment"] is True and params["vision_messages"] is image


@pytest.mark.parametrize(("call", "wanted"), [(True, _BLOCK), (False, _LINE)], ids=["call", "text"])
async def test_the_agent_heeds_the_key_only_in_a_live_call(call: bool, wanted: str) -> None:
    scene, latest = _render_scene(_CAN, 0.06)
    observation = _dm_obs(
        captain_msg="Try it now.", scene=scene, novelty=latest.novelty_score, summary=latest.description,
    )
    observation["params"][_KEY] = True
    if call:
        observation["params"]["live_call"] = True
    prompt = await _make_on_agent()._build_user_message(observation)
    assert [mark for mark in (_BLOCK, _LINE) if mark in prompt] == [wanted]


def test_a_call_keeps_its_start_until_it_ends(tmp_path: Path) -> None:
    store = ChatThreadStore(tmp_path / "threads.db", clock=_Clock())
    room = store.create_thread(title="call", participants=["a1"]).id

    def _press(active: bool) -> Any:
        thread = store.set_meeting_active(room, active)
        assert thread is not None
        return thread

    assert _press(True).metadata["meeting_started_after"] == 0  # nothing was said yet
    store.append_message(room, author_id="captain", role="captain", body="Good evening.")
    assert _press(True).metadata["meeting_started_after"] == 0  # a Start from another tab
    ended = _press(False)
    assert ended.metadata == {}
    again = _press(True)
    assert again.metadata["meeting_started_after"] > 0

    from probos.cognitive.live_call import live_call_started_after

    assert live_call_started_after(again) == again.metadata["meeting_started_after"]
    assert live_call_started_after(ended) is None
    assert live_call_started_after(SimpleNamespace(metadata={"meeting_active": True})) is None  # running since before the upgrade
    for value in (True, 1.0, "1", None):
        strange = SimpleNamespace(metadata={"meeting_active": True, "meeting_started_after": value})
        assert live_call_started_after(strange) is None


async def test_a_thread_deleted_during_the_call_changes_nothing(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # SQLite gives the row numbers of deleted newest rows out again, so a call's start is counted in its own thread.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    other = vessel.threads.create_thread(title="Other", participants=[vessel.ids["security_officer"]]).id
    for count in range(9):
        vessel.threads.append_message(other, author_id="captain", role="captain", body=f"Entry {count}.")
    vessel.threads.set_meeting_active(vessel.thread_id, False)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    assert vessel.threads.delete_thread(other) is True
    assert await _turns(vessel, "Can you see this?", "Try it now.") == ["full", "full"]


# --- the budget ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("shape", "path", "call"),
    [
        ("line", "agentic", True), ("line", "single_pass", True), ("block", "agentic", True), ("block", "single_pass", True),
        ("line", "agentic", False),
    ],
    ids=["line-agentic", "line-single_pass", "block-agentic", "block-single_pass", "line-text_chat"],
)
async def test_a_tight_budget_keeps_the_scene_and_the_captains_words_in_a_call(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, shape: str, path: str, call: bool,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, call=call)
    opening = "Can you see this? " if shape == "block" else ""
    said = (opening + "The engineering status is unchanged. " * 200)[: 4 * 990 - len("Captain says: ")]
    assert estimate_tokens(f"Captain says: {said}") == 990  # premise: no room for the scene beside it
    model, _agent = await _on_a_budget(vessel, path)
    await vessel.chat(model, said)
    [request] = model.requests
    assert said in _sent(request)
    assert _shown([request]) == [{"line": "line", "block": "full"}[shape] if call else "none"]


@pytest.mark.parametrize("path", ["agentic", "single_pass"])
@pytest.mark.parametrize("size", ["fits", "too_long"])
async def test_a_project_description_competes_as_before_beside_the_scene(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, size: str, path: str,
) -> None:
    # The route puts the project's description before the Captain's words, in one text. The scene takes no room from it, and
    # gives it none: a description past the budget stays out of the prompt in a call too.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    said = "How is engineering?"
    around = f"Captain says: --- Project: Refit ---\n\n--- End Project Context ---\n\n{said}"
    cost = 990 if size == "fits" else 1900
    about = ("The refit of the forward array goes on. " * 250)[: 4 * cost - len(around)].strip()
    assert estimate_tokens(around + about) == cost  # premise
    projects = vessel.runtime.project_store = ProjectStore(tmp_path / "threads.db")
    vessel.threads.update_thread(vessel.thread_id, project_id=projects.create_project(name="Refit", description=about).id)
    model, _agent = await _on_a_budget(vessel, path)
    turn = SimpleNamespace(message=said, history=[], attachment_ids=[], thread_id=vessel.thread_id, system_trigger=False)
    await agent_chat(vessel.agent_id, turn, vessel.runtime)
    [request] = model.requests
    assert vessel.delivered[-1].params.get("live_call") is True and about in vessel.delivered[-1].params["text"]  # premise
    assert _shown([request]) == ["line"]
    if size == "fits":
        assert about in _sent(request) and said in _sent(request)
    else:
        assert about not in _sent(request)


@pytest.mark.parametrize(("speaker", "captain_turn"), [("Captain", True), ("", False)], ids=["captains_turn", "cascade"])
async def test_a_group_round_in_a_call_keeps_its_budget(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, speaker: str, captain_turn: bool,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, _agent = await _on_a_budget(vessel, "single_pass")
    room = vessel.threads.create_thread(title="Briefing", participants=[vessel.agent_id, vessel.ids["security_officer"]])
    vessel.threads.set_meeting_active(room.id, True)
    body = ("The engineering status is unchanged. " * 180).strip()
    assert estimate_tokens(body) > 1000  # premise: more than the whole budget
    await _fan_one_round(
        vessel.runtime, vessel.threads, room.id, trigger_body=body, trigger_speaker=speaker, candidate_ids=[vessel.agent_id],
        exclude_ids=set(), vision_messages=None, sanity_gate=None, t_start=time.monotonic(), addressed_callsigns={"ezri"},
        captain_turn=captain_turn,
    )
    params = vessel.delivered[-1].params
    assert params["is_group_chat"] is True and params.get("live_call") is True and body in params["text"]  # premise
    [request] = model.requests
    assert body not in _sent(request)


async def test_an_alert_does_not_cut_the_scene_in_a_call(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, agent = await _on_a_budget(vessel, "agentic", arousal_enabled=True)
    agent.on_exogenous_event("alert", text="Shields are down on deck four.")  # red: ambient context goes, the budget is halved
    await vessel.chat(model, "How goes the day?")
    [request] = model.requests
    assert "Shields are down on deck four." in _sent(request)  # premise: the alert reached this turn
    assert _shown([request]) == ["line"]


# --- what counts as a question ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        _ASK,
        "Tell me what you see in my hand again and read the description.",
        "I'm holding a can, describe it.",
        "I\u2019m holding something.",
        "Can you see this?",
        "Look at this.",
        "Describe this for me.",
        "Wait, I will hold it up.",
        "What is on my screen?",
        "Is the camera on?",
    ],
    ids=[f"ask_{number}" for number in range(1, 11)],
)
def test_what_asks_about_what_the_captain_shows(text: str) -> None:
    from probos.cognitive.salience import visual_ask, visual_reference_score

    assert visual_ask(text) is True
    assert visual_reference_score(text) == 1.0


@pytest.mark.parametrize(
    "text",
    [
        "I see what you mean.",
        "Let me look into it.",
        "The numbers look good.",
        "See you tomorrow.",
        "How is the hull holding up?",
        "Describe the warp core status.",
        "Show me the report.",
        "The crew is in good hands.",
        "Try it now.",
        "",
    ],
    ids=[f"other_{number}" for number in range(1, 11)],
)
def test_what_does_not(text: str) -> None:
    from probos.cognitive.salience import visual_ask

    assert visual_ask(text) is False
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

Main text matched: the file's heading and the empty line under it, as in v6; no entry moves them. v6 text it replaces: one clause in the bullet "Change", "up to the message being answered".

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1963 (YYYY-MM-DD), BF-1028 slice 2 -- in a call, the camera scene stays with the agent for a few turns after the Captain asks about what he shows.**
- **Cause.** The scene is withheld when a message names nothing visual and the picture has hardly changed. "Try it now", said while holding up a can, is such a message, so the agent answered that it saw no can although the description named it. "What am I holding in my hand?" named nothing visual either.
- **Change.** The DM route asks one more thing in a live call: was one of the Captain's last messages in this call a question about what he shows? If so, the full scene goes with his next three messages, for at most ten minutes. The answer is read from the thread, up to the message being answered; rows of others and work items neither start it nor use it up. A new test, `visual_ask` in `cognitive/salience.py`, says what such a question is; "I see" and "looks good" are not. Its phrases also count on their own turn, in any chat with a live camera.
- **One stored value.** A thread's metadata now holds `meeting_started_after` while its call runs: the row number of its newest message at Start. Which call a message belongs to, and which are his last messages, come from the order they were stored in and from no date, so a clock that is set back changes neither. The clock says only how old a question is; one dated ahead of it does not count yet. A thread row whose use raises costs one WARNING and the follow-through, not the scene. A call that was running before the upgrade has no stored start: end it and start again.
- **Budget.** In a 1:1 call, with the camera scene bid on (the default), an attention budget never cuts the scene, and the scene takes no room from anything else; that budget is off by default. Restart; no UI change, no new setting. Tests: `tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py`. Contract `prompts/bf-1028-s2-a-call-agent-hears-what-the-captain-holds-up.md`.
- **Unchanged.** On ordinary call turns an unchanged scene stays quiet, as the Captain tuned it; a test holds that. Normal group fan-out is as before. A direct message sent with the id of a room's thread reads that room's call and gets the follow-through.
- **Not in this item.** An alert or model reload when the vision model keeps failing stays on #1963, with the two follow-ups of slice 1. A mention in the main chat still carries no camera scene. With the attention budget on, a message that does not fit it is still dropped whole, together with the project text before it.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

Main text matched: the end of the Era V heading and the empty line under it, as in v6; no entry moves them. v6 text it replaces: one clause in the bullet "Where the past is read".

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1963 -- BF-1028 slice 2: a visual question speaks for the next few turns of a call (YYYY-MM-DD, #1963)
- **The rule.** In a live 1:1 call, a question about what the camera shows makes the scene prominent for the Captain's next three messages of that call, for at most ten minutes. The DM route decides it once and tells the agent. Everything else about when the scene is prominent is as he tuned it.
- **Two tests, not one.** The broad word list decides one turn, where a false match costs little. What starts a follow-through is narrower, because "I see" and "looks good" would otherwise put the scene on nearly every turn.
- **Where the past is read.** From the thread, up to the message being answered (a later one can be stored, and answered, while it waits for an attachment), not from the history the page sends (it can begin with seed memories and carries no times), and not from a new counter. Only the Captain's own words count, and the query selects them, so no number of other rows matters.
- **A call has a start.** The live flag alone could not tell this call from the last one or from the text chat before it, so the flag's writer now also stores where in the thread the call began, `meeting_started_after`, and removes both at the end. That is a row number, not a time. Four drafts stored a time, and each repair of it left another case: a clock set back between two calls puts a question of the last call and one of this call at the same dates. The order rows were stored in has no such case. Messages are only added, and removed only with their thread, so a later message always has a larger number. It is the thread's own newest number, because SQLite gives those of deleted rows out again. A date says how old a question is, and nothing else. A `VACUUM` could renumber rows; ProbOS runs none on this store.
- **Rooms.** A room gets the same mark. Normal group fan-out does not read it; a direct message sent with the id of a room's thread does, and gets the follow-through.
- **The budget.** In a 1:1 call, with the camera scene bid on (the default), the scene stands beside the attention budget: always kept, and at no cost to anything else. Two earlier drafts paid for it from the budget. The first let the scene push a long message out; the second pinned the message as well, and that also kept long project texts and group messages at any size.
- **After the call.** When a turn in a follow-through is held and answered after its call, the scene it carried is one quiet line, however new the scene was and also beside an uploaded image. The key that carried the follow-through then says False, so the agent can tell this turn from one that never had it. If the thread cannot be read then, the key is taken out: a failed read does not say that the call ended.
- **Rejected.** The full scene on every call turn: the Captain ruled it out. A tool by which the model asks to look: one more model round on a spoken turn. It can be weighed again if plain phrases prove too few.

```

## 10. PR body paragraph

> **BF-1028 slice 2 (#1963, 2026-12-25): in a call, the camera scene stays with the agent after a visual question.** On a video call the Captain held up a can and followed his question with "Try it now."; the DM route withheld the scene, because that message names nothing visual and the picture had hardly changed. In a live 1:1 call the route now also reads his messages stored since the call began, up to the message being answered: if one of his last three before this one asked about what he shows, at most ten minutes ago, the full scene goes with this one too, and the agent is told so with one key. Rows of other authors and work items stored under his role neither start this nor use it up. `visual_ask` in `cognitive/salience.py` is the narrow test for such a question ("what am I holding", "can you see this", "look at this"); a passing "I see" starts nothing. The same phrases now also count on their own turn in any chat with a live camera. While a call runs, its thread's metadata now holds `meeting_started_after`, the row number of the thread's newest message at Start. Which call a message belongs to, and which are his last ones, come from the order they were stored in and from no date, so a clock that is set back changes neither; a new store method, `messages_after`, reads them. A call that was running before the upgrade has no follow-through until it is ended and started again. In a 1:1 call, with the camera scene bid on (the default), the scene is always kept by the attention budget, which is off by default, and takes no room from any other context; messages, project texts and group rounds compete as before. Normal group fan-out is as before; a direct message sent with the id of a room's thread reads that room's call and gets the follow-through. When a turn in a follow-through is held and answered after its call, the scene it carried is one quiet line, also when the scene was new or an image was uploaded. On ordinary call turns an unchanged scene is as quiet as before, and a test holds it. A failed thread read costs one WARNING and the follow-through, not the reply, and a thread row whose use raises costs one WARNING and the follow-through, not the scene. No setting, schema or UI file changes and no existing test changed. Left on #1963: the vision-health alert and model reload, and the two follow-ups of slice 1. Not shown by any test: what the ship's own models answer. Refs #1963.

**One sentence is added after the measurement of section 7,** directly before "No setting, schema or UI file changes". Its shape, with the two medians of `messages_after` written as plain numbers where the words `case A` and `case B` stand: *On the real store that read takes case A ms (median of 30) in a call with 2,000 of his messages, and case B ms when 20,000 older messages stand before the call.* The paragraph above holds no placeholder: without that sentence it is complete and true, but the PR does not go up without it.

## 11. What this does not change

- **How long an unchanged scene stays quiet, and the numbers behind it:** `camera_novelty_minimum`, `camera_recessive_suppress_threshold`, the decay, the disposition text in the scene block.
- **The group round.** It puts the full scene before the text on every turn (`thread_fanout.py:807-809`). It never had this defect, and it does not have the quiet default either. Its budget is the base's (T16).
- **A mention in the main chat (a limit).** `routers/chat.py` marks a live call but renders no scene, so an agent mentioned there on a call's thread cannot see. By reading; not in the issue. **Text for #1963, if wanted:** "By reading: a `@mention` in the main chat carries no camera scene, in a call or not (`render_for_prompt` has two callers, the DM route and the group round)."
- **What a tight attention budget does to the Captain's own words (a limit, as on the base; the budget is off by default).** His words share one bid with the project text, the recall block and attachment text. When that bid does not fit, the model gets none of it, in a call or not. Outside a call a prominent scene can also displace it. **Text for #1963, if wanted:** "By reading and by the round 2 probes of slice 2: with `attention.enabled` on, a DM turn that does not fit the budget goes to the model without the Captain's words, because they share one bid with the project text, the recall block and attachment text (`routers/agents.py:3497-3551`, `cognitive_agent.py:11404-11409`); outside a call a prominent camera scene can displace them too (`_CAMERA_PROMINENT_SALIENCE`, `:524`). With `camera_scene_bid_enabled` off as well, the prepended scene shares that bid, so a message that fits alone can be dropped together with the scene (as on the base). Give his words a bid of their own and pin that, in every DM, before anyone turns the budget on."
- **A held turn with no follow-through.** Answered after its call, it is weighed as on the base: his own visual words, a new scene or an image still show the full scene.
- **A held turn's decision.** It is made when he speaks. If his call ended and another runs on the same thread when the turn is replayed, at most fifteen minutes later, the follow-through of the held turn stands: it answers what he said then.
- **What happens while a message waits for its attachment.** Later turns of the thread are still answered first, as on the base. The late turn keeps the call it was sent in: the route reads the thread when the message comes in, for this and for the call marker alike.
- **How fresh the scene is.** A DM starts a describe and does not wait for it (BF-932 S1). A question asked in the same second as the object goes up can still get the scene from just before; the follow-up then gets the new one.
- **Phrases.** "What is this?" and "What about the other one?" match nothing. They work inside a follow-through and cannot start one.
- **Labels and brands.** The vision model guesses at them, as the Captain noted.
- The vision-health alert, a model reload, the novelty score, the preview panel, `perception/`, `startup/`, `ui/`, the assembler and the faculty themselves.
- **`list_messages` and its readers.** v5 gave it two arguments; v6 takes them out again, so it is the base's method.
- **When a call began, as a time.** Nothing stores it. AD-923-2 can take the name `meeting_started_at` for it (`DECISIONS.md:8047`).
- **Work in flight.** #2106 slice 2b touches none of these five files (by the orchestrator's list of its paths; not read here); it adds an entry to both trackers, and the anchors of Q-K1 and Q-K2 stand above any entry. v6 does not touch `thread_fanout.py`. #1966 S2 to S7 will touch `cognitive_agent.py`, and later #2262 slices `live_call.py`; the hunks here in those two files are small, and none is in `CALL_GUIDANCE`.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#1963`, as slice 1's do, so `scripts/gen_ad_ledger.py` reads neither as an entry head. No roadmap row. On #1963 after the merge: record slice 2 as done, post section 11's text about the budget, ask the Captain for his check of section 4, and keep the issue for the alert.

## 13. Acceptance criteria

- [ ] F0 gave 47 failed and 20 passed; Q-25's file gave 3 failed and 64 passed on v6's candidate; every Q block applied, each SEARCH matched once.
- [ ] After a visual question in a call, "Try again" and "Try it now" reach the model with the full scene on both reply paths (T1).
- [ ] The Captain's quiet default holds on ordinary call turns (T2) and after a passing "I see" (T3).
- [ ] F1, and N4's limit on it: with the camera scene bid on (the default), a budget of 1,000 and a message of 990, the scene and the whole message reach the model in a call (T8), also when most of the 990 is project text (T15 `fits`).
- [ ] F2: a question from before the call does not count (T11, T14).
- [ ] F3: twenty work items do not use up the follow-through (T10).
- [ ] F4 and N1: a held follow-up answered after its call has no true key and one quiet line of scene, also with a new scene (T12) and beside an uploaded image (T17).
- [ ] N2: a project text past the budget stays out of the prompt in a call (T15 `too_long`). N3: a room message past the budget stays out in a group call, in the Captain's round and in a cascade (T16).
- [ ] N5: a replay that cannot read its thread carries no key, shows a new scene in full and is answered (T12 `unreadable`). N6: a question dated ahead of the clock does not count, and a clock set back in a call gives no fourth turn (T5 `ahead_of_the_clock`, `set_back`).
- [ ] N7: a question of the last call does not count when the clock was set back before Start (T11 `last_call_clock_set_back`). N8: a visual question whose date is a text costs one WARNING, not the scene (T7 `undated`).
- [ ] N9: a question asked in a call that began while the clock was behind speaks for exactly three turns, before and after the clock is put right (T11 `behind`). N10: Start reads no date. D11: another thread's rows do not move the mark (T14 `deleted`).
- [ ] N13: a message answered after later ones counts at its own place, in both orders (T19), and a turn whose message was not stored has no follow-through and no BF-1028 WARNING (T20).
- [ ] No date in the query, in the order or in the choice of the last four; `list_messages` is byte-identical to the base.
- [ ] The cost of the read was measured (section 7): both medians are at or under 25 ms, and the PR paragraph has the sentence with them.
- [ ] An alert does not cut the scene in a call (T18).
- [ ] The new file collects 67 nodes and passes; F1-A, F1-B, F1-C and F1-D each green on the index tree before the gate; no existing test changed.
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] No file under `ui/`, `config/`, `startup/` or `perception/` in the diff, and neither `thread_fanout.py` nor the attention modules.
- [ ] The trackers and the PR paragraph carry the commit date; the trackers hold none of the status words; `--check` passes.
- [ ] #1963 keeps its remaining scope after the merge, with section 12's record.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 27 `Q-` headings in document order (Q-1 to Q-25, Q-K1, Q-K2): 26 SEARCH/REPLACE blocks and 1 new file (Q-25). Per commit: C0 none, C1 24 blocks and the new file, C2 2 blocks. Blocks per file: `salience.py` 3, `live_call.py` 4, `threads/__init__.py` 4, `routers/agents.py` 6, `cognitive_agent.py` 7, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit, as in v6: C0 1 (this file); C1 6 (`src/probos/cognitive/salience.py`, `src/probos/cognitive/live_call.py`, `src/probos/threads/__init__.py`, `src/probos/routers/agents.py`, `src/probos/cognitive/cognitive_agent.py`, `tests/test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py`); C2 4 (`PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`). Placeholders: the date in C2 (2). New test functions 24, new nodes 67; existing test functions changed 0. Red-before: 47 failed, 20 passed. On v6's code: 3 failed, 64 passed. Mutants 48 (M1 to M37 and M41 to M51), no-op controls 2. F0: 1 file. F1: 4 groups, 107 files (A 22, B 19, C 41, D 25). F2: 2 files. Every focused, mutant and F2 run uses `-n 0`; the gate's count is **Gate workers**. Timing samples of section 7: 30 for each case. Scripts in the repository: 0.

**Delta against v6, block by block.** Same text (20 blocks): Q-1 to Q-10, Q-13, Q-15, Q-17 to Q-24. Same SEARCH, changed REPLACE (5): Q-11, Q-14, Q-16, Q-K1, Q-K2. New (1): Q-12. Changed file: Q-25 (two functions and three nodes more, two imports; no v6 function changed). Mutants: M48 to M51 are new; no Old or New text of v6 changed; the cells of M1, M3, M5, M6, M11, M12, M14, M15, M16, M23 and M32 changed.

**Delta of v6 against v5 (a record).** Same text (15 blocks): Q-1 to Q-4, Q-6, Q-15 to Q-24. Same SEARCH, changed REPLACE (9): Q-5, Q-7, Q-8, Q-9, Q-10, Q-13, Q-14, Q-K1, Q-K2. New SEARCH (1): Q-11, now above `count_messages`. Gone: v5's two hunks in `list_messages`. Changed file: Q-25 (3 functions more, one helper more; T4, T7, T11 and T14 changed). Mutants: M38, M39 and M40 are gone; M42 to M47 are new; M1 to M3, M7, M8, M11 to M13, M31, M32, M37 and M41 have other text; the cells of M1, M3, M5, M6, M11 to M16, M23, M27, M32 and M37 changed.

## 14. Verified Against Codebase (2026-12-25; main `d679306bd`, read at `G:\tmp\read-main-d679`)

**For v7.** `git diff --stat e79f9eee6 d679306bd` names 16 files: `ui/`, `docs/architecture/hearing.md`, one prompt and the four tracker and ledger files. None is a file of this slice but the two trackers, so every line below, read for v6 on `e79f9eee6`, holds here. Read again on `d679306bd`: `routers/agents.py:3063-3569`, `threads/__init__.py:1375-1649`, `vision_dispatch.py:105-356`, `filesystem_store.py:121-215`, and in v6's candidate (`G:\tmp\bld-bf1028s6`) `routers/agents.py:3570-3899`. New for v7:

```
routers/agents.py (base)
  3233:  # agent's greeting reply lands in the transcript.      (once in the file, on both mains; Q-12's anchor)
  3234-3242: if _thread_store is not None and thread is not None and not req.system_trigger: try: _thread_store.append_message(...)      3243-3247: "AD-791a: append captain message failed ..."
  3272:  await _dispatcher.maybe_lookup(      3318, 3323, 3361, 3372, 3497: the awaits of the attachment branch      (no other await stands between 3236 and 3668)
  3298:  message_text = req.message      3305: if req.attachment_ids:      3315: store = _get_attachment_store(runtime)
threads/__init__.py (base)
  1397-1416: append_message(...) -> ChatThreadMessage | None      1409: message_id=self._id_factory()
  1524-1526: the thread is gone: return None      1575-1586: the message is returned with its id      1551: the INSERT, in its own BEGIN IMMEDIATE transaction
attachments/filesystem_store.py (base)
  121: class FilesystemAttachmentStore      318: async def write(content_hash, blob, mime, *, origin="chat_attachment")      411: async def read      559: async def mime_for
cognitive/vision_dispatch.py (base)
  145: blob = await store.read(attachment_id)      165: build_multimodal_messages      304-306: the text of the file goes into the prompt
routers/chat.py (base)
  1079: def _get_attachment_store(runtime)      (one per runtime; tests/conftest.py:293 empties the cache before each test)
config_models/integrations.py
  144: class AttachmentsConfig      153: enabled: bool = True      163: attachments_dir: str = "data/attachments"      (an absolute path stands as it is: store.py:107-120)
```

**For v6.** `git diff --stat b4e96d1c6 e79f9eee6` names 10 files: the four tracker and ledger files, #1982's contract, `cognitive/oracle_service.py`, `startup/communication.py`, `tools/event_log_access.py`, `tools/event_log_query_tool.py` and one new test. None is a file of this slice, so the lines below, read for v5 on `b4e96d1c6`, hold here. The ones v6 rests on were read again on `e79f9eee6` and in v5's candidate (`G:\tmp\bld-bf1028s5m`). Lines marked v5 are that candidate's.

```
routers/agents.py
  9:     import time
  47:    from probos.cognitive.live_call import mark_live_call  # AD-1436
  2975:  def _unheard_greeting(agent_id: str, callsign: str, thread: Any) -> dict[str, Any]:
  3107:  _explicit_id = getattr(req, "thread_id", None)      (T15 names its thread: the default lookup skips a thread with a project)
  3109-3115: any thread whose roster holds the agent is taken, a room's too (N12); 3137-3145 of v5
  3153:  a slash command is stored under role="captain"      3239: the captain message is stored here, before the scene block
  3497:  message_text = await augment_prompt_with_attachment_text(prompt=req.message, ...)
  3515-3516: the recall block goes before it      3543-3551: "--- Project: {name} ---\n{description}\n--- End Project Context ---" goes before both
  3562:  _visual_summary_for_bid: str = ""
  3633:  _scene_block = _wm.render_for_prompt(freshness_s=...)
  3643:  if "Camera not active" in _scene_block:   (sent on every turn, with an empty summary; never with the new key)
  3668:  _suppress = suppress_visual_injection(
  3669:      referenced=visual_reference_score(req.message) > 0.0,
  3693-3695: elif _scene_block: ... message_text = f"{_scene_block}\n\n{message_text}"      (the legacy prepend, N4)
  3696:  except Exception: logger.debug("AD-733a: scene-context injection failed ...")   (why D10 has its own handler)
  3704:  "text": message_text,      3711:  "captain_message": req.message,      3721: _params["has_image_attachment"] = True
  3728-3730: _params["_visual_scene"], ["_visual_novelty"], ["_visual_summary"]
  3803:  mark_live_call(_params, thread)      (after the key is set, with the same thread)
cognitive/cognitive_agent.py
  34:    from probos.cognitive.live_call import live_call_block  # AD-1436
  523-526: prominent floor -1_000_000, salience 1_000_000.0; recessive floor 1_000_000, salience -1.0
  1732:  def _compose_attention_organ(self) -> None:      1779: def _active_attention_faculty      1809: def on_exogenous_event(
  2443:  role="captain",   (the work item's row)
  4276:  user_message = await self._build_user_message(observation)
  4693:  _agentic_output = await self._maybe_run_conversational_agentic(... user_message=user_message ...)
  10972: if _att_cfg is not None and getattr(_att_cfg, "enabled", False):
  10974: return _UNBOUNDED_ATTENTION_TOKEN_BUDGET
  11055: return f"Captain says: {text}"      11060-11061: a group turn's own two forms
  11138: zone_floor: int | None = None,      11149: token_cost=estimate_tokens(text),
  11150: # AD-1031: an explicit zone_floor (the camera-scene bid)      (11149 alone also matches :11511, so Q-20 anchors on both lines)
  11404: _trigger = self._format_direct_message_trigger(params)      11409: _emit("captain_message", [_trigger])
  11437: _referenced = visual_reference_score(      11443-11446: _changed, _visual_task
  11447: _prominent = _referenced or _changed or _visual_task      11449: if _prominent or not _summary:
  11457: zone_floor=_CAMERA_PROMINENT_ZONE_FLOOR,      11468: zone_floor=_CAMERA_RECESSIVE_ZONE_FLOOR,
  11475-11482: the faculty when composed, else ContextAssembler, both with the configured token budget
cognitive/salience.py
  34: "visual_reference_score",   148-171: the word list and the phrases   173: _VISUAL_TOKEN_RE   198: tokens = set(...)
  226-232: threshold off, referenced or task, raw novelty, then decayed_novelty < suppress_threshold
cognitive/attention.py
  48: return max(1, (len(text) + 3) // 4)      75: token_cost: int = 0      77: pin: bool = False
  92-94: pinned bids are always kept and may together exceed the budget      109-120: pinned first, then by salience while they fit
cognitive/attention_faculty.py
  74: "alert": CognitiveZone.RED      108-110: _AMBIENT_SOURCES holds both camera bids      326: used_tokens from the rendered text
  401-403: an event's bid is ranked after the turn's bids      541-546: red and amber keep a pinned bid; red multiplies the budget
cognitive/live_call.py
  27: LIVE_CALL_PARAM = "live_call"      56: def is_live_call(thread: Any) -> bool:
  62: def mark_live_call(params: MutableMapping[str, Any], thread: Any) -> None:      71: params.pop(LIVE_CALL_PARAM, None)
  82: __all__ = [...]
cognitive/vision_dispatch.py
  350-356: his words first, then an image marker or the attachment's text
threads/__init__.py
  34: import math      74: created_at REAL NOT NULL      (an int becomes a real there; a text that is no number stays a text)
  78: idx_messages_thread ON chat_thread_messages (thread_id, created_at)
  69: id TEXT PRIMARY KEY      (so the table has a rowid of its own, with no AUTOINCREMENT and no column of that name)
  288-289: isolation_level=None, row_factory = sqlite3.Row      506: conn.execute("BEGIN IMMEDIATE"), before the metadata is read
  1067, 1104, 1902: the three DELETEs on chat_thread_messages, each with the row of its thread (1069, 1106; 1902 is the project's)
  1628: def count_messages(self, thread_id: str, *, role: str) -> int:      (Q-11's anchor)
  1631-1633: its docstring: messages are only added, and removed only together with their thread
  1439-1441: append_message_once refuses a date that is not a finite number      1551: the one INSERT into the table
  2057-2105: _migrate_v2 adds columns; it does not rebuild the table
  2120: _row_to_message returns the stored date as it is
  273: clock: Callable[[], float] = time.time      1413: created_at=self._clock()
  401: update_thread(..., project_id=...)      1258: AND project_id IS NULL      1743: class ProjectStore      1779: create_project(*, name, description)
  499: the key entirely (clean "not in a meeting"). The read-modify-
  521-524: if active: existing["meeting_active"] = True / else: existing.pop("meeting_active", None)
  942: and set(thread.metadata) == {"crew_provisioning"}
  1588-1626: list_messages(thread_id, *, limit, before, newest); 1594: newest: bool = False,   1600: params.append(before)
  1623:  "ORDER BY created_at ASC LIMIT ?"      (order by date, N6: why the new read is a method of its own; runtime.py:807 gives the store no clock: time.time)
routers/thread_fanout.py
  546-571: _fan_one_round(...)      782-792: its params: "text", "is_group_chat", "trigger_speaker", no "captain_message", no scene key
  809: params["text"] = f"{_scene_block}\n\n{trigger_body}"      830: mark_live_call(params, fanout_thread)
  1747-1761: round 0, captain_turn=opener_id is None      1892-1894: a cascade round, trigger_speaker=""
startup/finalize.py
  3413-3423: replay_params = dict(params) ... mark_live_call(replay_params, thread_now)      (thread_now is None when the read fails: 3422)
  3417-3421: one warning, "AD-1436: could not read thread %s before replaying a held turn; ..."      33: logger = logging.getLogger(__name__)
  3407: open_plan_mode_replay_gate(...) runs first; agent_mode.py:453, 485 return before any read unless agent modes are on
  config_models/agentic.py:766-767: agent_modes_enabled defaults to False      cognitive_agent.py:4661: the agent's own read of the thread, after the replay's
cognitive/deferred_turns.py
  195: params=dict(params)      201: def held_for      266: async def drain_once      309-347: _replay_params copies them and adds history
perception/consumer.py
  802: a description that is not usable is not stored, so a follow-through turn always has a summary (:11449's second half needs none)
config/system.yaml
  124-133: attention: camera_scene_bid_enabled: true, camera_recessive_suppress_threshold: 0.15 (no `enabled`)
config_models/cognition.py
  28: enabled: bool = False      31: token_budget: int = Field(default=120_000, ge=1000)      53: camera_scene_bid_enabled: bool = True
  51-52: "Set False to restore the legacy AD-733a router prepend"      (system.yaml:129 sets it true)
  58: camera_novelty_minimum 0.3      71: camera_recessive_suppress_threshold 0.15      78: arousal_enabled False      81: red multiplier 0.5
config.py
  2223: PerceptionConfig.enabled = False      2326: prompt_freshness_seconds = 120.0
ui/src/components/profile/ProfileChatTab.tsx
  365-368: CALL_OPEN_TRIGGER ("... live video call ... you can see and hear each other ...")
  1477: a call soon after the last message opens without a greeting      1537: setMeetingActive(tid, true)      1554: setMeetingActive(activeThreadId, false)
  2039: [...seedMemories, ...history]      2540: content: m.text
tests/test_ad1378_s0_e2e.py
  90: class ScriptedLLM   133: class Vessel   172: connect(llm)   196: chat(llm, text, *, system_trigger=False)      202: the request it builds
  219: hold_degraded_turns()   228: recover()   240: say(role, body, **metadata)
tests/test_ad1378_s0_synth_tool.py
  65: HANG_GUARD_S = 30.0
tests/test_ad1031_camera_bid.py
  47: _render_scene      73: _make_on_agent      88: _dm_obs(*, captain_msg, scene, novelty, summary, has_image=False)
```

**Each SEARCH was checked for one match on `e79f9eee6`** by Grep for its distinctive line, all 25 again for v6, at the base lines the headings give; `token_cost=estimate_tokens(text),` stands twice (`:11149`, `:11511`), so Q-20 anchors on two lines. The two tracker anchors stand once, on lines 1 and 11, each with an empty line under it. The texts that the mutants of the new read and the new mark match (`rowid`, `if after is None:`, `for row in rows if`, `0 <= now`, `messages_after`) were looked for in `routers/agents.py` and `threads/__init__.py` of main: none is there, so each comes from these blocks alone. **On `d679306bd`, for v7:** the anchors in `routers/agents.py` (Q-12 to Q-17) and the two tracker anchors were looked for on both mains, those in `threads/__init__.py` (Q-8 to Q-11) on the new one, one match each; the other three product files are the same on both by the diff above. `rowid`, `if current is not None else None` and `_captain_row` stand nowhere in the two files of main. `PROGRESS.md` begins with the heading and an empty line, and the Era V heading of `DECISIONS.md` stands at `:11` with an empty line under it, on both mains, with different entries below.

**The reviewer's probes were read, not run** (`novel_replay_probe.py`, `image_replay_probe.py`, `pin_boundary_probe.py`, `group_reach_probe.py`, `faculty_probe.py`). T12's new scene, T15 `too_long`, T16 and T18 keep their shapes. Differences: T15 names its thread as the probe does and makes the text a little longer; T16 adds the Captain's round, which the probe did not run; T17 starts at the production mark, not at the upload route. Two assertions of the probes change with v3 on purpose: `pin_boundary_probe.py` with the pin in place, and `faculty_probe.py`, which asks for a message of 990 under an alert that leaves 500. Of round 3's probes, `replay_call_read.py` and the clock part of `base_and_clock.py` were read: T12 `unreadable` fails the same read without looking at the caller's frame, and T5 `ahead_of_the_clock` dates the question ahead where the probe sets the clock back. Of round 4's, the lines of `call_boundary.py` and `timestamp_boundary.py` that set the scene up were read: T11 `last_call_clock_set_back` calls the store where the probe uses the PATCH route, and T7 `undated` has an unchanged scene, so it asks for the quiet line and not the full one. Of round 5's, `current_call_boundary.py` and `group_reader.py` were read: T11 `behind` moves `time.time` and the store's clock together as the first does (it ran that way on both reply paths of v4 and v5), without the PATCH route and without a new picture for each turn; T5 `set_back` is that probe's step inside a call with three turns in it and fifteen minutes. No node repeats the second (N12 is text). Both probes assert `meeting_started_at`, and `group_reader.py` counts reads of `list_messages`, so they need the new names to run on v6. Of round 6's, `current_message_boundary.py` was read: T19 keeps its shape (the real attachment store, one read held until the later turns are answered) on the agentic path only, with other plain texts and without a new picture for each turn. The probe asserts the row order and the clock by SQL; T19 asserts the order of delivery and the attachment's text. T20 is not in any probe.

**Corrections to the consult's premises.** The group round is not touched by the defect at all: it always sends the full scene. "Read the last few messages" needs the thread, not the page's history. The present scorer cannot start the follow-through, in both directions: it misses "what am I holding" and accepts "I see". "No new stored state" does not hold: a boolean cannot say when a call began. His third line asks for the scene and says nothing about the message: v2's message pin answered a problem that the scene's cost had made.

**Executed:** nothing. No test, no import of the package, no hash.

## 15. Absence Verified (2026-12-25; Grep over the older main, whose source is the same in this slice's files; A5, A15, A17 to A20 on `e79f9eee6`)

| Claim | Pattern and place | Found | Holds |
|---|---|---|---|
| A1: `visual_reference_score` and `suppress_visual_injection` have no other caller | both names, `src/**/*.py` | the definitions, `routers/agents.py:3668-3669`, `cognitive_agent.py:11433-11437` | yes |
| A2: nothing in the repository sets the attention budget on | `attention:`, `attention.enabled`, `memory.attention`, `"attention"` in `config/`, `src/`, `scripts/` | `system.yaml:124` with two camera keys; readers only | yes |
| A3: no override in the live data folder | a line starting with `attention:` or `memory:`, or a `camera_` setting name, in `*.yaml`, `*.yml`, `*.json`, `*.toml` under the live `data` folder | none | yes for those file types; the running process's own config was not asked |
| A4: a scene is rendered for a prompt in two places | `render_for_prompt`, `src/**/*.py` | `routers/agents.py:3633`, `thread_fanout.py:524` | yes; so `chat.py` renders none |
| A5: the new names are new | `meeting_started_after`, `live_call_started_after`, `messages_after`, `_visual_follow_through`, `beside_budget` in `src`, `tests`, `ui/src`, `config`, `scripts`; `_on_call`, `_after_call` in `cognitive_agent.py` | none | yes |
| A6: the federated wire does not carry the new key | `test_ad730_4_directed_federated_vision_dm.py:1136-1171` | unknown params are dropped, `text` stays | yes |
| A7: no existing test pins the texts Q-2 newly accepts | the census of section 7 | six negative texts in `test_ad1031_camera_bid.py:142-156`, none matched | yes |
| A8: nothing stored today says when a call began | `meeting_active`, `live_call` in `src/**/*.py` | one writer, `threads/__init__.py:488-533`, one boolean; readers in `live_call.py:59`, `routers/crew.py:207`; the PATCH route `routers/threads.py:382-383` | yes |
| A9: every place that marks a turn as in a call uses `mark_live_call` | the name, `src/**/*.py` | `routers/agents.py:3803` (`:3838` in v3's candidate), `chat.py:280, 630`, `thread_fanout.py:830`, `finalize.py:3423` | yes; so one place turns the key, or takes it out |
| A10: the page sends Start only on a press | `setMeetingActive` in `ui/src/components` | `ProfileChatTab.tsx:1537, 1554`, `GroupChatHeader.tsx:128` | yes; a Start on a running call can come from a stale view, so it keeps the start |
| A11: his role in a 1:1 thread is written in five ways | `role="captain"` in `src/**/*.py` | the DM route (`:3153` a slash command, `:3239`), `mode_command.py:244`, `chat.py`, the work item (`cognitive_agent.py:2443`) | yes; the last is the only one not typed by him |
| A12: only the DM route gives a turn a scene bid | `_visual_scene`, `_visual_novelty`, `_visual_summary` in `src/**/*.py` | written at `routers/agents.py:3728-3730`, read at `cognitive_agent.py:11427-11455` | yes; so D8 cannot reach a group round, a cascade or a mention |
| A13: a bid's cost is read for selection only | `token_cost` in `src/**/*.py` | `attention.py:112, 118-119`; the rest set it | yes; a cost of 0 changes no audit figure |
| A14: only the DM route sets the second key | `VISUAL_FOLLOW_THROUGH`, `_visual_follow_through` in v3's candidate, `src/probos` | set at `routers/agents.py:3765`; turned at `live_call.py:84-85`; read at `cognitive_agent.py:11446-11447` | yes; so N5's branch does nothing in the chat and fan-out routes |
| A15: `set_meeting_active` has one production caller | the name, `**/*.py` | `routers/threads.py:383`; a comment at `:90`; tests | yes |
| A16: `_visual_ask_still_counts` has one caller | the name in v4's `routers/agents.py`; it is new there | the definition `:2975`, the call `:3701` | yes |
| A17: one statement puts rows in the messages table | `INTO chat_thread_messages`, `UPDATE chat_thread_messages`, `**/*.py` | `threads/__init__.py:1551`; one test writes its own | yes; so a date that is not a finite number comes from outside the store, and a row number is given out at one place |
| A18: nothing in the page names a call's start | `meeting_started_at`, `meeting_started_after` in `ui/src/**/*.ts, *.tsx` | none; `meeting_active` is read in `ProfileChatTab.tsx`, `GroupChatHeader.tsx`, `threadApi.ts`, `navigation/host.ts` and `store/callLive*.ts`, each as one key, with the other keys copied along | yes |
| A19: nothing renumbers the rows | `VACUUM`, `auto_vacuum`, any case, in `*.py`, `*.yaml`, `*.toml`, `*.ps1`, `*.sh`, `*.ts` of the whole tree | one word list in `test_ad1346_admission_shadow_report.py:113` | yes; none in `src` or `scripts`. A run by hand is outside this check (section 16) |
| A20: only `_visual_ask_still_counts` used v5's two arguments of `list_messages` | `list_messages(` with `role=` or `since=` in v5's `src` and in `tests` | `routers/agents.py:2991` of v5 | yes; so they can go |
| A21: v7's third argument and `through` have no other caller to serve | `_visual_ask_still_counts`, `messages_after(`, `live_call_started_after` in `**/*.py` of v6's candidate | the import `:47`, the definition `:2975`, the reads `:2985` and `:2989`, the call `:3701`; `live_call.py:65, 102`; `threads/__init__.py:1639`; this slice's test file | yes |
| A22: nothing in the route used the append's result, and the name is free | `append_message`, `_captain_row` in `routers/agents.py` of `d679306bd` | four appends (`:3150`, `:3157`, `:3236`, `:4011`), each a bare statement; the name nowhere | yes |
| A23: only the lookup and the attachments can hold a turn between its append and the decision | reading `routers/agents.py:3236-3569` on the base and `:3570-3703` in v6's candidate | the awaits at `:3272`, `:3318`, `:3323`, `:3361`, `:3372`, `:3497` of the base | yes; the upper end does not depend on it |

## 16. Prior Art and Blind Spots

**Internal.** AD-1031, AD-1060 and BF-632 (#973) are the quiet default; this slice adds one more reason beside "referenced", "changed" and "task", and moves none of their numbers. BF-1023 is the precedent for reading the Captain's rows of the thread in this route. `set_agent_mode` (AD-1156) is the precedent for a time from the store's clock in the thread's metadata. The faculty's pinned event bid (AD-1032, `attention_faculty.py:503-514`) is the precedent for a bid that no narrowing cuts; it pays its cost, and D8 differs there because of F1. The "captain role is not always the Captain" rule is AD-839's, as `skills/violin/practice_record.py:355` applies it; that helper belongs to the violin skill, so the router restates the one condition it needs.

**External** (v1's searches; two SQLite pages for v6; no reference-project review for a defect slice).
- [Telnyx's vision tool](https://developers.telnyx.com/docs/inference/ai-assistants/vision) lets the assistant decide when to look at a buffered frame. *Considered, left for later:* it needs a tool call on a spoken turn, and the scene here is already text.
- [LiveKit's vision guide](https://docs.livekit.io/agents/build/vision) attaches the newest frame to each user turn. *Rejected:* that is the every-turn scene the Captain tuned away.
- [Pydantic AI's camera example](https://pydantic.dev/docs/ai/examples/realtime/realtime-camera/) keeps all frames in the model's context and leaves silence to the model. *Rejected* for the same reason.
- [SQLite on row numbers](https://www.sqlite.org/autoinc.html): a new row gets one more than the largest number in the table, and numbers of deleted rows can be given out again. *Adopted:* the first is why the order holds, the second why the mark is the thread's own maximum (T14 `deleted`). `AUTOINCREMENT` would rule the second out, but needs another key and a rebuilt table.
- [SQLite's VACUUM page](https://www.sqlite.org/lang_vacuum.html): it may change the row numbers of a table with no integer primary key, and this is one. See the blind spot below.

**Blind spots.**
- **The first question** (D7) and **ordinary "I see"** (D2): neither is in the issue; without them the slice would either not start or start all the time.
- **A rule about one bid that is paid by the others.** v1 and v2 both moved the scene's cost onto something else and then had to protect that too. Since v3 nobody pays: the price is a prompt that may pass the budget by one scene (a description of at most 400 characters and its frame), against a default budget of 120,000.
- **The newest message is not always the one being answered** (N13). Every draft up to v6 took that for granted. The read now names its own end, so no order of finishing matters.
- **The clock.** It now decides one thing, the age of a question. After a backward step a question asked before it waits until the clock has passed it, and may then count for longer than ten minutes, by at most the step; a forward step makes it older at once. Neither can bring in another call or a fourth follow-up.
- **`VACUUM`, or a store filled again from a dump, while a call runs.** Row numbers can change then. Nothing in `src` or `scripts` does it (A19). By reading, new numbers would run from 1 in the old order, so none is larger than before: the running call would lose its follow-through until it is ended and started again, and no older question would come in.
- **A long call, or a long thread.** The read returns his whole side of the running call and may walk the thread's index. Section 7 measures both and names the limit and the way out.
- **A thread whose metadata does not decode** is read, not `None`, so a replay takes it for a call that ended, as the base's `is_live_call` does. The held turn read that metadata well minutes before, so it would have to break in between.
- **A call that never got its End** (a page that went away) keeps its flag and its start; the ten minutes still hold.
- **The quiet line after a call still reads "[Live camera]"**, though the picture is from the call, at most fifteen minutes back. It is the base's label for a held turn's scene and one line long; a label with an age would be a change to the bid for every turn.
- **Phrases are phrases.** The list is short and English, like the one beside it. If the Captain's real wording misses it, the check of section 1 says so before the build, and his live check after it.
- **The model may still be wrong.** The agent now has the description; what `qwen2.5vl:3b` wrote in it is another matter.
