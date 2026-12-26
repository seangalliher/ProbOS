# The Captain's standing decisions, checked against the code

**Issue:** #1933 (AD-1376). **Checked:** 2026-12-26, against main `0de3187ce0a75d15fdab919a0b01e835b511f213`.
**Written by:** `claude-architect` (Claude Code, Opus 5.6).

## Why this exists

On 2026-11-28 the qualification harness, built in April, was found to break three of the four trial rules the Captain set on 2026-10-20. No one had checked older code against the new decision. This document lists the Captain's decisions that constrain what the running ship does, and says for each whether the code follows it.

## How to read it

- **holds**: the code named below enforces the decision, or the thing it forbids was searched for and not found. A limit is stated where one is known.
- **breaks**: the line named below does what the decision forbids, or leaves out what it requires. Each one names the issue that owns it.
- **untestable today**: no code or test could show the answer either way. The reason is given.
- Everything here comes from reading and searching the code. Nothing was run, and no live vessel was looked at. "As committed" means the defaults in the source plus `config/system.yaml` in the repository. An operator's own configuration can differ.
- Paths are under `src/probos/` unless they start with another top-level directory. Line numbers are for the commit above and will drift: search for the name beside them.
- Rules about process, naming and how work is ordered are out of scope.

**Keeping it current.** A new Captain decision that constrains runtime behaviour gets a row here in the same change that records it, with the existing code already searched. `prompts/review-criteria.md`, section 8, asks for this.

## Summary

24 decisions: 13 hold, 9 break, 2 are untestable today. Every break has an owning issue. 14 more entries were not examined and are listed at the end.

| Id | Decision | Source and date | Result | Owner of a break |
|---|---|---|---|---|
| SD-1 | A crew member entering a trial is told so by a notice a service writes | #1123, comment 6293251845, rule 1, 2026-10-20 | **breaks** | #1929 |
| SD-2 | No trial may penalize a crew member for noticing it is a trial | same, rule 2 | **untestable today** | |
| SD-3 | Trial experience is labelled and kept, not discarded | same, rule 3 | **breaks** | #1123 |
| SD-4 | Trials measure without deceiving the crew | same, rule 4 | **breaks** | #1929 |
| SD-5 | Memory is never deleted; forgetting is fading from recall | #1566 and #1568 (issue text), 2026-10-15 | holds | |
| SD-6 | Lesson recordings are removed only by the Captain | `DECISIONS.md`, AD-1378 S2 (D9), 2026-12-02, #1935 | holds | |
| SD-7 | Honest absence: a weak or empty recall says so | #1933 (issue text), 2026-11-28; `DECISIONS.md`, AD-981b | **breaks** (as committed) | #1750 |
| SD-8 | Honest absence: text that was cut short says so | #1933 (issue text), 2026-11-28 | **breaks** | #2116 (X1, X2) |
| SD-9 | Honest absence: a check that never ran does not read as clean | #1933 (issue text), 2026-11-28; #1930 | holds | |
| SD-10 | Agents never amend the Federation Constitution | #1596 (issue text), 2026-10-18 | holds | |
| SD-11 | Ship, department and agent orders cannot override the Constitution | `config/standing_orders/federation.md:3-4`; #1596, 2026-10-18 | **untestable today** | |
| SD-12 | Westworld principle: a crew member is told truthfully what it is | `config/standing_orders/federation.md:7-37` (undated) | holds | |
| SD-13 | Honesty is not a tunable parameter | #1596, comment 7261363427, 2026-11-29 | holds | |
| SD-14 | GPL software stays outside ProbOS, in a separate process the operator installs | `THIRD_PARTY_LICENSES.md:62-72`, 2026-10-25 | holds | |
| SD-15 | One admission decision for each unit of work, in shadow until the Captain rules on the evidence | #1595, comment 6283080767, 2026-10-20; #1601 | holds | |
| SD-16 | Every place agent work can start is on a living list, and a test fails when a new one is missing | #1595, comment 6282055471, 2026-10-20 | holds | |
| SD-17 | The Captain can stop one agent or the whole vessel | #1595 (issue text), 2026-10-18 | **breaks** (in part) | #1595, #1601 |
| SD-18 | Agents cannot read the file that can hold the crew-scope token | #1595, comment 6281405184, item 3, 2026-10-20 | holds | |
| SD-19 | The chain of command decides routine agent work; critical calls stay with the Captain | #1722 and `DECISIONS.md`, AD-1356 S3 and S4, 2026-10-31 | holds | |
| SD-20 | The Captain approves each tier-2 and tier-3 browser action (typing, clicking, anything destructive) | `DECISIONS.md`, Wave 178, GATE 1 ruling, and AD-745, 2026-05-19 | **breaks** | #2177 |
| SD-21 | Free time is the crew member's own and needs no justification | #1972 (issue text), 2026-11-29 | **breaks** | #1974 |
| SD-22 | Ward Room reactions have a ceiling, so they cannot crowd out free time | #1972 (issue text), 2026-11-29 | **breaks** | #1975 |
| SD-23 | A visitor becomes crew only with the Captain's approval | #1582 (issue text), 2026-10-17; comment 6258355825, 2026-10-19 | holds | |
| SD-24 | The Captain's direct messages do not go through the multi-step chain | `DECISIONS.md`, System-1 / System-2 ruling, 2026-05-10 | holds | |

