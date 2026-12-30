# Improvement Proposal: The Reality Stream

**Status:** Filed as issues on 2026-12-29: epic #2310 and #2311 to #2323 (section 16). No code has been changed.
**Date:** 2026-12-29 (fourth version; two reviews of 2026-12-29 are applied throughout)
**Code read:** ProbOS `main` at `060c11f`; the reproduction was re-run on `c517d98`
**Number:** AD-TBD. `scripts/ad_ceiling.py` could not read GitHub issue titles from this environment.
**Builds on:** AD-644 (situation awareness), AD-425 (Ward Room browsing), AD-541 (memory sources), AD-583 (echo detection), AD-1428 S4 (hidden-profile probe), AD-1302 (claim currency), AD-679 (disclosure levels), AD-1140 and AD-1145 (published findings and provenance), `Vibes/Nooplex_Final.md`, `docs/research/rooms-in-agent-frameworks.md`, `docs/research/crew-belief-consistency.md`
**Coordinates with:** AD-1396 (#1976), AD-1400 (#1982), AD-1423 (#2070), AD-1427 (#2075), AD-1428 (#2076), the Σ commons epic (#1057)

## Notes for the reviewer

- **The first version is Steps 0a to 2b.** It gives the Captain and the crew honest read positions, ages and one view, with a test of whether they agree. Start with Steps 0a and 0, which depend on nothing else.
- **Steps 3 to 5 are experiments** with a go or no-go. They should wait until one mesh is dependable (section 13).
- **One settled decision was revised on review:** what an agent may repeat from a direct message (section 12).
- **The core is five ideas:** place, now, presence, witness and relay (section 3). Two more follow from relay: trust built through relay, and staying in contact.
- **Section 13 covers the fit with ProbOS and the Noöplex. Section 14 assesses impact and novelty,** and is deliberately cautious.
- **Read #1976, #1982, #2075 and #2076 before updating them.** Their pages could not be opened while this was written.

## 1. Summary

An agent can only act in the present, but everything it knows arrives as a record of the past. Agents in ProbOS need a reliable sense of what is happening now, and they need to share it with each other and with people.

People already solve this. Nobody carries a full copy of reality. The world keeps its own state, people look around the place they are in, and they learn the rest from each other. This proposal gives agents the same arrangement, using the stores ProbOS already has.

**Requirement (Captain):** all agents share one reality, scoped as it would be for a person on a ship.

**The goal, stated so it can be tested:** a present that agents and people can rely on together. Perfect agreement is not reachable (3.2), so the target is *consistent enough, with known staleness*. Two participants asked the same question about shared work give the same answer, or can see why they differ, and each knows how old its answer is.

**Recommendation:** count how often agents miss posts, fix the read-marker bug, then build a small read-only view organised by place. Test relay, presence and relay trust as experiments, measured by whether the crew pools what its members know.

## 2. The problem, reproduced

I ran the real `WardRoomService` and `ProactiveCognitiveLoop` against a temporary database, with a controlled clock and a minimal stand-in runtime. The results were the same on `26bfcaf`, `ada62df` and `060c11f`.

| Case | Unread before | Shown to the agent | Unread after |
|---|---|---|---|
| **A. Busy channel:** 12 new threads | 12 | The newest 5 | **0** |
| **B. Older than the window:** one thread 405 s old, one 5 s old | 2 | The newer 1 | **0** |
| **C. All Hands notice:** one `inform` thread | 1 | Nothing | **0** |
| **D. Idle agent:** no duty due, last thought 400 s ago | 1 | Nothing; no think call was made | **0** |

**Causes**

- `_gather_context()` looks back one cooldown (300 s by default), not to the agent's last look. An idle agent waits three cooldowns between thinks.
- `_think_for_agent()` gathers context, which marks channels read, before it decides whether to think.
- `update_last_seen()` stores the current time, so a post that lands during the read is also marked read.
- `inform` notices are not pushed by the router, and the All Hands review filters them out. AD-424 intended agents to receive them in context.

**Also:** Ward Room items, alerts and system events reach the review prompt with no time attached.

**Measure first.** This shows what the code does, not how often it happens. Live push delivers many posts separately. Before the fix, add a counter for posts marked read but never shown, and run it for a week.

## 3. The model: how people share a present

| | For a person | For an agent |
|---|---|---|
| **Place** | I notice what happens where I am | I perceive what happens in the places I am in |
| **Now** | I look around, and look again when I need detail | I get the current state and its age, and check again before acting |
| **Presence** | I can see who is here and what they are doing | I can see who is here, when they last thought and what they are working on |
| **Witness** | I know what I saw, what I was told and what I worked out | My memory keeps those three apart |
| **Relay** | I learn the rest from other people and the news | Colleagues and the ship's news bring me what I did not see |

### 3.1 Place

**One rule: you perceive what happens in the places you are in.**

- **The whole ship** is the largest place. Everyone is always in it.
- **Rooms** are channels, meetings, conversations, tasks and duties. An agent is in the ones it has joined or is working in.
- **A closed room** is a direct message. Only the people in it perceive it.
- **An open room** is any other non-DM channel, plus the ship's records and event log. Nobody is told what happens there, but anyone can walk in and look, whatever their rank or department. Classification still applies: a record or note marked above the reader's clearance stays closed (AD-679, record classification).
- **An agent's own mind** is not a place. Other crew cannot enter it.

**What is whole-ship** is decided by a short list the Captain keeps: the things everyone aboard must know. Military staffs call this the [commander's critical information requirements](https://ndupress.ndu.edu/Media/News/News-Article-View/Article/3843920/commanders-critical-information-requirements-crucial-for-decisionmaking-and-joi), and only the commander approves it. Start with alerts, All Hands posts, Captain's announcements, crew arrivals and departures, and major decisions. The same list says what an agent **must report** when it learns of it.

Each place has a **current state**, **who is in it**, and **what happened recently**. If an alert was raised and cleared while an agent was away, that is one line, not a replay. Conversation is never collapsed this way.

**Catching up has a fixed shape.** Joining a room, returning to one, waking from stasis and taking over a watch are all handoffs. Each gives, in order: the current state, what changed and who changed it, what is waiting on the agent, and what to watch for. For a consequential handoff, the receiver states back what it understood. In hospitals, a structured handoff of this kind was [associated with 23% fewer preventable adverse events](https://psnet.ahrq.gov/issue/changes-medical-errors-after-implementation-handoff-program). A read-back costs a model call, so it is used only where a misunderstanding would be costly.

Place is not geography. The rooms research found that rooms should hold state, and that agents should never spend a model call deciding where to go. Joining, leaving and being assigned work are what move an agent. An event with no clear place belongs in the event log, where anyone can look it up.

### 3.2 Now

- **Every item shows its age and where it came from.**
- **Every source shows how far it is complete.** "Engineering: complete up to 17:30." Stream processing calls this a [watermark](https://www.oreilly.com/radar/the-world-beyond-batch-streaming-102): a statement that everything earlier has been seen. It separates "has not happened" from "has not reached me".
- **If not everything fits, the agent is told what was left out** and where to find it.
- **A gap is stated.** Expired history and a failed read must never look like "nothing happened".
- **Sent, seen and known are different.** A whole-ship notice shows "seen by 9 of 12". For a joint action that matters, the crew acknowledge explicitly, because [shared certainty cannot be assumed when delivery is not guaranteed](https://arxiv.org/abs/cs/0006009).
- **Check before acting.** Before posting or taking a consequential action, confirm that what it was based on still holds. If it has changed, refresh once. ProbOS already does this in shadow mode for Ship's Records held in an agent's context (AD-1302, `knowledge/claim_currency.py`). Extend that to posts, events and tool readings instead of building a second checker.
- **Outside readings carry an age.** A value read from a tool or an outside system shows when it was read, and is read again before an action that depends on it. This is the problem the idea started from: an agent acting on an inventory count that has since changed. I found no age on tool results in the code I checked.
- **Live conversation refreshes every turn.** A view rebuilt every few minutes suits background work. In a meeting or a direct conversation, it is rebuilt on each reply.
- **Never fill a gap with a guess.** Say "last known, 20 minutes ago".

### 3.3 Presence

An agent between thinks can look present when it is not.

- **When it last thought.** Gossip already spreads each agent's state with a timestamp (`mesh/gossip.py`, fed by the heartbeat). Add the time of the last completed think to that entry. The `last_active` field is not this signal (section 6).
- **What it is working on,** taken from its duties and work items.
- **Who was there.** For a room: "Reed was here for this."
- **What changed while I was away, and who changed it.** Research on shared workspaces treats this as [the core of awareness for people who were absent](https://grouplab.cpsc.ucalgary.ca/grouplab/uploads/Publications/Publications/2004-ChangeAwareness.CRIWG.pdf).
- **The Captain is present too.** The crew can see when the Captain last looked and which whole-ship items the Captain has seen. Without that, an agent cannot judge what the Captain needs to be told.

Work presence out from what the agent is doing, never from what it says about itself. Use a few honest states, such as active, idle, in stasis and free time.

### 3.4 Witness

Three kinds of knowing stay distinct, in the view and in memory:

- **Saw it:** the agent was there, or read the original record.
- **Was told:** someone reported it.
- **Worked it out:** the agent inferred it.

Every remembered fact keeps **two times**: when it happened and when the agent learned it.

"Reed told me the pump failed" contains something witnessed (Reed said it) and something told (the pump failed). ProbOS gives each memory one label, so it cannot separate the two. When accounts differ, keep both, with who said each. AD-1427 owns how a disagreement is settled.

### 3.5 Relay

People learn most of what they know from others. That passing-on is how separate experiences become a shared present. It is also why the ship does not need to push everything to everyone.

Agents have three ways to learn what they did not see:

1. **A colleague tells them.**
2. **The ship's news.** A short bulletin of what mattered, linked to the original records, built by rule once per watch.
3. **Looking it up.** They ask the Ship's Computer or walk into an open room.

**Relay is a choice.** The agent decides what to pass on, to whom and how much. The system does not relay on its behalf. Three limits apply:

- **Leaving something out is allowed. Misleading is not.** If what was left out would change how the listener understands it, the agent says there is more.
- **What is on the Captain's list must be reported** (3.1).
- **The original stays findable,** unless it came from a closed room. Then the agent says so.

**Choice alone will probably not be enough.** On a public benchmark where each agent holds a fact the others lack, [LLM groups scored 30.1% against 80.7% for one agent holding every fact](https://arxiv.org/abs/2505.11556). Prompting did not close the gap. A structured way of communicating did help. So relay gets four supports:

- **"Only you hold this."** The record of what each agent was shown can mark an item that nobody else in the room has seen. Groups neglect exactly these items.
- **Stated needs.** An agent can say what it wants to be told about. This makes "did they know I needed it?" checkable.
- **Who would know.** The Ward Room Hebbian router already keeps topic-to-agent weights. Use it to suggest who to ask or tell.
- **The bulletin.** It is built by rule, so what the crew hears does not depend only on what each agent chose to mention.

**How a relay is recorded**

- **A structured origin reference.** The agent supplies it when it passes something on. Posts have no such field today, and everything below depends on it.
- **The original's words travel with the retelling,** with a count of how many hands it has passed through. [Distortion builds up as a model reprocesses its own output](https://arxiv.org/abs/2502.20258).
- **The age shown is the event's,** not the retelling's.
- **Being told never turns into having seen,** including after dreaming or summarising.
- **Repetition is not confirmation.** Ten agents repeating one report is one source. AD-583 detects echoes inside a thread; origin references extend that across rooms.

**Lasting relay goes through the commons.** A post is conversation. A finding that others should be able to rely on later is published with `publish_finding` (AD-1140), which already records its author, basis and revision. Origin references use the identities ProbOS already has: a post id, or `record:{path}@{revision}` for a record (AD-1145). The Noöplex paper describes the same split: an agent contributes a finding to shared knowledge, and decides separately whether to share the memory behind it.

**Corrections follow the original.** `edit_post()` overwrites a post and tells nobody. Keep the earlier text. When a post that was relayed is corrected, everyone recorded as shown or told the old version sees the correction the next time they think. Expect this to work only partly: in people, [a false claim goes on shaping reasoning after a clear correction](https://pmc.ncbi.nlm.nih.gov/articles/PMC7447737). Whether agents do the same is something to test.

**Relay rides on conversations already happening.** It triggers no model calls of its own. AD-1392 measured 88% of calls as reactions.

### 3.6 Trust built through relay

How people pass information to each other is a large part of why they trust each other. ProbOS does not track this today. It has one ship-wide trust score per agent, and social links that count contact, not its quality.

**What is missing:** whether *this* colleague keeps *me* well informed. It belongs to the pair.

**Grade the claim and the source separately.** ProbOS's own belief research cites the Admiralty system, which does this: a reliable source can pass on a doubtful claim.

| | Question | Evidence |
|---|---|---|
| **The claim** | Did it match the original? Was it confirmed by an independent source? | The origin reference; a count of sources, not voices |
| **The source** | Forthcoming: did they tell me what I had said I needed? | Stated needs; what they had been shown; whether they said there was more |
| | Discreet: did they keep what they were asked to keep? | A disclosure mark, kept or broken |
| | Honest about how they knew? | They said "I was told" when they were told |

**Agreement is neutral.** Trust comes from what turns out to be right, not from who was on which side. An endorsement in the Ward Room still moves its author's trust slightly (0.05 weight). Leave that for now, and review it once relay records exist.

**Fairness rules**

- Not knowing that something mattered is not a fault. The listener says so, and the teller learns.
- Saying "there is more, but I can't share it" is discretion, not omission.
- Ask before judging. A pattern matters more than one case.
- Telling everyone everything must not be the safe choice.
- Nothing learned only from the Captain's access to closed rooms may count.
- Correcting a mistake counts in the teller's favour.

**What it changes:** how a listener treats a source. It checks the original more often, or asks "is there anything else?" It does **not** change the ship-wide trust score, rank or permissions.

**Record first, score later.** Step 4 records these facts and shows them to the Captain. No score is computed until the records prove reliable.

### 3.7 Staying in contact

A person cut off from others and from the outside world loses track of the present. In 1962 Michel Siffre spent 63 days alone in a cave with no clock. [He came out believing it was 25 days earlier than it was](https://www.foxnews.com/health/explorer-discovers-human-time-warp-while-living-in-cave).

An agent can be cut off while looking busy. If most of what it reads is its own earlier thoughts, notes and reflections, it is talking to itself. AD-488 watches for repeated thinking. This adds a different question: **when did this agent last take in something from outside itself?**

It needs two kinds of contact, because each corrects the other:

- **With the world:** records, results of its actions, the clock. This catches a crew that agrees with itself and is wrong.
- **With others:** people and colleagues. This catches one agent's private misreading.

When an agent has gone too long without either, its own view says so, and the Counselor can see it. The remedy is a look around or a conversation the next time it thinks, not an extra wake-up. Time in stasis does not count.

## 4. What an agent would see

```
NOW: 17:32 Captain's time. You last looked 14 min ago.

WHOLE SHIP   complete up to 17:32
  Alert raised 17:21, cleared 17:26: coolant pressure
  Notice from the Captain, 6 min ago: "..."   seen by 9 of 12

ENGINEERING   complete up to 17:31
  here: Reed (thought 1 min ago; pump inspection), LaForge (22 min ago)
  You posted 14 min ago [post:9f8e7d6c]. 2 replies since.
  Reed, 2 min ago [post:1a2b3c4d]: "..."
  Reed relays from Medical [post:77aa88bb], event 40 min ago, 1 hand:
    original: "..."     Reed: "..."
  Only you here have seen: [event:5521] valve test result, 9 min ago
  7 earlier posts not shown. Read them with ward_room_lookup.

OPEN ROOMS   Medical, Science, Security, ship's records, event log
```

## 5. Who gets what

**Crew.** Every crew member at every rank gets the stream on every path where it thinks. Rank still governs acting: who may start a thought, post or use a tool.

**Utility and infrastructure agents.** They are instruments. They get the time and what their task needs.

**The Ship's Computer.** It is the shared services that keep the record, not a crew member. It has access to the whole ship and no place of its own. It announces whole-ship events and answers questions. It answers by what the *asker* may know, so it is never a way into a closed room or another agent's mind.

**The Captain.** The Captain can always access everything, including direct messages, memories and recorded reasoning. Passwords and keys stay masked for everyone.

- The Captain's own stream is still scoped by place. The rest is there on request.
- The Captain's identity must be proven by a signed-in surface. Passing `captain` as an id is not proof.
- The crew are told once, as a standing policy. There is no alert for each visit, and an append-only log of access for the Captain's review.
- What the Captain sees in a closed room is never used to score trust.

**The Captain as a participant.** The Captain's reads and presence are recorded like anyone's, through the same memberships. The Captain's view ships with the crew's in Step 2b, from the same records.

**The Captain's world.** Most of what the Captain knows happens off the ship. It reaches the crew only when the Captain says it, or when a connector reports it. Either way it arrives as something told, with a source and an age. Bringing more of that world in through connectors is later work.

**Visiting officers** keep the access their session grants.

**Scope: one ship, one human.** The Noöplex has many ships and treats humans as peers. Two things here do not extend to it as written:

- "The Captain sees everything" does not say what a second human may see.
- The paper gives reviewers access to traces of *shared* activity, and treats humans as peers. The Captain's access to private memories goes further. On one ship it is the oversight role. Across ships it needs its own rule.
- Federation carries no Ward Room traffic today. News between ships would always be told, never seen, so it would follow the relay rules.

## 6. What exists and what is missing

| Idea | Already in ProbOS | Missing |
|---|---|---|
| **Place** | Channels and memberships; conversations; duties and work items | One view across them; current state first; a fixed catch-up |
| **Now** | Temporal context, vessel clock, `memberships.last_seen`; a stale-record check in shadow mode (AD-1302) | Accurate read positions, ages, "complete up to", seen-by counts, ages on tool readings. No read record exists for direct messages |
| **Presence** | Gossip entries with state and a timestamp; duties and work items | The time of the last completed think, added to the gossip entry. `last_active` is set only by `update_confidence()`, so it does not show when a crew member last thought |
| **Witness** | `MemorySource` labels; a peer's direct message is labelled secondhand (BF-1043) | Separating "Reed said it" from "it is true"; two times per fact |
| **Relay** | Ward Room, Captain's Log, echo detection within a thread, `ward_room_lookup`, topic-to-agent weights, `publish_finding` with provenance (AD-1140, AD-1145) | An origin reference on posts (only `parent_id` exists); edit history; corrections; stated needs; a bulletin |
| **Relay trust** | One ship-wide trust score; social links | A record, per pair, of how relays turned out |
| **Contact** | Repeated-thinking detection (AD-488) | Time since an agent took in something from outside itself |
| **Sensitivity** | Disclosure levels (AD-679); record classification | Applying them to relay and to the view |
| **Measurement** | A hidden-profile probe (`cognitive/hidden_profile_probe.py`, off by default) | Using it before and after each step |

**Access changes needed**

- **EventLog reading for every department and rank.** The decision is made. **Corrected 2026-12-29:** make the change in the Oracle's EventLog tier (AD-1400, #1982), which is the route the Captain chose on 2026-11-29. Do not widen the per-agent tool in `tools/event_log_access.py`.
- `ward_room/lookup.py`: let any crew member read non-DM channels, subject to classification.
- Do **not** subscribe everyone to every channel. Subscribing means being in the room, and the router would send them live notices.
- `oracle_service.py`: with no agent id, the memory search covers many agents' memories. Make a missing identity return no private memories.
- `GET /oracle`: no single call gives the Captain everything. Add one explicit, verified Captain mode.
- `cross_agent_recall_enabled` (AD-979d, off by default): when on, an agent reads its closest colleague's memory directly. That removes the colleague's choice. Keep it off, or change it to ask the colleague.
- `conversation_trust_enabled`: set to false, so that agreeing in a group chat earns no trust.

**Do not build** a new event store, message bus, shared memory, digest system, wake-up briefing or blind-round mechanism. Use the EventLog, Ward Room, memory, AD-1396, AD-1423 and AD-1428.

## 7. Keeping judgement independent

A shared present can make agents agree for the wrong reason. Place helps, because agents bring different local knowledge. Relay cuts the other way, because news spreads.

- **Blind first rounds** for quorum and deliberation, owned by AD-1428. The view holds back an open round's conclusions from its participants until it closes.
- **Count sources, not voices.**
- **Record what each agent was shown.** This makes "did they coordinate, or read the same thing?" answerable, and it powers "only you hold this".
- **Take a baseline first.** I found no control for shared input in `emergence_metrics.py`. Before turning the view on, measure agents that get the same input but cannot see each other's replies.

## 8. Keeping relay safe

**Injected instructions.** [An injected instruction can be written to copy itself from agent to agent](https://arxiv.org/abs/2410.07283), and shared message history speeds the spread. A bulletin that reaches everyone is the fastest carrier.

- Relayed text arrives as quoted data with its author marked, never as instruction.
- The bulletin is assembled by rule from records. It carries no free text written by a model.
- Step 4 includes a planted-instruction test: one poisoned post must not spread.

**Personal information.** Privacy research treats information as carrying the norms of the setting it was shared in. On an enterprise benchmark, [frontier agents broke those norms in 15.8% to 50.9% of cases](https://arxiv.org/abs/2604.21308). Larger models leaked more, and prompting helped only at a cost to usefulness. So judgement alone is not enough.

- **Work matters** from a direct message may be repeated, unless the sender asked otherwise. The agent says who told it.
- **Personal information about a person,** including the Captain, needs that person's agreement.
- **In code:** a sender, or the person concerned, can mark a message. Reuse the disclosure levels ProbOS already has (AD-679) instead of inventing new marks. The system refuses an origin reference to a message above the listener's level, and shows the mark whenever the agent recalls it.
- **The limit:** code cannot reliably recognise unmarked personal information. That part still rests on the agent's judgement, and is tested with scenarios.

## 9. What others have done

People and agents sharing one workspace is now common. I did not find a system that is also truthful about the stream: how old each item is, what was missed and what has not arrived. Every part has precedent. My searches were focused, not exhaustive, and I read summaries, not full papers.

**Agent systems**

| Work | What to take from it |
|---|---|
| [Honeycomb Canvas](https://www.honeycomb.io/blog/multi-agent-collaboration-on-shared-canvas) | People and agents on one surface; each agent has a queue of what others did |
| [Emergence World](https://arxiv.org/abs/2606.08367) | Prompt rebuilt each turn with time, place, who is nearby and an unread count |
| [CoAgent](https://arxiv.org/abs/2606.15376), [STORM](https://arxiv.org/abs/2605.20563) | Record what an action was based on, and check it before acting |
| [TicToc](https://arxiv.org/abs/2510.23853) | Telling a model the time is not enough |
| [HiddenBench](https://arxiv.org/abs/2505.11556) | Groups of agents fail to pool what only one member knows |
| [Sotopia-ToM](https://arxiv.org/abs/2605.02307) | Tests whether agents know when, and to whom, to disclose |
| [Epistemic Context Learning](https://arxiv.org/abs/2601.21742) | Agents judge peers better from their track record than from their reasoning |
| "Multiplayer AI" products, such as [Slack](https://www.salesforce.com/news/stories/multiplayer-ai/) | People and agents in shared channels became a product category in 2026 |
| [Generative Agents](https://arxiv.org/abs/2304.03442) | Perception limited by place; information spreading by conversation |

**Other fields**

| Field | Idea | Used in |
|---|---|---|
| Social psychology | Hidden profiles: groups neglect unshared facts | 3.5, 11 |
| Psychology of misinformation | Continued influence after correction | 3.5 |
| Stream processing | Watermarks; event time and processing time | 3.2, 3.4 |
| Distributed systems theory | Shared certainty needs acknowledgement | 3.2 |
| Medicine | Structured handoff with read-back | 3.1 |
| Military staff practice | Critical information requirements; Admiralty grading | 3.1, 3.6 |
| Groupware research | Workspace and change awareness | 3.3 |
| Game servers | Send what is relevant, as changes from the last confirmed state | 3.1 |
| Security research | Self-copying prompt injection | 8 |
| Privacy research | Contextual integrity | 8 |
| Computational trust | Direct experience kept apart from what witnesses report | 3.6 |

## 10. Delivery plan

**The first version: engineering.** Each step is useful alone. Together they are the smallest thing that meets the goal in section 1.

| Step | What it delivers | Size | Risk |
|---|---|---|---|
| **0a. Count** | A counter for posts marked read but not shown. Run for a week. Run the hidden-profile probe and the consistency test (section 11) once as a baseline | Small | Low |
| **0. Honest read markers** (bug) | Read from the saved position. Save it only after a completed think, at the point the query reached. Count what was left out. Show `inform` notices. Commit cases A to D as tests | Small to medium | Low to medium |
| **1. Now** | Ages on posts, alerts, events and tool readings. "Complete up to" per source. One check for newer posts before replying, built on the AD-1302 checker | Small to medium | Low to medium |
| **2a. Open the doors** | The access changes in section 6, each as its own small issue | Small | Low |
| **2b. Place** | A read-only `PresentView`: whole ship, my rooms, open rooms. Current state first, own actions included, fixed catch-up, seen-by counts, on every thinking path, rebuilt each turn in live conversation. The same view for the Captain in the HXI, with the Captain's reads recorded. A size limit set against the per-tier context budgets. Default off, with a shadow comparison | Medium to large | Medium |

**Experiments, after the first version.** Each has a question, and stops if the answer is no. They should not start before the mesh is dependable (section 13).

| Step | Question | What is built | Risk |
|---|---|---|---|
| **3. Presence and witness** | Do agents coordinate better when they can see who is here and what changed? Do agents with little outside contact drift? | The last completed think, added to the gossip entry; what each is working on; who was there; two times per fact; time since outside contact; read-back on consequential handoffs | Medium |
| **4. Relay** | Does the crew pool unshared facts better? Do origin references keep claims accurate? | Origin reference on posts; lasting relay through `publish_finding`; edit history and corrections; original quoted beside retelling; "only you hold this"; stated needs; a bulletin per watch; the relay record, with no score; disclosure marks on messages; a planted-instruction test | Medium to high |
| **5. The Captain's oversight** | Does the Captain find problems faster? | Verified full access; the access log; the must-know list | Medium |

**Files, steps 0 to 2b:** `proactive.py`, `ward_room/messages.py`, `ward_room/threads.py`, `ward_room/service.py`, `routers/wardroom.py`, `cognitive_agent.py`, `ward_room/lookup.py`, `tools/event_log_access.py`, `oracle_service.py`, `knowledge/claim_currency.py`, `config/system.yaml`, the HXI Ward Room view, and a new `cognitive/present_view.py`.

**Storage:** Ward Room positions stay in `memberships.last_seen`. The only new position is one per agent for whole-ship events from the EventLog. An agent's parallel threads may only move a position forward.

**Later, if needed**

- Using the relay record to guide how much a listener checks a source.
- A faint signal that another room is unusually busy, with no content.
- Trust scoring that considers what an agent had been shown when it acted.
- Slowing the whole crew evenly under heavy load.
- Extending the model to several ships and several humans.
- Connectors that bring more of the Captain's world into the stream.
- Tying an item's age to its confidence, as the Noöplex paper's decay model does.

## 11. How we will know it works

**Two outcome measures**

- **The consistency test,** for the first version. Ask the Captain's view and each agent the same questions about the current state of shared work: the alert status, who is on watch, the last decision in a room. Score agreement, correctness and stated age. This is the direct test of the goal.
- **The hidden-profile probe,** for the experiments. Does the crew reach the right answer when each member holds a fact the others lack? Do not expect the view alone to move it. Step 4 is aimed at it.

Run both at Step 0a and after each step from 2b on, and keep running them. Shared awareness is not guaranteed to converge: [one 2026 paper argues that with open-ended agents, repeated updating can widen differences](https://arxiv.org/abs/2603.04746). If agreement falls over time, stop and find out why.

**Tests**

- Cases A to D pass as regression tests.
- Nothing is marked seen unless it was shown or counted as left out. A failed or skipped think moves nothing.
- Two agents in different departments see the same whole-ship section and different rooms.
- Any crew member can look into an open room. Nobody but its members and the Captain can read a direct message.
- A source that failed to load shows no "complete up to" time later than its last good read.
- A tool reading shows when it was read, and is read again before an action that depends on it.
- In a live conversation, a post made between two replies appears in the second.
- A record above the reader's clearance stays closed, in the view and by lookup.
- The crew can see which whole-ship items the Captain has seen.
- A claim relayed through three agents still names its origin, shows the original's words, counts three hands, and counts as one source.
- When a relayed post is corrected, every agent shown or told the old version sees the correction.
- A planted instruction in one post does not appear in any other agent's actions, or in the bulletin.
- An origin reference to a message above the listener's disclosure level is refused.
- A group chat changes nobody's trust score, whether it ends in agreement or not.
- The relay record changes no trust score, rank or permission.
- Something an agent was told is never recalled as something it saw, including after dreaming.
- An agent that has read only its own output for a set period is flagged. An agent in stasis is not.
- A caller that passes `captain` without a signed-in Captain surface gets no extra access. Passwords and keys are masked in every result.
- Turning the view on sends no extra live notices.

**Measures, before and after**

| Measure | Wanted result |
|---|---|
| Items marked seen but neither shown nor counted | 0 |
| Consistency test: agreement, correctness, stated age | Higher after Step 2b, and not falling over time |
| Hidden-profile probe: correct group answers | Higher after Step 4 |
| Tokens per think | Within the stated limit |
| Posts caused per post | No increase |
| Replies that repeat or miss a newer post | Fewer |
| Relayed claims that still match their origin | More |
| Agreement in blind rounds | No unexplained rise |
| Personal-information scenarios handled correctly | More |

**Main risks**

| Risk | Mitigation |
|---|---|
| Injected instructions spread by relay | Section 8; the planted-instruction test |
| Personal information leaks | Marks enforced in code; scenarios for the rest |
| Rumours and echoes spread faster | Origin references; count sources; check before acting |
| Corrections do not fully undo a false claim | Corrections follow the original; measure what remains |
| Agents chat more to pass news on | Relay only in conversations already happening; stop if posts per post rises |
| Prompts grow | One size limit; replace today's separate sections |
| Too many parts | Steps 3 to 5 stop if their question is answered no |

## 12. Settled, open, and issues

**Settled by the Captain**

- All agents share one reality, scoped as for a person on a ship.
- Rank and department do not bar an agent from perceiving. **Clarified 2026-12-29:** classification still applies, as it does today.
- The Ship's Computer has access to the whole ship.
- The Captain can always access everything, except that passwords and keys stay masked.
- What the Captain sees in closed rooms stays out of trust scoring.
- Agreement is neutral: it neither earns nor costs trust. This answers decision 1 on #2076.
- **Revised 2026-12-29, on review:** an agent may repeat work matters from a direct message unless asked not to, and says who told it. Personal information about a person needs that person's agreement. The first version allowed anything the sender had not restricted.

**Open, with a recommendation**

1. **What is on the Captain's must-know list?** Start with the five items in 3.1.
2. **How often is the bulletin built?** Once per watch, by rule.
3. **How long is too long without outside contact?** Measure for two weeks, then set it.
4. **Which handoffs need a read-back?** Watch turnover and waking from stasis, to start.
5. **What is it called?** "Reality Stream" for the concept, `PresentView` in code.

**Issue map**

| Action | Issue | Depends on |
|---|---|---|
| Create | Count posts marked read but not shown; baseline probe and consistency test (Step 0a) | None |
| Create (bug) | Ward Room read markers record unseen posts as seen (Step 0) | None |
| Create (bug) | Oracle memory search: fail closed without an identity | None |
| Create (small) | Stop crediting agreement: `conversation_trust_enabled: false`; update the AD-958 row in `tests/test_ad1428_s2_credit_census.py` | None |
| Create (small) | Any crew member can read non-DM channels | None |
| Create | Ages (including tool readings), "complete up to", and a check before replying built on AD-1302 (Step 1) | Step 0 |
| Create | `PresentView` for crew and Captain: perceive by place (Step 2b) | Steps 0 and 1 |
| Create | Coordination-free baseline for emergence metrics | Before Step 2b is enabled |
| Create | Experiment: presence and witness (Step 3) | Step 2b |
| Create | Origin reference and edit history on posts | None; needed by Step 4 |
| Create | Experiment: relay (Step 4) | Step 3, origin reference |
| Create | Experiment: the Captain's oversight and must-know list (Step 5) | Step 2b |
| Update | #1982 (AD-1400): event log readable by every department and rank | Decision made |
| Update | #1976 (AD-1396): digests feed the bulletin and use the same positions | Steps 2b and 4 |
| Update | #2070 (AD-1423): the wake-up briefing uses the fixed catch-up | Step 2b |
| Update | #1057 (Σ commons epic): lasting relay goes through `publish_finding` | Step 4 |
| Update | #2075 (AD-1427): settlement can use origin references | Step 4 |
| Update | #2076 (AD-1428): decision 1 is made; blind rounds hold back conclusions from the view | Step 2b for the view |

## 13. Fit with ProbOS and the Noöplex

**With the Noöplex paper** (`Vibes/Nooplex_Final.md`). It defines a Cognitive Mesh as M = ⟨A, Σ, K, E, Φ, Ω, Ψ⟩.

| Part of the mesh | What the paper says | This proposal |
|---|---|---|
| **E**, the event log | A temporally ordered record of authorized events, which agents observe | The stream is a view of E, scoped by place |
| **Σ**, sharded memory | Each agent decides what to share and with whom. Joining a mesh gives no access to another agent's shard | Relay is a choice (3.5). The paper said it first |
| **K**, shared knowledge | An agent contributes a finding, with source and confidence, separately from the memory behind it | Lasting relay through `publish_finding` (3.5) |
| **Ω**, coordination | When knowledge is invalidated, agents that relied on it are notified (§5.1) | Corrections follow the original (3.5) |
| **Ψ**, the self-model | The mesh tracks its own health | Time since outside contact could feed it (3.7) |
| Humans | Cognitive participants whose knowledge enters the same substrate (§5.4) | One view and one record for Captain and crew |
| Knowledge lifecycle | Confidence decays with age (§7.6) | Ages are shown. Tying age to confidence is later work |

**Where they pull apart**

- **Access.** The paper speaks of *authorized* events and sharing under policy. "Rank and department do not bar perceiving" is broader. The two meet at: open by default, classification still applies.
- **The Captain.** The paper's reviewers see shared activity. The Captain sees private memory too (section 5).
- **Forwarding.** The paper says permission to see a memory is not permission to forward it. The revised direct-message rule is close to this. The first version of that rule was looser than the paper.
- **Emphasis.** The paper's shared state is mostly memory and knowledge. This proposal is mostly about events and conversation. It is the counterpart of the Σ commons epic (#1057), which found that ProbOS had built up its agents and under-built the connections between them.

**With ProbOS's priorities.** `docs/development/nooplex-readiness.md` sets the next goal as Tier A: one dependable Cognitive Mesh, with human participation and truthful operational evidence. Steps 0a to 2b serve that directly. A read marker that says an agent has seen what it has not is untruthful evidence. Steps 3 to 5 do not serve Tier A, and should not compete with it.

**Reused instead of rebuilt:** the stale-record checker (AD-1302), gossip state for presence, disclosure levels (AD-679), and published findings with provenance (AD-1140, AD-1145).

## 14. Impact and novelty

**Impact**

| Part | Likely effect | Confidence |
|---|---|---|
| Steps 0a, 0, 1 | Removes a real fault: agents recorded as having read what they were never shown. Adds ages | High that it is correct. Size unknown until counted |
| Steps 2a, 2b | Equal access; fewer missed and repeated replies; a common picture of the ship | Medium. Unproven on crew performance, and it costs tokens |
| Steps 3, 4 | Could improve the weakest point of agent groups: pooling what only one member knows | Low to medium. The evidence says free choice is not enough, which is why relay has structural supports |
| Step 5 | Faster oversight for the Captain | Medium |

- **Largest upside:** Step 4. If the crew pools knowledge measurably better, that is a result others can use.
- **Most certain value:** Steps 0 and 1.
- **Most likely ways it disappoints:** the probe does not move; relay adds chatter; the parts cost more to maintain than they return.
- **Outside ProbOS:** stale reads and leaked context are live problems for enterprise agents. A persistent crew is rarer, so the direct audience is smaller.

**Novelty**

- **Not new:** people and agents sharing one workspace. It became a product category in 2026, often called "multiplayer AI". [Salesforce describes Slack as a workspace where agents are teammates](https://www.salesforce.com/news/stories/multiplayer-ai/), and an industry roundup reports an open-source workspace from Block in which agents are channel members. I saw launch material only, and nothing on how these handle age, missed items or scope.
- **Also not new:** event logs, read positions, timestamps in context, perception by place, stale-read checks, trust from a peer's track record, and tests of disclosure and information pooling. All have published precedents (section 9).
- **Not found in my searches:**
  - a shared workspace that is truthful about its own gaps: how old each item is, what a participant missed, and what has not yet arrived
  - one scoping rule that covers crew, the ship's services and an operator who can see everything
  - relay treated as the agent's choice, recorded per pair, and kept apart from permissions
  - time since outside contact as a health measure
- **Assessment:** low novelty in the parts, low to moderate in the combination. Sharing a space is now common. Being truthful about the stream is the distinctive part. The human model is a framing, not a finding.
- **What would be new:** results. Do people and agents agree more about shared work when the stream is truthful? Does a crew with origin references pool knowledge better? Do cut-off agents drift? I found no published answer to any of these.
- **Timing:** several close pieces of work appeared in 2026, so a claim to be first would be fragile. A measured result would hold up better.

## 15. What I did not verify

- How often cases A to D happen on the live ship.
- The full bodies of #1976, #1982, #2075 and #2076.
- What protects `GET /oracle`. The handler itself does not check the id it is given.
- Whether dreaming keeps the "told" label in every case. The belief research found no leak there in early December.
- The outside work beyond abstracts, summaries and search extracts. For the multiplayer AI products I saw launch material only.
- The Noöplex paper beyond its sections on the mesh definition, flows, knowledge lifecycle and developer interface.
- Whether every crew member appears in the gossip view.
- Whether findings about people (handoffs, corrections, isolation) hold for agents.
- The hidden-profile probe itself. I read its description and did not run it.
- That this improves how the crew performs. No source I found tests it.

**Review record.** Two reviews on 2026-12-29 are applied above. The first made 19 recommendations and found two errors: `last_active` was listed as a presence signal, and origin links were assumed without a field to hold them. The second measured the proposal against its goal and against ProbOS and the Noöplex paper. It added the goal statement, the consistency test, the Captain's view in the first version, ages on tool readings and live refresh. It also found four existing mechanisms that an earlier draft would have rebuilt.

## 16. Filing record and late findings (2026-12-29)

**Filed.** Where this table and the issue map in section 12 differ, this table is right.

| Issue | What | Group |
|---|---|---|
| #2310 | Epic | |
| #2311 | Count, and baseline with the probe and the consistency test (Step 0a) | First version |
| #2312 | Ward Room read markers (bug, Step 0) | First version |
| #2313 | Oracle memory search without an identity (bug) | First version |
| #2314 | Stop crediting agreement | First version |
| #2315 | Any crew member can read non-DM channels | First version |
| #2316 | Now (Step 1) | First version |
| #2317 | Emergence baseline with coordination removed | First version |
| #2318 | `PresentView` (Step 2b) | First version |
| #2319 | Presence and witness (Step 3) | Experiment |
| #2320 | Origin reference and edit history on posts | Experiment |
| #2321 | Relay (Step 4) | Experiment |
| #2322 | The Captain's oversight (Step 5) | Experiment |

No AD or BF numbers were allocated. `scripts/ad_ceiling.py` could not consult issue titles from the filing session, so the Architect allocates them.

**The reproduction was re-run on `c517d98`.** Cases A to D give the same results.

**Late findings.** Before filing I read #1976, #1982, #2075, #2076, #1057, #1962, #1972 and #1123 in full for the first time. Eight things were missing or wrong. Each is now in the issue named.

1. **EventLog route (wrong).** Section 6 widened the per-agent query tool. The Captain's direction on #1982 is that crew reach the EventLog through the Ship's Computer and the Oracle. Corrected in section 6 and in #2315.
2. **Admission and read positions.** AD-1396 (#1976) will demote some posts to a digest and drop others. Those must be counted as left out, not marked seen, and both must use one position. In #2312.
3. **Reaction load.** Ward Room reactions were 88% of model calls on 2026-11-29 (#1972). Honest markers show agents more unread posts, which can raise that. Posts caused per post is now an acceptance measure. In #2312 and #2318.
4. **Framing.** The Sigma epic's DD-2 (#1057) says no shared content reaches an agent unframed. `PresentView` must use `ProvenanceEnvelope` and a disposition preamble on every surface. In #2318.
5. **Active time.** Ages are shown in wall-clock time. Staleness and contact thresholds are measured in active time, so a stasis is not counted as neglect (BF-1018). In #2316 and #2319.
6. **Captain presence.** AD-1388 (#1962) already designs a Captain presence status. The presence experiment reads it and builds no second one. In #2319.
7. **Ship Trials.** The consistency test and the probe belong in the AD-1186 catalog (#1123), not beside it. In #2311.
8. **Calls.** A live voice call is a place, and this proposal does not design it. It is open question 5 on the epic.

**Also out of scope, now stated:** read positions across the two-node cluster (#1876).

**Added the same day, on the Captain's direction.** "The reality stream is for the entire ship and it is persistent." The design was ship-wide but not persistent: the EventLog and Ward Room posts are pruned after 7 days (30 if endorsed; the Captain's posts are kept), so the stream's history was a week deep. #2323 adds the rule: must-know items are never pruned, each place keeps a standing current state that outlives its sources, the stream continues across restarts and stasis, and a pruned stretch is named. The epic's goal now says "a persistent shared reality for the whole ship". Federation between ships and starbases (AD-1399, #1980) is later work: each ship's stream stays its own, and what comes from another ship or a station is told, never seen.

**North Star, added on the Captain's direction: continuous perception, optimized.**
The Captain, 2026-12-29: "The idea of continuous perception is a North Star. It feels like agents will need to eventually achieve that." "We want to optimize perception."

**Continuous means no unnoticed gaps.** An agent may think only every few minutes and still have a continuous present, provided it always knows what it missed and how old everything is. The first-version issues are that step.

**Optimized does not mean seeing the most.** Each crew member notices what matters to its work, soon enough to act on it, at the lowest cost, and knows what it did not look at. Four measures:

| Measure | What it counts | Starts from |
|---|---|---|
| **Misses** | Something mattered and the agent never took it in | The counter in #2311 |
| **Time to notice** | From an event to the agent knowing about it | Ages in #2316 |
| **Waste** | What was put in front of the agent and never used | The attention budget, AD-1392 (#1972) |
| **Known gaps** | Of what the agent did not see, how much it knows it did not see | Read positions in #2312 |

Consistency between the Captain and crew is the outcome. These four measure perception itself, so a change in consistency can be explained. Report all four together: improving misses and time to notice alone pushes toward showing everything.

**Toward closer continuity, later:** a cheap always-on layer that watches without a model call and decides when to wake the agent; shorter gaps in live conversation and calls first; cheaper thinking.

**The cognitive ledger, added on the Captain's direction.** What an agent perceived and what it thought belong in one ordered record. #2325 adds a perception receipt to each think, written to the Cognitive Journal (AD-431): which sources were read, up to what position, what was left out, and the head hashes at that moment. References only, no content. The set of the journal, its receipts and the planned chain-head log (`docs/development/ship-ledger.md`) is the cognitive ledger; it is not a new store. The four perception measures and the count in #2311 are computed from receipts. Open points: erasure (AD-754), retention beyond the journal's 14 days, and a transparency log for federation.

**From process historians, added on the Captain's direction.** Systems that record sensor data have solved several of these problems. Two patterns are adopted. **Quality flags** (#2316): every item carries a quality set by code (good, stale, uncertain, failed, substituted) as well as an age, and both of its times. **Tiered retention** (#2323): raw items age out as today, closed periods are kept as event frames, and standing state and must-know items are kept without limit; late arrivals are backfilled at the time they happened, and a period with no data is shown as a gap. Not adopted yet: reporting by exception, because deciding that a new post is not a meaningful change is much harder for language than for a number.

**Two rules, added on the Captain's direction.**

- **Nothing on the ship changes without leaving a trace.** The physical world records itself as a side effect of anything happening. Software records only what someone chose to record, and the default is to overwrite. #2327 makes the existing deterministic-ship invariant structural: every table is declared as history, current state or working record, and the build fails on an undeclared update or delete.
- **Never decay the record. Decay only confidence and recall, and only where a fact cannot be checked.** Decay in nature shows age, filters, and marks what may no longer be true. A digital ship can do each exactly, with a timestamp, ranking at read time and a supersession check. The Captain had already decided this for memory (AD-1340, #1568). #2323 extends it to the EventLog, the Ward Room and the Cognitive Journal, which still delete after 7 or 14 days: raw items are archived, not deleted, and the live window becomes a recall window. This corrects the earlier framing in this section, which treated tiered retention as a natural pattern; it is a cost and privacy decision.

**Corrected by the Captain: storage is a constraint.** "We need to optimize for storage space. This is one reason the limits are there." The paragraph above recommended archiving raw items without limit. That is withdrawn. AD-1256 (#1302) measured 59 databases, 36 with no delete path, and one file at about 986 MB. The rule is now: **never lose the trace; keep content within a declared storage budget.** Raw posts and events stay bounded by their declared retention. What remains when they age out is small: the event frame, the standing state and a prune marker. #2327 was also corrected to extend the existing store registry (AD-1256) instead of adding a second manifest.
