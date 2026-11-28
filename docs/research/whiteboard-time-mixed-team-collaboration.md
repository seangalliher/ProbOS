# Whiteboard Time: Mixed-Team Ideation and Balanced Reward

*Sean Galliher, 2026-11-28. Drafted by Claude Code (Opus 5.5) from three research passes: outside products, ProbOS's existing work, and the reward and teaming literature.*
*Companion to [collective-reward-balance.md](collective-reward-balance.md), which records the reward gaps this proposal acts on.*
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28 — repo claims verified against `main` `664520fe`; design corrected (sections 2, 4, 6, 7, Decisions).

**Status: a proposal.** `scripts/ad_ceiling.py` read AD-1364 (GitHub issue titles) on 2026-11-28; the Architect confirmed AD-1365 to AD-1368 below as free. Nothing is filed and nothing here is built.

## Purpose

The Captain's direction: **a common whiteboard time where agents and people come together and ideate toward goals that agents then turn into tasks to complete**, with individual and collective rewards balanced, as they are for people. This note:

1. records what outside products do and don't do;
2. records what ProbOS already has, so the design extends it;
3. proposes the design and the ADs that build it.

## 1. What outside products do (November 2026)

| Product | Launched | Agents | From ideas to work |
|---|---|---|---|
| **Claude Whiteboards** (Anthropic, beta) | 2026-11-10 | One assistant, asked for things. Groups notes, turns a spoken plan into a timeline with owners, drafts action items, converts the board to a doc or deck | Action items stay drafts. Boards export to Lucid, Miro, Zoho |
| **Copilot Workspaces** (Microsoft, early access) | Ignite, 2026-11-17 | Agents draft, people comment, an agent picks up the comment. Autopilot has its own Entra Agent ID and a named human manager, but in Workspaces it is "coming soon" | Summaries of what is unresolved and which actions need owners. No tracked tasks |
| **FigJam** (Figma) | MCP skill 2026-04-28 | Outside coding agents read and write boards over MCP | The closest loop: plan board, human review, the agent implements, the PR links back to the board |
| **Miro** | Sidekicks, May 2026 (private beta) | One sidekick per goal; outside agents over MCP | Flows with a human in the loop; connectors push decisions to Atlassian, GitHub, Slack |
| **tldraw agent kit** | open source | Agents act through typed, validated canvas actions and show as cursors | A toolkit, not a product |
| **Notion Custom Agents** | 2026-02-24 | Autonomous on triggers, with run logs and undo | No approval step |

Sources: the research pass's citations, kept in the session record. Several details (Figma's parallel agents, Workspaces' December general availability) come from secondary outlets only.

**The three gaps no product fills:**

1. **Named agent peers.** Every product offers one assistant, or outside agents as tools. None has several agents with their own roles, characters and presence ideating beside people.
2. **Measured collaboration.** None measures or rewards how well the mixed team works: whose idea it was, which ideas survived, how people and agents built on each other.
3. **Ideas that become verified work.** None closes the loop from an idea on the board to an assigned task, completed work, a checked result, and that result shown back on the board.

ProbOS has the parts for all three. That is the differentiation.

## 2. What ProbOS already has

No whiteboard or ideation canvas exists, built or planned. The parts do:

