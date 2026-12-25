# Reference Projects

*Sean Galliher, 2026-10-15*

## Purpose

Absorbing outside work has been ad hoc: a project gets researched when someone happens to hear of it, and the Architect's prior-art review can only find what an earlier note already recorded in `docs/research/`. This list keeps the projects ProbOS learns from in one place, with when each was last examined and how deeply. During its prior-art review (`.claude/agents/claude-architect.md`), the Architect re-examines a bounded number of the overdue projects that are relevant to the AD it is drafting.

Projects appear here only as technical design references. Positioning against them belongs in the commercial repository.

## How to use it

- **Last reviewed** is the date of the work that examined or cited the project: the research note, or the commit that added the citation. It is not the date a file was last edited.
- **Overdue** means *Last reviewed* is older than the row's *Interval*, or the project has never been reviewed. Judge it against today's date, and state the date you used.
- **Depth:**
  - *absorption*: a dedicated note in `docs/research/`.
  - *checked*: examined for a specific AD, with the result recorded in that AD, including "nothing new".
  - *passing*: named inside another note or prompt, not examined.
  - *never*: not reviewed.
- **Interval:** 90 days for fast-moving agent harnesses and sandboxes; 180 days for frameworks, protocols, memory systems and research lines.
- **When drafting a design AD,** pick at most two overdue projects that are relevant to its problem and examine them within the bounded external search. The other overdue ones become one-line "considered, deferred" notes and stay overdue. Update each examined row: date, depth (*checked* or *absorption*), and where it is recorded. Under `--read-only`, put the row updates in the answer, and the caller (the orchestrator) applies them in its next docs change.
- **Add a project** when it bears on more than one AD or on the harnesses ProbOS's own workflow runs on. A project that matters to one problem only belongs in that AD's Prior Art section.

