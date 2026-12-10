# ProbOS — Claude Code Instructions

The repository's shared standing orders live in `.github/copilot-instructions.md`; the orchestration procedure (delegation, waiting, Backlog Burn-Down, Delegated AD Execution, the gate, push and closure) lives in `.github/agents/orchestrator.agent.md`. Read the first at the start of every session, and the second too when this session orchestrates the queue; both apply to Claude Code exactly as they do to Copilot. This file only adds what Claude Code needs on top of them: the subagent workflow and the Claude Code equivalents of Copilot-only mechanics. Where they disagree on anything else, those two files win.

For current state (latest AD/BF, test counts, what's next) read `PROGRESS.md` and `DECISIONS.md`.

## Subagents

| Agent | File | Model | Role |
|---|---|---|---|
| `claude-architect` | `.claude/agents/claude-architect.md` | Opus 5.5 | Drafts and reviews build prompts, triages failures, makes architectural decisions, updates trackers. Does not write production code. |
| `claude-builder` | `.claude/agents/claude-builder.md` | Sonnet 5.5 | Executes one build prompt from `prompts/`: code, focused tests, section audit, tracker updates. Makes no architectural decisions. |
| `claude-diff-reviewer` | `.claude/agents/claude-diff-reviewer.md` | Haiku 5.5 | Adversarial pre-commit review: does the next component accept this change? Read-only. |

`.gitignore` excludes `.claude/`; these agent files are force-added. Add new agent files with `git add -f`.

## Workflow (one issue or slice, or a batch of up to three coupled ones)

1. **Architect** drafts or reviews the build prompt in `prompts/` (verify-first, grep evidence, AD/BF number via `scripts/ad_ceiling.py`).
2. **Builder** implements it section by section, running only the **focused tests** for each changed slice and its immediate consumers. No full suite. The main session does not re-run each milestone's tests; it runs one consolidated focused check on each frozen candidate (**Gate, Batch and Push**, `.github/agents/orchestrator.agent.md`).
3. **Diff Reviewer** reviews the staged or working-tree diff. Tell it what the change claims to do and name the consumer that must accept it. Repair its findings before committing; anything that would break the next run is a blocker. A repair round re-reviews the delta unless it changes a shared contract (Adversarial Review Before Every Commit). Which findings to fix and the stop after round three: **Review Rounds and Progress** (`.github/agents/orchestrator.agent.md`).
4. **Commit locally** — each slice or issue separately, after the pre-commit deletion check (`git diff --cached --stat`; stop on any unexpected file with more than 200 deletions). Never `git add -A`.
5. **Broad gate, once** for the issue or batch (slices of one AD, or up to three coupled issues: **Batched execution**, `.github/agents/orchestrator.agent.md`): `scripts/run_test_gate.py --label <issue-or-wave> --receipt logs/gates/<issue-or-wave>.receipt.json`. Always pass `--receipt`: without it the gate writes no receipt and the run does not count as evidence. Merge the base branch into the work *before* this step, not after — a base that moves after the gate invalidates it. It refuses an index that differs from `HEAD`, which is why step 4 comes first. The main session runs it, not the Builder. A change after the gate invalidates it — rerun.
   Its worker count: **Gate workers** in `.github/agents/orchestrator.agent.md`.
   Whether it adds `--select`, and what a selected run's receipt may advance: **Selected gate status** and **Selected gate** in the same file (AD-1391); until that line reads in effect, the gate is the full one above.
6. **Push and verify closure** only after a green gate: one PR for the batch, then every issue or parent checklist it closes. A merge into main waits on `scripts/nightly_status.py --check-merge` (**Nightly merge freeze** in `.github/agents/orchestrator.agent.md`).

If the Builder hits a hard stop, hand its report to the Architect for triage; relay any question that needs the Captain. (This is the all-Claude workflow; under the split workflow below, the Copilot orchestrator calls the Architect itself.)

## Split workflow (Claude Architect, Copilot build)

An alternative to the all-Claude workflow above, for when the build and gate run under the Copilot orchestrator:

1. **`claude-architect`** drafts or reviews the build prompt and saves it in `prompts/`, with its dated **Verified Against Codebase** section and its **Drafted by** / **Revised by** provenance line (see `.claude/agents/claude-architect.md`, Prompt Drafting Standards). It does not build, review the diff or run the gate.
2. **The Copilot orchestrator builds it.** The Copilot Builder, the GPT-6.1 Sol Diff Reviewer and the single receipted broad gate run there, per `.github/agents/orchestrator.agent.md`, selected as **ProbOS Orchestrator** in the agent picker.
3. **The orchestrator calls `claude-architect` itself** for every Architect step — drafting, option ranking, hard-stop and test-failure triage — through `scripts/claude_architect.py`, which runs the Claude Code CLI headless (`claude -p --agent claude-architect --model claude-opus-5-5`) on the Captain's claude.ai login. No relay by the Captain is needed. The script refuses to run unless the CLI is logged in through claude.ai with no API-key, token, non-official base-URL, profile or provider variable set (environment or settings `env` block); the Copilot `Architect` is the reported fallback.

The Captain can still run `claude-architect` directly from a Claude Code session; the prompt and provenance rules are the same. Headless runs log their raw JSON to `logs/architect/` (gitignored).

Use `claude-architect` for this role. The Copilot `Architect` and `Builder` definitions also live (gitignored) in `.claude/agents/` and are not for use from Claude Code. To list the prompts `claude-architect` touched: `git grep -l -E "^\*\*(Drafted|Revised) by:\*\* .claude-architect." -- prompts/`.

## Claude Code equivalents of Copilot-only rules

**Running a subagent when the next step needs the result** (Copilot `mode: "sync"`): launch it with `run_in_background: false`. A failure then comes back as the tool result and is handled at once.

**Watchdog for background agents** (Copilot `Start-Sleep` + `read_agent`): never end a turn waiting on a background agent without a watchdog. Start a background Bash command such as `sleep 900` (`run_in_background: true`), then end the turn: the agent's completion notification or the sleep's exit, whichever comes first, wakes the idle session. While a background agent is running, never block in the foreground on a background command or its watchdog for more than 60 seconds; a blocking wait delays the resume past the completion (a sync delegation returns when it completes, so it is not covered). On wake, check the agent: if it failed, recover at once; if it is still running, start another `sleep`. Report a failure by when it happened, not by elapsed time since launch.

**Overlap with read-only preparation** (Delegation and Waiting, `.github/agents/orchestrator.agent.md`): launch the next item's `claude-architect` consult with `run_in_background: true` before the current item's foreground wait (a sync Diff Reviewer, a CI watch), and read it when that wait returns if it has finished (otherwise after the current item's closure steps). Change nothing for that item until the current one is merged or parked.

**Reviewer model independence.** The Copilot `Diff Reviewer` runs on a GPT model (`gpt-6.1-sol`, passed explicitly on each call) so the reviewer is a different model family from a Claude author. Claude Code subagents run Claude models only, so `claude-diff-reviewer` runs Haiku against a Sonnet Builder: a fresh read, not a different family. For security, data-integrity or other high-risk changes, also run the Copilot `Diff Reviewer` (`.github/agents/diff-reviewer.agent.md`). Brief either reviewer with properties to verify, not attack scenarios.

**Claims** (**Claims** in `.github/agents/orchestrator.agent.md`): a Claude Code session that runs the queue claims, heartbeats and releases issues with `scripts/issue_claim.py`, under the lane name its Captain's direction gives it (`main` when it takes the main lane's queue).

## Environment

The test commands in `.github/agents/orchestrator.agent.md` and `docs/development/engineering-principles.md` use the Captain's Windows paths (`d:/ProbOS/.venv/Scripts/...`). In any other environment (Linux, a cloud session), use the interpreter that environment has and say which one you used. The running vessel's data lives under `%LOCALAPPDATA%\ProbOS\data` on the Captain's machine; live-system claims must come from the live system, never from the repo's `data/`.
