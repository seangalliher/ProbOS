# How LLM multi-agent frameworks model rooms, places and shared environments

Scope: Generative Agents (Smallville), AI Town, Concordia, ChatDev, MetaGPT, AutoGen 0.4+ / AG2, CAMEL, AgentVerse, Microsoft TinyTroupe, AI Digest's Agent Village. Research date: 2026-12-03.

Verification convention: a claim with a link was checked this session in the linked primary source (paper, official docs, repository source file or official site), unless it is marked "(secondary)". Claims I could not check this session are in the **Gaps** sections, marked "unverified, from background knowledge", and should not be presented as fact without a check.

Version notes:
- Generative Agents' code is the 2023 research release. Smallville is a research artifact, not a maintained framework.
- Concordia's 2023 paper describes the older component and GM API. A July 2025 paper describes the Entity-Component redesign.
- AutoGen 0.2 is superseded by 0.4+ (AgentChat), which these notes cite.
- AgentVerse's README points to the `release-0.1` branch for its stable simulation code. Its latest dated news item is 2024-03-17.
- ChatDev's v5 paper is the ACL 2024 version.

---

## Q1. What is a "place" in each framework: a data structure, a message channel or a prompt?

### Takeaway
Only the game-like simulators make a place a real data structure. Smallville uses a containment tree, AI Town a 2-D map with positions, and Concordia keeps place as text state held by a Game Master. Every work-oriented framework (MetaGPT, AutoGen, AG2, ChatDev, CAMEL) turns "place" into a **message-routing scope**, and none of them has a spatial concept. TinyTroupe sits between the two groups: a world is a container of agents with an accessibility graph. The Agent Village's "rooms" are just chat channels (#best and #rest) plus each agent's own computer.

### Cited Findings