## Coding-agent harnesses (interval: 90 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| OpenHands (Software Agent SDK, Agent Canvas, GitHub resolver) | 2026-10-15 | absorption | `openhands-absorption.md` (PR #1561); earlier passing in AD-360 (2026-03-20) |
| OpenAI Codex | 2026-12-21 | absorption | `codex-harness-absorption.md`; AD-1332 S1 (#1535) Prior Art, `prompts/ad-1332-s1-apply-patch-tool.md` (checked: the apply_patch grammar in `codex-rs/apply-patch/src/parser.rs`; `seek_sequence.rs` tries four passes and takes the first match, with no ambiguity check) |
| Claude Code | 2026-12-06 | checked | Bash permission rules (compound splitting, wrappers, assignments, documented limits) for AD-1328 (#1530), `prompts/ad-1328-s1-command-policy-core.md`; sandbox and permission model studied for AD-1335 (#1557); lexical search in the AD-989 ripgrep absorption (2026-06-13, `DECISIONS.md`); context forking in `cognitive-sub-task-protocol.md` (2026-04-15); BF-1015 S3 (#1904) Prior Art, `prompts/bf-1015-s3-finish-paged-read.md` (WebFetch answers a caller-given prompt with a small model over the fetched page and takes an offset to read on, per its own tool definition; the question-directed reader is deferred) |
| GitHub Copilot coding agent | 2026-10-15 | checked | AD-1336 (#1558) Prior art |
| GitHub Agentic Workflows (gh-aw; runs Copilot, Claude Code, Codex, Gemini or Pi in Actions) | 2026-10-30 | absorption | `gh-aw-absorption.md` (job architecture, safe outputs, threat detection, protected files, `min-integrity`, MCP gateway, audit and cost docs; `sandbox.md`, `permissions.md`; not `engines.md` or the ADRs); drove BF-943 (#1707), the protected-paths floor for the runtime writers |
| OpenCode (magic context) | 2026-11-02 | absorption | `opencode-magic-context-absorption.md`; BF-946 (#1723) Prior Art, `prompts/bf-946-read-only-delivery-failure-continues.md` (checked: tool output over the configurable 2,000-line / 50 KB limits is truncated and saved to a file; the shell tool shows a truncated part and the saved file's path) |
| SWE-agent | 2026-11-18 | checked | AD-1361 (#1743) Prior Art, `prompts/ad-1361-tool-results-state-the-whole-and-refusals-name-the-next-action.md` (the ACI page states the 100-line window, not whether the viewer gives a total); BF-946 (#1723) Prior Art, `prompts/bf-946-read-only-delivery-failure-continues.md` (the ACI file viewer works best showing 100 lines per turn; the editor has scroll and search commands); AD-360 builder guardrails (container-scoped isolation) |
| Aider | 2026-12-21 | checked | AD-360 (pre-edit dirty commit, edit-lint-test-reflect); AD-989 (lexical search); BF-904a (#1585) Prior Art, `prompts/bf-904a-native-build-git-hardening.md` (`--git-commit-verify` default False); AD-1332 S1 (#1535) Prior Art, `prompts/ad-1332-s1-apply-patch-tool.md` (unified-diff format and flexible patching, not adopted) |
| Cline | 2026-10-16 | checked | command auto-approval for AD-1328 (#1530), `prompts/ad-1328-s1-command-policy-core.md` (model-flagged `requires_approval`, no fixed allowlist); AD-360 (shadow git checkpoints, workspace access tiers) |
| Cursor | 2026-11-02 | checked | AD-1356 S2 (#1722) Prior Art, `prompts/ad-1356-s2-tool-effect-table.md` (Auto-review: allowlisted calls run, calls that can be sandboxed run in a sandbox, all other calls go to a classifier subagent; its docs say Auto-review is not a security boundary); AD-989 (lexical search); also named as an AgentSkills.io adopter |
| Goose | 2026-10-16 | checked | AD-1328 S2c (#1530) Prior Art, `prompts/ad-1328-s2c-command-escalation-resume.md` (interactive permission modes only, nothing new); `universal-agent-activation-research.md` (as an MCP Apps host) |
| Darwin Gödel Machine (Sakana) | 2026-10-15 | absorption | `darwin-godel-machine-absorption.md`; drove BF-898 (#1563) and the AD-1336 (#1558) evidence amendment. Its follow-up is the HyperAgents row |

## Agent frameworks and SDKs (interval: 180 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| LangGraph | 2026-12-06 | checked | AD-1328 S2c (#1530) Prior Art, `prompts/ad-1328-s2c-command-escalation-resume.md` (an interrupt's resume re-runs the node from its start, as an AD-855 re-dispatch is a fresh run of the task); `cognitive-jit-procedural-learning-research.md` (orchestration survey); BF-1016 S1 (#1907) Prior Art, `prompts/bf-1016-one-decision-per-chain-think.md` (update_state with as_node records a node as the producer and resumes from its successors; the seeded phase-2 chain takes that shape without a checkpointer) |
| AutoGen | 2026-11-02 | checked | `cognitive-jit-procedural-learning-research.md`; `dynamic-communication-register-research.md`; AD-1356 S3 and S4 (#1722) Prior Art, `prompts/ad-1356-s3-s4-chain-of-command-and-who-decides.md` (0.2's `human_input_mode` on `ConversableAgent`: NEVER, TERMINATE (the default: input is asked for only when a termination condition is met) or ALWAYS; nothing new) |
| CrewAI | 2026-11-02 | checked | the same two notes; `emergence-taxonomy.md`; AD-1356 S3 and S4 (#1722) Prior Art, `prompts/ad-1356-s3-s4-chain-of-command-and-who-decides.md` (the task's `human_input` flag: the agent asks before its final answer; confirm.dev's guide gates a tool with a `BaseTool` subclass that calls an approval service; nothing new) |
| Letta (MemGPT) | 2026-10-17 | passing | `cognitive-jit-procedural-learning-research.md` (self-editing memory blocks); AD-1339 (#1566) Prior art (sleep-time agents, from a search summary); AD-1340 S1 (#1568), `prompts/ad-1340-s1-archive-and-erase.md` (an out-of-context archival tier, the same shape as the episode archive; nothing new) |
| Voyager (skill library) | 2026-10-15 | passing | `cognitive-jit-procedural-learning-research.md`; AD-1338 (#1565) Prior art (from a search summary) |
| Hermes Agent | 2026-06-06 | passing | `crew-capability-architecture.md` (self-improving skills, AD-596) |
| Google Agent Development Kit | 2026-10-20 | checked | AD-1343 batch A (#1595) Prior Art, `prompts/ad-1343-batch-a-m0-seam-registry-n1-stop-retry.md` (`before_agent_callback` skips an agent at one entry: the single-gate shape #1601 targets; nothing to absorb for M0); `universal-agent-activation-research.md` (the agent layer of Solace Agent Mesh) |
| OpenAI Agents SDK | 2026-10-20 | checked | AD-1343 batch A (#1595) Prior Art, `prompts/ad-1343-batch-a-m0-seam-registry-n1-stop-retry.md` (a guardrail tripwire raises an exception the application maps, as `AgentStopped` does; nothing new); `docs/architecture/architecture-review-2026-10-20.md` §7 (guardrail coverage limits: only the first agent's input, not handoffs, not hosted or built-in tools; rejected as the enforcement model); AD-1343 S1 (#1595) Prior Art (guardrail tripwires: refuse before dispatch, not in parallel) |

## Memory, retrieval and knowledge (interval: 180 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| RAGFlow | 2026-11-20 | checked | `ragflow-absorption.md`; BF-984 (#1830) Prior Art, `prompts/bf-984-recall-gate-every-read.md` (a search found nothing on RAGFlow retrieval-time filtering; nothing new) |
| LoCoMo benchmark | 2026-11-26 | passing | `memo-memory-as-a-model-absorption.md` Prior art (from search summaries, not verified against the paper: the adversarial category tests abstention on false premises, already covered by `MemoryAbstentionProbe`; it has no hard-negative distractor arm, so nothing new for AD-1362); first absorbed in `locomo-benchmark-absorption.md` (2026-05-08) |
| Memvid | 2026-10-22 | absorption | `memvid-evaluation.md`; AD-1341 S1 (#1569) Prior Art (append-only frames match the content-hash key; nothing new) |
| AI Meets Brain memory survey (arXiv 2512.23343) | 2026-10-24 | absorption | `agent-memory-survey-absorption.md`; AD-1341 S2 (#1569) Prior Art, `prompts/ad-1341-s2-inherited-label.md` (abstract only; nothing on inheritance labelling) |
| MeMo, Memory as a Model (Quek et al., arXiv 2605.15156; arunv3rma/MeMo, MIT) | 2026-11-26 | absorption | `memo-memory-as-a-model-absorption.md` (the paper HTML, the README, the structured multi-turn loop and its prompts, the synthesis prompts and the negative-sampling scripts, at `a679d322cf77`); drafts for AD-1362 (hard-negative recall trial) and AD-1363 (structured recall protocol). Memory in weights rejected for crew memory (the Captain, 2026-11-26) |
| Governed Collaborative Memory (Cuadros et al., arXiv 2605.04264; selection regimes for shared memory) | 2026-10-25 | absorption | `coral-governed-memory-absorption.md` (read in full); draft amendments for the AD-1336 (#1558) child 8 graduation rule and for keeping declined proposals at intake |

## Protocols and standards (interval: 180 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| AgentSkills.io (`SKILL.md`) | 2026-06-06 | passing | `crew-capability-architecture.md`; adopted for T2 skills (AD-596) |
| MCP Apps | 2026-04-08 | passing | AD-597; `universal-agent-activation-research.md` |
| AG-UI | 2026-12-17 | checked | AD-1433 (#1991) Prior Art, `prompts/ad-1433-eventtype-per-domain-declarations.md` (one `EventType` discriminator documented in categories; nothing to adopt) |

## Isolation and sandboxing (interval: 90 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| Microsoft MXC | 2026-10-15 | checked | AD-1334 (#1556) and AD-1335 (#1557), from the README and the v1.0.0 release notes; the per-backend docs are not yet read (AD-1334, Decision 1). Earlier: AD-995 (#939, 2026-06-13) |

## Speech and voice (interval: 180 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| Kokoro / misaki / HeadTTS / mlx-audio | 2026-12-04 | checked | AD-738g (#1662) Prior Art; S1 contract `prompts/ad-738g-s1-local-kokoro-voice.md`: kokoro-onnx 0.6.1 and its dependencies (phonemizer GPL-3; espeakng-loader bundles espeak-ng with no licence file), model-files-v1.0 hashes from the Hugging Face LFS ids, and that release's `kokoro-v1.0.onnx` has no `duration` output. S3a contract `prompts/ad-738g-s3a-synthesizer-timed-lipsync.md`: release `model-files-v1.1` re-exports the same weights with a `duration` output that kokoro-onnx 0.6.1 reads (`has_timings`, `create_timed`); its asset digests from the GitHub API; HeadTTS's viseme timing offsets (`deltaStart` -10 ms, `deltaEnd` +10 ms). AD-738f S2 contract `prompts/ad-738f-s2-the-voice-catalogue-and-picker.md`: VOICES.md grades of the 28 English voices and the model card's training-data statement (licence per voice) |
| pedalboard (Spotify; VST3 and Audio Unit plug-in host, offline renderer; GPL-3.0) | 2026-11-29 | checked | AD-1378 (#1935) S0, `prompts/ad-1378-s0-music-host-and-note-events.md` sections 3, 4 and 16: 0.9.26 loaded SWAM Violin 3 headless and rendered it offline in the spike (G-B1 to G-B4, G-B7, G-C1); `reset=False` on repeated `process` calls (API reference, first half re-read 2026-11-29); GPL-3.0 with statically linked JUCE 6 and the VST3 SDK, which is why the worker runs in its own venv behind a pipe (`THIRD_PARTY_LICENSES.md`) |
| DawDreamer | 2026-11-29 | checked | the same contract, section 3 (H2): GPL-3.0; the alternative host, not needed once pedalboard passed the spike, so not built |
| mir_eval (note-level transcription metrics) | 2026-11-29 | checked | AD-1378 (#1935) S2, `prompts/ad-1378-s2-the-lesson-loop.md` section 19 (the Architect's check of 2026-11-29): considered, not adopted. S1's comparison (`probos.audio.hearing.compare`) already aligns notes one to one, which is mir_eval's matching rule; S2's onset tolerance is its own (`ONSET_SAME_MS` in `src/probos/skills/violin/progress.py`, 25 ms, S1's onset error on a re-bowed attack); and no F-measure is needed for one phrase |
| Windows MIDI Services | 2026-11-29 | checked | AD-1378 (#1935) S0, `prompts/ad-1378-s0-music-host-and-note-events.md` section 3 (H3): MIT; MIDI out to SWAM's standalone app over a loopback, kept as the fallback if a later SWAM update breaks headless loading; not built |
| librosa (pYIN, YIN, onset detection; ISC) | 2026-11-29 | checked | AD-1378 (#1935) S1, `prompts/ad-1378-s1-hearing-the-violin.md` sections 3 and 16: 1.0.1 (released 2026-11-12) adopted as the engine of the operator-installed hearing worker, in its own venv behind a pipe; its source read for the bin snapping, the frame-length check and parabolic interpolation (YIN refinement within ±50 cents, D2); soxr (LGPL-2.1-or-later) and soundfile's libsndfile (LGPL) are installed unmodified, as the policy allows (`THIRD_PARTY_LICENSES.md`) |
| libf0 (groupmm; pYIN and other F0 trackers) | 2026-11-29 | checked | the same contract, section 3: MIT per the package listing, "other" per the GitHub metadata, and its LICENSE file was not readable (404); considered, not adopted: kept as the fallback if librosa fails the pitch gates, after its licence file is read |
| aubio | 2026-11-29 | checked | the same contract, section 3: GPL-3.0, with YIN but no pYIN and uncertain Windows wheels; rejected, because nothing needs a GPL component out of process |
| LiveKit Agents (turn handling, interruptions) | 2026-12-24 | checked | BF-1025 S2b-2 (#1959) Prior Art, prompts/bf-1025-s2b2-auto-barge-in.md section 14: minimum interruption 0.5 s, false-interruption resume 2 s (deferred), interruption metrics per detection (absorbed as one line per episode); AD-1434 (#2261) Prior Art: agent states |
| Pipecat (Silero VAD analyzer; interruptions) | 2026-12-19 | checked | BF-1025 S2b-2 (#1959) Prior Art: confidence 0.7, and its advice to profile before changing confidence or volume (absorbed: A1 measures before 2b-3 tunes); BF-1025 S2b-4, prompts/bf-1025-s2b4-group-call-barge-in.md section 14: an interruption discards queued output across the pipeline (absorbed: a barge-in ends the whole crew batch) |

## Research lines (interval: 180 days)

| Project | Last reviewed | Depth | Where recorded |
|---|---|---|---|
| MASS multi-agent self-supervision (UC Berkeley, Sakana AI) | 2026-10-11 | absorption | `mass-self-supervision-absorption.md` |
| HyperAgents (arXiv 2603.19461) | 2026-10-15 | absorption | `hyperagents-absorption.md`; drove AD-1338 (#1565), AD-1339 (#1566) and the AD-1299 (#1352) meta-level amendment. Read in part (first 100K of about 179K characters) |
| Diversity scaling in multi-agent systems (Yang et al. arXiv 2602.03794; X-MAS; CAPA, ICML 2025) | 2026-10-17 | absorption | `diversity-scaling-absorption.md`; feeds #1139, AD-1342 (#1582), and later revisions of AD-1327 and AD-1324 |
| Harness-variance studies (Claw-SWE-Bench arXiv 2606.12344; "Don't Blame the LLM" arXiv 2607.03691) | 2026-10-17 | absorption | `diversity-scaling-absorption.md`; AD-1342 (#1582) adapter protocol and version pinning, and AD-1186 (#1123) harness-as-parameter trials |
| Self-evolving harnesses (Live-SWE-agent arXiv 2511.13646; HarnessX arXiv 2606.14249) | 2026-10-17 | absorption | `self-evolving-harness-absorption.md` (abstracts only; papers, not a harness product, so 180 days); AD-1338 (#1565) in-task tool promotion, AD-1299 (#1352) trace-driven meta-level adaptation |
| Skill-library selection and lifecycle (Dynamic Agent Skills survey arXiv 2607.10113; SkillRouter arXiv 2603.22455; SkillSeek arXiv 2609.38822) | 2026-10-17 | absorption | `self-evolving-harness-absorption.md` (abstracts only); AD-1338 (#1565) selection as a measured service, and AD-1186 (#1123) for the selection-accuracy trial |
| Harness² recursive harness improvement (Google Research, arXiv 2610.14224; google-research/harness2) | 2026-10-18 | absorption | `harness2-absorption.md` (first 100K of about 169K characters); AD-1299 (#1352) matched probes, scoped editors and frozen-during-run library, AD-1338 (#1565) evidence-carrying lesson records and start-from-base reuse |
| Microduck (Pollen Robotics; physical embodiment, MuJoCo twin `duck-sim`) | 2026-10-23 | absorption | `microduck-embodiment-absorption.md` (README, cheatsheet, simulation design read); AD-1348 (#1630, paused), AD-1342 (#1582), AD-1186 (#1123) |
| CORAL multi-agent evolution (arXiv 2604.01658; Human-Agent-Society/CORAL) | 2026-10-25 | absorption | `coral-governed-memory-absorption.md` (project page, README, paper HTML to about 100K of 119K characters); draft AD-1290 (#1337) amendment: reflection checkpoints and an attempts ledger |
| ImpossibleBench (reward hacking in coding agents, arXiv 2510.20270) | 2026-10-16 | checked | BF-898 (#1563) Prior art, `prompts/bf-898-fix-loop-grader-protection.md` (coding agents passing tests that contradict the specification) |

A *passing* row is a weak signal: the project was named, not examined. When an AD's problem is the one a passing project addresses, treat the row as *never*.
