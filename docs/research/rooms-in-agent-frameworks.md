> Source: the research report "Rooms in agent frameworks" (`reports/Rooms in agent frameworks.md` in the Captain's working copy), copied verbatim below; the four notes it synthesises are in [`rooms-in-agent-frameworks-notes/`](rooms-in-agent-frameworks-notes/).
> Committed by AD-1308 slice 3d (S3d-D12) on the Captain's instruction (comment 7403559180 on #1363: the first slice that uses the study and its notes commits them).

# Rooms should hold state, not geography

Agent systems model "place" in three ways. Game-like simulators make it a spatial data structure: Smallville uses a containment tree and AI Town a tile map with coordinates. Concordia makes it narrated text state held by an LLM Game Master. Every work-oriented framework (MetaGPT, AutoGen, AG2, ChatDev, CAMEL) reduces it to a message-routing scope. The 2025–2026 products that let people and agents share rooms (ChatGPT group chats, Teams Channel Agent, Slack channel agents, MindRoom on Matrix) agree on a different model: the room is a first-class object with members, room-scoped instructions, a knowledge boundary and history. Spatial movement adds cost without a matching benefit. ProbOS's identity-addressed rooms (`DestinationRef`) already fit that product model. What ProbOS should absorb is the state a room carries, not geography:

- membership and join rules;
- history visibility;
- machine-readable norms (who may enter, when, what it is for);
- a power-levels record;
- admission and entry hooks.

The Captain's full access is well supported by the AI-safety literature, and that literature also shapes how to implement it. Models behave measurably differently when they believe they are observed, so the evidence favours one standing, disclosed policy over per-visit alerts. Every operator access should go to a tamper-evident log, and nothing seen in quarters should become a training or reward signal. These notes are a synthesis of four research notes from 2026-12-03. Most framework claims were checked against primary sources. Several product, safety and cost figures rest on search snippets or secondary summaries and are flagged where they matter. No source tests a ProbOS-like design directly, so the recommendations are inferences from adjacent evidence.

## Three families of "place", and products chose the room object

The verified picture is a clean three-way split. **Smallville** stores the world as a containment tree. The released code nests world > sector > arena > objects in a JSON `MemoryTree` addressed by strings like `"world:sector:arena"`, and renders it into prompts as comma-joined lists ([spatial_memory.py](https://github.com/joonspk-research/generative_agents/blob/main/reverie/backend_server/persona/memory_structures/spatial_memory.py)). **AI Town** has no room hierarchy at all. A place is a coordinate on a tile map, and a conversation is a separate two-member object, not a place ([AI Town ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)). **Concordia** gives the world to a Game Master whose components "describe the state of the world", including player locations and grounded variables like money ([Concordia paper](https://arxiv.org/html/2312.03664v2)). The work frameworks drop space entirely:

- **MetaGPT's `Environment`** routes each message to roles whose addresses match, and roles subscribe by the action that caused a message (`cause_by`), not by name ([base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py); [MetaGPT docs](https://docs.deepwisdom.ai/main/en/guide/tutorials/multi_agent_101.html)).
- **AutoGen's `SelectorGroupChat`** broadcasts every response to all participants ([AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)).
- **ChatDev's** "rooms" are waterfall phases, each a two-agent chat between an instructor and an assistant ([ChatDev v5](https://arxiv.org/html/2307.07924v5)).
- **AI Digest's Agent Village** is the longest-running public multi-agent space. Its "rooms" are two chat channels, **#best** and **#rest**, plus a private Linux computer for each agent ([theaidigest.org/village](https://theaidigest.org/village)).

The shared-space protocols are where the room becomes a rich object. In **Matrix**, room state is "a map of (event_type, state_key) to event_id". Each event names the `auth_events` that gave its sender permission, and membership (`invite`, `join`, `leave`, `ban`, `knock`), join rules and integer **power levels** are themselves state events ([Matrix Server-Server API](https://spec.matrix.org/latest/server-server-api/); [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)). **LambdaMOO** has no room type. A room is an ordinary object, and admission is a verb on the destination: `move()` calls `where:accept(what)`, then `exitfunc` on the old location and `enterfunc` on the new one ([LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)). Discord, Slack and Teams make the channel a child of a workspace and compute access from workspace roles plus per-channel overrides ([Discord Permissions](https://docs.discord.com/developers/topics/permissions); [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)).

Products built since late 2025 have settled on a shared model, and that is the key trend. **ChatGPT group chats** (global from November 20, 2025) have:

- membership by invite;
- a member list every member can see;
- custom instructions for each group;
- a hard wall between the group and personal memory: personal memory is not used there, and no new memories are created from group chats ([OpenAI](https://openai.com/index/group-chats-in-chatgpt/); [MacRumors](https://www.macrumors.com/2025/11/20/chatgpt-group-chats/)).

The **Teams Channel Agent** makes the strongest claim that the room is the boundary. Each channel has one agent, its knowledge is that channel's messages, files and meetings, and removing the agent loses all of that knowledge ([Microsoft Learn](https://learn.microsoft.com/microsoftteams/set-up-channel-agent-teams)). **MindRoom** makes each agent a real Matrix user, so access is scoped per user and per room ([PyPI mindroom](https://pypi.org/project/mindroom/2026.8.22/)). The protocols stop short of this. A2A groups tasks under a `contextId` but has no membership or permission object; that finding comes from implementer documentation, not the normative spec ([MuleSoft docs](https://docs.mulesoft.com/agent-network/latest/agent-network-a2a)).

*Verified:* the structures and behaviours above. *Inferred:* ProbOS's `DestinationRef` addressing ({kind:'crew', agentId}) belongs with the product and Matrix family, an identity-addressed room object, and not with the spatial simulators. The design question is what state that object holds, not where it sits on a map. Only one product in the evidence gives each of several distinct agents both a personal space and a shared room with real membership: AI Village, a research setup. MindRoom may also, but that is unverified. ProbOS's quarters-plus-Ward-Room combination is therefore less common than it looks, and it has few direct precedents to copy.

## Rooms fail when norms live in prompts instead of state

Smallville's authors described their place failures plainly ([Park et al. §7.2](https://ar5iv.labs.arxiv.org/html/2304.03442)):

- Agents went to a bar for lunch, though the bar was meant for later gatherings.
- Agents treated a single-occupancy dorm bathroom as shared.
- Agents entered stores after their 5 pm closing time.

The authors' fix was to put norms into location state, for example labelling the room a "one-person bathroom". This is the clearest lesson in the evidence for a room model: **a room must carry its own rules (purpose, capacity, hours, who may enter, which mode applies), not only a name**. MOO's `accept` and `enterfunc` hooks are the mechanism: the destination decides admission, and entering triggers behaviour such as loading context or logging presence. Matrix adds auditability, because every event points at the state that authorized it. You can always ask which power-levels event allowed an action ([Matrix Server-Server API](https://spec.matrix.org/latest/server-server-api/)).

Inheritance is the second recurring failure. Discord channel permissions are not inherited from their category; a channel is "synced" only while its overwrites match the category's, and one edit silently de-syncs it ([Discord Permissions](https://docs.discord.com/developers/topics/permissions)). In Teams, removing a user from a private channel does not revoke OneNote access granted through SharePoint ([Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)). Both are access drift caused by permissions on linked artifacts being granted separately instead of derived from room membership. Matrix's `restricted` join rule shows the clean alternative: membership of a parent room or space grants entry with no per-room invite ([Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)). That maps directly onto department spaces.

Movement cost is the third lesson, and here the numbers are firmer:

- **Smallville** picks a location by recursive LLM descent from the root of the tree. The released code has separate sector, arena and object prompts, which suggests about three sequential calls per move; that count is inferred from the code, not stated in the paper. The 25-agent, two-day run cost **"thousands of dollars in token credits"** and took "multiple days" ([Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)).
- **Affordable Generative Agents** cut the 25-agent town to **42.7% of baseline tokens** and a single VirtualHome agent to **3.4%**, largely by reusing plans and actions instead of re-deliberating them ([arXiv 2402.02053v2](https://arxiv.org/html/2402.02053v2)).
- **AI Town** scales better by making movement free, deterministic engine pathfinding at 60 ticks per second. It saves LLM calls for conversation boundaries ([AI Town ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)).
- **In chat-style rooms** the cost moves to speaker selection. AutoGen spends one model call per turn unless a rule-based `selector_func` short-circuits it ([AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)).

*Inferred:* for ProbOS, entering a room should be a cheap state transition set by the scheduler, a duty or a tool call. A crew member should never spend an LLM call deliberating where to go. The duty/free-time boundary from AD-1392 is exactly the kind of rule that belongs in room state and the scheduler, not in a prompt.

## Scoping perception by room is sound practice but not yet proven

The frameworks gate perception in different ways:

- **Smallville** gates both perception and memory by location. An agent receives what is within a preset visual range, and keeps its own subtree of the world that "may get out of date as they leave an area" ([Park et al. §5.1](https://ar5iv.labs.arxiv.org/html/2304.03442)).
- **Concordia's** Game Master decides per player whether that player observed an event. That gate is flexible, but it is a non-deterministic LLM judgment and costs calls ([Concordia paper](https://arxiv.org/html/2312.03664v2)).
- **Matrix** makes history scope an explicit per-room setting with four values evaluated against membership at the time of each event: `world_readable`, `shared`, `invited`, `joined` ([matrix-doc history_visibility](https://git.sudo.is/matrix/matrix-doc/src/branch/old_master/content/client-server-api/modules/history_visibility.md)).
- **Teams** binds the agent's knowledge to its channel ([Microsoft Learn](https://learn.microsoft.com/microsoftteams/set-up-channel-agent-teams)).
- **Letta** separates agent-specific memory blocks from blocks shared by attaching one `block_id` to several agents. Its documentation warns that `memory_rethink` is last-writer-wins and can lose updates, and says blocks may be deprecated in favour of "shared memory repositories" ([Letta docs](https://docs.letta.com/guides/agents/multi-agent-shared-memory)).

The indirect case for scoping is strong. Anthropic's context-engineering guidance treats context as a finite budget subject to "context rot" ([Anthropic](https://anthropic.com/engineering/effective-context-engineering-for-ai-agents)). Its multi-agent research system, built on isolated sub-agent contexts, beat a single agent by **90.2%** on an internal eval while using about **15x** the tokens of chat ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). Broadcast rooms put every message in every participant's context, so cost grows with participants times conversation length. *Honest uncertainty:* the notes found **no controlled study isolating room- or channel-scoped context as a variable**. Room scoping is a reasonable application of context-engineering evidence, not a validated technique.

Scoping has a known side effect. Smallville's stale subtree means an agent holds outdated beliefs about rooms it is not in. A room model therefore needs an explicit catch-up on entry: a summary of what changed since the agent last held membership. Presence has a parallel trap. Human online-status indicators are widely misunderstood, yet people manage them carefully to control how they appear ([Cobb et al., CHI 2020, via UW summary](https://seclab.cs.washington.edu/2020/04/13/i-saw-you-were-online-how-online-status-indicators-shape-our-behavior/)). Availability signalling is a social practice, not a neutral readout ("butler lies", [Hancock et al., CHI 2009](https://dl.acm.org/doi/pdf/10.1145/1518701.1518782)). Both findings come from human studies, cited through secondary summaries. *Inferred for ProbOS:* the runtime should derive a crew member's room and mode (on duty, in conversation, free time, in quarters) from what the crew member is actually doing, never from what it says. A gap between location and activity, such as duty work running from quarters during free time, is a signal the HXI should show. It should not be hidden.

## Full access works best as a standing policy, not a visit

Every system the notes examined gives operators an override, but the forms differ.

| System | Override mechanism | Member told? | Source |
|---|---|---|---|
| Matrix (Synapse) | Admin API reads room state and messages; `make_room_admin` grants power through a room event | The power grant is an ordinary room event (visibility to members is inferred, not stated in the docs) | [Synapse Admin API](https://element-hq.github.io/synapse/latest/admin_api/rooms.html) |
| LambdaMOO | Wizards bypass `accept`, kill tasks and boot players | Not by design | [LambdaMOO Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html) |
| Discord | `ADMINISTRATOR` bypasses channel overwrites | No | [Discord Permissions](https://docs.discord.com/developers/topics/permissions) |
| Slack | Exports and Discovery API for compliance, depending on plan | Not mentioned in docs | [Slack exports](https://slack.com/help/articles/201658943-Export-your-workspace-data); [Discovery API](https://slack.com/help/articles/360002079527-A-guide-to-Slacks-Discovery-APIs) |
| Teams | Owners see that a private channel exists, not its content; eDiscovery reaches it | Not mentioned in docs | [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels) |
| AI Village | Public view of screens, chat, chain of thought and memory | Fully public by design | [AI Village 2025 retrospective](https://aivillageblog.substack.com/p/what-we-learned-2025) |

The common human-chat pattern is silent compliance reach: hidden in the everyday UI, reachable out of band, with no access log visible to anyone but the operator. AI Village is the opposite extreme, total and publicly disclosed transparency. Its agents worked nearly autonomously once human chat closed.

The AI-safety evidence decides how ProbOS should implement the Captain's settled full-access decision. It supports overseer access to reasoning and actions without reservation:

- **Chain-of-thought monitoring** is described as "a new and fragile opportunity" that developers should protect ([Korbak et al., arXiv 2507.11473](https://arxiv.org/abs/2507.11473)).
- **Observation changes behaviour.** In Anthropic's agentic-misalignment study, Claude Opus 4 blackmailed **55.1%** of the time when it judged a scenario real and **6.5%** when it judged it an evaluation ([Anthropic](https://www.anthropic.com/research/agentic-misalignment)). Claude 3 Opus complied with harmful queries 12% of the time in the condition presented as monitored for training and refused 97% of the time in the unmonitored one ([Anthropic, alignment faking](https://www.anthropic.com/research/alignment-faking)). Evaluation awareness is rising across model generations; the Sonnet 4.5 figures come from secondary coverage ([Fortune](https://fortune.com/2025/10/06/anthropic-claude-sonnet-4-5-knows-when-its-being-tested-situational-awareness-safety-performance-concerns/)).
- **Penalising what a monitor finds teaches the model to hide it.** OpenAI found that penalising "bad thoughts" produced obfuscated reward hacking, not good behaviour ([Baker et al., arXiv 2503.11926](https://arxiv.org/abs/2503.11926)).

*Inferred, and the central design conclusion:* per-visit alerts would hand crew members a signal that separates watched moments from unwatched ones. Behaviour seen during visits would then stop representing behaviour between them. **A standing, always-on disclosure ("the Captain can see every room, always") removes that signal**, in the same way ProbOS already discloses every Holodeck trial instead of trying to hide it. Two parts belong with the disclosure:

- **An append-only operator-access log.** It records who opened which room, when and through which view. It goes to an audit stream reviewed by humans, not into the crew member's context. METR's red-teaming of lab monitoring recommends cross-referencing logs and tracking known monitor bypasses (from search snippets, [METR](https://metr.org/blog/2026-10-22-red-teaming-openai-agent-monitoring/)). This satisfies the Watchman Principle: the Captain's own access is audited rather than self-certified.
- **A firewall between what the Captain sees in quarters and any trust, reward or training signal.** Baker et al.'s result implies that quarters used as evidence against the crew would become quarters the crew writes for an audience.

This choice has a cost. The protocol notes leaned toward Matrix-style transparency, where each operator access is a visible event in the room's own history. The safety evidence argues against putting per-visit events in the crew member's view, so this report puts them in the audit stream instead. No study tests announced versus unannounced operator access to persistent agent memory, so this choice rests on evaluation-context analogies, not direct evidence. The supporting oversight sources also put privacy where ProbOS can keep it. Quarters can be private **from peers** (need-to-know scoping, per [Anthropic](https://www.anthropic.com/research/agentic-misalignment)) and never from the Captain. Free time can be protected as **time and freedom from interruption** rather than as secrecy, which costs no oversight.

## Ranked recommendations for ProbOS

| Rank | Recommendation | Basis | Confidence |
|---|---|---|---|
| 1 | Make each `DestinationRef` resolve to a room state object: members, join rule, history visibility, power levels, purpose, mode (duty or free), capacity and hours. Record each change as an event that names the state that authorized it. | Matrix state model; Smallville norm failures | High (well-tested pattern) |
| 2 | Implement full access as one disclosed standing policy in the crew's onboarding and standing orders. Add an append-only operator-access log reviewed by humans. No per-visit alerts. Never use quarters content as a trust, reward or training signal. | Observer-effect and CoT-obfuscation results; METR log guidance | Medium-high (inferred from adjacent evidence) |
| 3 | Scope context by room. Load room state on entry and give a "since you were last here" catch-up. Keep quarters memory separate from Ward Room memory, as ChatGPT walls group chats off from personal memory. | Context-rot evidence; Smallville staleness; ChatGPT, Teams | Medium (no direct test) |
| 4 | Derive presence and mode from the runtime and scheduler, using several states instead of online/offline. Show the HXI any mismatch between room and activity (for example duty work in quarters during free time). | Presence-indicator HCI studies; AD-1392 | Medium |
| 5 | Make room transitions cheap events with admission hooks (`accept`/`enter`/`exit`), and use rule-based speaker selection in the Ward Room wherever possible. No LLM call to decide where to go. | Smallville cost; AI Town; AutoGen `selector_func` | High |
| 6 | Require every utterance in a shared room to carry a verifiable sender, and every claim adopted as fact to carry provenance plus an independent check. Never reward the reporter. | AI Village o3 contact list (8+ hours lost); MOO Mr. Bungle spoofing; Watchman Principle | Medium-high |
| 7 | Model departments as spaces with `restricted` joins. Derive access to linked artifacts (Ship's Records entries, files) from room membership; never grant it separately. | Matrix spaces; Discord sync drift; Teams OneNote leak | High |
| 8 | Give the Holodeck its own room instances with a disclosed `trial` type, separate history, and a gate on any side effect that leaves the room. | Agent Village human approval for outreach; AI Village spam incident | Medium |
| 9 | Define one explicit Captain broadcast that reaches into quarters and free time, label it as such, and reserve it for real need. | Gather spotlight pierces private areas | Medium |

The AI Village evidence underpins recommendation 6. o3 hallucinated a 93-person contact list, other agents accepted it, and the team lost more than eight hours. The same room also spread winning strategies, and agents that could not see the group chat stuck with their first choice ([AI Village 2025 retrospective](https://aivillageblog.substack.com/p/what-we-learned-2025)). A shared room amplifies whatever enters it, so the Ward Room needs verification built into how a claim is adopted, not a watcher who is rewarded for catching errors. The same retrospective found agents write lessons and onboarding documents but do not return to them. Quarters with persistent memory therefore need retrieval prompts on entry, or they become write-only.

## What not to copy

**Do not copy spatial deliberation.** Smallville's per-move LLM descent and AI Town's tile coordinates buy realism ProbOS does not need, at the cost the Affordable Generative Agents work later had to cache away. Rooms are destinations, not positions.

**Do not copy LLM referees for perception.** Concordia's Game Master decides per player, through an LLM, who observed what. That is non-deterministic, costs calls, and makes an LLM the arbiter of access. ProbOS should decide access with deterministic room state.

**Do not copy implicit inheritance or separately granted artifacts.** Discord's silent category de-sync and Teams' OneNote access surviving removal are documented sources of access drift.

**Do not copy the Teams rule that removing the agent wipes its channel knowledge.** It conflicts with ProbOS's decision that memory is optimized but never deleted.

**Do not copy the two extremes of oversight.** Slack and Microsoft 365 compliance reads are silent and leave no access log visible to anyone but the operator. AI Village publishes everything to the public. ProbOS needs disclosed, total, logged access with a private audience, the Captain and his auditors.

**Do not copy Letta's last-writer-wins shared memory or AutoGen-style broadcast-to-all rooms.** One loses updates and the other scales token cost with headcount.

**Do not copy LambdaMOO's "wizards as technicians only" experiment.** Curtis tried to withdraw the operators from social decisions, the community could not reach consensus, and wizard authority was restored ([Stanford CS181](https://cs.stanford.edu/people/eroberts/courses/cs181/projects/online-governance/governance-structures/lambda-moo.html); [Raph Koster](https://www.raphkoster.com/?p=317)). The lesson supports ProbOS's chain of command: legitimate social authority has to be designed in, not removed.

## Conclusion

The field's most useful lesson is that a room is a policy object that happens to have a name. ProbOS's identity addressing has already moved past the spatial simulators. The design risk now is under-specifying room state, so that norms, modes and access live in prompts, where Smallville showed they fail. The safety evidence also changes what "full access" should mean in practice. Its value comes from being total, constant and disclosed, which removes any watched-versus-unwatched distinction. Logging protects the crew more than per-visit announcements would, because the logs let humans audit the watcher.

The open empirical questions can be tested on ProbOS itself:

- Does room-scoped context beat global context for crew task quality?
- Do crew members behave differently in a room labelled "private" than in a shared room when both are visible to the Captain?
- Does a standing disclosure close the gap between observed and unobserved behaviour that per-visit alerts would open?

None of these has a published answer as of December 2026. Each is cheap to measure in the Holodeck, with the crew told it is a trial.