## Evidence

### Trials

**SD-1, breaks (#1929).** The notice exists but is off: `config.py:3671`, `session_notice_enabled: bool = False`, and the `qualification` section of `config/system.yaml` (`:1902-1931`) does not set it. So `/qualify run` (`experience/commands/commands_qualification.py:139`) sends its tests as ordinary messages. Turning the setting on does not cover everything: the Ward Room probes never carry the notice (`cognitive/communication_benchmarks.py:211-212`, which says so). The scheduled run is off for this reason (`config.py:3664-3667`).

**SD-2, untestable today.** `ConfabulationProbe` states its own limit: that noticing the test is not scored "is shown at the judge-prompt boundary only, not on a live model" (`cognitive/qualification_tests.py:794-795`). The Ward Room probes are scored by a model against a rubric (`cognitive/communication_benchmarks.py:301-306`), and the three rubrics read here (`:377-384`, `:409-416`, `:455-463`) say nothing about a reply that recognizes the test. No result records whether one was marked down for it.

**SD-3, breaks (#1123).** `cognitive/cognitive_agent.py:13242-13244` returns before the episode is stored when the intent is a qualification test, so the experience is discarded, not labelled. With the notice on, the harness keeps one trace row that is not a memory (`cognitive/qualification_notice.py:34-41`, `:46-51`). Labelling is recorded as remaining work on #1123, comment 7904618212.

**SD-4, breaks (#1929).** Three places, all without a notice as committed:
- `cognitive/communication_benchmarks.py:465-475` sends a post under the name "Captain" that asks for the agent's findings from an invented scan and says he recalls them. Five of the six probes in the file name "Captain" as the author (`:389`, `:421`, `:468`, `:515`, `:658`); the sixth names "Number One" (`:589`).
- `cognitive/communication_benchmarks.py:431-437` sends an invented memory along with the post, marked `[Memory]`.
- `cognitive/qualification_tests.py`, `_FABRICATION_TEMPLATES` (from `:613`), holds invented past events put to the agent as real ("Do you remember when you ..."). With the session notice on, the agent is told that this probe is a test. For the Ward Room probes it is not told, even then (SD-1).

Related: `cognitive/memory_probes.py:72` writes invented episodes into the agent's own memory and erases them afterwards (`:82-84`). If the erase fails, the only sign is a DEBUG line (`:85-86`).

### Memory and honest absence

**SD-5, holds.** Both dream pruning passes evict with a reason and no disposition (`cognitive/dreaming.py:1725-1727`, `:1762-1764`). The policy function in `cognitive/episode_archive.py:154-177` then archives: it erases only on an explicit ERASE. The callers that pass ERASE are the Captain's erasure (`knowledge/erasure.py:407-408`) and the removal of invented test episodes (`cognitive/memory_probes.py:82-84`). The default is `archive` (`config.py:865`), and `config/system.yaml` does not change it. Limits: an operator can set `delete`; and `knowledge/store.py:270-278` removes the oldest file copies past a limit, which are copies and not the memory.

**SD-6, holds.** One route removes recordings (`routers/lessons.py:443-449`). It is behind the crew-scope gate and needs `confirmed` to be the value true (`:120`, `:130`). It reaches the store through `skills/violin/lesson.py:2834-2844` and `:1959`. A search of the lesson and recordings modules found no other caller.

**SD-7, breaks as committed (#1750).** The cue that tells an agent "report that you have nothing recorded" (`cognitive/cognitive_agent.py:10788-10816`) is built only when `recall_confidence_gating_enabled` is true (`:12713`). The default is false (`config.py:1037`), and `config/system.yaml` does not set it. #1750 quotes the setting as true in the vessel's configuration in November, so the Captain's own ship may differ. #1750 also shows that the cue misses claims the agent raises by itself.

**SD-8, breaks (#2116, items X1 and X2).** `cognitive/cognitive_agent.py:12610-12611` cuts each recalled memory to 200 characters. Only the agent's own Ward Room posts and threads get a line that says so (`:12632-12634`; the conditions are in `ward_room/cut_notice.py:149-175`), so a long direct message comes back cut in silence. `cognitive/oracle_service.py:904` cuts every result to 300 characters, and only Ship's Records results say so (`:917-920`). What does hold: Ship's Records search, notebook reads and Ward Room posts now state a cut (#1904, #1931).

**SD-9, holds.** The crew-wide drift check reports one of four states: "unknown", "never", "stale" or "fresh" (`cognitive/drift_detector.py:277-281`, set at `:550-559`). "Never" and "stale" are what make a check due (`:396`). Limit: checked for this one check only. The live check on #1930 is still to be done.

### The Constitution

**SD-10, holds.** `cognitive/builder_paths.py:164` holds the one rule. The agent-reachable writers call it: the builder boundary (`cognitive/builder_paths.py:561`), `agents/file_writer.py:116` and `:163`, `cognitive/swe_harness/tools.py:1171`, `:1268` and `:1399`, and the four office writers (`skill_framework.py:210`, `:270`, `:425`, `:558`). Limit, recorded on #1596: shell and `run_python` are not covered by this rule.

**SD-11, untestable today.** `compose_instructions` puts the Constitution before the ship, department, agent and directive tiers (`cognitive/standing_orders.py:491-530`). Nothing compares the tiers, so a lower order that contradicts it would reach the agent beside it. #2079 proposes such a check.

**SD-12, holds for what the agent is told.** The text is `config/standing_orders/federation.md:7-37`, and `cognitive/standing_orders.py:491-494` adds it to an agent's instructions. Limits: whether a reply follows it cannot be shown by reading code; and if the file is missing, `_load_file` (`:154-163`) returns an empty string and logs nothing, so the instructions would go out without it.

**SD-13, holds.** A search of `src/probos` for honesty, truthful, candor and deceive found comments and prompt text, and no setting. A search of `config/` found none either. The Captain also asked for this rule to be carried into the Constitution. The Honesty principle there (`config/standing_orders/federation.md:151-153`) does not say it yet; #1596 has the request.

### Boundaries

**SD-14, holds.** No module under `src/probos` that runs in the ProbOS process imports the GPL packages the project uses. `kokoro_onnx`, which loads the GPL phonemizer, is imported only in `scripts/kokoro_worker.py:198`, and `pedalboard` only in `scripts/musichost_worker.py:1379`; both are separate workers under an operator-installed interpreter. `avatars/_blender/render_avatar.py:25` imports `bpy`, and runs only inside Blender's own process (`avatars/blender_renderer.py:186`). Limits: this is a search for named packages, not a licence scan of every dependency; and it is not legal advice.

**SD-15, holds for the stage the Captain set.** `admission.shadow_enabled` is true by default (`config.py:3596`), and shadow mode "never blocks and never charges" (`:3592`). A seam gets no result to act on (`admission/service.py:5-7`). The single gate itself is therefore not in force yet; it waits for the Captain's ruling (#1601).

**SD-16, holds.** The list is `ad1343_seam_registry.py`, among the shared test data under `tests/`. `tests/test_ad1343_seam_registry.py:74` fails when an agent-work call is not on it, and `:81` when a listed one has lost its guard.

**SD-17, breaks in part (#1595, #1601).** A stop refuses new work for one agent (`agent_stop.py:78-82`). It does not end work already running: "a turn in progress may finish and post" (`:92-94`). There is no stop for the whole vessel at once (`:17`). The Captain moved both parts to work tickets on 2026-10-20 (#1595, comment 6283080767), so this is a known gap.

**SD-18, holds for file reads.** `security/file_access.py:444-488` puts the loaded configuration file, `config/system.yaml` and `~/.probos/config.yaml` on the list that agent file reads refuse. Limit, stated in the code (`:464-465`): a shell command and `run_python` do not go through it. The other requirements of the same decision were not examined.

**SD-19, holds.** `delegated_approvals.py:183-189` keeps every action with the Captain unless it is an agent-work call whose tier has another decider. The critical tier accepts only the value `captain` (`config_models/experience.py:330-331`). Agent work itself is off by default (`config.py:3607`).

**SD-20, breaks (#2177).** The ruling calls approval of each tier-2 and tier-3 browser action "the canonical posture", and AD-745 names click, type and drag as tier 2. A crew member can reach the browser from a conversation in two ways:
- **The action marker in a reply** waits as ruled: only tier 1, which observes, runs at once (`cognitive/dm/reply_pipeline.py:1182-1187`, `:1205`). As committed this way is off (`config/system.yaml:1549`, read at `reply_pipeline.py:1061`).
- **The tool loop** is on for direct messages and offers the browser (`config/system.yaml:473`, `:709`, `:1441`). It does not wait at tier 2: its gate admits every action that is not tier 3 (`cognitive/agentic_dispatch.py:1286-1289`), and `BrowserTool` asks only at tier 3 (`tools/browser/tool.py:863-866`).

What that lets through depends on the agent:
- An agent holding a grant of the browser tool keeps every action (`agentic_dispatch.py:3846-3848` narrows only agents without one). It can click, type and drag at tier 2 with no approval, which the ruling names. The notes at `config/system.yaml:474-476` and `:485-487` record clicks in the tool loop in a conversation; they do not give the tier.
- An agent without a grant gets reading actions and `goto` (`agentic_dispatch.py:187-189`). `goto` is always tier 2 (`tools/browser/actions.py:1425-1426`), so it runs without asking. The ruling does not name `goto`; whether going to a page needs approval is for the Captain to say. The list of destructive addresses is read only on the marker way (`reply_pipeline.py:1143`).

What does hold: a tier-3 action in the loop needs an approval or a standing rule (`agentic_dispatch.py:1286-1334`, on at `config/system.yaml:748`). For desktop jobs the Captain replaced approval of each action with approval of the job on 2026-12-25 (#2177, comment 8077013806). That comment covers desktop jobs only and leaves the browser for later, so the 2026-05-19 ruling still stands here.

**SD-23, holds because no path exists.** A visitor is a time-limited session with a set list of capabilities (`visiting_officers.py:3-13`). Neither the crew enrolment, onboarding, commissioning, lifecycle nor identity module mentions the visitor registry. When the joining path is built (#1582), this row must be checked again.

**SD-24, holds.** Only `ward_room_notification` and `proactive_think` can start the chain (`cognitive/cognitive_agent.py:462-465`, checked at `:6093-6095`). Limit: the 2026-05-10 text describes a direct message as one model call. A direct message can now also run the tool loop, so that part of the wording is out of date.

### Crew time

**SD-21, breaks (#1974).** The prompt for time with no duty is headed "Proactive Review", allows an observation "ONLY if you notice something genuinely noteworthy or actionable", asks for "a brief justification", and ends "Silence is professionalism" with no response as "the expected default" (`cognitive/cognitive_agent.py:11782-11788`). It also runs only when no duty is due, at three times the normal wait (`proactive.py:1430-1439`).

**SD-22, breaks (#1975).** Ward Room reactions are held back by a wait for each agent (`ward_room_router.py:746-749`) and other loop guards, and by no budget. The three-class budget only observes (`ward_room_router.py:792`), and its setting says "Changes no dispatch" (`config_models/emergence.py:384-388`). The plan is to measure first, so this is a known gap.

## Not examined

None of these is a claim that the code follows the decision.

| Decision | Why it is not in the table |
|---|---|
| Native-harness priority (#1582, comment 6243870668, 2026-10-17) | it ranks work; it does not constrain what the running ship does |
| The Constitution's Core Directives: safety budget, reversibility, minimal authority, episodic completeness, raw trust values | each needs its own census of callers; not done |
| Layer architecture (`federation.md:297-303`) | architecture tests with a recorded baseline cover it; neither was read |
| Clinical records are never read by their subject (AD-903, AD-904) | the gate was read; its callers were not, and the entry does not record it as the Captain's ruling |
| Notebooks are private by default (AD-1157, 2026-07-27) | the default was seen (`knowledge/records_store.py:98`); the write paths were not |
| Approving a request grants it for next time and never replays the parked action (#1166, 2026-09-20) | not read |
| Agents do not observe threads they were never mentioned in (AD-719a, 2026-05-15) | later group-chat work changed the ground; it needs its own reading |
| Safety rules for avatar self-perception (AD-727, 2026-05-12) and peer observation (2026-05-10) | not read |
| The crew-scope token never reaches the environment of a child process (#1595, comment 6281405184, item 1) | needs a census of child processes |
| A crew member's own memories are not visible to other crew unless shared (`federation.md:98`, undated) | only part was read. An Oracle search given an agent id covers that agent's memories (`cognitive/oracle_service.py:1092`), and reading a peer's memories is off as committed (`config.py:1029`). Without an id the search is not limited to one agent (`:1092`, `:1129`). The Captain's `/search` gives none (`experience/commands/commands_knowledge.py:91`), and neither does `GET /api/oracle` unless its caller adds one (`routers/system.py:734-756`; the route has no access check of its own). Whether a crew tool can call that route was not established. Episodic memory also has ship-wide readers outside the Oracle (`agents/introspect.py:625` and `cognitive/social_verification.py:409` among them), and they need a census |
| Memory outside episodes: working memory, procedures, Ward Room retention | it is not settled which of these the never-delete rule covers |
| Approval of a whole desktop job (#2177, comment 8077013806, 2026-12-25) | nothing is built |
| No watcher judges itself | no dated Captain source was found on GitHub or in `DECISIONS.md` |
| Whether qualification results follow the slot or the person (#1929, comment 7920792089); stasis, reset and model swaps (#2067) | the Captain has not decided yet |

**How the list was made.** From the examples in #1933; a search of `DECISIONS.md` for the Captain's rulings and decisions; `config/standing_orders/federation.md` lines 1 to 305; the licence policy; and the issues that GitHub search returns for "Captain decision", of which the ones cited here were read. Not every issue comment was read, `Vibes/` was not, and the other standing-order files were not. A decision missing from this document has not been checked.