| Part | Status | Where |
|---|---|---|
| **AD-1307 HXI spatial collaboration programme** (#1360) | planned | `docs/development/hxi-spatial-collaboration-program.md` |
| **AD-1310 shared evidence and artifact handback canvas** (#1361): claims, questions, dissent, decisions, human challenge, with provenance | planned | programme doc `:217-230` |
| **AD-1289 Typed Mission Blackboard** (#1336): claims, evidence, challenges, decisions, dissent, questions, artifact refs, owned by the CrewSession. Authors are worker attempts/profiles only; no human author, no idea/build-on link, no sealed-until-reveal read (its amendments add `disproved` evidence and an independence-until-submit read rule) | planned, no code; depends on AD-1286 (#1333, closed) | `docs/development/roadmap.md:529`; issue #1336 |
| **AD-1309 progressive intake**: a shared brief (objective, inputs, collaborators, constraints, success evidence) | planned | programme doc `:102-107` |
| **"Collaboration Canvas"** in the Glass Bridge design: a task diagram the human can rearrange, agent notes on the canvas | designed; shipped read-only (AD-389) | `docs/design/hxi-glass-bridge.md:152-158` |
| **AD-641d Crew Deliberation Protocol**: the Captain opens, the crew argues, the Captain resolves ADOPTED / REJECTED / DEFERRED | built, enabled, **dormant**: `startup/finalize.py:5484` sets `runtime.deliberation_protocol` and nothing reads it. Sessions live in an in-memory dict (`protocol.py:90`); resolve authority is a callsign string match (`protocol.py:214`); OPEN and ENDORSE deferred (`protocol.py:23-24`) | `src/probos/cognitive/deliberation/protocol.py`, `config/system.yaml:1823` (HEAD; `:1828` in the current uncommitted working copy) |
| **Meetings** (AD-913 to AD-923, AD-985): crew avatars, ranked turns, voice, open mic | built; output is an end marker only; LLM summary is the AD-923-1 forward marker (`DECISIONS.md:6167`), no action items | `ui/src/components/profile/MeetingView.tsx` |
| **CrewSession** (AD-1124 to AD-1130): states `discussing`, executing, verifying, blocked_needs_captain, done, failed. `discussing` can only move to executing, blocked or failed; one session binds to a room thread, and a different goal on that thread is refused (`crew_session_thread_task_incompatible`) | built | `src/probos/cognitive/crew_session.py:55-97`, `:3649-3672` |
| **Start work** from a room: goal, success criteria, deliverable → `CrewSessionService.open_or_resume` | built | `src/probos/routers/threads.py:266-301`; agents via `[CREW]` (`proactive.py`) |
| **Crew collaboration epic** (AD-858 to AD-862): decompose, execute, verify, synthesise with Shapley credit | built | `src/probos/cognitive/crew_*.py` |
| **Workstations** (AD-1021 to AD-1023) and CoEdit (AD-1021c: agents propose, the Captain accepts through a governed write) | built | `ui/src/components/workspace/WorkspacePanel.tsx`, `ui/src/components/workstation/CoEditPanel.tsx` |
| **Room Todos** (AD-1081), **Scrumban board** (AD-497) | built | `src/probos/cognitive/dm/todo_extractor.py`, `ui/src/components/work/WorkBoard.tsx` |
| **Elastic teams** (AD-1286 #1333 closed; AD-1287 #1334 closed; AD-1290 #1337 open): AD-1287 keeps raw Beta per *execution profile*; AD-1290 owns Team Trials (fixed crew vs replicas vs model-diverse, ablations) and slot `independence` | partly built | `src/probos/cognitive/profile_qualification_store.py:44-46`, `elastic_team.py:255` |
| **Ship Trials** (AD-1186 #1123) with human-effort accounting; cooperation-benefit epic #1139 (matched baselines) | planned | issues #1123, #1139 |
| Team-level trust or reward; any measure that includes the Captain | **none** (AD-1287 is per profile, not per team) | trust is per agent (`consensus/trust.py:372`); Shapley floor `crew_trust.py:303`; AD-571 limits emergence to crew (`emergence_metrics.py:364`) |

**Constraints the programme already sets** (`hxi-spatial-collaboration-program.md:32-37`, `:83-92`), which this design keeps:

- no second task engine, memory store, approval inbox or UI-only server state;
- layout is presentation only and never grants authority;
- human and agent provenance are always kept apart;
- agents decide what work matters (AD-1231); the HXI is not a dispatcher.
- AD-1310's blackboard projection is its **second** slice, after the artifact-handback slice and after the AD-1199 (#1136) and AD-1289 contracts; it depends on the AD-1308 (#1363) host (`hxi-spatial-collaboration-program.md:217-224`, #1361 "Bounded slices").

So **the whiteboard is a view over the AD-1289 blackboard, inside a CrewSession in `discussing`.** The CrewSession service owns the phases; AD-641d contributes its outcome vocabulary and Captain-resolves rule, not its engine. AD-641d's in-memory session store and callsign-string authority would be a second state authority beside CrewSession, which the programme forbids, so AD-1365 retires that store rather than reviving it. The whiteboard adds no store of its own.

## 3. What the research says

- **Hinton's argument** (Maxwell Lecture transcript, posted 2026-11-26): hens bred one by one for egg output turned aggressive; breeding whole cages produced cooperative hens (Muir, *Poultry Science*, 1996: mortality fell from 68% to 8.8%). He applies it to AI: reward collaboration with each other and with people. A TED version is reported secondhand only.
- **Balance, not replacement.** The supported pattern mixes an agent's own credit with the team's verified outcome, starting with more individual weight and moving toward the team (OpenAI Five's "team spirit" weight). Team rewards help most when shares follow contribution rather than being equal (Garbers and Konradt, 2014), and loafing falls when individual work stays visible (Karau and Williams, 1993).
- **Lazy agents.** Under a shared reward, one agent can stop contributing once another succeeds (the VDN paper names it). ProbOS's 0.1 Shapley floor is a small equal share and should be watched as a lazy-agent signal.
- **Mixed teams often lose.** A meta-analysis of 370 results found human-AI teams on average did *worse* than the better of the two alone (Vaccaro, Almaatouq and Malone, 2024). Synergy appeared in creative work. So the measure must be **the team against the best of crew-alone and Captain-alone**, not agreement or activity.
- **Reliance both ways.** Good teams rely on each other when right and override when wrong (Schemmer et al., 2023). The crew should be credited for catching the Captain's errors as much as for following correct direction.
- **Agreement is the trap.** Multi-agent debate collapses through sycophancy and conformity. Never reward consensus; reward verified outcomes and *correct dissent*.
- **Brainstorm privately first.** Open groups produce fewer and worse ideas than people working alone and pooling (Diehl and Stroebe, 1987; Mullen et al., 1991), because people block each other. LLM agents on one base model also converge (Doshi and Hauser, 2024). Brainwriting, then reveal, then build, with distinct personas.

## 4. The design: Whiteboard Time

A **whiteboard session** is a CrewSession in `discussing`, with the Captain and a chosen set of crew. The board shows the session's blackboard entries as cards. It runs in seven phases.

1. **Frame.** The Captain, or a crew member, states the goal. The AD-1309 shared brief records objective, constraints and what success would look like.
2. **Diverge in private (brainwriting).** Every participant, the Captain included, writes ideas that the others can't see yet: the same read-exclusion-until-submit rule AD-1289 and AD-1290 already specify for `independence` slots, extended to a reveal point. Each crew member works from its own role and character; where possible, different crew run on different models.
3. **Reveal and build.** Cards appear together, each with its author. Participants cluster, merge and build on cards; a build-on link keeps the lineage. The crew show presence on the board, and the session can run as a voiced meeting.
4. **Challenge.** Anyone can attach evidence or dissent to a card. Dissent is a first-class entry, as AD-1289 already specifies.
5. **Converge and decide.** Participants endorse (the deferred AD-641d ENDORSE phase). The Captain resolves each candidate: ADOPTED, REJECTED or DEFERRED. Layout never decides; only a resolution does.
6. **Commit.** The adopted cards become **the whiteboard session's own plan**: each is a child work item with its success criteria, and the session moves `discussing` → `executing`. This replaces the decomposer's plan for that session; it does not open a CrewSession per card, because the room thread already holds this session and a second goal on it is refused (`crew_session.py:3649-3672`), and because `discussing` has no path to `done` (`:89`). A card needing its own room opens a new thread through the existing start-work path. The card keeps a link to its work item.
7. **Follow through.** The children's state (executing, verifying, done, failed) and verified results flow back onto the cards through the existing verify and synthesise path (Shapley credit included). The board becomes the record of what the session produced. A short retrospective closes the session.

Every card carries its lineage: who wrote it, who built on it, who challenged it, whether it was adopted, and whether its work was verified. That lineage is what the reward reads.

## 5. Balanced reward

Three layers, each starting as measurement only.

1. **Individual credit, from lineage.** An agent earns credit when an idea it wrote or built on is adopted *and its work is verified*, and when its dissent proved right. No credit for card counts or for agreeing.
2. **Team credit.** A trust record for the session's team, earned only from its verified outcomes. An agent's standing blends its own trust with its teams':
   `standing = (1 − τ) · own + τ · team`.
   τ starts low for new crew and rises with tenure. Its values come from Ship Trials, not by hand.
3. **The mixed team, with the Captain.**
   - **Synergy over best-alone:** on matched trial tasks, the crew-and-Captain outcome against the better of crew-alone and Captain-alone.
   - **Two-way reliance:** the Captain overriding crew errors and accepting correct crew work; the crew flagging Captain errors and accepting correct direction.
   - **Process:** the Captain's load and satisfaction per session (AD-1186's human-effort accounting).
   - The Captain is measured, never scored: no trust record, standing or agency for the Captain.

**Guards:**

- only verified outcomes ever pay;
- AD-557 synergy and the c-factor stay diagnostics; if one ever feeds reward, an alert fires when it moves while verified outcomes don't;
- the Shapley floor becomes a lazy-agent flag: an agent sitting on it repeatedly is surfaced, not paid;
- pairs whose joint credit runs ahead of their independently verified outcomes are flagged for collusion review;
- idea diversity across a session is measured, and the Counselor's groupthink response applies to boards too.

## 6. Proposed ADs and issues

In build order. Numbers confirmed free by the Architect (ceiling AD-1364, 2026-11-28). The original draft's "commit and follow-through" AD is folded into AD-1365: commit is the same seam as resolution (a Captain decision becomes the session's plan), and a protocol that cannot commit fails the Captain's direction on its own.

| # | Item | What it delivers | Depends on |
|---|---|---|---|
| 1 | **AD-1289** (existing, #1336) Typed Mission Blackboard, **amendment** | Idea entries (`claim` with a `proposal` marker, following the no-new-kind precedent of its `disproved` amendment); `builds_on` links (one or more targets) and merge-by-supersession; a Captain author through `CrewSessionPrincipal` origin `captain`, kept apart from agent provenance; a sealed-until-reveal read window. Clusters stay presentation state | AD-1286 (done) |
| 2 | **AD-1365** Whiteboard session protocol and commit | Phases inside CrewSession `discussing`, owned by the CrewSession service: frame, sealed diverge, reveal, build, challenge, endorse (bridging to `WardRoomService.endorse`), Captain resolution as an AD-1289 governed `decision` with `DeliberationOutcome` values; adopted cards become the session's plan (`discussing` → `executing`); retires AD-641d's dormant in-memory store. First surface: the room thread, no new canvas | 1 |
| 3 | **AD-1310** (existing, #1361) slice 2, whiteboard projection | Cards, build-on lineage, dissent, presence, Captain resolution controls, each card's work-item state. A view only | 1, 2; AD-1308 (#1363), AD-1199 (#1136), AD-1310 slice 1 |
| 4 | **AD-1366** Contribution lineage and collaboration measures | Per-card lineage credit paid only on verified children; idea diversity; two-way reliance events; Captain load; read-only, on the board and in the Counselor's view | 1, 2 |
| 5 | **AD-1367** Team trust and the blend (τ) | A crew-only team trust record (raw Beta) from verified outcomes; `standing` blend behind a default-off flag; Shapley floor as a lazy-agent flag; collusion flag | 4 |
| 6 | **AD-1368** Mixed-team trials | Crew-alone, Captain-alone and mixed arms on matched tasks under AD-1186 Ship Trials, child of epic #1139; trials choose τ | 4, 5; AD-1186 (#1123) |
| 7 | **AD-923-1** (existing forward marker) meeting summary into the board | A voiced meeting's summary and proposed actions land as revealed idea entries for resolution | 2 |
| — | **AD-641d dormant** | Not a separate issue: an acceptance line of AD-1365 | — |

**Smallest useful first step:** item 1 and item 2 on the existing room-thread surface, run as one Captain-and-crew session on a real goal through to verified children. The AD-1310 canvas waits for AD-1308 and AD-1199, per the programme's slice order; it is not on the first step's path. Measures (4 to 6) follow once sessions produce lineage.

## 7. The layers around the board: projects, media and vocabulary

*Added 2026-11-28 after the Captain's review. The Captain's points: the blackboard was built for elastic teams of agents working toward a goal, and a whiteboard overlaid on it brings a human surface into that work and makes it visible; a whiteboard should carry text, images and sound; ProbOS's Projects resemble Microsoft's Workspaces; and the information gathered in a project may need an ontology.*

### The stack

| Layer | Lifetime | Holds | Exists? |
|---|---|---|---|
| **Project** (AD-793) | months | description, members, pinned files, its threads, and (proposed) its decision log and vocabulary | built: `Project`, `ProjectStore` (`src/probos/threads/__init__.py:1671`, `:1701`); the description is injected into every thread in the project |
| **Whiteboard session** | one goal | a CrewSession in `discussing`, in one of the project's threads | proposed (AD-1365) |
| **Blackboard** (AD-1289) | one session | typed entries: proposals, claims, evidence, dissent, decisions, artifact refs | planned (#1336) |
| **Whiteboard** (AD-1310 slice 2) | a view | cards drawn from the blackboard, with presence and Captain controls | planned (#1361) |
| **Work items** | one task | the adopted cards, executed and verified | built (CrewSession, AD-858 to AD-862) |

**The architecture is right, with one missing layer made explicit.** The blackboard is per session and ends with it. The Project is what makes context persist from one session to the next, and it is the ProbOS counterpart of Copilot Workspaces. AD-793 already holds a project's threads, and each thread can hold one CrewSession, so a project reaches its whiteboard sessions without a new link. What it lacks:

1. **A decision log across sessions.** Each session's Captain resolutions and verified results should roll up to the project, so the next session starts from what was decided, not from a blank board. This is a read model over the sessions' AD-1289 `decision` entries, not a new store.
2. **Members.** A project has no crew list today. The members are the project's standing team, and that team is the natural unit for AD-1367's team trust: a team that works together across sessions has a record worth keeping, where a one-session team mostly doesn't.
3. **Context beyond the description.** Today the description, written by the Captain, is the only project text injected into its threads. A short project brief built from the decision log and the vocabulary (below) would give the crew the project's state, within a fixed budget.
4. **A standing board between sessions.** Crew should be able to add a proposal to a project between sessions, during their own proactive time. It waits sealed for the next session's reveal, so the brainwriting rule holds.

### Media on the board

A whiteboard card can be text, an image, a sketch, a voice note, a document or a link. The blackboard already has an `artifact_ref` entry kind (#1336), and the AttachmentStore is content-addressed (AD-731, `src/probos/attachments/store.py`), so the bytes have a home. Four things are missing:

- **Every non-text card needs a text form the crew can reason over:** a caption or description for an image, a transcript for a voice note, an extract for a document. Each is a derived entry with its own provenance: who or what produced it, and from which artifact. Images also reach vision-capable models through the existing visual prepend (AD-733a). Agents never see only the derived text without knowing it is derived.
- **The crew can add media too:** a diagram (Mermaid or SVG), a chart, a generated image or a spoken summary through the crew voices (AD-738f, AD-738g).
- **Retention.** Spoken-reply audio is deleted by age (`tts_audio`, BF-918). Media on a board must be pinned to its session or project instead.
- **Injection.** Every vendor names prompt injection through shared canvases as a risk. A card's content is data, never instructions, and an uploaded file carries the Captain's or an agent's provenance, never the system's.

### Is an ontology needed?

**A small, shared project vocabulary, yes. A formal ontology, no.** ProbOS already has two related layers:

- **The vessel ontology** (AD-429a to AD-429e: `config/ontology/*.yaml`, `src/probos/ontology/`): the ship itself. Crew, organisation, skills, operations, communication, resources, records, spatial.
- **The knowledge edge store** (AD-687 to AD-689: `src/probos/knowledge/edges.py`), which the Oracle traverses (AD-688). Its entity types are about running the ship (agent, department, incident, decision, duty, finding, capability, standing order; `:41-50`), and its edges have no project scope (`:173-188`).

Neither covers **the domain a project works in.** Say a project is a product launch. Its terms, the things it names, and the relations between them ("pricing tier A replaces B", "the beta cohort is the design partners") exist only in prose scattered across threads. When agents each hold their own reading of a term, they talk past each other, and the board fills with near-duplicate cards.

The proposal is a **project vocabulary**: terms with definitions and synonyms, the project's named entities, and a few typed relations, scoped to one project. It is drafted by the crew from the project's boards and threads, and certified by the Captain. It would be stored as project-scoped edges in the existing knowledge edge store, with new entity and relation types, not as a new store. A formal ontology language (OWL, RDF) would bring a reasoner ProbOS doesn't need and an authoring cost the Captain would carry; LLM agents need shared words and links, with their evidence.

### NVIDIA Auto Ontology: what to absorb

[NVIDIA/auto-ontology](https://github.com/NVIDIA/auto-ontology), Apache-2.0, read through its README and `docs/architecture.md` on 2026-11-28. **It is a text-to-SQL semantic layer**: it builds business terms, joins and reusable calculations over SQL databases, so agents can resolve "revenue last quarter" to the right tables before writing SQL. It runs on Postgres with pgvector and FastAPI, uses NVIDIA Nemotron models by default (any OpenAI-compatible endpoint can stand in), and serves agents through read-only MCP tools. Its README reports first place on two text-to-SQL leaderboards (self-reported).

**Not adopted as code:** it is shaped around tables and columns, not project concepts, and it brings a second database. **Six of its patterns are adopted as design for the project vocabulary:**

1. **Drafted and certified tiers.** Machine-drafted entries stay separate from entries an expert certified. In ProbOS the crew drafts and the Captain certifies, the same earned-agency pattern as everywhere else.
2. **Compile only what is new.** Each pass drafts entries only for items that have none, so human edits survive recompilation.
3. **Lineage on every entry.** Each term links to its evidence: here, the blackboard entries, threads and decisions it came from.
4. **An answerability check before asking.** A tool grades how much of a question the vocabulary covers, so an agent knows when to ask the Captain instead of guessing.
5. **Deterministic guards.** A reference to a term or entity that doesn't exist is refused before use. This catches invented names cheaply.
6. **Read-only agent tools, with writes through a certified path.**

**A later option, outside this proposal:** for a Nooplex deployment over an enterprise's databases, auto-ontology itself could run as an operator-installed MCP tool the crew queries. Its Apache-2.0 licence permits that.

### Added ADs

| # | Item | What it delivers | Depends on |
|---|---|---|---|
| 8 | **AD-1289 amendment, media** (with item 1) | `artifact_ref` cards for images, sketches, audio and documents; derived text entries (caption, transcript, extract) with their own provenance; media pinned to the session, not aged out | AD-731 |
| 9 | **AD-1369** Projects as workspaces | AD-793 extended: project members (the standing team AD-1367 records), a decision log read across the project's sessions, a budgeted project brief injected beside the description, and sealed between-session proposals | AD-1365 |
| 10 | **AD-1370** Project vocabulary | Project-scoped terms, entities and relations in the knowledge edge store; crew-drafted, Captain-certified; compile-only-new; lineage to entries; an answerability check; refusal of unknown references; read-only agent tools | AD-1369, AD-687 |

AD-1369 and AD-1370 are proposed numbers, after the Architect's AD-1365 to AD-1368; `scripts/ad_ceiling.py` confirms them before filing.

## 8. The Captain's answers (2026-11-28)

1. **Who starts a session?** "The crew can start sessions and collaborate proactively. Humans can also start sessions and they can join sessions started by the crew." So AD-1365 v1 supports both: a crew member opens a session through its own cognition (AD-1231), within its proactive budget, and the Captain can join a crew-started session at any phase. A Captain who joins after the sealed phase contributes from reveal onward.
2. **Who resolves?** "Department chiefs can decide on ideas in their own department sessions." So the Captain resolves any session, and a department's chief resolves that department's sessions. A session spanning departments is resolved by the Captain. Authority is a principal check (the chief's billet, through the vessel ontology), never a callsign match. Adopted work stays inside the chief's authority ceiling; anything beyond it still goes to the Captain's approvals.
3. **Models per persona.** "Crew members should run on different models; it's okay to continue testing with Sonnet today, but I would like to try out other combos based on the models available from the proxy." This is **AD-1351** (#1650), already filed and paused under the new-capability pause. On 2026-11-28 the proxy at `127.0.0.1:8080` listed Claude (Sonnet 5.5, Sonnet 5, Haiku 5.5, Haiku 4.5), GPT (6.2, 6.1, 6, 5.6 and Codex variants), Gemini (3.8 Flash and four 4.x variants), Grok (4.6, 4.7) and MAI Code models. AD-1368's trials are where combinations get compared.
4. **Trust visibility.** "Crew should know their trust scores, it lets them know where they stand and see the impact of their actions." Crew already see their own trust in context (`src/probos/cognitive/cognitive_agent.py:9477`, "Your trust: …"). AD-1367 adds their team's trust, their blended standing and the causes of recent changes (the trust deltas episodes already record, AD-295b), so each agent sees the effect of its own actions. Gaming is guarded by paying only on verified outcomes.

## Decisions

1. **The whiteboard is a view over the AD-1289 blackboard in a CrewSession**, whose service runs the phases; AD-641d lends its outcome vocabulary and its dormant store is retired. Adopted ideas become that session's plan. It adds no store, engine or inbox.
2. **Brainwriting first, then building together,** with distinct personas.
3. **Rewards blend individual and team credit,** pay only on verified outcomes, never reward agreement, and start as measurement.
4. **The Captain is inside the measure** from the start, as AD-571 deliberately was not.
5. **The ADs above are filed** on the Captain's direction of 2026-11-28 ("Move forward with recommendations and file"), after the Architect's confirmation: AD-1365 #1886, AD-1366 #1887, AD-1367 #1888, AD-1368 #1889 (child of #1139), AD-1369 #1890, AD-1370 #1891, AD-923-1 #1892; amendments posted on AD-1289 #1336 and AD-1310 #1361; the models direction recorded on AD-1351 #1650.
6. **The Project is the persistent layer** above whiteboard sessions; it extends AD-793 rather than adding a workspace concept.
7. **Board media are artifact references with derived text,** each with its own provenance.
8. **A project vocabulary, not a formal ontology,** stored in the knowledge edge store; NVIDIA Auto Ontology's drafted/certified, compile-only-new, lineage, answerability and guard patterns are absorbed as design, not code.