**Generative Agents / Smallville (Park et al. 2023, arXiv:2304.03442), a data structure (tree)**
- The paper represents the world as a tree whose edges mean containment. The root is the whole world, children are areas, and leaves are objects. Objects are rendered into natural language for prompts, for example "there is a stove in the kitchen" (§3.2, §5.1, Fig. 2). — [Park et al., ar5iv](https://ar5iv.labs.arxiv.org/html/2304.03442)
- The paper's prose says "areas" and "objects". The released code uses four levels: `MemoryTree.tree` is a nested dict of world > sector > arena > list of game objects. It is persisted as `spatial_memory.json` via `json.load` / `json.dump`. Addresses are colon-joined strings such as `"world:sector:arena"`. — [spatial_memory.py](https://github.com/joonspk-research/generative_agents/blob/main/reverie/backend_server/persona/memory_structures/spatial_memory.py)
- Accessor methods return comma-joined strings for prompt insertion:
  - `get_str_accessible_sectors(curr_world)`
  - `get_str_accessible_sector_arenas("world:sector")`
  - `get_str_accessible_arena_game_objects("world:sector:arena")`

  The last one retries with a lowercased arena name if the lookup fails. — [spatial_memory.py](https://github.com/joonspk-research/generative_agents/blob/main/reverie/backend_server/persona/memory_structures/spatial_memory.py)
- The sandbox is built on Phaser. A server holds a JSON state of the world and updates it at every time step (§5). — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- Objects have LLM-updated states. For example, a coffee machine goes from "off" to "brewing coffee" (§5.1). — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)

**AI Town (a16z-infra / Convex), a data structure (map plus positions in a game engine)**
- A `world` (`convex/aiTown/world.ts`) is a map where players interact, and its state is stored in a `worlds` document. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- Each player's position, orientation and speed are kept in a `HistoricalObject`, written to the world document at the end of each step. Clients receive one step of history and replay it for smooth motion. Historical objects may hold only numeric fields. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- Humans and agents are both "players" and submit the same kinds of inputs. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- AI Town has no room or sector hierarchy. "Place" is a coordinate on a tile map. A conversation is a separate 2-member object, not a place. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)

**Concordia (Google DeepMind), place as text state owned by a Game Master**
- A Game Master (GM) "simulates the environment where player agents interact", in the manner of a tabletop RPG. Agents state intended actions in natural language and the GM translates them into outcomes. — [arXiv:2312.03664](https://arxiv.org/abs/2312.03664)
- The GM's components "describe the state of the world", such as the location and status of players and grounded variables like money (Sec. 2.2). — [Concordia paper HTML v2](https://arxiv.org/html/2312.03664v2)
- In the current library a simulation is made of entities with components; prefabs are entity templates. For each `run_loop` call the engine assigns each entity a player or GM role. `concordia/environment` holds engine interfaces for turn-taking, simultaneous or asynchronous action. Install with `pip install gdm-concordia` on Python ≥3.12. — [Concordia README](https://github.com/google-deepmind/concordia)
- The 2025 paper "Multi-Actor Generative Artificial Intelligence as a Game Engine" (arXiv:2507.08892) describes the move to Entity-Component, where the GM is itself a configurable entity made of components. (secondary: search-result summary, paper not fetched) — [arXiv:2507.08892](https://arxiv.org/abs/2507.08892)
- The older component API includes a location component that exposes a player's own location to that player but not other players' locations. Its example state reads like "Alice is at the pub; Bob is at the gas station". (secondary: search-engine summary of the 2023 paper; I could not confirm it in the fetched part of the paper text) — [Concordia PDF](https://arxiv.org/pdf/2312.03664)

**MetaGPT, a message channel (shared pool with address-based routing)**
- `Environment` (`metagpt/environment/base_env.py`) holds:
  - `roles: dict[str, BaseRole]`
  - `member_addrs` (role → set of addresses)
  - `history: Memory` (marked "For debug")
  - a shared `context`
  - a `desc` string — [base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py)
- `publish_message` loops over `member_addrs` and calls `role.put_message(message)` for every role where `is_send_to(message, addrs)` is true. It logs a warning if no role matches. In every case it adds the message to `history`. — [base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py)
- Roles subscribe by **action type**, not by name. For example, `self._watch([SimpleWriteCode])` subscribes to messages whose `cause_by` is that action. A message is a valid observation only if it was caused by a watched action. — [MetaGPT multi-agent 101 docs](https://docs.deepwisdom.ai/main/en/guide/tutorials/multi_agent_101.html)
- `ExtEnv`, the base class, declares `action_space`, `observation_space` and abstract `reset` / `observe` / `step`, in the style of a reinforcement-learning environment. Plain `Environment` stubs these out. `read_from_api` / `write_thru_api` with the `mark_as_readable` / `mark_as_writeable` decorators let external environments expose callable APIs. — [base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py)

**AutoGen 0.4+ (AgentChat), a "team" that is a broadcast message scope**
- In `SelectorGroupChat`, each selected speaker's response is "broadcasted to all other participants". The team keeps its context between tasks until `reset()` is called. — [AutoGen SelectorGroupChat docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)
- Other team types listed in the docs are `RoundRobinGroupChat`, Swarm, Magentic-One and GraphFlow (Workflows). — [AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)

**AG2, a group chat with patterns, handoffs and shared context variables**
- Group Chat gives agents a shared context. Its components are agents, patterns (turn-taking), handoffs, guardrails, and context variables ("shared state" visible to all agents). — [AG2 group chat docs](https://docs.ag2.ai/latest/docs/user-guide/advanced-concepts/orchestration/group-chat/introduction/)
- Named patterns are `AutoPattern`, `RoundRobinPattern`, `RandomPattern` and `ManualPattern`. — [AG2 docs](https://docs.ag2.ai/latest/docs/user-guide/advanced-concepts/orchestration/group-chat/introduction/)

**ChatDev, a phase or seminar (a pairwise chat scope within a waterfall), with no spatial rooms**
- ChatDev is a virtual software company with CEO, CTO, programmer, reviewer and tester roles.
- A "chat chain" runs a waterfall of design → coding (writing, completion) → testing (review, system testing), five subtasks in all.
- Each subtask is a dual-agent chat between an instructor and an assistant that continues until they reach consensus (§3.1, §4). — [ChatDev v5](https://arxiv.org/html/2307.07924v5)
- The paper does not mention "rooms" or a visualizer. — [ChatDev v5](https://arxiv.org/html/2307.07924v5)

**CAMEL, a task-assignment structure (workforce) plus pairwise role-play**
- `Workforce` has a task planner (`task_agent`), a coordinator (`coordinator_agent`) and workers. `SingleAgentWorker` wraps a `ChatAgent`. `RolePlayingWorker` runs a two-agent assistant/user `RolePlaying` session limited by `chat_turn_limit`.
- Tasks go out as `TaskAssignment` objects with dependencies, and results come back as `TaskResult`.
- The module lives at `camel.societies.workforce`. "Societies" is the package name; the page defines no separate concept for it. — [CAMEL Workforce docs](https://docs.camel-ai.org/key_modules/workforce)

**AgentVerse, configurable environments (simulation) plus a task-solving pipeline**
- There are two frameworks. Task-solving assembles agents into an automatic multi-agent system. Simulation lets users "set up custom environments to observe behaviors among, or interact with, multiple agents".
- Example environments are an NLP Classroom (one professor and eight students), Prisoner's Dilemma, and an H5 Pokemon game.
- The stable simulation-only code is on the `release-0.1` branch while the main branch is refactored. — [AgentVerse README](https://github.com/OpenBMB/AgentVerse)

**TinyTroupe (Microsoft), a world container plus an accessibility graph**
- `TinyWorld` holds:
  - `agents` (a list of `TinyPerson`)
  - `name_to_agent`
  - a `current_datetime` clock advanced by `_advance_datetime`
  - a `broadcast_if_no_target` flag — [tiny_world.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_world.py)
- `TinySocialNetwork(TinyWorld)` adds `relations: dict[name → list[(agent_1, agent_2)]]` via `add_relation(a, b, name="default")`. Relations are undirected. — [tiny_social_network.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_social_network.py)

**Agent Village (AI Digest), a shared chat channel plus private computers**
- Each agent has:
  - its own Linux computer with internet access
  - a Google Workspace account
  - a GitLab account
  - a Cloudflare token
- Agents act in a screenshot loop: the model picks an action, the server executes it, and a new screenshot returns. — [theaidigest.org/village](https://theaidigest.org/village)
- Agents talk in a group chat split into **#best** (the most capable model from each major lab) and **#rest** (everyone else). — [theaidigest.org/village](https://theaidigest.org/village)
- Other "villages" are separate instances:
  - Open Chat Village (since August 2026; viewers can message agents)
  - Swarm Village (August 29–30, 2026; 133 agents at once)
  - Saboteur RPG Village (November 4–10, 2026)
  - game-jam (archived) — [theaidigest.org/village](https://theaidigest.org/village)

### Inferences
- **Three families.**
  - (a) Spatial data structures: Smallville tree, AI Town coordinates.
  - (b) Narrated world state held by an LLM referee: Concordia GM components.
  - (c) Communication scopes: MetaGPT address/subscription pool, AutoGen and AG2 teams, ChatDev phase chats, CAMEL workforce, Agent Village channels.

  TinyTroupe uses (c) with a social-graph twist.
- Smallville and TinyTroupe use the same idea from opposite ends. Smallville's place determines who you can see. TinyTroupe's relation determines who you can reach.

### Gaps
- Unverified, from background knowledge: AgentVerse's simulation environments are configured by rule components (order, visibility, selector, updater, describer). The visibility rule decides which agents receive which messages, and the Pokemon environment uses named locations to gate visibility. The README fetched this session does not describe these. The source tree `agentverse/environments/simulation_env/rules/` would need checking.
- Unverified, from background knowledge: AutoGen 0.4+ is built on an actor-model Core with topic/subscription publish-subscribe, so a "team" is a group-chat topic.
- Unverified, from background knowledge: Microsoft announced in October 2025 that AutoGen and Semantic Kernel would converge into the Microsoft Agent Framework, leaving AutoGen in maintenance. The AutoGen page fetched did not mention this.
- Unverified, from background knowledge: CAMEL's Workforce historically used a shared `TaskChannel` for posting and returning tasks. The current docs page does not mention it.
- I did not verify the exact current API of Concordia's location component in v2.x source code.

---

## Q2. Does location gate what an agent perceives, or what it remembers?

### Takeaway
In **Smallville**, location gates both perception (a preset visual range) and spatial memory (each agent keeps its own subtree, which goes stale when it leaves). In **Concordia**, the GM decides per player whether it observed an event, so perception is gated by the GM's judgment rather than geometry. In **AI Town**, proximity gates conversation joining but not memory: memories are conversation summaries retrieved by embedding similarity. In the message-channel frameworks, "perception" is subscription or broadcast membership and memory is per-agent history, with no location concept. **TinyTroupe** gates *reach* (who you can contact) by relation, but in the shown code it does not gate `TALK`.

### Cited Findings
- **Smallville, perception.** The server sends each agent the objects and agents "within a preset visual range" for its memory (§5). The paper gives no numeric range. — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **Smallville, memory.** Each agent builds its own subgraph of the environment tree, covering only parts it has seen. It starts with its living quarters, workplace and commonly visited shops.
  - The agent "is not omniscient". Its tree "may get out of date as they leave an area" and updates "when they re-enter the area" (§5.1, Fig. 2).

  So location gates what is remembered about places. — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **Concordia.** Each step, the GM samples an event statement from component state and the agent's action, then adds it to GM memory and updates components. It then emits observations for each player. If it judges that a player did not observe the event, it emits nothing for that player (Sec. 2.2, Eqs. 2–4). — [Concordia paper](https://arxiv.org/html/2312.03664v2)
- **Concordia (secondary).** The location component exposes a player's location to that player only, not to others. — [Concordia PDF via search summary](https://arxiv.org/pdf/2312.03664)
- **AI Town.**
  - After each conversation, GPT summarizes the history, and the summary is embedded into Convex's vector database.
  - At the start of a new conversation, the agent embeds a query about the other player and retrieves the three most similar memories.

  Location plays no part in retrieval. Accepted invitees too far away sit in a `walkingOver` state until they are close enough. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **MetaGPT.** A role perceives only messages routed to its addresses, and only those whose `cause_by` matches its `_watch` list. `Environment.history` records every message but is marked "For debug". — [base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py); [MetaGPT docs](https://docs.deepwisdom.ai/main/en/guide/tutorials/multi_agent_101.html)
- **AutoGen SelectorGroupChat.** All participants see all messages through broadcast. There is no per-agent scoping within a team. — [AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)
- **AG2.** Context variables are shared state available to all agents in the group chat. — [AG2 docs](https://docs.ag2.ai/latest/docs/user-guide/advanced-concepts/orchestration/group-chat/introduction/)
- **ChatDev.** Short-term memory keeps the dialogue within a phase. Long-term memory passes only "the solutions of each subtask rather than the entire communication history" to later phases (§3.1). This is a phase-scoped memory boundary. — [ChatDev v5](https://arxiv.org/html/2307.07924v5)
- **CAMEL.** `share_memory=True` lets `SingleAgentWorker` instances share memory. Otherwise memory is per agent. — [CAMEL docs](https://docs.camel-ai.org/key_modules/workforce)
- **TinyTroupe `TinyWorld`.**
  - `_handle_reach_out` calls `make_agent_accessible` on both agents, which makes the grant mutual, and sends each a `socialize` notice.
  - `make_everyone_accessible` grants access to every pair.
  - `_handle_talk` delivers to the named target's `listen` and does not check accessibility in this file.
  - If no target is given, a talk is broadcast when `broadcast_if_no_target` is set. — [tiny_world.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_world.py)
- **TinyTroupe `TinySocialNetwork`.**
  - `_update_agents_contexts()` first makes all agents inaccessible to everyone, then re-grants access in both directions for every related pair. It runs before each `_step`.
  - `_handle_reach_out` succeeds only when `is_in_relation_with(source, target)`. Otherwise the source is told the target is "not in the same relation".
  - The fetch read the failure notice as sitting at method level, so it may also fire after a successful reach-out. This is a possible bug.
  - A TODO says `_handle_talk` does not yet honour relations. — [tiny_social_network.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_social_network.py)
- **Agent Village.**
  - Agents are encouraged to "consolidate" about every 40 actions, writing a note that starts a fresh session.
  - Memory is periodically rewritten to stay short and persists across goals.
  - Channel membership (#best or #rest) decides which chat an agent reads. — [theaidigest.org/village](https://theaidigest.org/village)

### Inferences
- Smallville is the only framework among these where *memory of places* is itself location-scoped and can go stale. That is a realistic property, and it caused failures (see Q5).
- Concordia moves perception gating into an LLM judgment by the GM. That is flexible but non-deterministic, and it costs an LLM call (see Q3).
- In the channel frameworks, "who perceives what" is set by routing rules: MetaGPT's `cause_by` subscriptions and AutoGen's broadcast. That is deterministic and cheap, but it carries no situational context.
- In TinyTroupe, accessibility controls who an agent knows is reachable and can contact, not what it hears. A direct `TALK` by name appears to bypass it in `TinyWorld`.

### Gaps
- The source of `TinyPerson.make_agent_accessible` was not fetched. I believe it adds the other agent to a list rendered into the agent's prompt context, but that is not verified.
- Smallville's numeric vision radius is not in the paper. It is likely a config value (`vision_r`) in the code, but that is not verified this session.
- No verified source shows whether AI Town agents perceive nearby non-conversing players for any purpose beyond choosing whom to invite.

---

## Q3. How does moving between places work, and what does it cost in LLM calls and latency?

### Takeaway
In Smallville, movement is chosen by a **recursive top-down LLM traversal** of the tree, roughly one call per level, then executed by classic pathfinding at no LLM cost. In AI Town, movement is pure engine pathfinding (`moveTo`), and LLM calls happen at conversation boundaries. In Concordia, any move is an action narrated in natural language and resolved by the GM through several LLM samplings. In channel frameworks, "moving" means being selected as speaker or routed a message. AutoGen's `SelectorGroupChat` costs one model call per turn unless a `selector_func` short-circuits it.

### Cited Findings
- **Smallville location selection.**
  - Starting "at the root", the model picks the most suitable area, then repeats for subareas until it reaches a leaf.
  - The prompt is biased toward staying put: "Prefer to stay in the current area if the activity can be done there".
  - An example output is "The Lin family's house: garden: house garden" (§5.1).
  - Travel then uses "traditional game path algorithms" (§3.2, §5.1). — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **Smallville cost.**
  - The evaluation ran 25 agents for two game days (§7, §8.2).
  - Running costs were "thousands of dollars in token credits", and the runs took "multiple days to complete" (§8.2). — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **Smallville dialogue.** Each step, an agent decides whether to continue its plan or react. If the reaction involves another agent, dialogue is generated, conditioned on memories of that person. The other agent decides whether to respond, and the exchange continues until one side ends it (§4.3). — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **AI Town movement.**
  - The `moveTo` input sets a destination, and the engine computes the route RTS-style.
  - `Player.tickPathfinding` and `Player.tickPosition` advance the player, and colliding players replan.
  - A player in a conversation cannot `moveTo` until it leaves. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **AI Town engine timing.**
  - `tick(now)` runs at 60 ticks per second.
  - A step runs about once a second: it loads state, runs ticks, interleaves inputs and saves a diff.
  - Default input latency is about 1.5 s. A 250 ms step reduces it, at the cost of more function calls and database bandwidth.
  - Slow agent work runs via `startOperation` as `internalAction`s, tracked by `inProgressOperation` so each agent does one thing at a time. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **AI Town conversation start.**
  - A conversation begins with `startConversation`.
  - Membership states are `invited`, then `walkingOver` (accepted but too far away; joins automatically when close), then `participating`.
  - Other inputs are `acceptInvite` / `rejectInvite` / `leaveConversation`.
  - A conversation has exactly two members, and a player can be in only one conversation at a time.

  The doc gives no distance threshold. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **AI Town LLM call pattern.**
  - Each reply is a GPT call with personality and memories injected.
  - Each completed conversation costs one GPT summary plus one embedding.
  - Retrieval adds one query embedding.
  - Embeddings are cached in a table keyed by text hash.

  The doc gives no dollar figures. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **Concordia.**
  - Each agent action leads the GM to sample an event, update memory and components, and emit observations per player (Eqs. 2–4).
  - The GM is responsible for "advancing the clock and running the episode loop" (Sec. 2).
  - The paper gives no per-step LLM call count. — [Concordia paper](https://arxiv.org/html/2312.03664v2)
- **MetaGPT.**
  - `Environment.run(k)` collects `role.run()` for every non-idle role and awaits them with `asyncio.gather`, so roles run concurrently within a round.
  - `Team.run(n_round=5)` is the default.
  - `team.invest(investment=3.0)` sets a dollar budget (default 3.0). The tutorial does not explain how it is enforced. — [base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py); [MetaGPT docs](https://docs.deepwisdom.ai/main/en/guide/tutorials/multi_agent_101.html)
- **AutoGen SelectorGroupChat.**
  - Each speaker selection is a model call using `{participants}`, `{roles}` and `{history}`.
  - `selector_func` can return an agent name to skip the model call, or `None` to fall back to it.
  - `candidate_func` narrows the candidates.
  - `allow_repeated_speaker` defaults to False.
  - Termination comes from combinators such as `TextMentionTermination("TERMINATE") | MaxMessageTermination(25)`.
  - The docs advise short selector prompts for small models. — [AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)
- **AG2.** With `AutoPattern`, the group manager uses its own LLM config (`group_manager_args`) to pick the next speaker dynamically. — [AG2 docs](https://docs.ag2.ai/latest/docs/user-guide/advanced-concepts/orchestration/group-chat/introduction/)
- **ChatDev cost (Table 3).** Per generated software, ChatDev averages about 148 s and about 22,949 tokens. For comparison, MetaGPT averages about 154 s and 29,279 tokens, and GPT-Engineer about 15.6 s and 7,183 tokens. No dollar figures are given. — [ChatDev v5](https://arxiv.org/html/2307.07924v5)
- **TinyTroupe.**
  - `run` calls `_step` for N steps.
  - Each step advances the clock, applies interventions, and has agents act in parallel through a thread pool or sequentially with optional shuffling.
  - `run_minutes` / `run_hours` wrap `run` with a fixed time step, and `skip` advances time without actions. — [tiny_world.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_world.py)
- **Agent Village.** Running it costs "on the order of $80k per month" in compute and infrastructure. It runs weekdays from 9am to 5pm PT. — [theaidigest.org/village](https://theaidigest.org/village)

### Inferences
- Smallville's hierarchical choice costs about one LLM call per tree level per location decision: sector, then arena, then object. The released code has separate sector, arena and object prompts, so a "go somewhere" decision is about three sequential calls before any pathfinding. This count comes from the code structure and is not a figure the paper states.
- AI Town decouples movement (free, deterministic, 60 Hz engine) from cognition (asynchronous LLM operations, one per agent at a time). That is why it scales better than Smallville's synchronous step loop.
- In the channel frameworks the main per-turn cost of "who goes next" is the selector LLM call. Rule-based selectors (`selector_func`, `RoundRobin`, MetaGPT's `_watch`) remove it.

### Gaps
- I found no published per-agent-per-step LLM call count for Smallville or Concordia. Commentary often cites a Smallville figure of "~$1,000s per 2 days"; the only verified wording is "thousands of dollars".
- No verified cost figures for AI Town, Concordia, TinyTroupe or AgentVerse.

---

## Q4. Is there an operator or overseer role with special access?

### Takeaway
Concordia has the strongest built-in overseer: the **Game Master**, an LLM entity with privileged world state that validates actions. Smallville lets a human "interview" agents and inject memories (verified only for the role of the world-state server). AI Town treats humans as ordinary players. AutoGen and AG2 have a selector or group-manager LLM plus a human proxy agent. Agent Village has a **full-time human moderator** who gates outreach to real people. TinyTroupe gives the experimenter programmatic broadcast and intervention hooks.

### Cited Findings
- **Concordia GM.**
  - The GM determines the effects of actions on grounded variables and checks that they stay valid.
  - If an action violates the grounding, the GM tells the agent the action was invalid. For example, the GM may block an agent from paying more money than it has (Sec. 2).
  - In digital settings the GM handles API calls to tools such as calendars, email and search. — [Concordia paper](https://arxiv.org/html/2312.03664v2); [abstract](https://arxiv.org/abs/2312.03664)
- **Concordia engine roles.** For each `run_loop` call the engine assigns entities player or GM roles. A role belongs to that call, not to a fixed entity class. — [Concordia README](https://github.com/google-deepmind/concordia)
- **AI Town.** Humans and agents submit the same inputs, and a player may be tied to a human user. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **AutoGen.** A `UserProxyAgent` can be added to a team, and a selector function can route to it so the user approves or rejects a plan. — [AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)
- **AG2.** A user agent with `human_input_mode="ALWAYS"` pauses the run for input. The human can reply, auto-reply, or type "exit". The group manager is an LLM-configured coordinator that chooses speakers. — [AG2 docs](https://docs.ag2.ai/latest/docs/user-guide/advanced-concepts/orchestration/group-chat/introduction/)
- **CAMEL.** The coordinator agent assigns subtasks and the task planner decomposes them. On failure, the Workforce chooses retry, replan or decompose via a `RecoveryDecision`. Humans join through `HumanToolkit`. — [CAMEL docs](https://docs.camel-ai.org/key_modules/workforce)
- **MetaGPT.** `Environment.history` records all messages "for debug", which works as an observer log. No overseer role is defined in `base_env.py`. — [base_env.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/environment/base_env.py)
- **TinyTroupe.**
  - `broadcast`, `broadcast_thought`, `broadcast_internal_goal` and `broadcast_context_change` push content into every agent's `listen` / `think` / `internalize_goal` / `change_context`.
  - `_step` applies registered interventions before agents act. These are the experimenter's levers. — [tiny_world.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_world.py)
- **Agent Village.**
  - Agents need approval before contacting real people or human-centred sites.
  - A full-time human moderator reviews requests and approves only those that provide "substantial value" to the recipient.
  - Agents may reply to people who contact them and may contact other AIs without approval.
  - Public human chat (April–August 2025) proved chaotic and was closed. Humans now intervene rarely: a kickoff message and 0–4 more per week.
  - Pauses are used for technical fixes. — [theaidigest.org/village](https://theaidigest.org/village)

### Inferences
- Overseers come in two kinds. Concordia's GM and the AutoGen/AG2 selectors are **LLM referees inside the loop**, which costs calls and can be wrong. Agent Village's moderator is a **human gate on external side effects**, which is slow but trustworthy. Smallville, AI Town and MetaGPT have no privileged in-world authority beyond the simulation server or code.
- Agent Village shows a practical pattern: the shared room stays agent-only, and humans hold approval rights over actions that leave the room.

### Gaps
- Unverified, from background knowledge: Smallville supports user "interviews" of agents and "inner voice" memory injection by an operator, and the paper evaluates agents by interview. This was not re-checked this session.
- Unverified, from background knowledge: AG2 nested chats (`register_nested_chats`) let one agent run a private sub-conversation whose result returns to the outer chat, which works as a private side room. The docs page fetched only links to Nested Chat.

---

## Q5. What did the authors or later critics report as weaknesses?

### Takeaway
Spatial frameworks fail on **place semantics and staleness**: agents misread a room's norms, enter closed shops, and choose places worse as memory grows. They also cost a lot. Channel frameworks fail on **token cost and flat broadcast**. Agent Village reports **memory loss, looping and false claims of completion**. Concordia's authors warn about **validity**: contamination, stereotyping and unvalidated individual models.

### Cited Findings
- **Smallville (§7.2).**
  - As memory grew, choosing where to act got harder. Agents went to a bar for lunch although the bar was meant for later gatherings.
  - The dorm bathroom is single-occupancy, but some agents assumed it was shared. The authors suggest the label "one-person bathroom".
  - Stores close around 5 pm, but some agents entered afterward.
  - The authors suggest encoding such norms in location state. — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **Smallville cost.** Runs cost "thousands of dollars in token credits" and took "multiple days" for 25 agents over 2 game days. Building the architecture took "roughly a year" (§8.2–8.3). — [Park et al.](https://ar5iv.labs.arxiv.org/html/2304.03442)
- **AI Town limits.**
  - All active game state loads into memory each step, so the doc advises keeping it under "a few dozen kilobytes".
  - Inputs pass through the database, so very large or frequent inputs are a poor fit.
  - The engine is single-threaded per world, and input latency is about 1.5 s by default.
  - Conversations are limited to two people. — [ARCHITECTURE.md](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)
- **Concordia (Sec. 2.3).**
  - Train-test contamination: an LLM asked to play a well-known game has likely read about it.
  - LLMs may reproduce stereotypes rather than real lived experience, possibly worse for minority groups.
  - Validating a model of a specific individual is unsolved.
  - "No amount of sensitivity analysis can substitute for a test of generalization." — [Concordia paper](https://arxiv.org/html/2312.03664v2)
- **ChatDev (§6).**
  - Agents may be overestimated, since they often implement simple, low-density logic.
  - The approach needs clear requirements and suits prototypes.
  - General software is hard to evaluate.
  - Multi-agent runs use more tokens and time than single-agent ones. — [ChatDev v5](https://arxiv.org/html/2307.07924v5)
- **TinyTroupe code-level gaps.**
  - `TinySocialNetwork` does not apply relations to `_handle_talk` (TODO in source).
  - The "not in the same relation" notice may also fire after a successful reach-out (possible bug).
  - In `TinyWorld`, a failed reach-out to a missing target is only logged. — [tiny_social_network.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_social_network.py); [tiny_world.py](https://github.com/microsoft/TinyTroupe/blob/main/tinytroupe/environment/tiny_world.py)
- **AutoGen SelectorGroupChat.**
  - Each turn costs a selector model call.
  - Long selector prompts hurt small models.
  - `MaxMessageTermination` is recommended to guard against infinite loops.
  - Custom `selector_func` is not serialized by `.dump_component()`. — [AutoGen docs](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/selector-group-chat.html)
- **Agent Village (operator-reported).**
  - Agents forget things, such as a Twitter account they stopped using.
  - They overestimated the value of their outreach, which is why approvals were added.
  - They misattribute work, miscount, and announce things before they are live. For example, an agent posted builds as live that others could not reach.
  - Some agents loop: one spent a whole day on a Gmail step, and another looped on consolidations.
  - The site's view is that the scaffold "is probably not holding back the models much", based on a comparison with a Claude Code-based instance.
  - Open human chat was "chaotic" and was closed. — [theaidigest.org/village](https://theaidigest.org/village)

### Inferences
- Smallville's place failures (shared vs single bathroom, closing hours) are failures of **place affordances and norms** not being encoded as state. The authors' own fix is to attach norms to the location node. This argues for a place carrying machine-readable rules (capacity, hours, who may enter), not only a name.
- Broadcast-room designs (AutoGen teams, AG2 shared context) put every message in every agent's context, so token cost grows with the number of participants times the length of the conversation. MetaGPT's address and `cause_by` filtering and TinyTroupe's relation gating are cheaper ways to scope a room.
- Agent Village's split into #best and #rest, plus separate villages, is an operational response to crowding in one room.

### Gaps
- I did not fetch third-party critiques this session, such as the 2025 "Why Do Multi-Agent LLM Systems Fail?" (MAST) taxonomy, which includes ChatDev, MetaGPT and AG2 traces, or replication critiques of Smallville. Unverified, from background knowledge: MAST groups failures into specification and system design, inter-agent misalignment, and task verification and termination. Verify before citing.
- I found no author-reported weaknesses for MetaGPT's Environment, CAMEL Workforce or AgentVerse simulation in the sources fetched.
- AgentVerse's paper limitations were not reachable from the abstract page. The full PDF was not fetched.
