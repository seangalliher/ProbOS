# AD-1460: a quiet member is invited once before a group chat ends

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02 (repair round 2, after the whole review of round 1)
**What round 2 changed:** findings 1 to 11. A decline now ends the turn at one point of the lifecycle; an invited reply is an episode that no dream learns from; structured work in a decline is not carried out; free time is read again at the asking; a room that an agent created is left out; recall gets the question without the scene. The promise about the reaction ceiling is narrowed to what AD-1393 can answer today (2.4).
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02 (repair round 3, after the delta review of round 2)
**What round 3 changed:** findings 12, 7 and 13. The text of an invited turn is the question alone, and the invitation stands beside it for the prompt (12; 2.5 lists who reads what). A question mark or a word of decision inside an address does not count, whatever the form of the address (7; 2.2). The evidence on `recall_query` is counted again at a named ref (13; section 14).
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02 (repair round 4, the redesign of the detector decided at the round-three brake; #2343, comment 8298871042)
**What round 4 changed:** F7, F14, F15 and F16. Whether a turn asks something is no longer decided by regular expressions over its Markdown source. The turn is parsed with `markdown-it-py`, and the rule looks at the words that are left (F7, F14, F15; 2.2, S-1). When a declined turn can leave a snapshot of telemetry is stated as the code has it (F16; 2.5, section 8). No other choice moved.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02 (repair round 5, a delta review only, decided at the brake after round 4; #2343, comment 8300880569)
**What round 5 changed:** one finding. An existing test, `tests/test_ad1378_s0_turn_provenance.py`, counted two calls of `_fan_one_round`, and this slice adds a third. T-7 changes that test, so that it reads all three calls and the one caller of the invitation round; M63 and M64 hold it. Nothing under `src/` moved. Also corrected: the groups of section 7 are selections by name and do not cover the suite. G9c is added, and 14.1 adds a supplemental selection of 108 files, one of which is also in G3.
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2343. This is slice 1 ("invite"); the issue stays open for slice 2 ("show that it mattered"), which waits for #2325.
**Dependencies:** AD-1457 and AD-1458 under it. AD-1459 may be under it: no block needs it, and each SEARCH text stands once with it and without it (section 13 names both trees). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid, a line of AD-1458's tree.
**Number:** AD-1460, from `scripts/ad_ceiling.py` (ceiling AD-1459, run by the orchestrator at 01:06Z). No other `prompts/ad-1460-*.md` exists in this worktree.
**Kind:** one slice, one gate. One new source module, nine changed ones, three generated documents, one new test file, six changed test files, and two texts at the root (a comment of `pyproject.toml`, a line of `THIRD_PARTY_LICENSES.md`). One new setting, off by default, and one new read route. No new table or column, no new dependency. **Size:** 39 edit blocks, 2 tracker blocks, 2 new files (the test file has 27 test functions, 79 cases).

Design: holds: the one suspect choice, patterns over the Markdown source, is replaced by the parser that the project already declares (`pyproject.toml:31`), so no list of address forms is kept here (2.2). The place, the one claim, the choice of members, the early return for a decline, the filter of the dream and the invitation beside the question stand after three reviews. Round 5 changes no choice: the property that the failing test guards still holds in the code (`thread_fanout.py:1875` is the only `captain_turn` that a call passes), and only its count of calls was out of date.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

In a group chat of five or more crew, as `config/system.yaml` is set, one member speaks in each round and the exchange stops after two more rounds (`max_speakers_per_turn: 1`, `max_agent_rounds: 2`; smaller rooms mostly ask everyone: `scale_aware_facilitation_enabled`). So a Captain's question is answered by at most a few members, chosen by who spoke last and by trust. A member whose work bears on the question may never be asked, and nobody sees that. Issue #2343 wants such a member asked once, with a real question, and wants "nothing to add" to cost it nothing.

## 2. Decisions

### 2.1 Where it starts: the issue's premise is half right

The issue says to start at the AD-915 facilitator, "which already decides when an exchange ends".

- **What is there.** `src/probos/cognitive/chat_facilitator.py` ranks the members for one round and says whether the last replies agree. It is pure: it keeps no state, does not know who has spoken in the thread, and does not know whether the thread asks anything.
- **What ends the exchange** is its caller, `group_chat_fanout` in `src/probos/routers/thread_fanout.py`: the facilitator's convergence, the cap on rounds, or a round in which all decline. That is the place, after the last round and before the replies go back to the Captain.
- **Only group chats.** The Ward Room has no facilitator and no such point: a thread there just gets no more posts. It is left out, and the issue's "thread" is read as a group chat.

The invitation stands after the two trust readers of the fan-out (`_record_conversation_trust`, `_observe_conversation_corrections`), so they never see an invited reply. It stands before the deliberation shadow of AD-1428, which counts it as one more round when somebody answered.

### 2.2 The rule (this is the full statement; the docstring of `quiet_voices.py` repeats it and other texts refer to it)

**When.** The Captain's turn in a group chat has run its rounds, and the turn asks something (`asks_something`). Not in a room that an agent created, whoever posts in it, not in a task room, and not in a live call.

**What asks something** is decided in two steps. No regular expression reads the Markdown source for it.

1. *The words are read* (`_words`). The turn is parsed as CommonMark, and the text of its paragraphs, headings, lists and quotes is kept, with the labels of its links. A code span, an image and a web address in angle brackets each leave one mark that is no word. Emphasis, the two ends of a link and an HTML tag leave nothing. Code blocks, HTML blocks, the addresses and titles of links, and reference definitions are not read.
2. *Each run is judged.* A run is what stands between two spaces. The turn asks something if a question mark ends a run, or if a word of decision (or one of the short phrases of `_ASKS`) is a run of its own, marks aside: quotes and brackets before it, and punctuation after it. A slash, a hyphen, an underscore and the signs that an address can go on with are no such marks.

So no address in a link, an image, a code span or angle brackets makes a turn count, and no part of a longer bare address is a word of decision. A doubt leaves everybody uninvited.

**Limits of this reading, all accepted:**

- *A bare address that ends in a question mark counts*, marks aside, also when the parser took out emphasis or a tag at its end (`/log?<day>`). Its form cannot be told from "Did you see https://example.test/log?", which must count.
- *A bare run that is only a word of decision counts*, also where a file of that name is meant.
- *What the parser does not take for a link, an image or code is read as plain words:* a malformed link, such as one with a space in its address, and a code span without its end. So is a bare path with a space in it. Past the parser's own limits (32 brackets inside an address, 20 levels of nesting) text is read as plain words or not at all.
- *The label of a link is words*, also when the label is itself an address.
- *A question or a word of decision does not count* in code (text indented by four spaces is code), in an HTML block, in the text or title of an image, in the title of a link, or in a reference definition (`[name]: word?`).
- *A mark that is joined to more text does not count:* "decide/vote", "vote-count", "Ready?<br>Go". Only the sign `?` is a question mark.
- *An escape or an entity is read as the character it stands for.*

**Who.** A crew member of the room can be invited if

1. it has never spoken in the thread, and was not asked in this turn (one that was asked and declined has answered);
2. it is not in free time, when it is chosen and when it is asked (2.4);
3. the ledger of AD-1393 would admit one more reaction of it now (2.4); and
4. its post record shares a word with the question: title, department, what the department does, and the summaries of its work. Here the words of an address count as each other word: once the turn asks something, they say what it is about.

Most shared words first, then the order of the room; at most two.

**How often.** A thread has one such round in its life. So it has at most two invitations, and no member is invited in it twice.

**How.** One text for each member, made from its post record, without a model (2.3). `[NO_RESPONSE]` is a full answer.

### 2.3 Who is asked and how: the options

| Option for the choice | Correct | Safe | Model calls | Ruling |
|---|---|---|---|---|
| **A. Words of the post record against the question** | coarse; says why it chose | public data, no score | 0 | **chosen** |
| B. The facilitator's own ranking | its department score compares the question with "medical diagnostician" and is nearly always 0, so trust decides | links the invitation to trust, which the issue forbids | 0 | rejected |
| C. Search each member's memories | best for a fact held outside the post | reads private memories, also of direct messages, for a choice that the room can see | 0, but one embedding search each | rejected |
| D. Hebbian or skill routing | favours who did well before | rewards past success | 0 | rejected |
| E. Standing interests | good, few members have them | fine | 0 | considered, deferred |
| F. A model chooses | best | its reason is not checkable | 1 for each question | rejected |

Memory still counts, at the right place: the invited member's own turn recalls with the question. For an invited turn `text` is the question alone, without the scene that leads the text of a group turn when perception is on, because `_dm_recall_query` takes its first 200 characters. **Limit:** a member that holds a fact far from its post is not found by A.

**The text:** the question, then that the discussion is about to end and the member has not spoken here, its title and department, the piece of its work that shares most words with the question, and: "Does anything from that work, or anything you remember, bear on the question and has not been said here yet?" It does not pretend that the Captain asked: it goes without a speaker, as a later round does, and without the mark of the Captain's own words (AD-1378).

**The path.** One more call of `_fan_one_round`, with both members and no cap, so stops, perception, receipts and tools are those of each group turn. A decline ends earlier than in such a turn (2.5). The answer comes back as a message of the room and in the reply to the Captain's POST. No round follows on it. The invitation round is not the Captain's turn: it never passes `captain_turn`, so round 0 stays the only round that can carry that mark (AD-1378 S0; T-7 holds it).

### 2.4 The limits

- **Free time.** No protected window is in the code: AD-1395 (#1975) is open. What is there is the cause `free` of AD-1393: a proactive think without a duty, or a move in a game. So "in free time" means that a cycle with that cause runs for the member now. New: `CognitiveAgent.in_free_time`. A member that cannot say it is passed over. It is read when the members are chosen, and again after the scene was refreshed, in the statement before the send, with no await between. Free time that begins after the send is not seen, and the gather of a proactive think, before its cycle starts, is not counted.
- **The reaction ceiling (this is the full statement).** No ceiling is enforced in the ship: AD-1395 is open. What is there is the ledger of AD-1393, which says what it would admit. New: `CrewAttentionShadow.has_room_for_reaction` asks it. So "inside the reaction ceiling" means here: **a member whom that ledger would refuse a reaction now is not asked.** Without the ledger nobody is invited, and a WARNING says so; the trial needs `cognitive_journal.crew_attention_shadow: true` as well. An invitation is **asked for and not charged**, so it does not lower what the next one finds, and over several threads this is no cap. What bounds invitations is another thing: each round needs a new thread with a question of the Captain, and asks two at most. A real ceiling needs admission with a charge, a refund for a decline and one for a failed turn, and ordinary group turns on the same ledger (they are on none today); that is the single gate of AD-1395, and the invitation joins it there. A charge made here would be a second budget, and would change what AD-1393 measures.
- **Two per thread, once each, over a restart.** The number of members chosen is put in the thread's metadata, key `invitations`, in one transaction, before they are asked. One that is passed over at the last moment stays in the number. A second claim finds it and asks nobody. It names no one. It goes with the thread when that is deleted or purged. A crash between the claim and the asking loses the round and never doubles it.
- **A blind first round (#2076)** is not built, and no thread can say that it is blind. Rule 1 covers it: a turn in which all were asked leaves nobody to invite.

### 2.5 What an invited turn leaves (this is the full statement)

**A decline** is what the fan-out reads as one: `[NO_RESPONSE]` anywhere in the answer, in any case, or no words (`declines`). It is read at two points: in the lifecycle right after `decide`, which then returns (S-8.5), and in the fan-out right after the send (S-2.13). Nothing after either point runs for it. **An answer** is a turn like each group turn, with two exceptions: no dream learns from its episode, and it says nothing about a strategy.

**The two texts of the turn.** The intent's `text` is the question ("Captain: ..."). The invitation, led by the scene when there is one, is the parameter `invitation`, and `_format_direct_message_trigger` alone reads it, for the prompt. So whatever else takes the words of the turn, now or later, takes the question.

"As each" means: as each group turn, with the question and with no word that it was an invitation. What the member itself writes is its own: if it says that it was invited, its message and what is made of it say so. The last column names the test, or says that it was read. Lines are those of the candidate of round 2.

| Place | Decline | Answer | Held by |
|---|---|---|---|
| What reads `text`: recall with its classifier and anchors (`cognitive_agent.py:849`), the excerpt of a transcript (`:12990`), the look at its own telemetry and the goal of salience (`:11416`), the summary of the action (`:9305`) | the question | the question | the asked pair test for `text`; the recall, the real member and the invited answer test for its readers |
| The snapshot of its own telemetry in working memory (`:11436`) | none, unless the question matches the existing introspection detector (`_is_introspective_query`, `:10887`), which also matches words such as sleep, dream and offline; then as each, before the answer | as each | the real member test, the invited answer test; the exception read |
| What takes the whole prompt: the model call and its reply cache in memory; the journal row and the manifest of the message (a hash and lengths) | as each | as each | read |
| The room, the reply to the POST | nothing | one message, marked `invited` | the decline test, the message test |
| The steps for structured work in a reply (`run_escalation_only`: notebook, task, action, image) | not run | as each | the structured decline test |
| The group episode | none | stored and recalled as each, with `invited` in its outcome. `_outcome_evidence` leaves it out of all that a dream learns: trust, Hebbian weights, contradictions, pre-warming, clusters with what is made of them, the evolution of procedures | the dream test |
| The member's working memory (action, conclusion, reasoning), also as it is persisted, and the thought episode | nothing | as each: the action quotes the question and the reply, the conclusion and the thought are the reply's first line; reasoning comes from a chain alone, and a direct message runs none | the real member test, the invited answer test |
| Its confidence, its counts, `last_active` | nothing | as each | the real member test |
| The Counselor's profile of it, `SELF_MODEL_DRIFT`, the check for a memory leak | nothing | as each | the real member test for the profile; read |
| The use of a skill | nothing | as each | the real member test |
| The worth of a strategy (`StrategyAdvisor.record_outcome`, inside `decide`) | nothing | nothing | the real member test |
| The end of a task (`TASK_EXECUTION_COMPLETE`), what a procedure is worth, `PROCEDURE_FALLBACK_LEARNING` | nothing | as each | the real member test for the two events; read |
| The member's own action episode (`_store_action_episode`) | none | none: it passes over each message from `hxi_profile` | read |
| The trust readers of the fan-out | nothing | nothing (2.1) | the trust reader test |
| The deliberation shadow (AD-1428) | nothing | one more round | the message test |
| The ledger of AD-1393 and its rows | nothing | nothing (2.4) | the decline test, the ceiling test |
| The thread's metadata; the log | the number chosen; one INFO line with the thread and two numbers | the same | the decline test |
| The journal: the model call, the cause of the cycle | as each: `priority`/`dm`, and `no_response` for the bare marker alone, else `answered` | as each | read |
| The receipts of AD-1454, AD-1457 and AD-1459, when on | as each: what was shown; the early return gives the same metadata | as each | read |
| The decision cache (off by default) | `invited` and `invitation` are in `params`, so in the key, which is a hash: an invited turn and another one never share an answer, which is right | the same | read |
| The steps that act on an answer (a task, a title, a deliberation), the group episode's input, the capture of owned steps | not run; none; the question | the question: each is given `trigger_body` (`thread_fanout.py:879`, `:996`, `:1002`, `:1214`) | the invited answer test for the episode; read |

**Not reached by a group turn:** the promotion of a long turn to a work item, which would put `text` on the board (`cognitive_agent.py:1075`; the tool loop passes over a group chat, `:5197`); the reply pipeline's retry and its own memory steps (`reply_pipeline.py:573-585`).

Three more readers of episodes in a dream do not use `_outcome_evidence` and find nothing in this one: the skill step reads `intent_type`, which an `Episode` does not have (`dreaming.py:2740`); the attribution step reads scores from `dag_summary`, which a group episode leaves empty (`:3022`); the procedure challenger reads ids that came out of the filter (`procedure_challenger.py:296-298`). Retrieval practice takes the episode as it takes each memory (`retrieval_practice.py:254`, `:292`), and the filter's own text leaves that step out.

**Written before the answer is known,** so the same for a decline and an answer, and saying only that a turn ran: the access times of recalled memories, the search for a procedure, the hits and misses of the prediction cache, the counts of the bus, the shadow of admission, the note of activity of perception, the timing lines of the log. The reply check (AD-1458) is for the Ward Room.

A turn that **fails** is not a decline. If it raises, no record of the member is written after the raise; without a model client it counts as each failed turn. A reply of a procedure that started other steps (`compound`) is never read as a decline in the lifecycle.

Asked minus added is "no message", for whatever reason: a decline, a failed model, a stopped member, one that was passed over at the last moment. It is never called a decline, and it has no name. In a small room a reader can guess who was asked and did not answer; the ship does not say it.

### 2.6 The setting, the count and the cost

The setting is `group_chat.quiet_voices`: `off` (the default) or `invite`. Off, the fan-out reads one setting more, compares with None, and makes no object for it. In the agent a counter, three comparisons and one look at the parameters stay, and in a dream one more look at each episode.

**The parser is imported and made at the first call of `asks_something`, not when the module is imported.** That call stands behind the setting. So off, this slice neither imports nor makes the parser, at the start of the ship or in `group_chat_fanout`, and "off means as before" needs no exception for it. A parser made at import would be one object and one package at each start, also while off. On, the first turn that is looked at pays for the import, and later turns share the one parser: it keeps no state of a turn, because each parse makes its own.

**The count** is over threads, which is why it is no mark on a member. `GET /api/threads/invitation-totals` gives `threads` (that had the round), `asked` and `added`, over the threads that are still there. An invited reply carries `invited: true` in its metadata, so that the Captain can find it and judge it. It may not be counted per member, and no route does.

**Cost.** At most two more turns in the life of a thread. A turn can make more than one model call when it uses tools, up to the limits that each group turn has. With perception on, one more description of the picture can come. The Captain's message waits for these turns. The journal does not name the thread of a group turn, so "model calls per thread" cannot be read there; a test holds that the sends are those of today plus the invited ones. On, each Captain's turn in a group chat that is no task room and no live call is parsed once, on the event loop, also in a thread that had its round. The length of a message is not limited (`routers/threads.py:98`), and neither the import nor the parse of a very long message was measured. If the parser raises, the round is given up with a WARNING and the replies stand (S-2.8).

### 2.7 Rejected, each heavier than the issue needs

- A table of invitations, or a journal row for each: it would name who was asked.
- A follow-up round on the invited replies: more calls than the invitations, which the issue forbids.
- A hook in the Ward Room: no point there where a thread ends.
- Its own budget or ceiling beside that of AD-1393: two rules for one limit.
- An enforcing ceiling or a window for free time: that is AD-1395.
- A guard at each place that a decline could mark: one early return skips them all, also one that is added later.
- Regular expressions over the Markdown source to find what asks: brackets nest to any depth, so the list of address forms never ends. Three rounds each left or opened one.
- Only a question mark at the end of the message: it misses "Is it low? Tell me." and each turn that heads for a decision, which #2343 asks for.
- The invitation in `text`, with the question beside it for recall and for each record: every reader of `text`, also one that is added later, would have to know it.
- No episode for an invited reply, or one without `success`: the first takes the member's memory of what it said; the second is read as a failure by the Hebbian replay (`dreaming.py:2658`).
- A split that leaves the lifecycle for later: the third acceptance line would then not be met.

### 2.8 What this slice meets

| Line of #2343 | Here |
|---|---|
| Acceptance: off by default and identical to today when off, with a test | met |
| Acceptance: at most two per thread, each member once, none in free time, with tests | met, with "free time" as in 2.4 |
| Acceptance: declining leaves no mark on the member, with a test | met, as in 2.5 |
| Design: "always inside the reaction ceiling (AD-1395, #1975)" | **open until AD-1395:** the ledger is asked, and nothing is enforced (2.4). The issue's Acceptance section does not name it |
| The slice "show that it mattered" and its lines | slice 2, after #2325 |

## 3. Implementation

In the commands, `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-10, T-1 to T-7, D-1, D-2 and the three generated documents, subject `AD-1460: a quiet member is invited once before a group chat ends (#2343)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2343.`

**Generated documents of C1, each once, in this order, after the blocks are applied and the new files are staged; then stage all three:**

1. `PY scripts/gen_config_reference.py`. Expected: one new row, `quiet_voices`, and the changed text of `crew_attention_shadow`.
2. `PY scripts/check_config_facade.py --update-baseline`. Expected: the new field and digests.
3. `PY scripts/check_store_traces.py --write`. Expected: in the row `chat_threads`, `update 12` becomes `update 13`, and nothing else. The table is `current-state`, so no answer is needed.

**Text that the stack and this contract both touch.** Same files, other lines; the blocks do not overlap. `dreaming.py` and `finalize.py` are changed by none of them; `pyproject.toml` and `THIRD_PARTY_LICENSES.md` are the same from AD-1459's first review to BF-1210.

| File | AD-1457 to AD-1459 | Here |
|---|---|---|
| `src/probos/routers/thread_fanout.py` | AD-1457: `_view` and its `params.update`; AD-1459: one argument of `history_note` | other lines; S-2.5 stands above `params.update(_view)` and S-2.6 below it |
| `src/probos/cognitive/cognitive_agent.py` | AD-1457 and AD-1459: imports, the docstring, the lines before and after `bind_cycle`, the call of `record_turn`; AD-1458: an import, `_self_post_ward_room_response`; AD-1459 puts `note_recalled(observation)` above `decision = await self.decide(observation)` | the seven SEARCH lines of S-8: none of them changed one. S-8.5 stands on the line below the call of `decide` |
| `tests/test_ad1270e1_config_facade.py` | AD-1458: the count 1951. BF-1210, which is built on this one, adds one more on the same line | the same line: 1951 to 1952 |
| `tests/test_ad1152_agentic_correlation.py` | BF-1210, later: one line near `:298` | another line |
| `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, both trackers, the ledger pair | each | each: generate again on the final base |

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 to T-7 that needs a change to pass; an import cycle; a change in a generated document that this section does not name.

### S-1: new file `src/probos/cognitive/quiet_voices.py`

```python
"""AD-1460 (#2343): which quiet members of a group chat are invited before a Captain's question ends, and with which words.

Pure: no I/O, no model. ``routers/thread_fanout.py`` gathers what it needs and sends the texts.

When: the Captain's turn has run its rounds and asks something (``asks_something``): in the words that a CommonMark parser
finds in it, a question mark ends a run, or a word of decision is a run of its own. What an address in a link, an image, a
code span or angle brackets holds is no word. Not in a room that an agent created, a task room or a live call.

Who: a crew member of the room that has never spoken in the thread, was not asked in this turn, is not in free time when
it is chosen and when it is asked (``CognitiveAgent.in_free_time``), whom the ledger of AD-1393 would admit one
more reaction (``CrewAttentionShadow.has_room_for_reaction``; asked and not charged, and without that ledger nobody is
invited), and whose post record shares a word with the question. Most shared words first, then the order of the room; at
most ``MAX_INVITATIONS``. How often: a thread has one such round in its life
(``ChatThreadStore.claim_invitations``). ``[NO_RESPONSE]`` is a full answer: the member's turn ends there (``declines``),
nothing counts it, and no record names who gave it as an answer to an invitation.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from markdown_it import MarkdownIt

MAX_INVITATIONS: Final = 2
#: Of a long question, what an invitation repeats.
MAX_QUESTION_CHARS: Final = 500
#: The key that marks, with True, the group episode of an invited reply: a memory, and no evidence for a dream.
EPISODE_INVITED_KEY: Final = "invited"

# What a code span, an image or an address that is a link of itself leaves among the words: a mark that is none.
_NO_WORD: Final = "\x60"
# A run is what stands between two spaces. A word of decision starts one, after quotes and brackets alone.
_STARTS: Final = r"(?<!\S)[\"'(\[{\u201c\u2018\u00ab\u00bf\u00a1]*"
# It ends the run, as a question mark does: punctuation alone may follow, and no sign that an address can go on with.
_ENDS: Final = r"(?=[^\s\w/\\=&#%+@$~*<>\x60-]*(?!\S))"
# Read over the words that _words gives, and never over the Markdown source of a turn.
_ASKS = re.compile(
    r"(?:\?|" + _STARTS + r"(?:decide|decision|choose|vote|recommend|settle|agree on|should (?:we|i)))" + _ENDS,
    re.IGNORECASE,
)
_NOTHING = re.compile(r"\[NO_RESPONSE\]", re.IGNORECASE)
_WORD = re.compile(r"[a-z]{4,}")
_KEY_CHARS: Final = 6
# Words that many posts and many questions have; they say nothing about whose work a question is.
_COMMON: Final = frozenset(
    "about agent agents also analysis analyze anything been captain could crew data department does everyone from have "
    "into more most need report reports ship should some system systems than that their them then there they think this "
    "using want were what when where which will with would your produce".split()
)


@dataclass(frozen=True)
class MemberPost:
    """What the ship's organization says of one member's post: no score, and nothing that the member has done."""

    agent_id: str
    title: str
    department: str
    about: str
    work: tuple[str, ...] = ()


@functools.cache
def _parser() -> MarkdownIt:
    """The CommonMark parser, imported and made at the first turn that is looked at: never while the setting is off."""
    from markdown_it import MarkdownIt

    class _Reader(MarkdownIt):
        def validateLink(self, url: str) -> bool:
            """A link whose address a page would refuse (``file:``) is a link here too: nothing of it is shown."""
            return True

    return _Reader("commonmark")


def _words(text: str) -> str:
    """The words of a turn: the text of its paragraphs, headings, lists and quotes, with the labels of its links."""
    words: list[str] = []
    for block in _parser().parse(text):
        address = False
        for token in block.children or ():
            if token.info == "auto":  # the two ends of a link whose text is its own address
                address = token.nesting > 0
            if token.type in ("code_inline", "image") or (address and token.type == "text"):
                words.append(_NO_WORD)
            elif token.type == "text":
                words.append(token.content)
            elif token.type in ("softbreak", "hardbreak"):
                words.append("\n")
        words.append("\n")  # a block ends here
    return "".join(words)


def asks_something(text: str) -> bool:
    """Whether a turn asks a question or heads for a decision, by its words (``_words``) alone."""
    return _ASKS.search(_words(text or "")) is not None


def declines(text: object) -> bool:
    """Whether a reply adds nothing, as the fan-out reads one: ``[NO_RESPONSE]`` anywhere, in any case, or no words once
    an echoed scene and the intent tag are out."""
    from probos.avatars.divergence_detector import strip_intent_self_tag  # at use: a decline is all that needs them
    from probos.perception.working_memory import strip_visual_context_block

    words = strip_intent_self_tag(strip_visual_context_block(text)) if isinstance(text, str) else ""
    return not words.strip() or _NOTHING.search(words) is not None


def episode_answers_invitation(episode: object) -> bool:
    """Whether an episode keeps an invited reply. Any other shape reads False."""
    outcomes = episode.get("outcomes") if isinstance(episode, dict) else getattr(episode, "outcomes", None)
    return isinstance(outcomes, list) and any(
        isinstance(outcome, dict) and outcome.get(EPISODE_INVITED_KEY) is True for outcome in outcomes
    )


def _keys(text: str) -> set[str]:
    words = (word for word in _WORD.findall(text.lower()) if word not in _COMMON)
    return {(word[:-1] if word.endswith("s") and len(word) > 4 else word)[:_KEY_CHARS] for word in words}


def invitation_text(question: str, member: MemberPost) -> str:
    """The one question for ``member``, about the piece of its work that shares most words with ``question``. It
    is for the prompt alone: recall and the member's records get the question."""
    wanted = _keys(question)
    pieces = [piece for piece in (*member.work, member.about) if piece]
    piece = max(pieces, key=lambda text: len(wanted & _keys(text)), default=member.title)
    return (
        f"{question.strip()[:MAX_QUESTION_CHARS]}\n\n"
        "The discussion of this question in the room is about to end, and you have not spoken here. You are asked as "
        f"{member.title} ({member.department}). Your work includes: {piece}\n"
        "Does anything from that work, or anything you remember, bear on the question and has not been said here yet? "
        "If yes, say that one thing in a few sentences. If no, answer [NO_RESPONSE]. That is a full answer and needs no "
        "reason."
    )


def choose_quiet_voices(question: str, members: Sequence[MemberPost]) -> dict[str, str]:
    """The members to invite, best first, each with its text. ``members`` are those who can be invited, in the order of
    the room; one whose post shares no word with the question is not chosen."""
    wanted = _keys(question)
    scored = [
        (len(wanted & _keys(" ".join((member.title, member.department, member.about, *member.work)))), member)
        for member in members
    ]
    best = sorted((pair for pair in scored if pair[0]), key=lambda pair: -pair[0])
    return {member.agent_id: invitation_text(question, member) for _, member in best[:MAX_INVITATIONS]}
```

### S-2: `src/probos/routers/thread_fanout.py` (14 blocks)

S-2.1, `:45`.

SEARCH:
```python
from probos.cognitive.live_call import mark_live_call  # AD-1436
```
REPLACE:
```python
from probos.cognitive.live_call import is_live_call, mark_live_call  # AD-1436
```

S-2.2, `:55`.

SEARCH:
```python
from probos.cognitive.similarity import jaccard_similarity, text_to_words
```
REPLACE:
```python
from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
from probos.cognitive.quiet_voices import (  # AD-1460
    EPISODE_INVITED_KEY,
    MemberPost,
    asks_something,
    choose_quiet_voices,
    declines,
)
from probos.cognitive.similarity import jaccard_similarity, text_to_words
```

S-2.3, `:572`.

SEARCH:
```python
    _dispatched: set[str] | None = None,
) -> list[dict[str, Any]]:
```
REPLACE:
```python
    _dispatched: set[str] | None = None,
    invitations: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
```

S-2.4, `:598`.

SEARCH:
```python
    receives every agent the round asks, a member who declines included.
    """
```
REPLACE:
```python
    receives every agent the round asks, a member who declines included.

    ``invitations`` (AD-1460) gives a member its own text for the prompt, beside ``trigger_body``, which recall and the
    records read; its intent, the message it posts and the episode of that are marked ``invited``. A member whose free
    time began meanwhile is not asked.
    """
```

S-2.5, `:792`.

SEARCH:
```python
        params: dict[str, Any] = {
            "text": trigger_body,
```
REPLACE:
```python
        invitation = invitations.get(agent_id) if invitations is not None else None  # AD-1460
        params: dict[str, Any] = {
            "text": trigger_body,
```

S-2.6, `:820`.

SEARCH:
```python
            params["text"] = f"{_scene_block}\n\n{trigger_body}"
```
REPLACE:
```python
            params["text"] = f"{_scene_block}\n\n{trigger_body}"
        if invitation:
            # AD-1460: ``text`` is the question alone, for all that recalls with it or keeps it. The invitation, with the
            # scene, stands beside it, and CognitiveAgent._format_direct_message_trigger alone reads it.
            params["text"] = trigger_body
            params["invitation"] = f"{_scene_block}\n\n{invitation}" if _scene_block else invitation
            params["invited"] = True  # a decline ends the turn (CognitiveAgent._run_cognitive_lifecycle)
```

S-2.7, `:1087`.

SEARCH:
```python
            metadata: dict[str, Any] = {"intent_id": intent.id, "fanout": "ad914"}
```
REPLACE:
```python
            metadata: dict[str, Any] = {"intent_id": intent.id, "fanout": "ad914"}
            if invitation:
                metadata["invited"] = True  # AD-1460
```

S-2.8, `:1612`.

SEARCH:
```python
async def group_chat_fanout(
```
REPLACE:
```python
def _choose_invitations(
    runtime: Any, store: Any, thread_id: str, *, question: str, agent_ids: list[str], asked: set[str],
) -> dict[str, str]:
    """AD-1460 (#2343): the members to invite and the text for each (``cognitive/quiet_voices.py`` states the rule).
    ``asked`` are the members that this turn has asked. The thread is read again: a call may have begun meanwhile."""
    thread = store.get_thread(thread_id)
    if thread is None or thread.task_id is not None or is_live_call(thread) or not asks_something(question):
        return {}
    if (thread.metadata or {}).get("created_by_agent"):
        return {}  # an agent's room (AgentGroupChatService), also when the Captain posts in it later
    shadow = getattr(runtime, "crew_attention_shadow", None)
    if type(shadow) is not CrewAttentionShadow:
        logger.warning(
            "AD-1460: nobody is invited in thread=%s: group_chat.quiet_voices needs "
            "cognitive_journal.crew_attention_shadow, whose ledger it asks about each member", thread_id,
        )
        return {}
    heard = asked | store.agent_authors(thread_id)
    members: list[MemberPost] = []
    for agent_id in dict.fromkeys(agent_ids):
        agent = runtime.registry.get(agent_id)
        if agent_id in heard or getattr(agent, "in_free_time", None) is not False:
            continue
        if not shadow.has_room_for_reaction(agent_id, thread_id=thread_id):
            continue
        post = runtime.ontology.get_post_for_agent(agent.agent_type)
        if post is None:
            continue
        department = runtime.ontology.get_department(post.department_id)
        members.append(MemberPost(
            agent_id=agent_id, title=post.title,
            department=department.name if department is not None else post.department_id,
            about=department.description if department is not None else "",
            work=tuple(capability.summary for capability in post.capabilities),
        ))
    return choose_quiet_voices(question, members)


async def _invite_quiet_voices(
    runtime: Any, store: Any, thread_id: str, *, question: str, agent_ids: list[str], asked: set[str],
    **round_args: Any,
) -> list[dict[str, Any]]:
    """AD-1460 (#2343): the one invitation round of a thread; returns the replies, [] when nobody is asked or all
    decline. ``round_args`` are what each round of this fan-out is given. Tier-2: a failure is logged, and the replies
    gathered before it stand. The log names no member."""
    try:
        invitations = _choose_invitations(
            runtime, store, thread_id, question=question, agent_ids=agent_ids, asked=asked,
        )
        if not invitations or not store.claim_invitations(thread_id, len(invitations)):
            return []
        replies = await _fan_one_round(
            runtime, store, thread_id,
            trigger_body=f"Captain: {question}", candidate_ids=list(invitations), exclude_ids=set(),
            vision_messages=None, max_speakers_override=0, convergence_gated=False, invitations=invitations,
            **round_args,
        )
    except Exception:
        logger.warning(
            "AD-1460: the invitation round failed for thread=%s; returning the replies gathered so far",
            thread_id, exc_info=True,
        )
        return []
    logger.info("AD-1460: thread=%s invited=%d added=%d", thread_id, len(invitations), len(replies))
    return replies


async def group_chat_fanout(
```

S-2.9, `:1638`.

SEARCH:
```python
    reactivity once a live-refresh exists is forward marker AD-935a.)
    """
```
REPLACE:
```python
    reactivity once a live-refresh exists is forward marker AD-935a.)

    AD-1460 (#2343): with ``group_chat.quiet_voices`` at ``invite``, a Captain's question may get one more round, for
    members who were not heard (``cognitive/quiet_voices.py`` states the rule). No round follows on it.
    """
```

S-2.10, `:1757`.

SEARCH:
```python
    round0_dispatched: set[str] = set()
```
REPLACE:
```python
    round0_dispatched: set[str] = set()
    asked_rounds: list[set[str]] | None = None  # AD-1460: whom each round asked; kept when an invitation can follow
    if opener_id is None and getattr(cfg, "quiet_voices", "off") == "invite":
        asked_rounds = [round0_dispatched]
```

S-2.11, `:1901`.

SEARCH:
```python
            nxt_dispatched: set[str] = set()
```
REPLACE:
```python
            nxt_dispatched: set[str] = set()
            if asked_rounds is not None:
                asked_rounds.append(nxt_dispatched)
```

S-2.12, `:1938`.

SEARCH:
```python
    _observe_conversation_corrections(runtime, thread, all_replies, agent_ids)
```
REPLACE:
```python
    _observe_conversation_corrections(runtime, thread, all_replies, agent_ids)
    # AD-1460 (#2343): after the two trust readers above, so that no invited reply reaches them.
    if asked_rounds is not None:
        invited_replies = await _invite_quiet_voices(
            runtime, store, thread_id, question=captain_body, agent_ids=agent_ids, asked=set().union(*asked_rounds),
            sanity_gate=sanity_gate, t_start=t_start, room_roster=room_roster, grounding_cue=grounding_cue,
            current_input_hashes=current_input_hashes, _semantic_replies=semantic_replies,
        )
        if invited_replies:
            all_replies.extend(invited_replies)
            round_ends.append(len(semantic_replies))  # one more round for the deliberation shadow
```

S-2.13, `:916`. The member is looked at for free time in the statement before the send. A decline goes out here, before the steps that carry out what a reply holds. The retry of BF-636 is for an addressed member; an invitation round has none.

SEARCH:
```python
        result, reply_text, _denied = await _dispatch_intent()
        # BF-636: an EMPTY result is a transient LLM failure, NOT a reply. For an
```
REPLACE:
```python
        # AD-1460: its free time may have begun while the round was prepared.
        if invitation is not None and getattr(agent, "in_free_time", None) is not False:
            return {"agent_id": agent_id, "callsign": callsign, "text": "", "_declined": True}
        result, reply_text, _denied = await _dispatch_intent()
        if invitation is not None and declines(reply_text):  # AD-1460: nothing that it holds is carried out
            return {"agent_id": agent_id, "callsign": callsign, "text": "", "_declined": True}
        # BF-636: an EMPTY result is a transient LLM failure, NOT a reply. For an
```

S-2.14, `:1260`.

SEARCH:
```python
                await episodic_memory.store(episode)
```
REPLACE:
```python
                if invitations is not None:  # AD-1460: a memory, and no evidence (dreaming._outcome_evidence)
                    episode.outcomes[0][EPISODE_INVITED_KEY] = True
                await episodic_memory.store(episode)
```

### S-3: `src/probos/threads/__init__.py` (1 block)

S-3.1, `:637`.

SEARCH:
```python
    def is_title_locked(self, thread_id: str) -> bool:
```
REPLACE:
```python
    def agent_authors(self, thread_id: str) -> set[str]:
        """AD-1460 (#2343): the agents that have a message in the thread, over all of its messages."""
        with _closing_connection(self._connect) as conn:
            rows = conn.execute(
                "SELECT DISTINCT author_id FROM chat_thread_messages WHERE thread_id = ? AND role = 'agent'",
                (thread_id,),
            ).fetchall()
        return {row["author_id"] for row in rows}

    def claim_invitations(self, thread_id: str, asked: int) -> bool:
        """AD-1460 (#2343): take the one invitation round of a thread for ``asked`` members.

        True for the first claim, which puts the number in ``metadata.invitations`` (no name). False when the thread had
        its round, or is gone. A scoped read-modify-write under ``BEGIN IMMEDIATE``, like :meth:`set_meeting_active`.
        """
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT metadata FROM chat_threads WHERE id = ?", (thread_id,)).fetchone()
                existing: dict = {}
                if row is not None and row["metadata"]:
                    try:
                        existing = json.loads(row["metadata"]) or {}
                    except (json.JSONDecodeError, TypeError):
                        existing = {}
                if row is None or "invitations" in existing:
                    conn.execute("ROLLBACK")
                    return False
                existing["invitations"] = asked
                conn.execute(
                    "UPDATE chat_threads SET metadata = ? WHERE id = ?", (json.dumps(existing), thread_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return True

    def invitation_totals(self) -> dict[str, int]:
        """AD-1460 (#2343): over the threads that are here now: ``threads`` that had an invitation round, members
        ``asked`` in them, and invited replies ``added``. It names no thread and no member."""
        with _closing_connection(self._connect) as conn:
            threads, asked = conn.execute(
                "SELECT COUNT(asked), COALESCE(SUM(asked), 0) FROM (SELECT CASE WHEN json_valid(metadata) "
                "THEN json_extract(metadata, '$.invitations') END AS asked FROM chat_threads)"
            ).fetchone()
            added = conn.execute(
                "SELECT COUNT(*) FROM chat_thread_messages WHERE role = 'agent' AND CASE WHEN json_valid(metadata) "
                "THEN json_extract(metadata, '$.invited') END = 1"
            ).fetchone()[0]
        return {"threads": threads, "asked": asked, "added": added}

    def is_title_locked(self, thread_id: str) -> bool:
```

### S-4: `src/probos/routers/threads.py` (1 block)

S-4.1, `:194`.

SEARCH:
```python
# AD-1092: batch per-room status (todos done/total + output count) so the
```
REPLACE:
```python
# AD-1460 (#2343): registered before /{thread_id} so the literal path wins.
@router.get("/invitation-totals")
async def invitation_totals(runtime: Any = Depends(get_runtime)) -> dict:
    """How many threads had an invitation round, how many members were asked and how many invited replies came. Asked
    minus added is "no message", for whatever reason. No thread and no member is named."""
    return _get_store(runtime).invitation_totals()


# AD-1092: batch per-room status (todos done/total + output count) so the
```

### S-5: `src/probos/config_models/experience.py` (1 block)

S-5.1, `:615`.

SEARCH:
```python
    independent_convergence: Literal["off", "shadow", "enforce"] = "off"
```
REPLACE:
```python
    independent_convergence: Literal["off", "shadow", "enforce"] = "off"
    # AD-1460 (#2343): invite asks at most two members who were not heard, once in the life of a thread, before a
    # Captain's question in a group chat ends (cognitive/quiet_voices.py states the rule). That is up to two more turns,
    # and the Captain's message waits for them. It needs cognitive_journal.crew_attention_shadow: that ledger is asked,
    # and not charged, and without it nobody is invited. Default off; the crew is told before the Captain turns it on.
    quiet_voices: Literal["off", "invite"] = "off"
```

### S-6: `src/probos/config_models/emergence.py` (1 block)

S-6.1, `:388`. The old words would not be true with an invitation that the ledger allows or stops.

SEARCH:
```python
            "and record each decision in this journal's crew_attention_shadow table. Changes no dispatch."
```
REPLACE:
```python
            "and record each decision in this journal's crew_attention_shadow table. Changes no dispatch there; "
            "group_chat.quiet_voices (AD-1460) asks the same policy before it invites a member."
```

### S-7: `src/probos/cognitive/crew_attention_shadow.py` (3 blocks)

S-7.1, `:12`.

SEARCH:
```python
replay keys on (``crew_attention_replay.replay_report``).
```
REPLACE:
```python
replay keys on (``crew_attention_replay.replay_report``).
AD-1460: ``has_room_for_reaction`` is the one question whose answer is acted on, by the invitations of a group chat.
```

S-7.2, `:25-33`.

SEARCH:
```python
from probos.cognitive.crew_attention_policy import (
    PARAMS_VERSION,
    AttentionLedger,
    AttentionPolicy,
    ShadowParams,
    shadow_row,
    would_be_from_cause,
)
from probos.cognitive.cycle_cause import classify_cause
```
REPLACE:
```python
from probos.cognitive.crew_attention_policy import (
    DECISION_ADMIT,
    PARAMS_VERSION,
    AttentionLedger,
    AttentionPolicy,
    ShadowParams,
    WouldBe,
    shadow_row,
    would_be_from_cause,
)
from probos.cognitive.cycle_cause import CAUSE_REACTION, classify_cause
```

S-7.3, `:96`.

SEARCH:
```python
    async def flush(self) -> int:
```
REPLACE:
```python
    def has_room_for_reaction(self, agent_id: str, *, thread_id: str) -> bool:
        """AD-1460 (#2343): whether the policy would admit one more reaction of ``agent_id`` in ``thread_id`` now. It
        records and charges nothing. An Exception is logged, and the answer is then False."""
        try:
            would_be = WouldBe(at=self._clock(), agent_id=agent_id, cause=CAUSE_REACTION, thread_id=thread_id)
            return self._policy.evaluate(self._ledger, would_be).decision == DECISION_ADMIT
        except Exception:
            logger.warning("AD-1460: the attention ledger could not be read; the member is not invited", exc_info=True)
            return False

    async def flush(self) -> int:
```

### S-8: `src/probos/cognitive/cognitive_agent.py` (7 blocks)

S-8.1, `:41`.

SEARCH:
```python
from probos.cognitive.cycle_cause import OUTCOME_ERROR, classify_cause, cycle_outcome, record_cycle_cause  # AD-1393 S1a
```
REPLACE:
```python
from probos.cognitive.cycle_cause import (  # AD-1393 S1a
    CAUSE_FREE,
    OUTCOME_ERROR,
    classify_cause,
    cycle_outcome,
    record_cycle_cause,
)
from probos.cognitive.quiet_voices import declines  # AD-1460
```

S-8.2, `:1309`.

SEARCH:
```python
    _initiative_tally: InitiativeCalibrationTally | None = None
```
REPLACE:
```python
    _initiative_tally: InitiativeCalibrationTally | None = None
    _free_cycles: int = 0  # AD-1460: the cycles of cause ``free`` that run for this agent now

    @property
    def in_free_time(self) -> bool:
        """AD-1460 (#2343): whether a cycle that ``classify_cause`` calls ``free`` runs for this agent now: a proactive
        think without a duty, or a move in a game."""
        return self._free_cycles > 0
```

S-8.3, `:8055`.

SEARCH:
```python
        token = bind_cycle(cycle_id)
```
REPLACE:
```python
        free = int(cause.cause == CAUSE_FREE)  # AD-1460
        self._free_cycles += free
        token = bind_cycle(cycle_id)
```

S-8.4, `:8073`.

SEARCH:
```python
            unbind_cycle(token)
```
REPLACE:
```python
            unbind_cycle(token)
            self._free_cycles -= free
```

S-8.5, `:8152`. The one point where a declined invitation ends. What it clears is what the end of each turn clears; what it returns has the metadata of each turn.

SEARCH:
```python
        decision["intent"] = intent.intent  # AD-398: propagate intent name to act()
```
REPLACE:
```python
        decision["intent"] = intent.intent  # AD-398: propagate intent name to act()
        # AD-1460 (#2343): an invited member that has nothing to add ends here. All that follows reads a turn as work
        # (the clinical checks, skills, act, working memory, episodes, procedures, confidence, the task event).
        if (
            intent.params.get("invited") is True and decision.get("action") != "error" and not decision.get("compound")
            and declines(decision.get("llm_output"))
        ):
            self._augmentation_skills_used, self._last_fallback_info = [], None
            if _wm:
                _wm.clear_correlation_id()
            self._current_correlation_id = ""
            if _captain_dm:
                write_stages(logger, intent.id, self.id)
            return IntentResult(
                intent_id=intent.id, agent_id=self.id, success=True, result=decision.get("llm_output"),
                confidence=self.confidence, metadata=_build_result_metadata({}, decision, observation),
            )
```

S-8.6, `:4219`.

SEARCH:
```python
            and observation.get("params", {}).get("_qualification_test") is not True
```
REPLACE:
```python
            and observation.get("params", {}).get("_qualification_test") is not True
            and observation.get("params", {}).get("invited") is not True  # AD-1460: nor does an invited turn
```

S-8.7, `:11222`. The one reader of the invitation.

SEARCH:
```python
        text = str(params.get("text", ""))
```
REPLACE:
```python
        # AD-1460: an invitation stands beside ``text``, which is then the question alone, for recall and the records.
        text = str(params.get("invitation") or params.get("text", ""))
```

### S-9: `src/probos/cognitive/dreaming.py` (2 blocks)

S-9.1, `:21`.

SEARCH:
```python
from probos.cognitive.gap_predictor import predict_gaps, detect_gaps, map_gap_to_skill, trigger_qualification_if_needed
```
REPLACE:
```python
from probos.cognitive.gap_predictor import predict_gaps, detect_gaps, map_gap_to_skill, trigger_qualification_if_needed
from probos.cognitive.quiet_voices import episode_answers_invitation  # AD-1460
```

S-9.2, `:100`.

SEARCH:
```python
    attribution, relationship inference.
    """
    return [ep for ep in episodes if not episode_ran_in_plan_mode(ep)]
```
REPLACE:
```python
    attribution, relationship inference.

    AD-1460 (#2343): the reply to an invitation in a group chat is left out too: being asked may earn a member nothing.
    """
    return [ep for ep in episodes if not episode_ran_in_plan_mode(ep) and not episode_answers_invitation(ep)]
```

### S-10: `src/probos/startup/finalize.py` (1 block)

S-10.1, `:4623`. The old words would not be true with an invitation that the ledger stops.

SEARCH:
```python
        "AD-1393 S3a: the shadow attention policy is on (run %s); it records decisions and changes no dispatch",
```
REPLACE:
```python
        "AD-1393 S3a: the shadow attention policy is on (run %s); it records decisions and changes no dispatch itself; "
        "group_chat.quiet_voices (AD-1460) asks it before it invites a member",
```

### T-1: new file `tests/test_ad1460_quiet_voices.py`

```python
"""AD-1460 (#2343): before a Captain's question in a group chat ends, at most two members who were not heard are asked once.

The real group_chat_fanout runs over a real ChatThreadStore, IntentBus, ontology and CrewAttentionShadow. A member is a
handler with a set answer, or a real CognitiveAgent where a test is about the member itself; the model is a stand-in. A
line marked "premise" asserts what a test's name takes for granted.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

import probos.cognitive.context_manifest as context_manifest
import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.counselor import CounselorAgent, CounselorProfileStore
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_WARD_ROOM, CrewAttentionShadow
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.cognitive.journal import CognitiveJournal
from probos.config import CommunicationsConfig, DreamingConfig, GroupChatConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.routing import REL_INTENT, HebbianRouter
from probos.mesh.signal import SignalManager
from probos.ontology import VesselOntologyService
from probos.routers import threads as threads_router
from probos.routers.deps import get_runtime
from probos.threads import ChatThreadStore
from probos.threads.agent_group_chat import AgentGroupChatService
from probos.types import Episode, IntentMessage, IntentResult, LLMRequest, LLMResponse
from tests.fixtures.ad1028_golden._capture_golden import _empty_sensorium

_ONTOLOGY = Path(__file__).parents[1] / "config" / "ontology"
_AGENTS = {
    "scout1": "scout", "bones1": "diagnostician", "arch1": "architect", "ops1": "operations_officer",
    "troi1": "counselor",
}
# By the ship's own post records: bones1 and troi1 share two words with it (health, cognitive), ops1 one (capacity), and
# scout1 and arch1 none.
_QUESTION = "Is the crew's cognitive health slipping, or is it a capacity problem?"
_DECLINE = "[NO_RESPONSE]"
_NOW = 1_000_000.0
# What a real member's turn sends out when it counts as work.
_TRACES = {"skill", "strategy", "procedure_fallback_learning", "task_execution_complete"}


class _Agent:
    def __init__(self, agent_type: str) -> None:
        self.agent_type = agent_type
        self.in_free_time = False


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return agent_type.title()

    def all_callsigns(self) -> dict[str, str]:
        return {agent_type: agent_type.title() for agent_type in _AGENTS.values()}


class _Memory:
    """Keeps each episode as the real store gives it back: written to its metadata and read from there."""

    def __init__(self) -> None:
        self.episodes: list[Episode] = []

    @property
    def agents(self) -> list[list[str]]:
        return [list(episode.agent_ids) for episode in self.episodes]

    async def store(self, episode: Episode) -> None:
        row = EpisodicMemory._episode_to_metadata(episode)
        self.episodes.append(EpisodicMemory._metadata_to_episode(episode.id, episode.user_input, row))


class _Deliberation:
    """Stands in for the AD-1428 S1 deliberation shadow and keeps the round ends that it is given."""

    def __init__(self) -> None:
        self.round_ends: list[int] = []

    async def record(self, config: Any, **kwargs: Any) -> None:
        self.round_ends = list(kwargs["round_ends"])

    async def record_retractions(self, **kwargs: Any) -> None:
        return None


@dataclass
class _Room:
    root: Path
    store: ChatThreadStore
    runtime: SimpleNamespace
    clock: Callable[[], float]
    agents: dict[str, Any]
    answers: dict[str, str]
    sent: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def asked(self) -> list[str]:
        return [agent_id for agent_id, _ in self.sent]

    def thread(self, participants: list[str] | None = None, **kwargs: Any) -> str:
        return self.store.create_thread(title="watch room", participants=participants or list(_AGENTS), **kwargs).id

    def metadata(self, thread_id: str) -> dict[str, Any]:
        thread = self.store.get_thread(thread_id)
        assert thread is not None
        return dict(thread.metadata)

    async def ask(self, thread_id: str, body: str = _QUESTION, *, opener: str | None = None) -> list[dict[str, Any]]:
        """The Captain's turn ``body`` (or an agent's opening), fanned out."""
        message = self.store.append_message(
            thread_id, author_id=opener or "captain", role="agent" if opener else "captain", body=body,
        )
        return await thread_fanout.group_chat_fanout(
            self.runtime, thread_id, captain_body=body, captain_msg=message, opener_id=opener,
        )


async def _room(
    root: Path, *, quiet: str | None = "invite", answers: dict[str, str] | None = None,
    bones: CognitiveAgent | None = None, **group_chat: Any,
) -> _Room:
    """Five crew members, one speaker a round and no cascade, unless ``group_chat`` says otherwise. ``bones`` is a real
    agent for the place of bones1."""
    root.mkdir(parents=True, exist_ok=True)
    values: dict[str, Any] = {"max_speakers_per_turn": 1, **group_chat}
    if quiet is not None:
        values["quiet_voices"] = quiet
    ontology = VesselOntologyService(_ONTOLOGY, data_dir=root / "ontology-data")
    await ontology.initialize()
    ticks = itertools.count(1)

    def clock() -> float:
        return float(next(ticks))

    agents: dict[str, Any] = {agent_id: _Agent(agent_type) for agent_id, agent_type in _AGENTS.items()}
    if bones is not None:
        agents["bones1"] = bones
    store = ChatThreadStore(root / "threads.db", clock=clock)
    bus = IntentBus(SignalManager(reap_interval=1.0))
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=bus, registry=agents, ontology=ontology, callsign_registry=_Callsigns(),
        project_store=None, trust_network=TrustNetwork(), episodic_memory=_Memory(),
        config=SimpleNamespace(
            group_chat=GroupChatConfig(**values), communications=CommunicationsConfig(), attachments=None,
        ),
        deliberation_shadow=_Deliberation(), independent_convergence=None,
        crew_attention_shadow=CrewAttentionShadow(journal=CognitiveJournal(db_path=None), clock=lambda: _NOW),
    )
    room = _Room(root, store, runtime, clock, agents, answers or {})

    def handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult | None]]:
        async def _h(intent: IntentMessage) -> IntentResult | None:
            room.sent.append((agent_id, dict(intent.params)))
            if bones is not None and agent_id == "bones1":
                return await bones.handle_intent(intent)
            return IntentResult(
                intent_id=intent.id, agent_id=agent_id, success=True,
                result=room.answers.get(agent_id, f"finding of {agent_id}"),
            )

        return _h

    for agent_id in _AGENTS:
        bus.subscribe(agent_id, handler(agent_id), intent_names=["direct_message"])
    return room


class _Mind:
    """A model with one answer to everything."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.prompts: list[str] = []

    async def complete(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.prompts.append(request.prompt)
        return LLMResponse(content=self.text, model="stand-in", tier=request.tier)


def _member(mind: _Mind, traces: list[str], counselor: CounselorAgent | None = None) -> CognitiveAgent:
    """A real agent for the place of bones1. Each of its turns finds a skill, a strategy and a procedure that is not near
    enough, and ``traces`` gets what the turn sends out."""

    async def nearly(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        return [{"id": "p1", "name": "stow", "score": 0.1}]

    async def exercised(*_args: Any, **_kwargs: Any) -> None:
        traces.append("skill")

    async def telemetry(*_args: Any) -> dict[str, Any]:
        return {"seen": True}

    member = CognitiveAgent(agent_id="bones1", instructions="Care for the crew.")
    member.agent_type, member.callsign = "diagnostician", "Bones"
    member._llm_client = mind
    member._dispatch_sensorium_async = _empty_sensorium  # type: ignore[method-assign]
    member._runtime = SimpleNamespace(
        config=SystemConfig(), cognitive_journal=None, episodic_memory=MockEpisodicMemory(), ontology=None,
        trust_network=None, recreation_service=None, procedure_store=SimpleNamespace(find_matching=nearly),
        registry=SimpleNamespace(get_by_pool=lambda pool: [counselor] if counselor and pool == "counselor" else []),
        emit_event=lambda kind, data: traces.append(getattr(kind, "value", kind)),
        _introspective_telemetry=SimpleNamespace(
            get_full_snapshot=telemetry, render_telemetry_context=lambda snapshot: "",
        ),
    )
    member._compose_organs()
    member.set_strategy_advisor(SimpleNamespace(
        query_strategies=lambda intent, agent_type: [{"id": "s1"}], format_for_context=lambda strategies: "",
        record_outcome=lambda strategy, agent_type, success: traces.append("strategy"),
    ))
    member._cognitive_skill_catalog = SimpleNamespace(
        find_augmentation_skills=lambda intent, **_kwargs: [SimpleNamespace(name="drill")],
        get_instructions=lambda name: "Do it well.",
    )
    member._skill_bridge = SimpleNamespace(check_proficiency_gate=lambda *_args: True, record_skill_exercise=exercised)
    return member


async def _marks(member: CognitiveAgent, profiles: CounselorProfileStore) -> list[Any]:
    """What a turn can leave on a member, one value for each place."""
    profile = await profiles.load_profile(member.id)
    assert profile is not None
    return [
        member.confidence, (member.meta.success_count, member.meta.failure_count), member.meta.last_active,
        len(member._working_memory._recent_actions), len(member._working_memory.get_active_conclusions()),
        await member._runtime.episodic_memory.count_for_agent(member.id),  # its thoughts
        profile.confabulation_rate,
    ]


def _totals(runtime: Any) -> Any:
    app = FastAPI()
    app.include_router(threads_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return TestClient(app).get("/api/threads/invitation-totals")


async def test_two_quiet_members_are_asked_about_their_own_work(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    await room.ask(room.thread())
    assert room.asked()[0] == "scout1"  # premise: round 0 asks the first of the room
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]  # and not ops1, which shares one word
    params = dict(room.sent)
    assert params["scout1"]["text"] == _QUESTION and "invited" not in params["scout1"]
    for agent_id, post, work in (
        ("bones1", "Chief Medical Officer (Medical)", "Crew health, cognitive diagnostics, treatment"),
        ("troi1", "Ship's Counselor (Bridge)", "Assess individual agent cognitive health"),
    ):
        text = params[agent_id]["invitation"]
        assert text.startswith(_QUESTION) and post in text and work in text and _DECLINE in text
        assert params[agent_id]["text"] == f"Captain: {_QUESTION}"  # for all that recalls with it or keeps it
        assert params[agent_id]["trigger_speaker"] == ""  # not shown as the Captain's own words
        assert params[agent_id]["invited"] is True and params[agent_id]["is_group_chat"] is True


async def test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    room.thread()  # a thread without an invitation round is not counted
    thread_id = room.thread()
    replies = await room.ask(thread_id)
    assert replies[0]["agent_id"] == "scout1"
    assert sorted(reply["agent_id"] for reply in replies[1:]) == ["bones1", "troi1"]
    marks = {
        message.author_id: message.metadata.get("invited")
        for message in room.store.list_messages(thread_id) if message.role == "agent"
    }
    assert marks == {"scout1": None, "bones1": True, "troi1": True}
    assert room.runtime.deliberation_shadow.round_ends == [1, 3]
    answer = _totals(room.runtime)
    assert (answer.status_code, answer.json()) == (200, {"threads": 1, "asked": 2, "added": 2})


@pytest.mark.parametrize("state", ["empty", "unavailable"])
async def test_the_totals_of_an_empty_and_of_a_missing_store(tmp_path: Path, state: str) -> None:
    room = await _room(tmp_path)
    if state == "unavailable":
        room.runtime.chat_thread_store = None
    answer = _totals(room.runtime)
    assert (answer.status_code, answer.json()) == (
        (200, {"threads": 0, "asked": 0, "added": 0}) if state == "empty"
        else (503, {"detail": "Chat thread store not available"})
    )


async def test_a_decline_leaves_nothing_that_names_the_member(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    room = await _room(tmp_path, answers={"bones1": _DECLINE, "troi1": f"Nothing new from my side. {_DECLINE}"})
    caplog.set_level(logging.INFO, logger=thread_fanout.logger.name)
    shadow = room.runtime.crew_attention_shadow
    before = shadow.stats()
    thread_id = room.thread()
    replies = await room.ask(thread_id)
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]
    assert [reply["agent_id"] for reply in replies] == ["scout1"]
    assert [message.author_id for message in room.store.list_messages(thread_id)] == ["captain", "scout1"]
    assert room.runtime.episodic_memory.agents == [["scout1"]]
    assert shadow.stats() == before
    assert room.metadata(thread_id) == {"invitations": 2}
    assert room.store.invitation_totals() == {"threads": 1, "asked": 2, "added": 0}
    lines = [record.getMessage() for record in caplog.records if "AD-1460" in record.getMessage()]
    assert len(lines) == 1 and lines[0].endswith("invited=2 added=0")
    assert not any(name in lines[0] for name in ("bones1", "troi1", "Diagnostician", "Counselor"))


@pytest.mark.parametrize("answer", [_DECLINE, "[no_response]", ""], ids=["exact", "lowercase", "empty"])
async def test_a_decline_leaves_no_mark_on_a_real_member(tmp_path: Path, answer: str) -> None:
    """The member's whole turn runs. The ordinary turn after it, which is answered, shows that each place is connected."""
    profiles = CounselorProfileStore(tmp_path)
    await profiles.start()
    try:
        counselor = CounselorAgent(agent_id="counselor-1", profile_store=profiles)
        mind, traces = _Mind(answer), []
        member = _member(mind, traces, counselor)
        profile = counselor.get_or_create_profile(member.id)
        profile.confabulation_rate = 0.5
        await profiles.save_profile(profile)
        room = await _room(tmp_path, bones=member)
        before = await _marks(member, profiles)
        replies = await room.ask(room.thread())
        await asyncio.sleep(0.01)  # a used skill is counted in a task of its own
        assert "bones1" in room.asked()[1:]
        assert mind.prompts  # premise: its model answered
        assert "bones1" not in [reply["agent_id"] for reply in replies]
        assert await _marks(member, profiles) == before
        assert _TRACES & set(traces) == set()
        assert member._last_fallback_info is None and member._augmentation_skills_used == []  # nor for its next turn
        assert member._working_memory._last_telemetry_snapshot is None  # test_an_invited_answer_... has its premise

        mind.text = "The sleep logs are short."
        await room.ask(room.thread(["bones1", "scout1", "arch1", "ops1", "troi1"]))
        await asyncio.sleep(0.01)
        assert "invited" not in [params for agent_id, params in room.sent if agent_id == "bones1"][-1]
        assert all(new != old for new, old in zip(await _marks(member, profiles), before, strict=True))
        assert _TRACES <= set(traces)
    finally:
        await profiles.stop()


async def test_an_invited_answer_keeps_the_question_and_no_word_of_the_invitation(tmp_path: Path) -> None:
    """The member's working memory as it is persisted, its thoughts, the episodes of the room and its messages."""
    mind = _Mind("The sleep logs are short.")
    member = _member(mind, [])
    room = await _room(tmp_path, bones=member)
    thread_id = room.thread()
    await room.ask(thread_id, "Health?")  # so short that the first hundred characters of the invitation go beyond it
    assert "bones1" in room.asked()[1:]
    invitation = dict(room.sent)["bones1"]["invitation"]
    assert invitation.startswith("Health?\n") and any(invitation in prompt for prompt in mind.prompts)
    kept = json.dumps([
        member._working_memory.to_dict(),
        [repr(episode) for episode in member._runtime.episodic_memory._episodes],
        [repr(episode) for episode in room.runtime.episodic_memory.episodes],
        [[message.body, message.metadata] for message in room.store.list_messages(thread_id)],
    ], default=str)
    assert "Responded to Captain's DM: 'Captain: Health?'" in kept and "[group chat] Captain: Health?" in kept
    words = ("discussion of this question", "not spoken here", "You are asked as", "full answer")
    assert all(word in invitation for word in words)  # premise
    assert [word for word in words if word in kept] == []

    # "anything you remember" is a word of the invitation: it asks for no look at the member's own telemetry.
    assert member._working_memory._last_telemetry_snapshot is None
    await room.ask(room.thread(["bones1", "scout1", "arch1", "ops1", "troi1"]), "Do you remember the health log?")
    assert member._working_memory._last_telemetry_snapshot == {"seen": True}  # premise: in a question it does


async def test_a_declined_invitation_carries_out_nothing_it_holds(tmp_path: Path) -> None:
    note = "[NOTEBOOK watch-log]\nkept\n[/NOTEBOOK]"
    room = await _room(tmp_path, answers={"scout1": f"Noted. {note}", "bones1": f"{note}\n{_DECLINE}"})
    saved: list[str] = []

    async def _save(agent: Any, text: str) -> tuple[str, list[dict[str, Any]]]:
        saved.append(agent.agent_type)
        return text.replace(note, "").strip(), [{"type": "notebook_write"}]

    room.runtime.proactive_loop = SimpleNamespace(extract_and_execute_notebooks=_save)
    await room.ask(room.thread())
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]
    assert saved == ["scout"]  # premise and point: the note in an answer is saved, the one in a decline is not


async def test_an_invited_answer_is_remembered_and_earns_nothing_in_a_dream(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    for _ in range(2):  # a dream counts a member from two episodes on
        await room.ask(room.thread())
    memory, trust, router = room.runtime.episodic_memory, room.runtime.trust_network, HebbianRouter()
    assert Counter(agent_id for ids in memory.agents for agent_id in ids) == {"scout1": 2, "bones1": 2, "troi1": 2}
    dream = DreamingEngine(router, trust, memory, DreamingConfig(trust_boost=0.1))
    dream._consolidate_trust(memory.episodes)
    dream._replay_episodes(memory.episodes)
    assert [agent_id for agent_id in _AGENTS if trust.get_record(agent_id) is not None] == ["scout1"]
    assert [agent_id for agent_id in _AGENTS if router.get_weight("direct_message", agent_id, REL_INTENT)] == ["scout1"]


async def test_an_invited_member_recalls_with_the_question_and_not_the_scene(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    scene = "--- Current Visual Context ---\n" + "A desk and a lamp. " * 15 + "\n--- End Visual Context ---"
    queries: list[str] = []
    start = context_manifest.start_recall

    def _start(observation: Any, *, query: str, captain_words: bool) -> None:
        queries.append(query)
        start(observation, query=query, captain_words=captain_words)

    monkeypatch.setattr(thread_fanout, "_render_agent_scene_block", lambda runtime, agent_id: scene)
    monkeypatch.setattr(context_manifest, "start_recall", _start)
    room = await _room(tmp_path, bones=_member(_Mind("The sleep logs are short."), []))
    await room.ask(room.thread())
    assert "bones1" in room.asked()[1:]
    assert dict(room.sent)["bones1"]["invitation"].startswith(scene) and len(scene) > 200  # premise
    assert queries == [f"Captain: {_QUESTION}"]


async def test_the_trust_readers_do_not_see_an_invited_reply(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    room = await _room(tmp_path)
    seen: list[list[str]] = []

    def _keep(runtime: Any, thread: Any, replies: list[dict[str, Any]], agent_ids: list[str]) -> None:
        seen.append([reply["agent_id"] for reply in replies])

    monkeypatch.setattr(thread_fanout, "_record_conversation_trust", _keep)
    monkeypatch.setattr(thread_fanout, "_observe_conversation_corrections", _keep)
    replies = await room.ask(room.thread())
    assert len(replies) == 3
    assert seen == [["scout1"], ["scout1"]]


async def test_off_by_default_the_room_is_as_before(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def _refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("nobody is invited while the setting is off")

    monkeypatch.setattr(thread_fanout, "_invite_quiet_voices", _refuse, raising=False)
    room = await _room(tmp_path, quiet=None)
    thread_id = room.thread()
    replies = await room.ask(thread_id)
    assert [reply["agent_id"] for reply in replies] == ["scout1"] == room.asked()
    assert room.sent[0][1]["text"] == _QUESTION and "invited" not in room.sent[0][1]
    assert room.metadata(thread_id) == {}
    assert all("invited" not in message.metadata for message in room.store.list_messages(thread_id))
    assert room.runtime.deliberation_shadow.round_ends == [1]


async def test_the_turns_are_those_of_today_and_the_invited_ones(tmp_path: Path) -> None:
    asked: dict[str | None, list[str]] = {}
    marker = 0
    for quiet in (None, "invite"):
        room = await _room(tmp_path / str(quiet), quiet=quiet, agent_reactivity_enabled=True)
        thread_id = room.thread()
        await room.ask(thread_id)
        asked[quiet] = room.asked()
        marker = room.metadata(thread_id).get("invitations", 0)
    today, invited = asked[None], asked["invite"][len(asked[None]):]
    assert len(today) > 1  # premise: the cascade ran
    assert asked["invite"][:len(today)] == today
    assert invited and not set(invited) & set(today)
    assert len(invited) == len(set(invited)) == marker <= 2


async def test_a_thread_has_one_invitation_round_also_after_a_restart(tmp_path: Path) -> None:
    room = await _room(tmp_path, answers={"bones1": _DECLINE, "troi1": _DECLINE})
    thread_id = room.thread()
    await room.ask(thread_id)
    assert sorted(room.asked()[1:]) == ["bones1", "troi1"]
    for restart in (False, True):
        if restart:
            room.store = room.runtime.chat_thread_store = ChatThreadStore(room.root / "threads.db", clock=room.clock)
        count = len(room.sent)
        await room.ask(thread_id)
        again = room.asked()[count:]
        assert len(again) == 1  # round 0 alone
        # premise: someone could still have been invited
        assert {"bones1", "troi1", "ops1"} - room.store.agent_authors(thread_id) - set(again)
    assert room.metadata(thread_id) == {"invitations": 2}
    count = len(room.sent)
    await room.ask(room.thread())
    assert len(room.sent) == count + 3  # another thread has its own


async def test_a_member_who_has_spoken_in_the_thread_is_not_invited(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    thread_id = room.thread()
    for agent_id in ("bones1", "troi1"):
        room.store.append_message(thread_id, author_id=agent_id, role="agent", body=f"earlier words of {agent_id}")
    await room.ask(thread_id)
    assert room.asked()[0] == "scout1"  # premise
    assert room.asked()[1:] == ["ops1"]


@pytest.mark.parametrize("cascade", [False, True], ids=["round0", "cascade"])
async def test_a_member_asked_in_this_turn_who_declined_is_not_asked_again(tmp_path: Path, cascade: bool) -> None:
    room = await _room(tmp_path, answers={"bones1": _DECLINE}, agent_reactivity_enabled=cascade)
    first = ["scout1", "bones1"] if cascade else ["bones1"]
    await room.ask(room.thread([*first, *(agent_id for agent_id in _AGENTS if agent_id not in first)]))
    assert room.asked()[:len(first)] == first  # premise: bones1 was asked in the turn itself
    assert sorted(room.asked()[len(first):]) == ["ops1", "troi1"]


@pytest.mark.parametrize("state", ["free", "cannot-say"])
async def test_a_member_in_free_time_is_passed_over(tmp_path: Path, state: str) -> None:
    room = await _room(tmp_path)
    if state == "free":
        room.agents["bones1"].in_free_time = True
    else:
        del room.agents["bones1"].in_free_time
    await room.ask(room.thread())
    assert room.asked()[0] == "scout1"
    assert sorted(room.asked()[1:]) == ["ops1", "troi1"]


class _CycleAgent(CognitiveAgent):
    """A real agent whose lifecycle is replaced: it notes whether it was in free time and ends as told."""

    agent_type = "ad1460_test"
    instructions = "AD-1460 cycle test agent."
    ends = "return"
    seen: bool | None = None
    held: asyncio.Event | None = None  # a proactive think waits for it

    async def _run_cognitive_lifecycle(self, intent: IntentMessage, *args: Any, **kwargs: Any) -> IntentResult:
        self.seen = self.in_free_time
        if self.held is not None and intent.intent == "proactive_think":
            await self.held.wait()
        if self.ends == "raise":
            raise RuntimeError("ad1460")
        if self.ends == "cancel":
            raise asyncio.CancelledError
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="done")


@pytest.mark.parametrize(
    ("intent", "params", "ends", "free"),
    [
        ("proactive_think", {}, "return", True),
        ("move_required", {"thread_id": "game"}, "return", True),
        ("proactive_think", {"duty": {"duty_id": "watch"}}, "return", False),
        ("direct_message", {"text": "hello"}, "return", False),
        ("proactive_think", {}, "raise", True),
        ("proactive_think", {}, "cancel", True),
    ],
    ids=["think", "game", "duty", "message", "raise", "cancel"],
)
async def test_free_time_lasts_as_long_as_a_free_cycle(intent: str, params: dict, ends: str, free: bool) -> None:
    agent = _CycleAgent()
    agent._runtime = SimpleNamespace(ontology=None)
    agent.ends = ends
    cycle = agent._run_cycle_bound_lifecycle(IntentMessage(intent=intent, params=params))
    if ends == "return":
        await cycle
    else:
        with pytest.raises(RuntimeError if ends == "raise" else asyncio.CancelledError):
            await cycle
    assert agent.seen is free
    assert agent.in_free_time is False


async def test_a_member_whose_free_time_begins_before_it_is_asked_is_passed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The refresh of the scene stands between the choice and the send; a real free cycle begins in it."""
    member = _CycleAgent(agent_id="bones1")
    member.agent_type, member._runtime, member.held = "diagnostician", SimpleNamespace(ontology=None), asyncio.Event()
    room = await _room(tmp_path, bones=member)
    thread_id = room.thread()
    cycles: list[asyncio.Task[IntentResult]] = []

    async def _refresh(runtime: Any) -> None:
        if "invitations" not in room.metadata(thread_id):
            return
        think = IntentMessage(intent="proactive_think", params={})
        cycles.append(asyncio.create_task(member._run_cycle_bound_lifecycle(think)))
        async with asyncio.timeout(5):
            while member.seen is None:
                await asyncio.sleep(0)

    monkeypatch.setattr(thread_fanout, "_maybe_force_describe_frame", _refresh)
    try:
        await room.ask(thread_id)
        assert room.metadata(thread_id) == {"invitations": 2} and len(cycles) == 1  # premise: two were chosen before
        assert member.in_free_time is True  # premise
        assert room.asked()[1:] == ["troi1"]
    finally:
        member.held.set()
        await asyncio.gather(*cycles)


async def test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing(tmp_path: Path) -> None:
    room = await _room(tmp_path)
    shadow = room.runtime.crew_attention_shadow
    for number in range(5):  # five reactions empty the shipped bucket (260,000 at 52,000 each)
        shadow.observe(
            IntentMessage(
                intent="ward_room_notification", params={"thread_id": f"ward-{number}"}, target_agent_id="bones1",
            ),
            seam=ATTENTION_SEAM_WARD_ROOM,
        )
    before = shadow.stats()
    thread_id = room.thread()
    assert [shadow.has_room_for_reaction("troi1", thread_id=thread_id) for _ in range(10)] == [True] * 10
    assert shadow.has_room_for_reaction("bones1", thread_id=thread_id) is False
    await room.ask(thread_id)
    assert sorted(room.asked()[1:]) == ["ops1", "troi1"]
    assert shadow.stats() == before


@pytest.mark.parametrize("ledger", ["none", "another-object"])
async def test_without_the_ledger_nobody_is_invited_and_the_log_says_why(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, ledger: str,
) -> None:
    room = await _room(tmp_path)
    room.runtime.crew_attention_shadow = (
        None if ledger == "none" else SimpleNamespace(has_room_for_reaction=lambda agent_id, thread_id: True)
    )
    thread_id = room.thread()
    with caplog.at_level(logging.WARNING, logger=thread_fanout.logger.name):
        await room.ask(thread_id)
    assert room.asked() == ["scout1"] and room.metadata(thread_id) == {}
    assert any("needs cognitive_journal.crew_attention_shadow" in record.getMessage() for record in caplog.records)


@pytest.mark.parametrize(
    ("case", "asked"),
    [
        ("no-question", ["scout1"]), ("task-room", ["scout1"]), ("live-call", ["scout1"]), ("agent-opened", ["bones1"]),
        ("agent-room", ["scout1"]), ("all-asked", sorted(_AGENTS)), ("no-match", ["scout1"]),
    ],
    ids=["no-question", "task-room", "live-call", "agent-opened", "agent-room", "all-asked", "no-match"],
)
async def test_nobody_is_invited_outside_the_rule(tmp_path: Path, case: str, asked: list[str]) -> None:
    """Each case differs from test_two_quiet_members_are_asked_about_their_own_work in the one thing it names."""
    room = await _room(tmp_path, **({"max_speakers_per_turn": 0} if case == "all-asked" else {}))
    thread_id = room.thread(**({"task_id": "task-1"} if case == "task-room" else {}))
    if case == "live-call":
        room.store.set_meeting_active(thread_id, True)
    if case == "agent-room":  # an agent makes the room, and the Captain posts in it later
        made = AgentGroupChatService(
            store=room.store, registry=room.agents, callsign_registry=room.runtime.callsign_registry,
            config=room.runtime.config.group_chat, ontology_provider=lambda: room.runtime.ontology,
        ).create_group_chat(creator_id="scout1", title="watch room", participants=list(_AGENTS))
        assert made.thread is not None and len(made.participants_added) == len(_AGENTS)
        thread_id = made.thread.id
    body = {
        "no-question": "Good work on the crew's cognitive health and on capacity.",
        "no-match": "Where shall the crew eat tonight?",
    }.get(case, _QUESTION)
    await room.ask(thread_id, body, opener="scout1" if case == "agent-opened" else None)
    assert sorted(room.asked()) == asked
    assert "invitations" not in room.metadata(thread_id)


def test_the_round_is_claimed_once_keeps_other_marks_and_goes_with_the_thread(tmp_path: Path) -> None:
    store, other = (ChatThreadStore(tmp_path / "threads.db") for _ in range(2))
    thread_id = store.create_thread(title="room", participants=["a"], metadata={"created_by_agent": "a"}).id
    assert store.claim_invitations(thread_id, 2) is True
    assert other.claim_invitations(thread_id, 1) is False
    thread = store.get_thread(thread_id)
    assert thread is not None and thread.metadata == {"created_by_agent": "a", "invitations": 2}
    store.delete_thread(thread_id)
    assert store.claim_invitations(thread_id, 2) is False
    assert store.invitation_totals() == {"threads": 0, "asked": 0, "added": 0}


async def test_a_failed_invitation_round_returns_what_was_gathered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    room = await _room(tmp_path)

    def _raises(thread_id: str, asked: int) -> bool:
        raise OSError("ad1460")

    monkeypatch.setattr(room.store, "claim_invitations", _raises, raising=False)
    with caplog.at_level(logging.WARNING, logger=thread_fanout.logger.name):
        replies = await room.ask(room.thread())
    assert [reply["agent_id"] for reply in replies] == ["scout1"] == room.asked()
    assert any("AD-1460: the invitation round failed" in record.getMessage() for record in caplog.records)


@pytest.mark.parametrize(
    ("text", "asks"),
    [
        ("What changed since noon?", True), ('He said "why?" and left.', True), ("Decide on the new watch.", True),
        ("Tell me which plan you recommend", True), ("Did you see https://example.test/log?", True),
        ("See https://example.test/log?day=2 for it.", False), ("See https://example.test/log?_=173 for it.", False),
        ("See https://example.test/vote/4 for it.", False), ("Open log?day=2 for it.", False),
        ("See [crew cognitive health log](/api/log?_=173).", False), ("See /api/log?_=173 for it.", False),
        ("See /api/vote for it.", False), ("Open `/api/log?_=173` and `log?` for it.", False),
        ("See [log](/log_(health)?) for it.", False), ("Did you see [the log](/api/log?_=173)?", True),
        ("[Is the log low?](/api/log)", True), ("_Is it low?_ **Tell me.**", True),
        ("Thanks, all.", False), ("The decider was late.", False), ("", False),
        ("See https://example.test/health_vote for it.", False),  # F14 of the third review
        ("See [crew health](/log_(health_(night))?) for it.", False),  # F15 of the third review
        ("Read this:\n~~~\nIs it low?\n~~~", False), ("See [log](file:///D:/crew/log?) for it.", False),
        ("See https://example.test/log? for it.", True),  # the limit: a bare address that ends in a question mark
        ("Open `/api/`vote for it.", False), ("The next step (decide) is yours.", True),
        ("Is it low?\nTell me.", True), ("Is it low?\n\nTell me.", True),
    ],
    ids=[
        "question", "quoted", "decide", "recommend", "asked-link", "link", "cache-buster", "vote-link", "query",
        "relative-link", "path", "vote-path", "code", "brackets", "asked-relative-link", "label", "emphasis", "thanks",
        "part-of-a-word", "empty", "vote-in-a-name", "nested-brackets", "code-block", "file-link", "bare-address-end",
        "joined-to-code", "word-in-brackets", "line-end", "paragraph-end",
    ],
)
def test_what_counts_as_asking(text: str, asks: bool) -> None:
    from probos.cognitive.quiet_voices import asks_something

    assert asks_something(text) is asks


# Addresses that ask nothing in any form, and some that end in a question mark, which ask nothing in each form but bare.
_ADDRESSES = (
    "/api/log?_=173", "/api/vote", "https://example.test/health_vote", "https://example.test/(vote)", "D:\\crew\\vote",
    "log?day=2",
)
_ADDRESSES_WITH_THE_MARK = ("/log?", "https://example.test/log?", "/log_(health_(night))?")


@pytest.mark.parametrize(
    ("form", "after"),
    [
        ("{}", ""), ("`{}`", ""), ("[the log]({})", ""), ('[the log]({} "Is it on?")', ""), ("[the log](<{}>)", ""),
        ("![on?]({})", ""), ("[the log][1]", "\n\n[1]: {}"), ("<{}>", ""),
    ],
    ids=["bare", "code", "link", "titled-link", "angle-link", "image", "reference", "autolink"],
)
def test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do(form: str, after: str) -> None:
    from probos.cognitive.quiet_voices import asks_something

    addresses = _ADDRESSES if form == "{}" else _ADDRESSES + _ADDRESSES_WITH_THE_MARK
    if form == "<{}>":  # only an address with a scheme is a link there
        addresses = tuple(address for address in addresses if address.startswith("https:"))
    expected = {
        (sentence.replace("X", form) + after).replace("{}", address): asks
        for address in addresses
        for sentence, asks in (("See X for it.", False), ("Did you see X?", True), ("Is it low? See X.", True))
    }
    assert {text: asks_something(text) for text in expected} == expected


def test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question() -> None:
    from probos.cognitive.quiet_voices import MAX_QUESTION_CHARS, MemberPost, choose_quiet_voices

    def post(agent_id: str, *work: str) -> MemberPost:
        return MemberPost(agent_id=agent_id, title="Officer", department="Deck", about="", work=work)

    one, two, three = (post(name, "Keep the coolant log") for name in ("one", "two", "three"))
    best = post("best", "Paint the hull", "Keep the coolant log of the reactor")
    other = post("other", "Write the menu")
    question = "Is the coolant of the reactor low? " + "x" * 900
    chosen = choose_quiet_voices(question, [other, one, two, three, best])
    assert list(chosen) == ["best", "one"]
    assert "Your work includes: Keep the coolant log of the reactor\n" in chosen["best"]
    assert chosen["best"].startswith(question[:MAX_QUESTION_CHARS] + "\n")
    # A plural and its singular are one word; the words that many posts have are none.
    assert list(choose_quiet_voices("Which order stands?", [post("orders", "Issue orders")])) == ["orders"]
    assert choose_quiet_voices("What does the crew think of the ship?", [post("crew", "Crew of the ship")]) == {}


def test_the_setting_takes_two_words_and_is_off_by_default() -> None:
    assert GroupChatConfig().quiet_voices == "off"
    assert GroupChatConfig(quiet_voices="invite").quiet_voices == "invite"
    with pytest.raises(ValidationError):
        GroupChatConfig(quiet_voices="on")
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

T-2.1, `:1625`.

SEARCH:
```python
    assert counts["field_definitions"] == 1951  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1460 (#2343) adds GroupChatConfig.quiet_voices (1951 -> 1952).
    assert counts["field_definitions"] == 1952  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

T-3.1, `:485`.

SEARCH:
```python
    assert config["group_chat"].pop("independent_convergence") == "off"
```
REPLACE:
```python
    assert config["group_chat"].pop("independent_convergence") == "off"
    # AD-1460 (#2343) adds the invitation of quiet members to the same section. It is off by default.
    assert config["group_chat"].pop("quiet_voices") == "off"
```

### T-4: `tests/test_ad1270e2c_experience_models.py` (1 block)

T-4.1, `:171`.

SEARCH:
```python
                           'independent_convergence': 'off'},
```
REPLACE:
```python
                           'independent_convergence': 'off',
                           # AD-1460 (#2343) appended the invitation of quiet members.
                           'quiet_voices': 'off'},
```

### T-5: `tests/fixtures/ad1346_store_census.py` (1 block)

T-5.1, `:287`.

SEARCH:
```python
    (_CHATS, "ChatThreadStore.set_meeting_active"): System(SHIP, "a thread's metadata's meeting_active"),
```
REPLACE:
```python
    (_CHATS, "ChatThreadStore.set_meeting_active"): System(SHIP, "a thread's metadata's meeting_active"),
    (_CHATS, "ChatThreadStore.claim_invitations"): System(SHIP, "a thread's metadata's invitations, a number (AD-1460)"),
```

### T-6: `tests/test_ad1346_admission_store_census.py` (1 block)

T-6.1, `:119`.

SEARCH:
```python
== {"StoreCheck": 20, "System": 81, "Pending": 16}
```
REPLACE:
```python
== {"StoreCheck": 20, "System": 82, "Pending": 16}
```

### T-7: `tests/test_ad1378_s0_turn_provenance.py` (1 block)

T-7.1, `:340` (a line of the candidate of round 4). The block goes from the docstring of `test_only_the_captains_round_zero_passes_captain_turn` to its second assertion. The check of the default `False` below it stays as it is.

SEARCH:
```python
    """The cascade and the AD-970 kickoff (which passes an ``opener_id``) never mark; behaviour is milestone r2b's."""
    tree = ast.parse((SRC / "routers" / "thread_fanout.py").read_text(encoding="utf-8"))
    rounds = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call) and _name(n.func) == "_fan_one_round"
    ]
    marked = {n.lineno: {k.arg: ast.unparse(k.value) for k in n.keywords}.get("captain_turn") for n in rounds}
    assert len(rounds) == 2, "premise: round 0 and the cascade round are the two callers"
    assert sorted(v for v in marked.values() if v is not None) == ["opener_id is None"]
```
REPLACE:
```python
    """The cascade, the AD-970 kickoff (which passes an ``opener_id``) and the AD-1460 invitation round never mark.
    Behaviour is milestone r2b's."""
    tree = ast.parse((SRC / "routers" / "thread_fanout.py").read_text(encoding="utf-8"))
    calls = [
        (_name(n.func), {k.arg: ast.unparse(k.value) for k in n.keywords})
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and _name(n.func) in ("_fan_one_round", "_invite_quiet_voices")
    ]
    assert sorted(name for name, _ in calls) == ["_fan_one_round"] * 3 + ["_invite_quiet_voices"], (
        "premise: round 0, the cascade round and the AD-1460 invitation round, which one caller starts"
    )
    marked = [(name, kw.get("trigger_body"), kw["captain_turn"]) for name, kw in calls if "captain_turn" in kw]
    assert marked == [("_fan_one_round", "captain_body", "opener_id is None")]
    # A ** argument could carry the mark unseen: only the invitation round has one, and its caller is read above.
    assert [kw[None] for _, kw in calls if None in kw] == ["round_args"]
```

The mark is read with `.get("trigger_body")`, because the call of `_invite_quiet_voices` has no such argument: M64 then goes red on the assertion, and not on a `KeyError`.

### D-1: `pyproject.toml` (1 block)

D-1.1, `:29`. A comment alone: no dependency line and no lock file moves.

SEARCH:
```toml
    # AD-1428 S4 (#2076): the hidden-profile probe reads a reply's block structure with markdown-it-py's CommonMark
    # parser. It was already installed as a required dependency of rich; declared here because the import is direct.
```
REPLACE:
```toml
    # AD-1428 S4 (#2076): the hidden-profile probe reads a reply's block structure with markdown-it-py's CommonMark
    # parser, and AD-1460 (#2343) the words of a Captain's turn (cognitive/quiet_voices.py). It was already installed as
    # a required dependency of rich; declared here because the imports are direct.
```

### D-2: `THIRD_PARTY_LICENSES.md` (1 block)

D-2.1, `:115`.

SEARCH:
```markdown
- Used by: `src/probos/cognitive/hidden_profile_probe.py` (`_own_lines`, its `commonmark` preset parser)
```
REPLACE:
```markdown
- Used by: `src/probos/cognitive/hidden_profile_probe.py` (`_own_lines`, its `commonmark` preset parser) and `src/probos/cognitive/quiet_voices.py` (`_words`, the same preset; AD-1460)
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1460 (YYYY-MM-DD), #2343 -- a quiet member is invited once before a group chat ends.** Slice 1 of two; slice 2 (show a member when its contribution mattered) waits for #2325.
- **Why.** In a room of five or more crew one member speaks in each round, and a question ends after a few. A member whose work bears on it may never be asked.
- **What.** After the last round of a Captain's question, at most two members who were not heard are asked once, each about its own work. The choice uses the words of the post records and no model.
- **Limits.** One such round in the life of a thread; nobody in a free think or a game; nobody whom AD-1393's ledger would refuse a reaction (it is asked and not charged, so this is no cap over several threads; that waits for AD-1395); not in task rooms, live calls or rooms that an agent created. The Ward Room is left out: nothing there says when a thread ends.
- **Nothing to add.** It is a full answer, and the member's turn ends there: no memory, confidence, skill, strategy, clinical or trust record of it. As in each group turn, a question with a word such as "sleep" or "offline" makes the member look at its own telemetry before it answers, and that snapshot stays. The thread keeps how many were asked, without a name.
- **An answer earns nothing.** It is kept as a memory, and no dream learns from its episode.
- **Setting.** `group_chat.quiet_voices`, off by default; `invite` needs `cognitive_journal.crew_attention_shadow: true`.
- **Count.** `GET /api/threads/invitation-totals`: threads, asked, added. Not per member.
- **Shown by.** `tests/test_ad1460_quiet_voices.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1460 -- an invitation is counted on the thread and never on the member (YYYY-MM-DD, #2343)

**Decision.** Before a Captain's question in a group chat ends, at most two members who were not heard are asked once. A thread has one such round in its life. The thread's row keeps how many were asked; nothing keeps who.

**Where.** The facilitator of AD-915 only ranks one round. The fan-out that calls it knows when the exchange ends and whom it asked, so the hook is there. The Ward Room has no such point.

**Whom.** The words of the question against the post record: title, department and work. It costs no model call, reads no private memory and can be explained. Trust was rejected, because the facilitator's own ranking would have brought it in.

**The ceiling and free time.** Neither is enforced in the ship yet (AD-1395). The ledger of AD-1393 is asked and not charged, so it is no cap over several threads, and without it nobody is invited. Admission with a charge and a refund belongs to the one gate of AD-1395. Free time is a running cycle of cause `free`.

**No mark and no link to trust.** A declined invitation ends the member's turn right after the model's answer, before all that reads a turn as work. The round stands after the two trust readers of the fan-out, and the episode of an invited reply is marked, so that no dream learns from it.

**Rejected.** A guard at each place that a decline could mark; a table or a journal row for each invitation; a round that follows on the invited replies; a model that chooses; a hook in the Ward Room.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | the base plus T-1's file | `PY -m pytest tests/test_ad1460_quiet_voices.py -n 0 -q -rf` | 70 failed, 9 passed (section 5) |
| R2 | C1 | the same; then `PY scripts/check_store_traces.py --check` and `PY scripts/check_config_profiles.py --check` | 79 passed; exit 0 twice |
| R3 | C1 | the six changed existing test files, T-2 to T-7 (T-5 through `tests/test_ad1346_admission_store_census.py`), `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone: M1 to M62 with T-1's file, M63 and M64 with T-7's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false`.

**What each red case of R1 fails on first** (a reading; 23 + 9 + 38 = 70):

- **`AssertionError`, 23 cases:** nobody was invited, or the log line or the route is not there: the asked pair 1, the message 1, the empty store 1, the decline 1, the real member 3, the invited answer 1, the structured decline 1, the dream 1, the recall 1, the trust readers 1, the turns 1, one round 1, has spoken 1, declined in this turn 2, free time 2, free time that begins 1, no ledger 2, the failed round 1. The base takes the unknown setting and ignores it.
- **`AttributeError`, 9 cases:** the free cycle 6 (`in_free_time`), the ceiling 1, the claim 1, the setting 1.
- **`ModuleNotFoundError`, 38 cases:** what counts as asking 29, an address in each form 8, the choice 1.

**Run first on C1:** the two tests of `asks_something`. Their expected results come from a reading of the parser at 4.0.0. A case that differs goes to the Architect with its text and the parser's tokens, and its expected value is not edited.

The nine that pass are the test of "off", the store that is not there, and the seven of `test_nobody_is_invited_outside_the_rule`. A first failure of another kind, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_two_quiet_members_are_asked_about_their_own_work` | 1 | **red** | 2.2, 2.3: who and how; 2.5, the two texts of the turn |
| `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name` | 1 | **red** | 2.6, the count and its route |
| `test_the_totals_of_an_empty_and_of_a_missing_store` (`empty`, `unavailable`) | 2 | `empty` **red**, `unavailable` green | 2.6, the route at its edges; both held in the candidate of round 1 too |
| `test_a_decline_leaves_nothing_that_names_the_member` | 1 | **red** | acceptance 3; 2.5, the room's side |
| `test_a_decline_leaves_no_mark_on_a_real_member` (`exact`, `lowercase`, `empty`) | 3 | **red** | acceptance 3; 2.5, the member's side, on its whole turn |
| `test_an_invited_answer_keeps_the_question_and_no_word_of_the_invitation` | 1 | **red** | 2.5, the answer, on the whole turn: the invitation reaches the model, and what is kept has the question |
| `test_a_declined_invitation_carries_out_nothing_it_holds` | 1 | **red** | 2.5, structured work |
| `test_an_invited_answer_is_remembered_and_earns_nothing_in_a_dream` | 1 | **red** | 2.5: reply, stored episode, the real consolidation of trust and the Hebbian replay |
| `test_an_invited_member_recalls_with_the_question_and_not_the_scene` | 1 | **red** | 2.3 |
| `test_the_trust_readers_do_not_see_an_invited_reply` | 1 | **red** | no link to trust |
| `test_off_by_default_the_room_is_as_before` | 1 | green | acceptance 1 |
| `test_the_turns_are_those_of_today_and_the_invited_ones` | 1 | **red** | 2.6, the cost; no round follows |
| `test_a_thread_has_one_invitation_round_also_after_a_restart` | 1 | **red** | acceptance 2 |
| `test_a_member_who_has_spoken_in_the_thread_is_not_invited` | 1 | **red** | 2.2, point 1 |
| `test_a_member_asked_in_this_turn_who_declined_is_not_asked_again` (`round0`, `cascade`) | 2 | **red** | 2.2, point 1 |
| `test_a_member_in_free_time_is_passed_over` (`free`, `cannot-say`) | 2 | **red** | acceptance 2 |
| `test_free_time_lasts_as_long_as_a_free_cycle` (`think`, `game`, `duty`, `message`, `raise`, `cancel`) | 6 | **red** | 2.4, on a real agent |
| `test_a_member_whose_free_time_begins_before_it_is_asked_is_passed_over` | 1 | **red** | 2.4, the second look, across the refresh of the scene |
| `test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing` | 1 | **red** | 2.4 |
| `test_without_the_ledger_nobody_is_invited_and_the_log_says_why` (`none`, `another-object`) | 2 | **red** | 2.4 |
| `test_nobody_is_invited_outside_the_rule` (`no-question`, `task-room`, `live-call`, `agent-opened`, `agent-room`, `all-asked`, `no-match`) | 7 | green | 2.2; `all-asked` is also what a blind first round would be |
| `test_the_round_is_claimed_once_keeps_other_marks_and_goes_with_the_thread` | 1 | **red** | 2.4, and an erased thread |
| `test_a_failed_invitation_round_returns_what_was_gathered` | 1 | **red** | the failure path |
| `test_what_counts_as_asking` (`question`, `quoted`, `decide`, `recommend`, `asked-link`, `link`, `cache-buster`, `vote-link`, `query`, `relative-link`, `path`, `vote-path`, `code`, `brackets`, `asked-relative-link`, `label`, `emphasis`, `thanks`, `part-of-a-word`, `empty`, `vote-in-a-name`, `nested-brackets`, `code-block`, `file-link`, `bare-address-end`, `joined-to-code`, `word-in-brackets`, `line-end`, `paragraph-end`) | 29 | **red** | 2.2, what asks something. By reading, `vote-in-a-name` (F14), `nested-brackets` (F15) and `code-block` were wrong in the candidate of round 3; `bare-address-end` holds the first limit; the first twenty have the results they had |
| `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`bare`, `code`, `link`, `titled-link`, `angle-link`, `image`, `reference`, `autolink`) | 8 | **red** | 2.2, each form with each address in three sentences; the title and the text of the image hold a question too |
| `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` | 1 | **red** | 2.2, the order |
| `test_the_setting_takes_two_words_and_is_off_by_default` | 1 | **red** | 2.6 |

Twenty-seven functions, 79 cases: 70 red and 9 green on the base.

**Existing tests that change:** T-2 to T-7. T-2 to T-4 count or list all settings, T-5 and T-6 all writers of a store, and T-7 the calls that start a round of the fan-out; no case is added and none goes.

**Existing tests that were checked and stay:** the tests of the fan-out call `group_chat_fanout` with the setting absent or off, so no line after the gate runs; `tests/test_ad1343_seam_registry.py` pins `_fan_one_round._send_one_impl`, whose stop check is untouched; `tests/test_ad1428_s2_credit_census.py` counts calls of `record_outcome` and weights in `thread_fanout.py`, and none is added; `tests/test_ad1448_store_trace_report.py` compares the report with the scan, and the report is generated again.

**What is not tested:** the rows of 2.5 that say "read"; the limits of 2.2 other than the first, code blocks and joined marks; that the parser is not loaded while the setting is off (read: one call, behind the setting); a version of the parser other than the installed one; real models and what they say when invited; a real camera (the scene is a stand-in text); two processes that claim at the same instant (the transaction is that of `set_meeting_active`); a write into `round_args` inside `_invite_quiet_voices`, which T-7 would not see because it reads the arguments of the calls (read: the function writes nothing into it).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; M1 to M62 run T-1's file, M63 and M64 run T-7's file alone)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/quiet_voices.py` | `MAX_INVITATIONS: Final = 2` | `MAX_INVITATIONS: Final = 3` | `test_two_quiet_members_are_asked_about_their_own_work`, `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M2 | `src/probos/cognitive/quiet_voices.py` | `for pair in scored if pair[0])` | `for pair in scored)` | `test_nobody_is_invited_outside_the_rule` (`no-match`), `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M3 | `src/probos/cognitive/quiet_voices.py` | `key=lambda pair: -pair[0]` | `key=lambda pair: 0` | `test_two_quiet_members_are_asked_about_their_own_work`, `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M4 | `src/probos/cognitive/quiet_voices.py` | `question.strip()[:MAX_QUESTION_CHARS]` | `question.strip()` | `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M5 | `src/probos/cognitive/quiet_voices.py` | `+ _ENDS,` | `,` | `test_what_counts_as_asking` (`link`, `cache-buster`, `query`, `path`, `part-of-a-word`), `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`bare`) |
| M6 | `src/probos/cognitive/quiet_voices.py` | `if word not in _COMMON)` | `)` | `test_nobody_is_invited_outside_the_rule` (`no-match`), `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M7 | `src/probos/cognitive/quiet_voices.py` | `word[:-1] if word.endswith("s") and len(word) > 4 else word` | `word` | `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M8 | `src/probos/cognitive/quiet_voices.py` | `key=lambda text: len(wanted & _keys(text))` | `key=lambda text: 0` | `test_two_quiet_members_are_asked_about_their_own_work`, `test_the_choice_takes_the_best_two_in_the_order_of_the_room_and_trims_the_question` |
| M9 | `src/probos/routers/thread_fanout.py` | `if opener_id is None and getattr(cfg, "quiet_voices"` | `if getattr(cfg, "quiet_voices"` | `test_nobody_is_invited_outside_the_rule` (`agent-opened`) |
| M10 | `src/probos/routers/thread_fanout.py` | `"quiet_voices", "off") == "invite":` | `"quiet_voices", "off") != "":` | `test_off_by_default_the_room_is_as_before` |
| M11 | `src/probos/routers/thread_fanout.py` | `or thread.task_id is not None or` | `or` | `test_nobody_is_invited_outside_the_rule` (`task-room`) |
| M12 | `src/probos/routers/thread_fanout.py` | `or is_live_call(thread)` | `or False` | `test_nobody_is_invited_outside_the_rule` (`live-call`) |
| M13 | `src/probos/routers/thread_fanout.py` | `or not asks_something(question)` | `or False` | `test_nobody_is_invited_outside_the_rule` (`no-question`) |
| M14 | `src/probos/routers/thread_fanout.py` | `if type(shadow) is not CrewAttentionShadow:` | `if shadow is None:` | `test_without_the_ledger_nobody_is_invited_and_the_log_says_why` (`another-object`) |
| M15 | `src/probos/routers/thread_fanout.py` | `store.agent_authors(thread_id)` | `set()` | `test_a_member_who_has_spoken_in_the_thread_is_not_invited` |
| M16 | `src/probos/routers/thread_fanout.py` | `heard = asked` | `heard = set()` | `test_a_member_asked_in_this_turn_who_declined_is_not_asked_again` |
| M17 | `src/probos/routers/thread_fanout.py` | `asked_rounds.append(nxt_dispatched)` | `pass` | `test_a_member_asked_in_this_turn_who_declined_is_not_asked_again` (`cascade`) |
| M18 | `src/probos/routers/thread_fanout.py` | `if agent_id in heard or getattr(agent, "in_free_time", None) is not False:` | `if agent_id in heard or getattr(agent, "in_free_time", None) is True:` | `test_a_member_in_free_time_is_passed_over` (`cannot-say`) |
| M19 | `src/probos/routers/thread_fanout.py` | `or getattr(agent, "in_free_time", None)` | `or False and getattr(agent, "in_free_time", None)` | `test_a_member_in_free_time_is_passed_over` |
| M20 | `src/probos/routers/thread_fanout.py` | `if not shadow.has_room_for_reaction(agent_id, thread_id=thread_id):` | `if False:` | `test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing` |
| M21 | `src/probos/routers/thread_fanout.py` | `not store.claim_invitations(thread_id, len(invitations))` | `store.claim_invitations(thread_id, len(invitations)) is None` | `test_a_thread_has_one_invitation_round_also_after_a_restart` |
| M22 | `src/probos/routers/thread_fanout.py` | `max_speakers_override=0, convergence_gated=False,` | `convergence_gated=False,` | `test_two_quiet_members_are_asked_about_their_own_work` |
| M23 | `src/probos/routers/thread_fanout.py` | `invitations.get(agent_id) if invitations is not None else None` | `None` | `test_two_quiet_members_are_asked_about_their_own_work` |
| M24 | `src/probos/routers/thread_fanout.py` | `params["invited"] = True` | `pass` | `test_two_quiet_members_are_asked_about_their_own_work`, `test_a_decline_leaves_no_mark_on_a_real_member` |
| M25 | `src/probos/routers/thread_fanout.py` | `metadata["invited"] = True` | `pass` | `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name` |
| M26 | `src/probos/routers/thread_fanout.py` | `all_replies.extend(invited_replies)` | `pass` | `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name` |
| M27 | `src/probos/routers/thread_fanout.py` | `round_ends.append(len(semantic_replies))  # one more round for the deliberation shadow` | `pass` | `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name` |
| M28 | `src/probos/threads/__init__.py` | `if row is None or "invitations" in existing:` | `if row is None:` | `test_the_round_is_claimed_once_keeps_other_marks_and_goes_with_the_thread`, `test_a_thread_has_one_invitation_round_also_after_a_restart` |
| M29 | `src/probos/threads/__init__.py` | `"SELECT COUNT(asked),` | `"SELECT COUNT(*),` | `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name` |
| M30 | `src/probos/threads/__init__.py` | `'$.invited') END = 1"` | `'$.invited') END IS NULL"` | `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name` |
| M31 | `src/probos/cognitive/crew_attention_shadow.py` | `.decision == DECISION_ADMIT` | `.decision != ""` | `test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing` |
| M32 | `src/probos/cognitive/crew_attention_shadow.py` | `cause=CAUSE_REACTION, thread_id=thread_id)` | `cause="other", thread_id=thread_id)` | `test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing` |
| M33 | `src/probos/cognitive/crew_attention_shadow.py` | `return self._policy.evaluate(self._ledger, would_be).decision` | `self._ledger.record(would_be, self._policy.evaluate(self._ledger, would_be)); return self._policy.evaluate(self._ledger, would_be).decision` | `test_a_member_at_the_reaction_ceiling_is_passed_over_and_asking_charges_nothing` |
| M34 | `src/probos/cognitive/cognitive_agent.py` | `self._free_cycles += free` | `pass` | `test_free_time_lasts_as_long_as_a_free_cycle` (`think`, `game`, `raise`, `cancel`), `test_a_member_whose_free_time_begins_before_it_is_asked_is_passed_over` |
| M35 | `src/probos/cognitive/cognitive_agent.py` | `self._free_cycles -= free` | `pass` | `test_free_time_lasts_as_long_as_a_free_cycle` (`think`, `game`, `raise`, `cancel`) |
| M36 | `src/probos/cognitive/cognitive_agent.py` | `free = int(cause.cause == CAUSE_FREE)` | `free = 1` | `test_free_time_lasts_as_long_as_a_free_cycle` (`duty`, `message`) |
| M37 | `src/probos/cognitive/cognitive_agent.py` | `intent.params.get("invited") is True and decision.get("action") != "error"` | `False and decision.get("action") != "error"` | `test_a_decline_leaves_no_mark_on_a_real_member` |
| M38 | `src/probos/routers/threads.py` | `return _get_store(runtime).invitation_totals()` | `return {}` | `test_an_invited_answer_is_a_message_of_the_room_and_is_counted_without_a_name`, `test_the_totals_of_an_empty_and_of_a_missing_store` |
| M39 | `src/probos/config_models/experience.py` | `quiet_voices: Literal["off", "invite"]` | `quiet_voices: str` | `test_the_setting_takes_two_words_and_is_off_by_default` |
| M40 | `src/probos/routers/thread_fanout.py` | `if (thread.metadata or {}).get("created_by_agent"):` | `if False:` | `test_nobody_is_invited_outside_the_rule` (`agent-room`) |
| M41 | `src/probos/routers/thread_fanout.py` | `if invitation is not None and getattr(agent, "in_free_time", None) is not False:` | `if False:` | `test_a_member_whose_free_time_begins_before_it_is_asked_is_passed_over` |
| M42 | `src/probos/cognitive/quiet_voices.py` | `re.compile(r"\[NO_RESPONSE\]", re.IGNORECASE)` | `re.compile(r"\[NO_RESPONSE\]")` | `test_a_decline_leaves_no_mark_on_a_real_member` (`lowercase`) |
| M43 | `src/probos/cognitive/quiet_voices.py` | `return not words.strip() or _NOTHING` | `return _NOTHING` | `test_a_decline_leaves_no_mark_on_a_real_member` (`empty`) |
| M44 | `src/probos/cognitive/cognitive_agent.py` | `and observation.get("params", {}).get("invited") is not True` | `and True` | `test_a_decline_leaves_no_mark_on_a_real_member` |
| M45 | `src/probos/routers/thread_fanout.py` | `if invitation is not None and declines(reply_text):` | `if False:` | `test_a_declined_invitation_carries_out_nothing_it_holds` |
| M46 | `src/probos/routers/thread_fanout.py` | `params["text"] = trigger_body` | `pass` | `test_an_invited_member_recalls_with_the_question_and_not_the_scene` |
| M47 | `src/probos/routers/thread_fanout.py` | `params["invitation"] = ` | `params["text"] = ` | `test_two_quiet_members_are_asked_about_their_own_work`, `test_a_decline_leaves_no_mark_on_a_real_member`, `test_an_invited_answer_keeps_the_question_and_no_word_of_the_invitation`, `test_an_invited_member_recalls_with_the_question_and_not_the_scene` |
| M48 | `src/probos/routers/thread_fanout.py` | `episode.outcomes[0][EPISODE_INVITED_KEY] = True` | `pass` | `test_an_invited_answer_is_remembered_and_earns_nothing_in_a_dream` |
| M49 | `src/probos/cognitive/dreaming.py` | `and not episode_answers_invitation(ep)]` | `]` | `test_an_invited_answer_is_remembered_and_earns_nothing_in_a_dream` |
| M50 | `src/probos/cognitive/quiet_voices.py` | `_ASKS.search(_words(text or ""))` | `_ASKS.search(text or "")` | `test_what_counts_as_asking` (`brackets`, `label`, `emphasis`, `nested-brackets`, `code-block`, `file-link`), `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`link`, `titled-link`, `image`, `reference`) |
| M51 | `src/probos/cognitive/quiet_voices.py` | `(address and token.type == "text")` | `False` | `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`autolink`) |
| M52 | `src/probos/routers/threads.py` | `_get_store(runtime).invitation_totals()` | `runtime.chat_thread_store.invitation_totals()` | `test_the_totals_of_an_empty_and_of_a_missing_store` (`unavailable`) |
| M53 | `src/probos/cognitive/cognitive_agent.py` | `self._augmentation_skills_used, self._last_fallback_info = [], None` | `pass` | `test_a_decline_leaves_no_mark_on_a_real_member` |
| M54 | `src/probos/cognitive/cognitive_agent.py` | `params.get("invitation") or params.get("text", "")` | `params.get("text", "")` | `test_an_invited_answer_keeps_the_question_and_no_word_of_the_invitation` |
| M55 | `src/probos/cognitive/quiet_voices.py` | `_STARTS + r"(?:decide` | `r"(?:decide` | `test_what_counts_as_asking` (`vote-path`, `vote-in-a-name`, `joined-to-code`), `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`bare`) |
| M56 | `src/probos/cognitive/quiet_voices.py` | `_NO_WORD: Final = "\x60"` | `_NO_WORD: Final = ""` | `test_what_counts_as_asking` (`joined-to-code`) |
| M57 | `src/probos/cognitive/quiet_voices.py` | `return True` | `return super().validateLink(url)` | `test_what_counts_as_asking` (`file-link`) |
| M58 | `src/probos/cognitive/quiet_voices.py` | `words.append(_NO_WORD)` | `words.append(token.content)` | `test_what_counts_as_asking` (`code`), `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`code`, `image`, `autolink`) |
| M59 | `src/probos/cognitive/quiet_voices.py` | `[\"'(\[{\u201c\u2018\u00ab\u00bf\u00a1]*"` | `"` | `test_what_counts_as_asking` (`word-in-brackets`) |
| M60 | `src/probos/cognitive/quiet_voices.py` | `address = token.nesting > 0` | `address = True` | `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do` (`autolink`) |
| M61 | `src/probos/cognitive/quiet_voices.py` | `("softbreak", "hardbreak")` | `("hardbreak",)` | `test_what_counts_as_asking` (`line-end`) |
| M62 | `src/probos/cognitive/quiet_voices.py` | `words.append("\n")  # a block ends here` | `pass` | `test_what_counts_as_asking` (`paragraph-end`) |
| M63 | `src/probos/routers/thread_fanout.py` | `convergence_gated=False, invitations=invitations,` | `convergence_gated=False, invitations=invitations, captain_turn=True,` | `test_only_the_captains_round_zero_passes_captain_turn` in T-7's file (its one case) |
| M64 | `src/probos/routers/thread_fanout.py` | `question=captain_body, agent_ids=agent_ids,` | `question=captain_body, captain_turn=True, agent_ids=agent_ids,` | `test_only_the_captains_round_zero_passes_captain_turn` in T-7's file (its one case) |
| control | `src/probos/cognitive/quiet_voices.py` | `#: Of a long question, what an invitation repeats.` | `#: The length of a question.` | `none` |

Sixty-four mutants and the control; no two have the same Old text in one file. Round 4 replaced M50, M51 and M55 to M57, kept the Old text of M5 with another Red cell, and added M58 to M62. Round 5 added M63 and M64. M18 and M19 share a line, as do M15 and M16, M9 and M10, M22 and M63, M31 and M33, M38 and M52, and M5 and M55, which is why each is applied alone. The Red column is a reading, and names what was found, not all that could go red: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the ten source files and T-1's file.

**Round 5 does not rerun M1 to M62.** They read the ten source files and T-1's file alone, and none of these moves. C1 of round 4 is commit `921eb4370972ec83268aee4e6fe5d7261e45e59a`, tree `ec039a365815ff4d2bd0b5052d8bb63239cb7c09`. The orchestrator records the tree id of the new C1 beside the campaign of record, with the results of M63 and M64, after it has compared these eleven files with the sha256 of the record. Their git blob ids at the head of round 4 (`ff3350e0f938583ec96aafe5b07336e595f398b1`):

| File | Blob |
|---|---|
| `src/probos/cognitive/quiet_voices.py` | `7360c7a19f8ffdb17cbfdbd1d16d365f37f6b5b9` |
| `src/probos/routers/thread_fanout.py` | `2b0b4ddc621cd0af91544e6dd0048ee648890df8` |
| `src/probos/threads/__init__.py` | `74c0412c78e43b41195bace4e8ac33f163c327c3` |
| `src/probos/routers/threads.py` | `c1832b7bcdc53d821749426690f3caa8178003ee` |
| `src/probos/config_models/experience.py` | `2c5ef25829daa6dbe77b3ac84eee6205d6b87dd7` |
| `src/probos/config_models/emergence.py` | `8bb6c85ebae60163cc1a7135de4ec3a931caa162` |
| `src/probos/cognitive/crew_attention_shadow.py` | `115f0d52b9b69ffd30ee4503548fa3a518c661e6` |
| `src/probos/cognitive/cognitive_agent.py` | `8c72c05d47172d3d1abac09c9fc7739276f65b06` |
| `src/probos/cognitive/dreaming.py` | `f2ded5d599fa8c95f1ec32b2986f530ae141e636` |
| `src/probos/startup/finalize.py` | `dff3837f3caeadb1dbe9172eb7d2e9ac2b9c3134` |
| `tests/test_ad1460_quiet_voices.py` | `053d4f0da3d0502acbcf1dc4ee6d4fe427daefcc` |

If a source file differs, its mutants run again; if T-1's file differs, all 62 do.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the fan-out | `test_ad1460_quiet_voices`, `test_ad914_group_chat_fanout`, `test_ad915_turn_taking_facilitator`, `test_ad933_group_chat_escalation`, `test_ad935_group_reactivity`, `test_ad951_next_speaker_selection`, `test_ad955_room_awareness`, `test_ad956_scale_aware_facilitation`, `test_ad961_cascade_extend`, `test_ad963a_broadcast_terminator`, `test_ad963b_broadcast_weight_tilt`, `test_ad970_agent_kickoff`, `test_bf1079_same_round_addressee`, `test_bf1093_captain_turn_converged_chat`, `test_bf1096_broadcast_cascade_every_member`, `test_bf636_empty_result_thinning`, `test_bf790_fanout_denial_not_retried` |
| G2 what a room leaves | `test_ad958_conversation_trust`, `test_ad958c_peer_correction`, `test_bf1170_agreement_earns_no_trust`, `test_ad1428_s1_deliberation_shadow`, `test_ad1428_s2_credit_census`, `test_ad1428_s3_independent_convergence`, `test_ad933a_group_episode`, `test_ad977_group_recall`, `test_ad978_group_perception`, `test_ad1357_context_manifest`, `test_ad1457_turn_receipts`, `test_ad1436_call_guidance`, `test_dreaming`, `test_bf1179_each_episode_counts_toward_trust_once`, `test_ad1441_s1_dream_credit_off_and_counted`, `test_ad1156_plan_mode_learning` |
| G3 the cycle, the ledger and the store | `test_ad1393_s1a_cycle_causes`, `test_ad1393_s1b_cycle_posts`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1393_s3b_attention_replay_report`, `test_ad1393_s3c_shadow_atomic_write_and_run`, `test_ad1360_s1_cycle_trace`, `test_ad1360_s2a_producers`, `test_cognitive_agent`, `test_cognitive_agent_dm_game`, `test_ad791_chat_threads`, `test_ad792_sidebar`, `test_ad794_auto_name`, `test_ad920_meeting_active`, `test_ad1156_plan_execute_mode`, `test_bf632_dm_recall_query`, `test_ad1451_continuity_checks`, `test_bf989_guided_reminiscence_recall`, `test_ad606_think_in_memory`, `test_ad669_conclusion_sharing`, `test_strategy_advisor` |
| G4 the setting and the license register | `test_ad705a_offline_stt_config`, `test_bf1008_c3_pinned_installs`, `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1270e2c_experience_models`, `test_ad1270e2h_emergence_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_service`, `test_ad1346_admission_shadow_routing`, `test_ad1343_agent_stop`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1360_s2b_direct_producer_guard`, `test_ad1378_s0_turn_provenance`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad1337_secret_masking`, `test_ad1448_store_trace_report`, `test_ad1456_a_change_of_a_history_needs_an_answer`, `test_ad1256_store_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf868_erasure_declared_fields` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |
| G9c, readers of `cognitive_agent.py` (38) | `test_ad1164_continue_or_ask`, `test_ad1180_agentic_disposition`, `test_ad1204_approval_resumes_the_turn`, `test_ad1248_slice_a_crossing`, `test_ad1248_slice_a_gaps`, `test_ad1270_boot_camp_orientation`, `test_ad1270_boot_camp_trust`, `test_ad1302_s1_claim_currency`, `test_ad1346_admission_ticket_issue`, `test_ad1374_s2b_session_trace`, `test_ad1427_s2b3_episode_citations`, `test_ad584_recall_qa_fix`, `test_ad584c_scoring_rebalance`, `test_ad590_composite_score_floor`, `test_ad591_quality_aware_budget`, `test_ad631_skill_effectiveness`, `test_ad643a_intent_routing`, `test_ad666_sensorium`, `test_ad721d_propose_appearance`, `test_ad722_avatar_telemetry`, `test_ad723a_1_consumer_migration`, `test_ad809_personality`, `test_ad979d_slice2_live_wiring`, `test_ad981b_recall_confidence_gating`, `test_bf1062_s2_skill_paths_agent_overlay`, `test_bf1062_s3_descriptions_and_profile_agent_overlay`, `test_bf1062_s3b_chain_step_compositions_agent_overlay`, `test_bf1062_s4_department_and_rank_for_the_skill_loaders`, `test_bf1065_routed_chain_standing_and_skill_data`, `test_bf157_mention_response`, `test_bf206_confab_feedback`, `test_bf688_chain_priority_inheritance`, `test_bf732_promoted_run_slot`, `test_bf733_promoted_run_deadline`, `test_bf773_failure_reaches_the_captain`, `test_bf798_cache_replays_no_provenance`, `test_bf825_a_run_someone_is_waiting_on`, `test_bf887_continue_resumes_the_promoted_turn` |
| G9c, readers of `finalize.py` (24) | `test_ad1125_room_bound_execution`, `test_ad1131_crew_session_delivery_metrics`, `test_ad1198_a2a_peer_identity`, `test_ad1270_boot_camp_lifecycle`, `test_ad1270_boot_camp_tracker_retired`, `test_ad1270_working_memory_cognition`, `test_ad1270a_startup_receipts`, `test_ad1273_agent_rehydration`, `test_ad1278_audit_durability`, `test_ad1296_working_dir_ownership`, `test_ad1335_build_sandbox`, `test_ad1341_s5_after_action_format`, `test_ad1341_s5_after_action`, `test_ad1341_s5_continuous_promotion`, `test_ad1379_s2_idleness_is_reported_in_shadow`, `test_ad1427_s2a_divergence_conflicts`, `test_ad1438_ward_room_read_shadow`, `test_ad541d_guided_reminiscence`, `test_ad637z_nats_cleanup`, `test_ad654d_internal_emitters`, `test_bf106_dreaming_di`, `test_bf745_mcp_credentials_survive_restart`, `test_bf753_browser_wiring_keeps_the_workbench`, `test_bf1174_saved_read_position` |
| G9c, readers of `dreaming.py` (3) and of `threads/__init__.py` (1) | `test_ad1326_config`, `test_ad1340_s1_eviction`, `test_ad551_notebook_consolidation`; `test_bf1085_thread_store_handles` |
| G9c, callers of the fan-out (9) | `test_ad1119_referent_gate`, `test_ad1120_ground_before_collaborate`, `test_ad1121_confab_probe`, `test_ad1192_owned_steps_dm`, `test_ad1293_turn_record_reaches_episode`, `test_ad1378_s0_entry_points`, `test_ad1390_call_turn_stages`, `test_ad918_agent_initiated_group_chat`, `test_ad967_room_roster` |

**These groups are selections by name and do not cover the suite.** That holds for G1 to G5, and for the two further groups, 9a (30 files) and 9b (14 files), that the orchestrator keeps in its own group file: each took tests that name a changed function or the path of a changed file. G9c (75 files) came at the brake after round 4, from a search of an older tree. The supplemental selection of 14.1 (108 files, one of them also in G3) runs once with G9c on the repaired tree, before the gate.

**What the choice of G1 to G5 covers.** The tests that name `group_chat_fanout`, `_fan_one_round`, `CrewAttentionShadow`, `_run_cycle_bound_lifecycle`, `_dm_recall_query`, `_outcome_evidence` or the thread store, cut to those nearest to the changed lines, and the scans of the whole tree. Where AD-1459 is under it, G3 also takes `test_ad1459_labels_and_added_sources`. The broad gate runs the rest.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the three of section 3 is out of date, or one of the three after its own command ran, stop and say which.

**Reviewer's checklist (properties to verify).** (a) With the setting off, no store read, no log line and no send is added, and each intent is what it was. (b) No path asks more than two members in a thread, or one member twice, also over a restart and with two questions at the same time. (c) No invited reply reaches a trust reader in its own fan-out, and no dream learns from its episode. (d) A declined invitation writes nothing after `decide` returns but the rows of 2.5 that say so; nothing that outlives the turn names a member together with its being invited, except the message that it chose to post and that message's episode; and nothing that outlives it holds words of the invitation, unless the member wrote them. (e) Each doubt leaves the member out: no ledger, no answer about free time, no post record, a failed read. (f) `_free_cycles` goes back after a return, a raise and a cancellation. (g) Each text on who is invited, and when, agrees with section 2.2, each on the ceiling with 2.4, and each on what an invited turn leaves with 2.5. (h) No address in a form that the parser reads makes a turn count; a bare one does only if it ends in a question mark (2.2); ordinary questions and words of decision still count; and no regular expression reads the Markdown source to decide whether a turn asks.

**Brief for round 5, a delta review.** To read: the test of T-7; `thread_fanout.py:1642-1706`, `:1861-1879`, `:2008-2024` and `:2045-2050`, which did not change; and the delta of this contract. Properties to verify:

1. Round 0 is the only round that a call marks: of the three calls of `_fan_one_round`, `:1861` alone passes `captain_turn`, and the parameter is `False` by default (`:576`).
2. The mark cannot arrive through `**round_args`. Only the keywords of the one call of `_invite_quiet_voices` (`:2046-2050`) fill it, `captain_turn` is not among them, and the function writes nothing into it. T-7 goes red when the mark is added at either call (M63, M64).
3. The counts of section 10 agree with the diff.
4. Nothing under `src/` moved: the blob ids of section 6.
5. Between the head of round 4 and the new head only these paths differ: this contract and `tests/test_ad1378_s0_turn_provenance.py`; and the ledger pair, if `gen_ad_ledger.py --check` asked for it.

A finding that is not a regression of this repair goes to the follow-up under the filing policy. There is no round 6.

## 8. Pull request paragraph

> **A quiet crew member can be asked before a group chat ends.** In a room of five or more crew only a few members answer a question. With `group_chat.quiet_voices: invite`, at most two members who were not heard are then asked once, each about its own work ("does anything from that work bear on the question and has not been said here yet?"). The choice uses the words of the crew's post records: no model, no trust.
>
> "Nothing to add" is a full answer, and the member's turn ends there: its memory, its confidence and its clinical and skill records keep nothing of it. One thing can stay, as in each group turn: a question with a word such as "sleep" or "offline" makes the member look at its own telemetry before it answers, and its working memory keeps that snapshot. The thread keeps how many were asked, without a name. An answer is remembered like each other one, and earns no trust in a dream.
>
> **Limits.** One such round in the life of a thread; nobody in a free think or a game; not in task rooms, live calls or rooms that an agent created. The Ward Room is left out. Before a member is asked, the attention ledger must say that it would admit one more reaction. The ledger is not charged, so this is no cap over several threads; that waits for #1975.
>
> Off by default. On, it adds at most two turns to a thread, and the Captain's message waits for them. It needs `cognitive_journal.crew_attention_shadow: true`, which keeps that ledger. `GET /api/threads/invitation-totals` counts threads, asked and added.
>
> AD-1460, slice 1 of #2343. Refs #2343.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Slice 1 ("invite") is merged** by pull request [number], merge commit [commit] (AD-1460). The issue stays open for slice 2 ("show that it mattered"), which waits for #2325.
>
> - **"Off by default and identical to today when off": met, with a test.**
> - **"At most two invitations per thread, each member asked once, none in free time": met, with tests.** A thread has one such round in its life, also after a restart. "Free time" is a proactive think without a duty or a move in a game that is running: no protected window is built yet (#1975).
> - **"Declining leaves no mark on the member": met, with tests on a member's whole turn.** The journal has the same rows as for each declined group turn; none says that it was an invitation. A question with a word such as "sleep" or "offline" makes a member look at its own telemetry before it answers, as in each group turn, and that snapshot stays.
> - **"Always inside the reaction ceiling" (Design): not met yet.** Nothing in the ship enforces a ceiling. The attention ledger is asked before each invitation and is not charged, so over several threads it is no cap. This line stays open until #1975, whose gate then admits invitations too.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Corrected on the way:** the AD-915 facilitator does not decide when an exchange ends. Its caller, the fan-out of a group chat, does, and the invitation is there. The Ward Room has no such point and is left out.
>
> **For the Captain: a trial, not urgent.**
> 1. Tell the crew that it is a trial, that some of them may be asked once in a room, and that "nothing to add" is a full answer that is not counted against anyone.
> 2. For a comparison, in `config/system.yaml` set `group_chat.deliberation_metrics_enabled: true` and **restart**: the ship reads it at its start. Note the time. Ask some questions as today.
> 3. Set `group_chat.quiet_voices: invite` and `cognitive_journal.crew_attention_shadow: true`, and **restart** again. Note the time, and read `GET /api/threads/invitation-totals` once.
> 4. Ask questions of the same kind, each in a new thread, in rooms of five or more crew. In a smaller room, or with "what do you all think?", most often everyone is asked already.
> 5. Read the totals again. The trial's numbers are the differences from step 3 (asked, added), because the totals are over all threads that are still there; delete none meanwhile. For the deliberation rows, compare those written between the two times with those written after the second.
> 6. Read the invited messages themselves: `GET /api/threads/[thread]/messages`, metadata `invited`.
>
> For the question of hidden facts use a case like the probe of #2076, with the one fact in the field of a member's post: that is how members are chosen.
>
> **Stop, and set it back to `off`,** if facts that one member holds do not reach the conclusion more often, or if the invited replies mostly repeat what was said.

The orchestrator ticks the three Acceptance lines from this comment, leaves the Design line on the ceiling open, and leaves the issue open. On #1975 it adds one line: the invitations of AD-1460 are among what its gate admits, with a refund for a decline.

## 9a. For #2333

Four findings on ordinary group turns, as they are without this slice. None is changed here, so that nothing changes while the setting is off. Lines are those of the candidate that was reviewed (section 13).

- **R1. A declined group turn leaves marks.** Reach: each group turn that a member declines. Its confidence and its count of successes go up (`cognitive_agent.py:8557`), the Counselor's record of it is updated (`:8193-8270`), working memory says "Responded to Captain's DM" with `[NO_RESPONSE]` (`:9288`), and a lowercase marker becomes a conclusion and a thought (`:9305`). Smallest repair: let the early end of S-8.5 take each turn with `is_group_chat`.
- **R2. With perception on, a group turn recalls with the scene.** Reach: each group turn while `perception.enabled` is on. The scene leads the text (`thread_fanout.py:828`), and the query is its first 200 characters (`cognitive_agent.py:847`). Smallest repair: keep the scene beside the text for each group turn, as S-2.6 does for an invited one.
- **R3. A declined group turn is carried out before it is dropped.** Reach: a reply with a notebook, a task or an action and `[NO_RESPONSE]`. The steps run at `thread_fanout.py:1008`, the check stands at `:1081`. Smallest repair: the second check of S-2.13 without its condition on the invitation.
- **R4. A group reply counts as work done in a dream.** Reach: each answer in a group chat is an episode with `"success": True` (`thread_fanout.py:1236`), and two of them raise the member's trust (`dreaming.py:2783`). Smallest repair: none that is small; it needs a ruling on what talk is evidence of.

## 10. Acceptance criteria

- [ ] **Issue line 1** (T-1: `test_off_by_default_the_room_is_as_before`, `test_the_setting_takes_two_words_and_is_off_by_default`).
- [ ] **Issue line 2** (T-1: `test_a_thread_has_one_invitation_round_also_after_a_restart`, `test_the_turns_are_those_of_today_and_the_invited_ones`, `test_a_member_in_free_time_is_passed_over`, `test_free_time_lasts_as_long_as_a_free_cycle`, `test_a_member_whose_free_time_begins_before_it_is_asked_is_passed_over`).
- [ ] **Issue line 3** (T-1: `test_a_decline_leaves_nothing_that_names_the_member`, `test_a_decline_leaves_no_mark_on_a_real_member`, `test_a_declined_invitation_carries_out_nothing_it_holds`); no word of an invitation is kept with an answer (`test_an_invited_answer_keeps_the_question_and_no_word_of_the_invitation`); no link to trust (`test_the_trust_readers_do_not_see_an_invited_reply`, `test_an_invited_answer_is_remembered_and_earns_nothing_in_a_dream`).
- [ ] What asks something is read from the words that the parser finds (2.2; T-1: `test_what_counts_as_asking`, `test_an_address_asks_nothing_in_any_form_and_the_words_around_it_do`).
- [ ] No text says that a reaction ceiling is enforced or charged (2.4).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows 23 paths: this contract, ten under `src/`, three under `docs/`, seven under `tests/`, and `pyproject.toml` and `THIRD_PARTY_LICENSES.md`. Neither `config/system.yaml` nor `uv.lock` is among them.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 41 SEARCH/REPLACE blocks: 39 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 31 in `src/` (S-2 fourteen, S-3 one, S-4 one, S-5 one, S-6 one, S-7 three, S-8 seven, S-9 two, S-10 one), 6 in `tests/` (T-2 to T-7, one each), 2 at the root (D-1, D-2), which count as edit blocks of C1 and as neither source nor test. Two new files beside this contract (S-1, T-1), which are not counted as edit blocks.

- **Paths:** 23 in C1, four in C2, 27 in all. C1 is this contract; `pyproject.toml`, `THIRD_PARTY_LICENSES.md`; `src/probos/cognitive/quiet_voices.py`, `src/probos/routers/thread_fanout.py`, `src/probos/threads/__init__.py`, `src/probos/routers/threads.py`, `src/probos/config_models/experience.py`, `src/probos/config_models/emergence.py`, `src/probos/cognitive/crew_attention_shadow.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/cognitive/dreaming.py`, `src/probos/startup/finalize.py`; `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, `docs/development/store-trace-report.md`; `tests/test_ad1460_quiet_voices.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1270e2c_experience_models.py`, `tests/fixtures/ad1346_store_census.py`, `tests/test_ad1346_admission_store_census.py`, `tests/test_ad1378_s0_turn_provenance.py`.
- **Generated:** 3 in C1, each by its command of section 3 in this order: `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, `docs/development/store-trace-report.md`. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Tests:** T-1 27 functions, 79 cases (70 red, 9 green on the base); six existing test files change, by one block each; slow 0.
- **Mutants:** 64 (M1 to M64), control 1. Round 5 runs M63 and M64 alone.
- **Focused groups:** 7 (G1 to G6 and G9c), with 17, 16, 20, 11, 22, 1 and 75 files. Beside them, run once: the supplemental selection of 14.1, 108 files, one of them also in G3.
- **Items for #2333:** 4 (R1 to R4).

**Batching:** it goes on top of the last ready head of the stack (AD-1458, or AD-1459 when that is ready) and can share its gate. What both edit is in the table of section 3.

## 11. What this does not change

The facilitator, the rounds, the cap, the convergence gate and the broadcast mode; who answers first; the Ward Room, its router and its notices; direct messages; rooms that agents create; task rooms; live calls; trust, rank, duties and budgets; what a dream learns from every other episode; the policy and the parameters of AD-1393, its rows and its replay; the cause of a cycle; receipts; the reply check; retention and the erase; the screens; `config/system.yaml`. An ordinary group turn, declined or answered, leaves what it left before (9a).

## 12. License posture

No dependency is added and none moves: no dependency line, no lock file, no model, no vendored code. One that is declared gets a second user, `markdown-it-py`.

- **License:** MIT (`METADATA` and `LICENSE` of the installed 4.0.0). The policy in `THIRD_PARTY_LICENSES.md:69` reads "Permissive (MIT, Apache-2.0, BSD, CC0, ISC) | As a normal dependency." Its entry there stays, and D-2 adds the second user to its "Used by" line. D-1 does the same in the comment above the dependency.
- **Versions:** declared `>=2.2.0` (`pyproject.toml:31`), locked and installed 4.0.0 (`uv.lock:1808`).
- **At the declared minimum,** by reading the tag v2.2.0: the `commonmark` preset has the same inline and block rules and the same limit of nesting; an autolink has the same three tokens with `info` "auto" and asks `validateLink`; an address in a link balances brackets to the same depth, 32. Two things differ and change no word: there an escape goes straight into the text, where 4.0.0 makes a token of it and joins it in a later step (`text_join`); and another step joins the parts of a text. `_words` joins all text itself. Of `link.py` and `main.py` at that tag I saw a summary alone: the destination is checked, and the check is a method that a subclass can replace.
- **What holds it:** T-1 runs with the installed version. The range has no upper end, so for any other version the two tests of `asks_something` are the check.

## 13. Verified Against Codebase (2027-01-01)

Read with Read and Grep in two trees. **AD-1458:** `G:\tmp\bld-ad1458d`, tree `c4f7c3ffbf126c21118b939b6b38f63dd85cbf84`, commit `df7ccfd81f7402420d4923a38c870f3a8ee4fa77`. **AD-1459, its first review:** `G:\tmp\bld-ad1459a`, tree `33ab4fd75437306217c3194583ea011b46dbc0ad`, commit `f263a66f998739d66ec6bd0ac6c6a049d9a2ea5a`. Lines are those of the first.

Read again for repair round 2: **AD-1459, as it is ready:** commit `7612e34fe33e4a0516a6fb6351996b6f250065f1`. **This slice, as reviewed:** `G:\tmp\bld-ad1460a`, tree `307e44cde07546fbe244ab2269fd09744fd67509`, commit `8585ae168ba4b8dbb424512e15653407fbdaf3ba`. The rows marked (r1) have its lines.

Read for repair round 3: **this slice, as reviewed again:** `G:\tmp\bld-ad1460b`, tree `d403bd4d622cb13ffdff00c39600c5231038e089`, commit `24af93c7d15cb2cac1a8af2fb200d672d2ddba5d`. The rows marked (r2) have its lines. The new SEARCH line of S-8.7 stands once in `refs/tmp/ad1459-review-r1`, `refs/tmp/ad1459-review-r3` and `refs/tmp/bf1210-review-r2`.

Read for repair round 4: **this slice, as reviewed a third time:** `refs/tmp/ad1460-review-r3`, tree `257c88b4355fed93e7eae41df445c9fb09127289`, commit `450a67894d8f0074eeac13098aafb7c8965f55fb`. The rows marked (r3) have its lines. **The parser:** `markdown_it` 4.0.0 and `mdurl` 0.1.2 in the venv; the rows marked (p) have their lines. The SEARCH lines of D-1 and D-2 stand once in `refs/tmp/ad1459-review-r1`, `refs/tmp/ad1459-review-r3` (tree `d71327900876541e321acba0daf6a0ff09139644`) and `refs/tmp/bf1210-review-r2`.

Read for repair round 5: **this slice, as reviewed a fourth time:** `G:\tmp\bld-e1`, tree `7faa32b31a51a8bd08e1215803f0a7bcbdc04f1c`, commit `ff3350e0f938583ec96aafe5b07336e595f398b1`, on the base `93a9b8777607bc6288f4cfac30046ae979e3af64`. The rows marked (r4) have its lines. The SEARCH text of T-7 stands once there, and once with BF-1210 and AD-1461 above it (commit `452aa916aab6bc7e898c09b8b5e4f54ef32bc144`).

| Claim | Evidence (file: search string) |
|---|---|
| the facilitator is pure and ranks one round | `chat_facilitator.py:359` `def facilitate(`, which returns an order and `converged` |
| the fan-out ends the exchange | `thread_fanout.py:1844-1936`, its `break` lines |
| the fan-out has two callers | `routers/threads.py:594`, `proactive.py:5184` (with an opener) |
| `_fan_one_round` has three call sites, and no other in `src/probos` (r4) | `thread_fanout.py:1693` (in `_invite_quiet_voices`), `:1861` (round 0), `:2008` (the cascade) |
| `_invite_quiet_voices` has one caller (r4) | `thread_fanout.py:2046` |
| round 0 alone passes `captain_turn` (r4) | `thread_fanout.py:1875` `captain_turn=opener_id is None,`; the default `:576`; its two readers `:661`, `:912` |
| whom a round asks is known before it is sent | `thread_fanout.py:1145-1146` `_dispatched.update(speaking_order)` |
| a decline returns before the message, and is dropped before the episode | `thread_fanout.py:1071-1073`, `:1154` |
| an empty answer is a decline and not a message | `thread_fanout.py:1071` `or not eligibility_text.strip()` |
| trust skips task rooms and is off by default | `thread_fanout.py:1288-1292` |
| the facilitator's ranking uses trust | `thread_fanout.py:302-310` `trust=trust` |
| no speaker means no "Captain says" | `cognitive_agent.py` `_format_direct_message_trigger` |
| a turn recalls with the first 200 characters of its text | `cognitive_agent.py:834` `raw = params.get("captain_message") or params.get("text", "")` |
| only `routers/agents.py` sets `captain_message` | `routers/agents.py:3752`; no other write in `src/probos` |
| what "free" is | `cycle_cause.py:124-131` |
| the policy reads the ledger and changes no answer | `crew_attention_policy.py:238` "reads the ledger and changes nothing", `:149` |
| five reactions empty the bucket | `crew_attention_policy.py:68`, `:72`: 52,000 and 260,000 |
| the ledger is on the runtime only while its setting is on | `startup/finalize.py:4615-4620` |
| the post records and their words | `config/ontology/organization.yaml:22-373`; `ontology/models.py:20-43` |
| a scoped write of the thread's metadata | `threads/__init__.py:507-543`, the pattern of S-3 |
| delete and purge take the row | `threads/__init__.py:1074`, `:1085` |
| literal routes stand before `/{thread_id}` | `routers/threads.py:176`, `:187`, `:197` |
| the model of the setting ignores unknown fields | `experience.py:454`: no `model_config` in the file |
| the count of settings | `tests/test_ad1270e1_config_facade.py:1625`, 1951 in both trees |
| the row of the trace report | `docs/development/store-trace-report.md:109` `delete 4, update 12`, in AD-1459's tree |
| all that reads a turn as work stands after `decide` (r1) | `cognitive_agent.py:8183-8599`: the two checks, the memory leak, skills, compound, `act`, working memory, conclusions, episode, procedures, `:8557` `self.update_confidence(success)`, the two events |
| one record of worth is written inside `decide` (r1) | `cognitive_agent.py:4237-4244` `self._strategy_advisor.record_outcome(` |
| a marker in lowercase, or an empty answer, was a decline to the fan-out alone (r1) | `thread_fanout.py:88` `re.IGNORECASE`, `:1081`; `cognitive_agent.py:9286`, `:9305` |
| the steps of a reply run before the decline check (r1) | `thread_fanout.py:1008`, `:1081` |
| a group episode says success, and a dream raises trust on it (r1) | `thread_fanout.py:1236`; `dreaming.py:2783`, `:2803`; `config/system.yaml:225` `trust_boost` |
| the dream has one filter for its evidence (r1) | `dreaming.py:90-102`; read at `:546`, `:582`, `:1997`, `:2652`, `:2782`, `:2851` |
| an episode without `success` is a failure to the replay (r1) | `dreaming.py:2658` `outcome.get("success", False)` |
| the scene is awaited between the choice and the send (r1) | `thread_fanout.py:1155`, `:902` |
| an agent's room is marked in its metadata (r1) | `threads/agent_group_chat.py:224` `metadata={"created_by_agent": creator_id}` |
| the deliberation shadow is made at the start (r1) | `runtime.py:3201-3208` |
| working memory kept the first hundred characters of the text of an answered turn, shows them later and persists them (r2) | `cognitive_agent.py:9305`, `:8396-8401`; `agent_working_memory.py:443-465`, `:799-801`, `:952-957` |
| words of the invitation ("you remember") made the member look at its own telemetry, also before a decline (r2) | `cognitive_agent.py:10879`, `:11416-11436` |
| the excerpt of a transcript is searched with the text, and that is on in the shipped config (r2) | `cognitive_agent.py:12990`; `config/system.yaml:139` |
| one function prints the text of a direct message in the prompt (r2) | `cognitive_agent.py:11272`, called at `:11642` |
| the tool loop, and with it the promotion, passes over a group chat (r2) | `cognitive_agent.py:5197` |
| a direct message runs no chain (r2) | `cognitive_agent.py:480-483`; `_pending_sub_task_chain` is only ever set to None (`:1649`, `:4171`) |
| a relative address is a link on the screen (r2) | `ui/src/components/ui/__tests__/AgentMarkdown.bf1140.test.tsx:69-72` |
| the existing detector of an introspective question matches single words, and a match writes the snapshot (r3) | `cognitive_agent.py:10882` `stasis\|offline\|sleep\|shutdown\|dream`; `:11427`, `:11436` |
| the length of a posted message has no upper limit (r3) | `routers/threads.py:98` `body: str = Field(..., min_length=1)` |
| another module parses with the same preset (AD-1459's ready tree) | `hidden_profile_probe.py:93`, `:269` `MarkdownIt("commonmark")` |
| a parse fills the children of the `inline` tokens, and keeps its state in its own object (p) | `rules_core/inline.py:6-10`; `main.py:265-272` |
| an autolink is two ends with `info` "auto" and a text between them, the address (p) | `rules_inline/autolink.py:41-51`; a last `?` stays in that text: `mdurl/_parse.py:275-277`, `_format.py:24` |
| a code span and an image are one token each, and the image's text stays inside it (p) | `rules_inline/backticks.py:51-53`; `rules_inline/image.py:129-137` |
| the address and the title of a link go to attributes, and its label to ordinary tokens (p) | `rules_inline/link.py:127-145` |
| a refused scheme leaves the whole link in the text, unless `validateLink` says yes (p) | `rules_inline/link.py:53-57`, `:83-94`; `common/normalize_url.py:66-81` (`file:`) |
| brackets in an address are balanced to a depth of 32 (p) | `helpers/parse_link_destination.py:63-71` |
| a reference definition makes no token (p) | `rules_block/reference.py:160-192`; `inline_definitions` is not in the preset |
| escapes and entities become text before the tokens are returned (p) | `rules_inline/escape.py:51-54`, `rules_inline/entity.py:30-38`; `rules_core/text_join.py:22-35` |
| nesting ends at 20 (p) | `presets/commonmark.py:16`; `parser_inline.py:79-101`, `:122-134`; `parser_block.py:64`, `:75` |

AD-1459 changes none of the SEARCH lines of S-2 and S-8, and nothing in the other files edited here.

**Words kept although a rule of the format would avoid them, because they are names:** `_closing_connection` in S-3, `tests/fixtures/ad1346_store_census.py`, `tests/fixtures/ad1346_effect_census.py` in section 14, in T-1 `pytest.LogCaptureFixture` and the import from `tests.fixtures.ad1028_golden`, and two names of existing test files in section 7 and 14.1: `test_ad584_recall_qa_fix` and `test_issue2116_g1_slot_resolver`.

## 14. Absence Verified (2027-01-01, in AD-1459's tree unless said)

| Claim | Search | Found | Holds |
|---|---|---|---|
| no blind first round, no invitation and no such setting exists | `(?i)blind[_ -]first\|blind_round\|quiet_voices\|in_free_time\|invitation` in `src/probos` | 1: `crew_attention_replay.py:193` `"opened_in_free_time"`, a count of the replay | yes |
| no ceiling and no free window is enforced | `crew_attention_shadow` in `src/probos/proactive.py`, `ward_room_router.py`, `runtime.py`, `startup/finalize.py` (AD-1458's tree) | the two observers and the wiring; neither reads a result | yes |
| no test pins the text that S-6 changes | `Changes no dispatch` in `tests/test_ad1270*.py`, `test_ad1393*.py`, `test_ad1152*.py` (AD-1458's tree) | 0 | yes |
| the bus records no trust or routing outcome for a send | `(?i)hebbian\|record_outcome\|record_interaction` in `src/probos/mesh/intent.py` (AD-1458's tree) | 1: a comment at `:1443` | yes |
| no read of the journal selects the outcome of a cycle | `outcome` in `src/probos/cognitive/journal.py` (AD-1458's tree) | the schema, the insert, and columns of `ward_room_reads` | yes |
| no `prompts/ad-1460-*.md` before this | `ls` | 0 | yes |
| no test pins the log line that S-10 changes | `(?i)changes no dispatch` in `tests/` (the reviewed tree) | 0 | yes |
| nobody used the name `recall_query` as a parameter before round 2, and nobody does after round 3 | `recall_query` in `src/probos` | `refs/tmp/ad1460-review-r1`: 4, all of the name `_dm_recall_query` (`cognitive_agent.py:832`, `:12379`, `:12380`; `memory_probes.py:1401`). `refs/tmp/ad1460-review-r2`: 6, those and the write and the read of the parameter, which round 3 takes out | yes |
| nobody uses the name `invitation` as a parameter | `["']invitation["']` in `src/probos` (r2) | 0 | yes |
| no other code reads the text of a crew member's direct message | `params(\.get\(\s*["']text["']\|\[["']text["']\])` in `src/probos` (r2) | `cognitive_agent.py`: those of 2.5; `:13523`, which a turn from `hxi_profile` does not reach (`:13500`); `:11798`, `:11804`, `:12399`, the Ward Room's. Elsewhere a graph query, two browser tools, a benchmark and the mock of the model client | yes |
| in `dreaming.py` no outcome of an episode is read past the filter | `_outcome_evidence\(` and `\.outcomes` in `dreaming.py` (the reviewed tree) | 6 calls of the filter; each `.outcomes` stands behind one | yes |
| no regular expression reads the Markdown source to decide whether a turn asks | `re\.` in S-1 | 3 patterns: `_ASKS`, over what `_words` returns; `_NOTHING`, over a member's reply; `_WORD`, in `_keys`, over the question and the posts, which says whom to ask (2.2, point 4) and not whether | yes |
| no test and no script reads the two passages that D-1 and D-2 change | `hidden-profile probe reads\|markdown.it` in `tests/**/*.py` and `scripts/**/*.py` (this worktree) | 1: `tests/fixtures/ad1346_effect_census.py:177`, the list of imported packages, which has `markdown_it` | yes |

One document still says that the shadow "Changes no dispatch": `docs/development/standing-decisions-audit.md:123`, a dated audit, which is left as it was.

### 14.1 Existing tests that read a text this change edits (round 5, on the candidate of round 4)

The finding of round 5 came from a test that reads `thread_fanout.py` as text and that no list here named. So the search was run again over `G:\tmp\bld-e1\tests` (`*.py`), with ripgrep:

| Search | Pattern |
|---|---|
| A, a changed file by its name | `(thread_fanout\|quiet_voices\|crew_attention_shadow\|cognitive_agent\|dreaming\|finalize\|experience\|emergence)\.py`, `["']threads\.py["']`, `threads/__init__\.py`, `routers/threads\.py`, `pyproject\.toml`, `config-facade-baseline`, `(THIRD_PARTY_LICENSES\|store-trace-report\|config-reference)\.md` |
| B, the source of a module or a function | `getsource(lines\|file)?\(`, and `\w*\.__file__` on a name of a module |
| C, a scan of files | `glob\(\s*[rf]?["'][^"']*\*\.py`, `os\.walk`, `iter_modules`, `ls-files`, `CodebaseIndex\(` |
| D, a shared census helper or a checker script | the names of the census helpers; `check_(architecture_principles\|seam_contracts\|config_facade\|store_registry\|store_traces\|dormant_classes\|config_profiles)`, `gen_(config_reference\|capability_truth)` |
| E, a caller of the fan-out | `group_chat_fanout\(\|_fan_one_round\|routers\.thread_fanout\|routers import thread_fanout` |
| F, a `?raw` import of such a file | `(src/probos\|pyproject\|THIRD_PARTY\|docs/development)[^"']*\?raw` in `ui/src`: 0 |

**In a group.** By search: the line that reads was seen, and not the whole test.

| Test files | They read | Group |
|---|---|---|
| `test_ad1156_plan_mode_learning`, `test_ad1428_s2_credit_census`, `test_ad1457_turn_receipts` | all of `src/probos`; the last also `finalize.py` | G2 |
| `test_ad1393_s3a_shadow_attention_policy` | `finalize.py` | G3 |
| `test_ad1270e2h_emergence_models` (an index of `src/probos`); `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1270e2c_experience_models`, `test_config_reference_current`, `test_ad1185_config_profiles` (search D) | the config models and the two generated documents on settings | G4 |
| `test_layer_boundaries`, `test_ad1337_secret_masking`, `test_ad1346_admission_service`, `test_ad1360_s2b_direct_producer_guard`, `test_bf925_guard_names`; by search D `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1448_store_trace_report`, `test_ad1456_a_change_of_a_history_needs_an_answer`, `test_ad1256_store_registry`, `test_phantom_api_precheck_kwargs` | all of `src/probos`, or what a helper or a checker takes from it | G5 |
| `test_ad1378_s0_turn_provenance` (read whole to its line 420) | `thread_fanout.py`, and all of `src/probos` for its census | 9a, and G5 from round 5 on |
| `test_ad1156_plan_mode_scope`, `test_ad1248_slice_b`, `test_ad1337_executor_seam`, `test_ad1337_reflect_route`, `test_ad1337_render_seam`, `test_ad1346_admission_egress_census`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_writes`, `test_ad1351_crew_model_profile`, `test_ad1355_birth_chamber_removed`, `test_ad1379_s1_a_skill_says_whether_it_was_exercised`, `test_ad1442_must_know_list`, `test_bf1145_only_one_full_dream_runs_at_a_time` | all of `src/probos` | 9a |
| `test_bf789_dispatcher_authorization` (`finalize.py`), `test_bf791_bf792_bypass_egress`, `test_bf927_boot_claims`, `test_bf941_cold_start_detector`, `test_codebase_index` | all of `src/probos` unless said | 9b |
| the 66 readers of section 7 | as its rows say | G9c |

**The supplemental selection: 108 files.** The lists of G1 to G6 and G9c in the table of section 7, and those of 9a and 9b, do not select them. One of them, `test_ad1459_labels_and_added_sources`, is also in G3, by the text under that table, where AD-1459 is in the base. The first eight rows are 95 readers, the last row is 13 callers. By search, except the two that are marked. None was run for this contract.

| Test files | They read | Files |
|---|---|---|
| `test_ad1444_context_ages`, `test_ad1453_source_readings`, `test_ad1454_perception_receipts`, `test_ad1458_reply_check`, `test_ad738g_s2_kokoro_prewarm`, `test_ad1378_s1_hearing_tool` (read, `:1480-1512`): the function `finalize_startup`; `test_bf811_dispatcher_delegate_identity`, `test_bf875_mcp_inbound_auth` (also all of `src/probos`), `test_bf876_a2a_inbound_auth`, `test_bf941_fresh_start_window`, `test_issue2116_g1_slot_resolver`: the file | `finalize.py` | 11 |
| `test_episode_clustering` (read, `:652-659`) | `dreaming.py` | 1 |
| `test_ad1126_verified_finalization` (`:1149`) | `routers/threads.py` | 1 |
| `test_bf_codebase_index_config_models`, `test_ad1270e2b_cognition_models`, `test_ad1270e2d_integrations_models`, `test_ad1270e2e_operations_models`, `test_ad1270e2f_knowledge_models`, `test_ad1270e2g_crew_models`, `test_ad1270e2i_agentic_models`, `test_bf880_codebase_index_test_discovery` | `config_models/*.py`, `config-facade-baseline.yaml`, or an index of `src/probos` | 8 |
| `test_ad1135_provider_setup`, `test_ad1137_doctor` (also `pyproject.toml`), `test_ad1195_eventlog_pair_freeze`, `test_ad1234_captain_card_contract`, `test_ad1240_workspace_result_lifecycle`, `test_ad1248_slice_c_one_shape`, `test_ad1265_backup_coverage`, `test_ad1270_night_orders_recall`, `test_ad1270a_capability_truth`, `test_ad1271_scaffolding_is_not_work`, `test_ad1287_slot_qualification`, `test_ad1288_s1_commission_chain`, `test_ad1299_s1b_repair_evidence_store`, `test_ad1299_s2a_approval_chain`, `test_ad1320_agentic_budget_awareness`, `test_ad1326_procedure_challenger`, `test_ad1328_s1_policy_evaluation`, `test_ad1328_s2a_startup_and_doctor`, `test_ad1337_per_run`, `test_ad1340_s1_erasure`, `test_ad1340_s2b_restore_route`, `test_ad1341_s1_promotion`, `test_ad1341_s1_reset_and_erase`, `test_ad1341_s2_inherited_label`, `test_ad1341_s3_erasure_cascade`, `test_ad1341_s3_veto_store`, `test_ad1341_s4_exit_note_erasure`, `test_ad1341_s6_clean_slate`, `test_ad1341_s6_records_snapshot`, `test_ad1346_admission_build_test_sink`, `test_ad1346_admission_egress_sinks`, `test_ad1346_admission_subprocess_plumbing`, `test_ad1346_admission_ticket_sinks`, `test_ad1346_admission_tickets`, `test_ad1346_identity_service`, `test_ad1351_s2_judges_crew_set`, `test_ad1375_s1a_conclusions_and_census`, `test_ad1378_s0_synth_tool` (also `finalize.py`), `test_ad1378_s1_boundaries`, `test_ad1378_s2_boundaries`, `test_ad1378_s2_lesson_service`, `test_ad1433_eventtype_declarations`, `test_ad1446_ward_room_text_finder`, `test_ad1452_store_trace_reading`, `test_ad1455_each_table_has_a_kind`, `test_ad620_clearance_model`, `test_ad680_public_runtime_api`, `test_ad738g_kokoro_voice`, `test_ad742a_vision_fast_tier`, `test_ad747_conversation_config`, `test_bf1073_challenge_tag_and_backlinks`, `test_bf1136_s2_later_prompts`, `test_bf781_isolation_claims`, `test_bf810_811_consumers`, `test_bf877_unapproved_design_is_refused`, `test_bf892_spawn_env_guard`, `test_bf908_crew_scope_token`, `test_bf938_episode_source_guard`, `test_bf949_notebook_reader_identity`, `test_bf984_recall_gate_coverage`, `test_bf987_drain_prunes_finished_tasks`, `test_events` | all of `src/probos` | 62 |
| `test_ad1137_quickstart_chain`, `test_ad1219_advertised_libraries_are_installed`, `test_ad1391_s5_standing_orders`, `test_ad1391_selected_gate`, `test_ad1391_serial_pass`, `test_ad484_ux_adoption`, `test_bf1008_dependabot_config`, `test_bf1030_process_timing_marker`, `test_bf1037_s6_meteorjson` | `pyproject.toml` | 9 |
| `test_ad1154_approval_inbox` (`:2278`), `test_ad1155_loop_until_done` (`:1634`) | `config-reference.md` | 2 |
| `test_ad1270f_shutdown_grace` (`:902`) | the files under `tests/` | 1 |
| `test_ad1459_labels_and_added_sources` (section 7 puts it in G3 where AD-1459 is under this slice, and it is), `test_ad916_chat_file_sharing`, `test_ad933b_group_image_gen`, `test_ad948_group_intent_tag_strip`, `test_ad986a_987_group_memory_enrichment`, `test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up`, `test_bf1057_s2b_handoff_parsers`, `test_bf1086_shared_frame_bindings`, `test_bf617_shared_meeting_vision`, `test_bf620_shared_meeting_vision_restart`, `test_bf624_stale_meeting_vision_refresh`, `test_bf866_artifact_channel_seams`, `test_bf932_s1_scene_refresh_background` | nothing as text: they call the fan-out or a function of its module | 13 |

**What was read.** In `finalize.py` only the log line of `_wire_crew_attention_shadow` changes (S-10), so the body of `finalize_startup`, which six of the eleven read, is as before. The word that `test_episode_clustering` refuses, `strategy_extraction`, is not in `dreaming.py`. For the other 88 readers no claim is made: their runs decide.

**Limits.** A test that builds the name of a file from parts, or reads it through a helper that no pattern names, is not found. `test_bf943_captain_document_write_refusal` names `pyproject.toml` in a list of files that may not be written; whether it reads the text was not checked. The broad gate runs the whole suite and is the last word.

## 15. Prior Art and Blind Spots

**Internal.** `docs/research/crew-attention-budget-research.md` and the epic #1972 (AD-1392 to AD-1398) own the classes, the ceiling and free time; this slice asks their ledger and adds no second rule. #2076 owns the blind first round and the hidden-profile probe. AD-963a and BF-1096 already ask everyone for a broadcast question. AD-1428 S4 already reads a model's reply with a CommonMark parser: adopted for the Captain's turn (2.2).

**External** (two searches, read as search summaries and not in full):

- Hidden-profile tasks for groups of models: [HiddenBench](https://arxiv.org/html/2505.11556v1) reports that facts held by one member often do not reach the group's answer, and that neither larger models nor more reasoning reliably helps. Adopted: the measure of the trial.
- Model facilitators in human groups: [2508.08242](https://arxiv.org/pdf/2508.08242) and [2611.19652](https://arxiv.org/pdf/2611.19652) report more shared information and more engagement of quiet members, and no better decisions. Adopted: off by default, a trial, and the issue's stop condition.
- [Hidden profile](https://en.wikipedia.org/wiki/Hidden_profile) (Stewart and Stasser, 1995): groups discuss unshared facts more when the members know each other's roles. Adopted: the invitation names the member's role and its work.
- No row of `docs/research/reference-projects.md` was examined.

**Blind spots, considered.**

- **The last word.** An invited fact comes after the other replies, and nobody answers it in that turn. The Captain reads it, and the next turn of the room has it in its history. A round on top would cost more than the invitations.
- **The shared word is coarse.** "Capacity" finds the operations chief for a question about a tank. The cost is one turn, once in a thread.
- **The first question takes the round.** A long thread has it at its first question that fits. That is the price of "each member once per thread", kept without names.
- **A bare address that ends in a question mark** takes the round without a question. It is rare, and to refuse it would refuse a question that ends in an address (2.2).
- **Many new threads.** One member can be invited in each of several threads in a row: the ledger is not charged (2.4). The Captain's questions are the limit until AD-1395.
- **A restart** fills the ledger again (AD-1393 keeps it in memory), so for some hours it refuses nobody.
- **Considered, deferred:** standing interests as a second reason to ask; a Ward Room form, once a thread there has an end.
