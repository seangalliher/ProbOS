# AD-1335 -- the Copilot build session runs its tests in an isolated container, and its texts are masked

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-29
**Revised by:** `claude-architect` (Opus 5.6), 2026-12-29, again 2026-12-29 and again 2026-12-29

Design: suspect: contract 2.4, "The sandbox builds its own gate". That gives the policy a second owner, which AD-1328's two censuses forbid (S1 `:1193`, S2a `:411`), and the contract named neither. 2.4 now takes the runtime's one gate, so what is built below does not repeat the choice. The container lifecycle (2.5), decided a second time once already, holds: review round 3 found no P1 and verified every earlier lifecycle finding.

**Status:** ready to build. **Issues:** #1557 (this slice ends it) and #1820 (the Copilot half of `ad-1337 R29`, and `ad-1337 R33`; #1820 stays open).
**Number:** AD-1335, the issue's own. None allocated.
**Dependencies:** AD-1337 slice 6, which merges first.
**Base:** `G:\tmp\arch-oracle-1557`, commit `ff407c845`. Line numbers are readings of that tree; the blocks go by text.
**Size:** 1 new product file, 8 changed ones, 1 new test file (83 cases), 11 existing test files, the image's three files, `pyproject.toml` and one line of `uv.lock`, four generated or measured baselines, the trackers and the ledger pair.
**Not run.** The author ran no test, probe or mutant, and imported nothing. Each "red before" and mutant result is read from the code; your run is the first measurement. No Docker daemon is assumed: every test uses a stand-in backend or a stand-in `docker` process.

## 1. Problem

1. **A visiting build session cannot run its own tests.** BF-896 denies every shell request (`copilot_adapter.py:297-325`), because the SDK runs an approved one on the host. The session writes code blind.
2. **The container backend exists and nothing uses it** (`container_sandbox.py:218`; its dormant row names AD-1335). As written it could not be used here: its default network is `bridge`, a run has no name and no kill step, so a timeout leaves the container running with the directory mounted (`:251-275`), all output is held in memory without a limit, and a missing image is pulled from a public registry, which is `docker run`'s default.
3. **The session's texts pass no mask.** The prompt holds whole file contents (`copilot_adapter.py:689-700`) and seven handlers return source or status text (`:604-654`). This is `ad-1337 R29`.
4. **On the queued route no mask is possible at all** (R33): `build_dispatcher.py:208` builds the adapter without a runtime, so slice 6's guidance mask finds no masker there.

## 2. Decisions

**2.1 The masker for the build routes.** The dispatcher is built in Phase 1 (`structural_services.py:126`) and the masker in finalize (`finalize.py:6257`), so it cannot be a constructor argument.

| Rank | Option | Verdict |
|---|---|---|
| 1 | `BuildDispatcher.set_visiting_session(secret_masker=, sandboxes=)`, called by finalize, as `set_admission` is late-bound | **chosen** |
| 2 | pass the runtime to the adapter | also adds the `system_self_model` tool and changes the read policy of `standing_orders_lookup` |
| 3 | a callable that looks the masker up at each build | one more indirection; the masker is set once |
| 4 | a constructor argument | the masker does not exist yet |

- The adapter uses the masker it is given, else its runtime's. `builder.py:2447` passes a runtime, so that route is masked too.
- With no masker the prompt, the handlers and the replies are what they were.
- The session waits for the masker's startup priming, as a tool call does. The executor's helper for that is private, so the adapter has its own three lines.
- The finished prompt gets one pass over its whole text. That is enough: `_build_prompt` cuts and escapes nothing. A failed pass opens no session.
- The wrapper masks each handler's reply once (one `mask_text` call). A sandbox reply was already masked whole inside `run_command`, where `mask_before_cut` calls `mask_text` once, and a second time when the first call found a value. So one sandbox reply costs two `mask_text` calls, or three when its output held a known value. A failed pass sends `MASKING_FAILED_TEXT`. The SDK sends the text of a handler's exception to the model, so with a masker an exception is answered with its type name only.
- **`commands_llm.py:110` needs no masker.** It calls `start`, `list_available_models` and `stop`, and nothing else, so it makes no prompt, tool or session (`test_the_models_command_opens_no_session`).

**2.2 The tool.** `run_in_sandbox` takes one string, `command`. The session cannot name a timeout, an image, a network, a mount or a variable. It is one more entry of the adapter's `tools` list, so BF-896's handler approves it by name as a `custom-tool`. That handler does not change: a `shell` request is denied with the flag on and off, because an approval would run it on the host.

**2.3 Which backend counts.**

| Rank | Option | Verdict |
|---|---|---|
| 1 | a backend whose `isolated` is `True` and whose outcome says `isolated`; in production Docker when its CLI is on PATH, looked up at each command; else a refusal | **chosen** |
| 2 | `get_container_sandbox()` | falls back to the host |
| 3 | wait for MXC (AD-1334) | the issue names it second; it can be added behind the same test later |

The request always says: `egress_policy="none"`, `pull="never"`, `entrypoint="/bin/sh"`, the session directory as the one mount, the twelve fixed variables below, and on a POSIX host the ship's own user and group, because `mkdtemp` makes the directory private to that user and the image's user is 1500. The entrypoint is replaced because the image's own one runs `pip install` for each line of `/workspace/requirements.txt`, which the policy never judged. A stand-in backend needs `name`, `isolated` and `async run(ContainerExec) -> CommandOutcome`.

**The container's environment.** Docker's client adds the proxy settings of its own configuration file to every container it starts, and Docker's page warns that those URLs can hold credentials. For each of five settings it writes an upper-case and a lower-case name, but only a name the call has not set.

| Rank | Option | Verdict |
|---|---|---|
| 1 | the request sets each of the ten names to an empty value | **chosen**: `-e NAME=` is a set name, so the client adds nothing |
| 2 | a clean `DOCKER_CONFIG` directory for the client | the operator's contexts and `currentContext` live there, so the client could talk to another daemon or to none |
| 3 | the bare names (`-e NAME`) | the client then copies the value of its own environment, which is the operator's: worse than nothing |
| 4 | the backend sets them for every caller | changes a dormant caller's arguments for no gain |

The variables are `PYTHONDONTWRITEBYTECODE=1`, `PYTEST_ADDOPTS=-p no:cacheprovider`, and, empty, `HTTP_PROXY`, `HTTPS_PROXY`, `FTP_PROXY`, `NO_PROXY`, `ALL_PROXY` and the same five in lower case. They are in the request (`_CONTAINER_ENV`), so neither backend changes for another caller. The container has no network, so an operator behind a proxy loses nothing. `test_a_command_sees_only_the_session_directory` pins the request and `test_the_docker_arguments_of_a_command` the arguments, each against a written-out list.

**2.4 The command policy.** `command_gate.py` gets the call site `build_sandbox`, whose dialect is `posix` on every platform: the shell is the container's. It is **not** added to `CALL_SITES`: `serving_dialects("win32")` would then self-test every rule under `posix` too, and an operator's Windows policy could stop startup with this flag off. The sandbox judges through the runtime's one gate and builds none. With the flag on, and only then, `make_build_sandboxes` asks that gate to load the policy under `posix` too (`CommandPolicyGate.prepare`); on a Linux or macOS host it is loaded already. If a rule fails the self-test under `posix`, `prepare` stores nothing and answers False, so every command is refused and startup goes on. If judging raises, that command is refused. Two kinds of rule pass on Windows and fail there, both `allow` rules: one with an example that needs Windows' case folding (`allow dir` with the example `DIR /w`, since `posix` compares an allowed program as written), and one whose `host_executable` names only Windows paths. A `forbid` or `escalate` rule matches its program in any case under every dialect, so its example holds. The probe of section 10 shows all three. `forbid` and `escalate` refuse before a backend is looked up. An `escalate` files nothing; its reply ends with the first 16 characters of the command's canonical key. `search_path` is None: a host lookup would name the wrong program, so a rule pinned to a program path does not admit a bare name.

*Who owns the policy.* AD-1328 allows one construction of `CommandPolicyGate` under `src/probos`, in `ProbOSRuntime.__init__`, and no use of the policy's module or its names outside the gate's file. Two censuses hold that (section 7), and neither file changes here.

| Rank | Option | Verdict |
|---|---|---|
| 1 | a method of the runtime's gate that loads the policy for one more call site | **chosen**: one gate, one configuration and one digest; the gate already keeps one policy for each dialect |
| 2 | a gate of the sandbox's own, named as an exception in both censuses | weakens a recorded rule, and two copies of the policy could differ |
| 3 | a second gate, built in the runtime | still two constructions |
| 4 | `build_sandbox` in `CALL_SITES` | a Windows policy could stop startup with the flag off |

- `prepare` changes nothing for the other dialects, so the verdicts of the two shell sites stay what they were. The constructor, `judge`, `dialects`, `CALL_SITES` and `serving_dialects` do not change.
- **A second call** answers True without building anything when the policy is loaded, or when there are no rules. After a failure it tests the rules again, logs the warning again and answers False again.
- **It takes no lock.** Finalize calls it once, on the event loop, before the dispatcher has a sandbox to open. The shell sites may already judge by then. That is safe on any thread: `prepare` adds one finished entry to a dictionary, under a key that no other site uses on that host, and `judge` looks up one key and walks over nothing. `self_test_reports` does walk over the dictionary; no code in `src` reads it (section 11).
- The gate is `None` only for a runtime without one, which is a test's stand-in. Every command is then refused.

**2.5 Bounds.** Five fields of `ExecutionConfig`:

| Field | Default | Range |
|---|---|---|
| `build_sandbox_enabled` | `False` | |
| `build_sandbox_max_commands` (a session) | 20 | 1 to 200 |
| `build_sandbox_command_timeout_seconds` (from the moment the sandbox hands the command to the backend, so with the making and the start of its container) | 60 | above 0, to 600 |
| `build_sandbox_max_seconds` (time of a session's commands together, with docker's removals) | 180 | above 0, to 3600 |
| `build_sandbox_max_output_bytes` (both streams of one command) | 1 MiB | 1 KiB to 16 MiB |

- A session is 300 s (`build_dispatcher.py:48`). One command runs at a time; the SDK can ask for several.

*The three calls of a command.* The backend makes a container under a name nobody else has (`docker create --name probos-sandbox-<uuid>`), starts it and reads its output (`docker start --attach`), and removes it by that name, with its anonymous volumes (`docker rm --volumes`, since `docker run --rm` would have removed those too; a named volume and the session directory are not touched). When the command's time or output is over, or its caller stops it, the backend kills the client of the second call and removes by force.

| Rank | Option | Calls | Verdict |
|---|---|---|---|
| 1 | `create`, `start --attach`, `rm` | 3 | **chosen**: the first call says whether there is a container and runs nothing; the last one proves that it is gone |
| 2 | `docker run --cidfile` without `--rm`, then `rm` | 3, one a question before the launch | the same proof, with a file to keep and to read |
| 3 | `docker run --rm` with the connection pinned, then `rm` | 4 | a run that ends as it should leaves nothing to remove, so "not there" must stay a proof |
| 4 | `docker run --detach`, then `wait`, `logs` and `rm` | 4 | the output goes to the daemon's log on disk, where the limit on output does not reach it |
| 5 | Docker's HTTP interface over one connection | none | a new dependency, and the operator's contexts would need a reader of our own |

*What proves that a container is gone.*

| Rank | Option | Verdict |
|---|---|---|
| 1 | its removal: `docker rm` ends with 0 and prints its name | **chosen**: only the daemon that made the container can report that, whichever daemon the client talks to by then. Every other answer, "no such container" among them, is not a confirmation |
| 2 | pin the context: ask its name once, then `docker --context NAME` on each call | "not there" stays a proof, now of that context. One more call for each command. A name does not pin an address: `docker context update` changes it, and on Docker Desktop for Windows the operator can switch which daemon the CLI talks to |
| 3 | the same with `DOCKER_CONTEXT` in the environment | as 2, and less certain: Docker's page says that it overrides `DOCKER_HOST`, and the source of v27.5.1 lets `DOCKER_HOST` win. The `--context` flag wins in both |
| 4 | the same with `--host` and the context's address | loses the context's TLS files |
| 5 | a private copy of the client's configuration directory | copies the operator's keys and registry logins |
| 6 | the daemon's identity before and after (`docker info`) | two more calls, to make a proof of an absence |
| 7 | record the limit | an operator's ordinary action would let the host read a directory that a container can still write |
| 8 | the client's exit code | not a proof: an error of the attached stream is returned before the exit status is read, after the container was started |

- **The operator's Docker connection.** ProbOS sets and overrides nothing. Each call gets the ship's own environment, so `DOCKER_HOST`, `DOCKER_CONTEXT` and the active context mean what they mean to the operator's own `docker`. Nothing has to be looked up, so nothing can fail to be found.
- **A switch of the daemon during a command** ends that build as failed, with a WARNING that names the container. The container stays on the daemon that made it: it runs until its command ends and is then left there, stopped. A switch between the first call and the second ends the build the same way, although nothing ran.
- A command that ended by itself is removed without force first, which docker refuses for a container that still runs. If it takes force, the client had ended first. That run is reported as `ended`, with "docker's client ended before its container did" and without its partial output.
- **A docker that makes no container** (its daemon is not running, the image is missing, the mount is refused) has started nothing. The command is refused, docker's own error goes to the ship's log, and the build goes on.
- Cost: three `docker` calls for each command, four when the first removal does not succeed. Their time was not measured. Without `--rm`, a ProbOS that dies during a command leaves its container on the daemon: `docker ps -a --filter name=probos-sandbox-` lists it.

*One deadline.*

| Rank | Option | Verdict |
|---|---|---|
| 1 | one absolute time for a command (`ContainerExec.deadline`), set when the sandbox hands it over: that moment plus the smaller of the command's limit and what the session has left | **chosen**: making, starting and running the container all end there, so none of them can add to another |
| 2 | a time of its own for each step | each step is within its limit and their sum is not |
| 3 | an allowance for the start of the container | the limit is then not what the field says |

- Making the container is stopped at the deadline. If the time is over once the container is made, it is not started: the command is refused with "its time was over before docker could start it", its record has the state `not_isolated`, and its seconds count for the session.
- After the deadline the Docker backend needs at most 40.1 s: one look at the clock (0.1 s), then either two removals of 15 s or 5 s after the kill and one removal of 15 s, then 10 s for its two readers. The sandbox grants 45 s (`CLEANUP_SECONDS`).
- **The bound: when a backend never answers, `run_command` returns at most the command's seconds plus 45 s (105 s with the defaults) after the sandbox handed it the command.** The bound is the sandbox's own and rests on nothing the backend does. `close` waits up to the same moment, and never more than 45 s from its own start.
- **What the bound does not count:** the wait for an earlier command of the same session, before it, and the masking of the reply, after it. The wrapper of 2.1 masks each reply on the event loop's shared worker threads without a time limit, and `run_command` masks a finished command's output on the same threads. While those threads are busy, for instance with a docker call that the sandbox has given up on, the SDK's call is held longer than the bound says. Section 13 records it.
- A cold start comes out of the command's 60 s. An operator whose daemon is slow raises the field. How long a cold start takes here was not measured.
- A session's total can be passed by at most the 45 s after the deadline of its last command.
- **A container that is not confirmed gone ends the sandbox and fails the build.** The scan reads the directory the container could still write.
- The scan runs after the sandbox has ended. With a sandbox it skips an entry that leads out of the session directory: a container can make a link, and a host-side read would follow it into a commit.
- Output is masked whole and then cut to its first 5,000 and last 15,000 characters. An ended command's output is not shown.
- `pytest==9.0.3` and `pytest-asyncio==1.3.0` go in the image, the versions `uv.lock` has. A pull request that changes that directory builds the image in CI.
- **Partial tree.** The container sees the build's own files. ProbOS is not in the image, so a test that imports another `probos` module cannot run there. The tool's description says so. `execute_approved_build` still runs the targeted tests in the worktree.

**2.6 Evidence.** One record for each command that a policy judged, with its build, number, tier (the backend's name or `none`), policy record, state, exit code, time, output size, and the command's digest and length. No command text. It goes to `QueuedBuild.sandbox_commands`, shown by `GET /api/build/queue`, and to the audit log as `build_sandbox_command`, whose parent is `build_id`. A failing audit write is logged and does not fail the command; a build with no audit log logs one WARNING. A malformed call, and a call past a session cap or after the session, leaves no record: nothing ran and nothing was judged. AD-1224's sink records the tool calls of an agent's run, and this session has no agent run, so it is not used.

**2.7 The SDK range.** `>=0.1.30,<0.2` in `pyproject.toml`, and the same range in the one `requires-dist` line of `uv.lock` (`:2997`). No locked version moves. It stays in this slice: it only narrows a range that the lock already meets.

**2.8 One slice.** It holds in one slice and ends #1557. If a review asks for a split: first 2.1 (it ends R33 and the Copilot half of R29), then the rest, which ends #1557.

**Heavier designs not taken.** Approving shell requests under a hook (the SDK would still run them on the host); a long-lived container a session reuses (state between commands, a second lifecycle); mounting the worktree (the session could change the repository); copying all of ProbOS into the image (a second build of ProbOS to keep current).

## 3. Return-path table

| # | Event | The session gets | Evidence | Shown by (T-1) |
|---|---|---|---|---|
| 1 | flag off | today's tools, instructions and denial | none | `test_with_the_flag_off_the_session_is_what_it_was` |
| 2 | a shell request, flag on | denied | none | `test_a_shell_request_stays_denied_with_a_sandbox` |
| 3 | a command ends by itself | exit code and masked output | `completed` | `test_a_command_sees_only_the_session_directory`, `test_a_queued_build_runs_its_tests_and_then_commits` |
| 4 | no isolating backend | `NO_BACKEND` | `refused_no_backend` | `test_without_an_isolating_backend_nothing_runs` |
| 5 | the policy forbids or escalates | the policy's refusal | `refused_policy` | `test_the_policy_refuses_before_any_backend`, `test_finalize_hands_the_sandbox_the_runtimes_gate` |
| 6 | the policy cannot judge | `COMMAND_POLICY_UNAVAILABLE_MESSAGE` | `refused_policy_unavailable` | `test_a_policy_that_cannot_judge_refuses_every_command` |
| 7 | time or output over | "The command was ended: ..." | `ended` | `test_an_ended_command_says_why`, `test_a_docker_run_past_its_bounds_is_ended`, `test_a_docker_run_ends_at_its_own_limit` |
| 8 | a cap of the session reached | the cap's text | none | `test_the_count_cap`, `test_the_seconds_cap` |
| 9 | the backend never answers, or its container may still run (also: the daemon was switched) | `NOT_CONFIRMED`; later calls `SESSION_ENDED`; the build fails | `not_confirmed` | `test_a_backend_that_never_answers`, `test_a_call_is_held_no_longer_than_it_says`, `test_a_container_that_may_still_run_fails_the_build` |
| 10 | the outcome says it was not isolated | "not run in an isolated container" | `not_isolated` | `test_an_outcome_that_was_not_isolated_shows_no_output` |
| 11 | masking the output fails | the exit code and `MASKING_FAILED_TEXT` | `completed` | `test_a_failed_pass_withholds_the_output` |
| 12 | the session ends while a command runs | the command is ended, then the scan | `ended` | `test_a_command_still_running_at_the_end_is_ended_before_the_scan` |
| 13 | a malformed call | `BAD_COMMAND` | none | `test_a_malformed_call_runs_nothing` |
| 14 | the prompt or a handler's reply with a known value | the placeholder | one WARNING with labels | `test_the_prompt_and_the_replies_are_masked` |
| 15 | masking the prompt fails | no session; the build fails | the build's error | `test_a_failed_pass_opens_no_session` |
| 16 | docker makes no container | "not run in an isolated container: docker made no container for it, so nothing was started"; the build goes on | `not_isolated`; docker's error in the ship's log | `test_a_docker_that_makes_no_container_starts_nothing` |
| 17 | docker's client ends while its container still runs | "The command was ended: docker's client ended before its container did" | `ended`; row 9 if the removal is not confirmed | `test_a_docker_client_that_ends_before_its_container`, `test_a_container_that_may_still_run_fails_the_build` (docker) |
| 18 | the time is over before the container is started | "not run in an isolated container: its time was over before docker could start it" | `not_isolated` | `test_a_command_does_not_start_when_its_session_is_over`, `test_a_run_that_is_over_before_it_begins_asks_docker_nothing` |
| 19 | docker's client cannot be started, or a reader of its output cannot be started | with a client: "The command was ended: docker's process could not be run (...)"; without: "not run in an isolated container: ..." | `ended` or `not_isolated` | `test_a_run_that_fails_after_its_container_was_made` |

**Acceptance of #1557.**

| Line | Test |
|---|---|
| flag off as BF-896 (golden) | row 1; `test_bf896_session_permission_handler` unchanged |
| flag on: only the session directory mounted, output returned | row 3; `test_the_docker_arguments_of_a_command` |
| no isolating backend: refused, no host process | row 4, which asserts that no process API was called |
| deny or escalate before any backend | rows 5 and 6 |
| caps end with a clear error | rows 7, 8, 9 and 18 |
| one test across the seam | `test_a_queued_build_runs_its_tests_and_then_commits` (both cases) |
| output masked | the same test plants a stored value; `test_output_is_masked_before_it_is_cut` |
| Engineering Principles | section 9 |

**Limits.** The masker matches whole forms. A command that prints a value in another encoding, or in pieces, shows it. The container has no network, and the files it writes are bounded by the host's disk only. An output pipe whose read fails ends that stream early: the error is logged at debug level, and a command that ended by itself is still recorded as `completed` and shows the part that was read. Masking a reply has no time limit (2.5). Section 13 records the last two.

## 4. Operation order and commits

1. **C0**: this contract.
2. **F0** (scratch): T-1 on the base with U-1 to U-4 only. For the red-before readings.
3. **C1**: U-1 to U-15, T-1 to T-12, then the generators:
   `scripts/gen_config_reference.py`; `scripts/check_config_facade.py --update-baseline`; `scripts/check_config_profiles.py --update-baseline`; `python -P scripts/check_dormant_classes.py --update-baseline`. Keep the row of `InProcessContainerSandbox`. Body: `Refs #1557. Refs #1820.`
4. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**May not:** change `builder_paths.py`, `build_session_permission_handler`, `_permission_verdict`, `CALL_SITES`, `InProcessContainerSandbox.run` or `config/system.yaml`; change an existing method of `CommandPolicyGate`, or any `tests/test_ad1328_*` file; move any locked version; change `tests/fixtures/ad1152_agentic_off_golden.json`; name `InProcessContainerSandbox` or `get_container_sandbox` in another `src` module.
**Hard stops:** a SEARCH text that does not stand exactly once; `uv lock --check` failing or wanting a second line; an existing test outside section 7's census that needs a change; `CopilotBuilderAdapter` above 500 lines; a T-1 case that differs from section 5.

## 5. Tests

The red-before tree is section 4's F0. There `BuildDispatcher` has no `set_visiting_session`, finalize has no `_wire_visiting_sessions`, and the adapter takes no `secret_masker`.

| T-1 case | On F0 |
|---|---|
| `test_with_the_flag_off_the_session_is_what_it_was` | **red** |
| `test_a_shell_request_stays_denied_with_a_sandbox` | **red** |
| `test_a_queued_build_runs_its_tests_and_then_commits` (2) | **red** |
| `test_a_command_still_running_at_the_end_is_ended_before_the_scan` | **red** |
| `test_a_container_that_may_still_run_fails_the_build` (2) | **red** |
| `test_a_link_out_of_the_session_directory_is_not_read` | **red** |
| `test_the_prompt_and_the_replies_are_masked` (3) | **red** |
| `test_a_failed_pass_opens_no_session` | **red** |
| `test_the_session_waits_for_the_priming` | **red** |
| `test_finalize_hands_the_dispatcher_its_masker_and_sandboxes` | **red** |
| `test_finalize_hands_the_sandbox_the_runtimes_gate` | **red**: finalize has no `_wire_visiting_sessions` there |
| `test_the_queue_route_shows_the_records` | **red** |
| `test_the_sdk_range_is_capped_and_locked` | **red** |
| `test_the_models_command_opens_no_session` | passes: it pins today's reach |
| `test_a_command_sees_only_the_session_directory` | passes: U-1 to U-4 |
| `test_without_an_isolating_backend_nothing_runs` (3) | passes |
| `test_the_policy_refuses_before_any_backend` (2) | passes |
| `test_the_sandbox_dialect_is_posix_on_every_platform` | passes |
| `test_a_policy_that_cannot_judge_refuses_every_command` (2) | passes: U-2 and U-4 |
| `test_preparing_a_site_leaves_the_shells_as_they_were` (2), `test_preparing_a_site_without_rules_builds_no_policy` | pass: `prepare` is in U-2, which F0 contains |
| `test_the_count_cap`, `test_the_seconds_cap`, `test_commands_run_one_at_a_time` | pass |
| `test_an_ended_command_says_why`, `test_a_backend_that_never_answers`, `test_a_backend_that_raises` | pass |
| `test_a_call_is_held_no_longer_than_it_says` (2) | passes: U-4 |
| `test_an_outcome_that_was_not_isolated_shows_no_output`, `test_a_malformed_call_runs_nothing` (5) | pass |
| `test_output_is_masked_before_it_is_cut`, `test_a_failed_pass_withholds_the_output` | pass |
| `test_each_command_leaves_a_record_without_its_text`, `test_an_audit_log_that_fails_or_is_absent` (2) | pass |
| `test_the_docker_arguments_of_a_command` | passes: U-3 and U-4 |
| `test_a_docker_run_returns_both_streams`, `test_a_docker_run_past_its_bounds_is_ended` (3), `test_output_over_the_limit_of_a_finished_run` | pass |
| `test_a_docker_run_ends_at_its_own_limit` (2), `test_a_docker_client_that_ends_before_its_container`, `test_a_docker_that_makes_no_container_starts_nothing` (2) | pass: U-3 |
| `test_a_command_does_not_start_when_its_session_is_over`, `test_a_run_that_is_over_before_it_begins_asks_docker_nothing` (2) | pass: U-3 and U-4 |
| `test_a_run_that_fails_after_its_container_was_made` (2), `test_docker_ends_a_run_within_the_time_it_is_given` (3) | pass: U-3 and U-4 |
| `test_a_cancelled_docker_run_removes_its_container`, `test_whether_a_container_is_gone` (8), `test_a_docker_cli_that_does_not_start` | pass |
| `test_the_bounds_of_the_fields` (5) | pass |

Forty-nine functions, 83 cases: 17 red, 66 green. The green ones test U-1 to U-4 themselves, which F0 contains, and say nothing about the wiring.

One of them, `test_the_models_command_opens_no_session`, pins what must stay as it is, so by design it passes with and without this change.

T-1's gates are a Windows host's (`platform="win32"`), whatever the host is, because a Linux host's gate has the `posix` policy from the start and would hide a missing `prepare`.

**T-12** is not in the table above. It edits six functions, six nodes, of a file of 19 nodes: each passes a name to `_build_args` and keeps its assertions. With U-3 they pass, so on F0 too. On the base they would fail, because `_build_args` takes one argument there.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks of section 8. A function in Red goes red in at least one case. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/security/build_sandbox.py` | `if getattr(backend, "isolated", False) is not True:` | `if backend is None:` | `test_without_an_isolating_backend_nothing_runs` |
| M2 | `src/probos/security/build_sandbox.py` | `egress_policy="none",` | `egress_policy="bridge",` | `test_a_command_sees_only_the_session_directory`, `test_the_docker_arguments_of_a_command` |
| M3 | `src/probos/security/build_sandbox.py` | `pull="never",` | `pull="missing",` | `test_a_command_sees_only_the_session_directory`, `test_the_docker_arguments_of_a_command` |
| M4 | `src/probos/security/build_sandbox.py` | `entrypoint="/bin/sh",` | `entrypoint=None,` | `test_a_command_sees_only_the_session_directory`, `test_the_docker_arguments_of_a_command` |
| M5 | `src/probos/security/build_sandbox.py` | `if verdict.runs:` | `if verdict.decision != "forbid":` | `test_the_policy_refuses_before_any_backend` |
| M6 | `src/probos/execution/command_gate.py` | `if site == "build_sandbox":` | `if site == "build_sandbox" and platform != "win32":` | `test_the_sandbox_dialect_is_posix_on_every_platform` |
| M7 | `src/probos/security/build_sandbox.py` | `if self._count >= config.build_sandbox_max_commands:` | `if False:` | `test_the_count_cap` |
| M8 | `src/probos/security/build_sandbox.py` | `if self._spent >= config.build_sandbox_max_seconds:` | `if False:` | `test_the_seconds_cap` |
| M9 | `src/probos/security/build_sandbox.py` | `config.build_sandbox_max_seconds - self._spent)` | `config.build_sandbox_max_seconds)` | `test_the_seconds_cap` |
| M10 | `src/probos/security/build_sandbox.py` | `async with self._lock:` | `if True:` | `test_commands_run_one_at_a_time` |
| M11 | `src/probos/security/build_sandbox.py` | `masked = await mask_before_cut(self._sandboxes.masker, text)` | `masked = await mask_before_cut(self._sandboxes.masker, _shown(text))` | `test_output_is_masked_before_it_is_cut` |
| M12 | `src/probos/security/build_sandbox.py` | `if not _container_gone(task):` | `if False:` | `test_a_backend_that_never_answers`, `test_a_backend_that_raises`, `test_a_container_that_may_still_run_fails_the_build` |
| M13 | `src/probos/security/build_sandbox.py` | `if outcome.isolated is not True:` | `if False:` | `test_an_outcome_that_was_not_isolated_shows_no_output` |
| M14 | `src/probos/security/build_sandbox.py` | `"command_chars": len(command),` | `"command_chars": len(command), "command": command,` | `test_each_command_leaves_a_record_without_its_text` |
| M15 | `src/probos/security/container_sandbox.py` | `args = [self._docker, "create", "--name", name]` | `args = [self._docker, "create"]` | `test_the_docker_arguments_of_a_command`, `test_a_docker_run_past_its_bounds_is_ended` |
| M16 | `src/probos/security/container_sandbox.py` | `gone = ended or self._remove(name, force=True)` | `gone = True` | `test_a_docker_run_past_its_bounds_is_ended`, `test_a_cancelled_docker_run_removes_its_container`, `test_whether_a_container_is_gone` |
| M17 | `src/probos/security/container_sandbox.py` | `if time.monotonic() >= deadline:` | `if False:` | `test_a_docker_run_ends_at_its_own_limit` (the first that reaches it; it hangs without a limit, so run it with one of 60 s) |
| M18 | `src/probos/security/container_sandbox.py` | `if error is None and output.over.is_set():` | `if False:` | `test_output_over_the_limit_of_a_finished_run` |
| M19 | `src/probos/security/container_sandbox.py` | `removed = done.returncode == 0 and done.stdout.strip() == name` | `removed = done.returncode == 0` | `test_whether_a_container_is_gone`, `test_a_container_that_may_still_run_fails_the_build` |
| M20 | `src/probos/security/container_sandbox.py` | `stop.set()  # the worker thread` | `pass  # the worker thread` | `test_a_cancelled_docker_run_removes_its_container` |
| M21 | `src/probos/cognitive/copilot_adapter.py` | `await _settle_sandbox(self._sandbox)` | `pass` | `test_a_command_still_running_at_the_end_is_ended_before_the_scan`, `test_a_container_that_may_still_run_fails_the_build` |
| M22 | `src/probos/cognitive/copilot_adapter.py` | `for f in _session_files(cwd, self._sandbox):` | `for f in cwd.rglob("*"):` | `test_a_link_out_of_the_session_directory_is_not_read` |
| M23 | `src/probos/cognitive/copilot_adapter.py` | `prompt = await asyncio.to_thread(_masked_prompt, self._build_prompt(spec, file_contents), masker)` | `prompt = self._build_prompt(spec, file_contents)` | `test_the_prompt_and_the_replies_are_masked`, `test_a_failed_pass_opens_no_session` |
| M24 | `src/probos/cognitive/copilot_adapter.py` | `tool.handler = _masked_handler(tool.handler, masker)` | `pass` | `test_the_prompt_and_the_replies_are_masked` |
| M25 | `src/probos/cognitive/copilot_adapter.py` | `while masker is not None and masker.priming_pending():` | `while False:` | `test_the_session_waits_for_the_priming` |
| M26 | `src/probos/build_dispatcher.py` | `secret_masker=self._secret_masker,` | `secret_masker=None,` | `test_a_failed_pass_opens_no_session`, `test_finalize_hands_the_dispatcher_its_masker_and_sandboxes` |
| M27 | `src/probos/build_dispatcher.py` | `records=build.sandbox_commands,` | `records=[],` | `test_a_queued_build_runs_its_tests_and_then_commits` |
| M28 | `src/probos/startup/finalize.py` | `    _wire_visiting_sessions(runtime=runtime, secret_masker=secret_masker)` | `    pass` | `test_finalize_hands_the_dispatcher_its_masker_and_sandboxes` |
| M29 | `src/probos/security/build_sandbox.py` | `if getattr(config, "build_sandbox_enabled", False) is not True:` | `if config is None:` | `test_with_the_flag_off_the_session_is_what_it_was` |
| M30 | `src/probos/routers/build.py` | `"sandbox_commands": b.sandbox_commands,` | `"sandbox_commands": [],` | `test_the_queue_route_shows_the_records` |
| M31 | `src/probos/security/container_sandbox.py` | `ended = error is None and self._remove(name)` | `ended = error is None` | `test_a_docker_client_that_ends_before_its_container`, `test_a_docker_run_returns_both_streams`, `test_whether_a_container_is_gone`, `test_a_container_that_may_still_run_fails_the_build` |
| M32 | `src/probos/security/container_sandbox.py` | `if made.returncode != 0:` | `if False:` | `test_a_docker_that_makes_no_container_starts_nothing`, `test_a_docker_cli_that_does_not_start` |
| M33 | `src/probos/security/container_sandbox.py` | `if error is None and not ended:` | `if False:` | `test_a_docker_client_that_ends_before_its_container` |
| M34 | `src/probos/security/container_sandbox.py` | `deadline = time.monotonic() + request.limits.wall_timeout_seconds` | `deadline = time.monotonic() + request.limits.wall_timeout_seconds + 10.0` | `test_a_docker_run_ends_at_its_own_limit` |
| M35 | `src/probos/security/build_sandbox.py` | `for spelling in (name, name.lower())` | `for spelling in (name,)` | `test_a_command_sees_only_the_session_directory`, `test_the_docker_arguments_of_a_command` |
| M36 | `src/probos/security/build_sandbox.py` | `"NO_PROXY", "ALL_PROXY")` | `"NO_PROXY")` | `test_a_command_sees_only_the_session_directory`, `test_the_docker_arguments_of_a_command` |
| M37 | `src/probos/security/container_sandbox.py` | `stopped=gone or proc is None,` | `stopped=True,` | `test_whether_a_container_is_gone`, `test_a_container_that_may_still_run_fails_the_build` |
| M38 | `src/probos/security/container_sandbox.py` | `deadline = request.deadline` | `deadline = None` | `test_a_docker_run_ends_at_its_own_limit` |
| M39 | `src/probos/security/container_sandbox.py` | `error = _over(deadline, stop)` | `error = None` | `test_a_command_does_not_start_when_its_session_is_over` |
| M40 | `src/probos/security/container_sandbox.py` | `over = _over(deadline, stop)` | `over = None` | `test_a_run_that_is_over_before_it_begins_asks_docker_nothing` |
| M41 | `src/probos/security/container_sandbox.py` | `except Exception as exc:  # whatever` | `except OSError as exc:  # whatever` | `test_a_run_that_fails_after_its_container_was_made` |
| M42 | `src/probos/security/build_sandbox.py` | `min(CLEANUP_SECONDS, left)` | `CLEANUP_SECONDS` | `test_a_call_is_held_no_longer_than_it_says` |
| M43 | `src/probos/security/build_sandbox.py` | `min(CLEANUP_SECONDS, left)` | `left` | `test_a_call_is_held_no_longer_than_it_says` |
| M44 | `src/probos/security/build_sandbox.py` | `deadline=started + seconds,` | `deadline=None,` | `test_the_seconds_cap` |
| M45 | `src/probos/security/container_sandbox.py` | `_ANSWER_SECONDS = 15.0` | `_ANSWER_SECONDS = 25.0` | `test_docker_ends_a_run_within_the_time_it_is_given` |
| M46 | `src/probos/security/build_sandbox.py` | `CLEANUP_SECONDS = 45.0` | `CLEANUP_SECONDS = 35.0` | `test_docker_ends_a_run_within_the_time_it_is_given`, `test_a_call_is_held_no_longer_than_it_says` |
| M47 | `src/probos/security/container_sandbox.py` | `self._ask(self._build_args(request, name), deadline - began)` | `self._ask(self._build_args(request, name), 3600.0)` | `test_docker_ends_a_run_within_the_time_it_is_given` |
| M48 | `src/probos/startup/finalize.py` | `gate=getattr(runtime, "command_policy_gate", None),  # AD-1335: the runtime's one gate` | `gate=None,` | `test_finalize_hands_the_sandbox_the_runtimes_gate` |
| M49 | `src/probos/security/build_sandbox.py` | `gate if gate is not None and gate.prepare("build_sandbox") else None` | `gate` | `test_finalize_hands_the_sandbox_the_runtimes_gate`, `test_the_policy_refuses_before_any_backend`, `test_each_command_leaves_a_record_without_its_text` |
| M50 | `src/probos/execution/command_gate.py` | `return False  # nothing is stored` | `return True` | `test_preparing_a_site_leaves_the_shells_as_they_were` |
| M51 | `src/probos/execution/command_gate.py` | `except CommandPolicySelfTestError as exc:` | `except KeyError as exc:` | `test_preparing_a_site_leaves_the_shells_as_they_were`, `test_a_policy_that_cannot_judge_refuses_every_command` |
| M52 | `src/probos/execution/command_gate.py` | `if not self._config.rules or dialect in self._policies:` | `if dialect in self._policies:` | `test_preparing_a_site_without_rules_builds_no_policy` |
| M53 | `src/probos/security/container_sandbox.py` | `*(["--force"] if force else []), "--volumes", name]` | `*(["--force"] if force else []), name]` | `test_the_docker_arguments_of_a_command`, `test_a_docker_run_past_its_bounds_is_ended` |
| control | `src/probos/security/build_sandbox.py` | `Nothing here starts a process itself` | `Nothing in here starts a process itself` | none |

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 sandbox | `test_ad1335_build_sandbox`, `test_ad798_container_sandbox`, `test_bf892_spawn_env_guard`, `test_bf892_spawn_env` |
| G2 build session | `test_copilot_adapter`, `test_bf896_session_permission_handler`, `test_bf896_dispatcher_confinement_seam`, `test_bf910_standing_orders_lookup`, `test_ad1200_repository_instruction_wire`, `test_ad1337_s6_guidance_evidence_and_inner_prompts` |
| G3 queue | `test_build_dispatcher`, `test_dispatch_wiring`, `test_bf937_queue_approve`, `test_ad1346_admission_build_test_sink`; also what `-k "bf844 or bf880 or bf904"` selects |
| G4 masking and policy | `test_ad1337_secret_masking`, `test_ad1337_reflect_route`, `test_ad1337_executor_seam`, `test_ad1328_s2a_gate`, and the two censuses `test_ad1328_s1_policy_evaluation` and `test_ad1328_s2a_startup_and_doctor`; also what `-k ad1328` selects |
| G5 censuses | `test_ad1346_admission_effect_census`, `test_ad1346_admission_subprocess_plumbing`, `test_ad1346_admission_service`, `test_ad1346_admission_ticket_sinks`, `test_ad1324_srp_layout` |
| G6 config | `test_ad1270e1_config_facade`, `test_ad1270e2e_operations_models`, `test_ad1185_config_profiles`, `test_ad1152_agentic_correlation`; also what `-k config_reference` selects |
| G7 image and range | `test_bf1008_c3_pinned_installs`, `test_bf1008_c4_cowork_image`, `test_ad815d_cowork_base`, `test_bf1008_c2_ci_workflows` |
| G8 ledger | your ledger group |

**Census: what moves.**

| Census | Why | Block |
|---|---|---|
| `tests/fixtures/ad1346_effect_census.py` | Docker's launch is now reached and holds a sink; making and removing its container is the ship's own launch (one function, `_ask`) | T-2 |
| `tests/test_ad1346_admission_effect_census.py` | 13 sink launches in 9 rows, 23 system, 2 unreached, 43 in all | T-3 |
| `tests/test_ad1346_admission_subprocess_plumbing.py` | two unreached rows, not three | T-4 |
| `tests/test_ad1346_admission_service.py` | one more module imports the admission package | T-5 |
| `tests/test_bf892_spawn_env_guard.py` | the Docker launch moved to `_run_sync`, and `_ask` is new | T-6 |
| `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1270e2e_operations_models.py` | five fields | T-7, T-8 |
| `tests/test_ad1152_agentic_correlation.py` | a digest of the whole default `SystemConfig`; by the file's own rule a new default is asserted and taken out, and the golden stays | T-11 |
| `tests/test_bf1008_c3_pinned_installs.py`, `tests/test_bf1008_c4_cowork_image.py` | two pins | T-9, T-10 |
| `tests/test_ad798_container_sandbox.py` | `_build_args` needs a name: nothing builds a `docker run` any more | T-12 |
| `docs/development/config-profiles.yaml`, `config-facade-baseline.yaml`, `config-reference.md` | one flag, five fields | U-15 and the generators |
| `docs/development/dormant-class-baseline.yaml` | three classes are now used | the generator |

**Census: what must not move.** Two tests of AD-1328 read every file under `src/probos`. Both pass with their files as they are on the base; if one wants a change, stop.

| Test | What it holds |
|---|---|
| `tests/test_ad1328_s1_policy_evaluation.py::test_only_the_gate_constructs_the_policy` | outside the five files it spares, no file imports the policy's module, imports or loads one of the policy's names or its two models', or calls `CommandPolicy` |
| `tests/test_ad1328_s2a_startup_and_doctor.py::test_only_the_runtime_builds_the_gate` | `CommandPolicyGate` is called once, in `ProbOSRuntime.__init__` |

`build_sandbox.py` imports `CommandPolicyGate` for its annotations, which neither test counts. `command_gate.py`, where `prepare` builds a policy, is spared all four rules of the first.

The files that move because of the five new fields are all the readers of the default `ExecutionConfig` or `SystemConfig` as a whole that compare it with something stored: section 11 has the searches and their counts. The two earlier commits that added fields to `ExecutionConfig` (`e1943d10a`, `373faa177`) changed the same three existing tests for them.

`CopilotBuilderAdapter` goes from 492 to 498 lines (the limit is 500) and gains no method; `BuildDispatcher` gains its 15th (the limit is 15). So `architecture-baseline.yaml` should not move: if it wants to, stop.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; the four generators' `--check`; `uv lock --check`; `gen_ad_ledger.py --check` (C2).

## 8. Implementation

Every added line is ASCII except U-K2's heading, which repeats the file's own. Each SEARCH stands once on the base. In `copilot_adapter.py`, slice 6 wrote the import line of block 1 and the `KeptRouteText` line of block 5; no other block touches a line of slice 6.

### U-1: `src/probos/config_models/operations.py` (one block)

SEARCH:
```python
    ship_call_max_seconds: float = Field(default=120.0, gt=0.0, le=3600.0)
```
REPLACE:
```python
    ship_call_max_seconds: float = Field(default=120.0, gt=0.0, le=3600.0)
    # AD-1335 (#1557): the queued Copilot build session may run commands, its tests above all, in an isolated container
    # that has no network and mounts only the session's directory. Needs Docker and the image of docker/cowork-base;
    # without them each command is refused. Default OFF.
    build_sandbox_enabled: bool = False
    # AD-1335: what one session may spend. A command's seconds include making and starting its container; the session's
    # seconds add up those of its commands and the time docker takes to remove each container.
    build_sandbox_max_commands: int = Field(default=20, ge=1, le=200)
    build_sandbox_command_timeout_seconds: float = Field(default=60.0, gt=0.0, le=600.0)
    build_sandbox_max_seconds: float = Field(default=180.0, gt=0.0, le=3600.0)
    # AD-1335: the bytes of both output streams of one command. A command that writes more is ended.
    build_sandbox_max_output_bytes: int = Field(default=1024 * 1024, ge=1024, le=16 * 1024 * 1024)
```

### U-2: `src/probos/execution/command_gate.py` (five blocks)

**1.** SEARCH:
```python
CallSite = Literal["run_command_tool", "shell_command_agent"]
```
REPLACE:
```python
#: AD-1335: ``build_sandbox`` is a visiting build session's container. It is not in ``CALL_SITES``: the gate tests every
#: rule in each dialect of those at startup. ``CommandPolicyGate.prepare`` tests them for this one, when it is needed.
CallSite = Literal["run_command_tool", "shell_command_agent", "build_sandbox"]
```

**2.** SEARCH:
```python
        return shell_command_agent_dialect(platform)
    raise ValueError("command_policy_call_site_invalid")
```
REPLACE:
```python
        return shell_command_agent_dialect(platform)
    if site == "build_sandbox":
        return "posix"  # AD-1335: /bin/sh in a Linux container, whatever the host is
    raise ValueError("command_policy_call_site_invalid")
```

**3.** SEARCH:
```python
    CommandEvaluation,
    CommandPolicy,
    Dialect,
```
REPLACE:
```python
    CommandEvaluation,
    CommandPolicy,
    CommandPolicySelfTestError,
    Dialect,
```

**4.** SEARCH:
```python
    """The runtime's one command policy, self-tested under each dialect its call sites use.

    Construction raises ``CommandPolicySelfTestError`` naming the dialect, each failing
    rule and example; ``ProbOSRuntime.__init__`` builds it, so that stops startup.
```
REPLACE:
```python
    """The runtime's one command policy, self-tested under each dialect its call sites use.

    Construction raises ``CommandPolicySelfTestError`` naming the dialect, each failing
    rule and example; ``ProbOSRuntime.__init__`` builds it, so that stops startup.
    AD-1335: ``prepare`` loads it for a site outside ``CALL_SITES``, and a failure there
    is an answer, not an error.
```

**5.** SEARCH:
```python
    def dialect_for(self, site: CallSite) -> Dialect:
        return call_site_dialect(site, self._platform)
```
REPLACE:
```python
    def dialect_for(self, site: CallSite) -> Dialect:
        return call_site_dialect(site, self._platform)

    def prepare(self, site: CallSite) -> bool:
        """AD-1335: load the policy for ``site``, one outside ``CALL_SITES``, before its first ``judge``.

        True when ``judge`` can answer for it: there are no rules, or the policy is loaded under its dialect, now or
        before. False when a rule fails the self-test there: a warning names it, nothing is stored, and the caller
        refuses the site's commands. The policies of the other dialects stay as they are. No lock: this adds one finished
        entry, and ``judge`` only looks up its own.
        """
        dialect = self.dialect_for(site)
        if not self._config.rules or dialect in self._policies:
            return True
        try:
            policy = CommandPolicy(self._config, dialect=dialect)
        except CommandPolicySelfTestError as exc:
            logger.warning("AD-1335: every command of %s is refused: %s", site, exc)
            return False  # nothing is stored
        self._policies[dialect] = policy
        return True
```

### U-3: `src/probos/security/container_sandbox.py` (eight blocks)

**1.** SEARCH:
```python
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable

from probos.execution.command_env import build_command_env, trusted_command_env

logger = logging.getLogger(__name__)
```
REPLACE:
```python
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Literal, Protocol, runtime_checkable

from probos.admission.seam import check_at
from probos.admission.taxonomy import EFFECT_SUBPROCESS
from probos.execution.command_env import build_command_env, trusted_command_env

logger = logging.getLogger(__name__)

#: AD-1335: how a Docker run's container is named, so that the run can remove it.
CONTAINER_NAME_START = "probos-sandbox-"
_POLL_SECONDS = 0.1
_KILL_WAIT_SECONDS = 5.0
#: How long docker has to answer one removal. A run has at most two.
_ANSWER_SECONDS = 15.0
```

**2.** SEARCH:
```python
    cpu_quota: float = 1.0
```
REPLACE:
```python
    cpu_quota: float = 1.0
    # AD-1335: the bytes of both output streams together, in the Docker backend. A run that writes more is ended.
    max_output_bytes: int | None = None
```

**3.** SEARCH:
```python
    limits: SandboxLimits = field(default_factory=SandboxLimits)
```
REPLACE:
```python
    limits: SandboxLimits = field(default_factory=SandboxLimits)
    # AD-1335, the Docker backend only. None leaves docker's own default: it pulls a missing image, runs the image's
    # entrypoint and is the image's user.
    pull: Literal["missing", "never"] | None = None
    entrypoint: str | None = None
    user: str | None = None
    # AD-1335: set by the caller to end the run; the outcome then says why it ended.
    stop: threading.Event | None = field(default=None, compare=False)
    # AD-1335, the Docker backend only: the ``time.monotonic()`` at which the run is over. Making and starting its
    # container count too. None: ``limits.wall_timeout_seconds`` from the call.
    deadline: float | None = None
```

**4.** SEARCH:
```python
    isolated: bool
    error: str | None = None
```
REPLACE:
```python
    isolated: bool
    error: str | None = None
    # AD-1335: False when the run's container is not confirmed gone, so it may still write.
    stopped: bool = True
```

**5.** SEARCH:
```python
    name = "inprocess"
```
REPLACE:
```python
    name = "inprocess"
    isolated = False  # AD-1335: a caller that needs isolation reads this before it runs anything
```

**6.** SEARCH:
```python
class DockerContainerSandbox:
    """``docker run``-based isolation backend."""

    name = "docker"

    def __init__(self, *, docker_binary: str = "docker") -> None:
        self._docker = docker_binary

    def _build_args(self, request: ContainerExec) -> list[str]:
        args = [self._docker, "run", "--rm"]
```
REPLACE:
```python
class _BoundedOutput:
    """AD-1335: the bytes of a run's two pipes, up to ``limit`` together. Past it ``over`` is set and the rest is read
    and dropped, so the writer is never blocked."""

    def __init__(self, limit: int | None) -> None:
        self._limit = limit
        self._lock = threading.Lock()
        self._kept = 0
        self._chunks: tuple[list[bytes], list[bytes]] = ([], [])
        self.over = threading.Event()
        self.too_much = f"it wrote more than {limit} bytes of output"

    def read(self, pipe: IO[bytes], stream: int) -> None:
        """Read ``pipe`` to its end into stream 0 (stdout) or 1 (stderr)."""
        try:
            while chunk := pipe.read1(65536):  # type: ignore[attr-defined]
                with self._lock:
                    room = len(chunk) if self._limit is None else self._limit - self._kept
                    if len(chunk) > room:
                        self.over.set()
                    self._kept += min(len(chunk), room)
                    self._chunks[stream].append(chunk[:room])
        except (OSError, ValueError) as exc:  # the pipe went away with its killed process
            logger.debug("AD-1335: a container's output pipe ended early: %s", type(exc).__name__)

    def text(self, stream: int) -> str:
        with self._lock:
            return b"".join(self._chunks[stream]).decode("utf-8", errors="replace").replace("\r\n", "\n")


def _over(deadline: float, stop: threading.Event) -> str | None:
    """AD-1335: why a run that has not started must not start any more, or None."""
    if stop.is_set():
        return "its caller stopped it"
    return "its time was over before docker could start it" if time.monotonic() >= deadline else None


def _not_started(error: str, began: float) -> CommandOutcome:
    """AD-1335: the outcome of a run that has no container."""
    return CommandOutcome(
        success=False,
        exit_code=-1,
        stdout="",
        stderr="",
        wall_ms=(time.monotonic() - began) * 1000,
        isolated=False,
        error=error,
    )


def _watch(
    proc: subprocess.Popen[bytes], output: _BoundedOutput, limit: float, deadline: float, stop: threading.Event,
) -> str | None:
    """AD-1335: wait for docker's client. None when it ended by itself, else which bound of the run is over."""
    while True:
        try:
            proc.wait(timeout=_POLL_SECONDS)
            return None
        except subprocess.TimeoutExpired:
            if output.over.is_set():
                return output.too_much
            if stop.is_set():
                return "its caller stopped it"
            if time.monotonic() >= deadline:
                return f"docker wall timeout after {limit}s"


class DockerContainerSandbox:
    """Docker isolation backend.

    AD-1335: a run is three docker calls on one name. ``create`` makes the container and runs nothing, ``start --attach``
    runs it, and ``rm --volumes`` removes it with its anonymous volumes. When its time or its output is over, or its
    caller stops it, the client of ``start`` is killed. ``CommandOutcome.stopped`` is True only when nothing was started,
    or when docker reported that it removed the container. "No such container" is not enough: the client may talk to
    another daemon by then.
    """

    name = "docker"
    isolated = True

    def __init__(self, *, docker_binary: str = "docker", admission: object = None) -> None:
        self._docker = docker_binary
        self._admission = admission

    def _build_args(self, request: ContainerExec, name: str) -> list[str]:
        args = [self._docker, "create", "--name", name]
        if request.pull is not None:
            args += ["--pull", request.pull]
        if request.entrypoint is not None:
            args += ["--entrypoint", request.entrypoint]
        if request.user is not None:
            args += ["--user", request.user]
```

**7.** SEARCH:
```python
    async def run(self, request: ContainerExec) -> CommandOutcome:
        args = self._build_args(request)
        loop = asyncio.get_running_loop()
        t0 = time.monotonic()
        try:
            result = await loop.run_in_executor(
                None,
                lambda: subprocess.run(  # noqa: S603
                    args,
                    env=trusted_command_env(),
                    capture_output=True,
                    text=True,
                    timeout=request.limits.wall_timeout_seconds + 10,
                ),
            )
        except subprocess.TimeoutExpired:
            return CommandOutcome(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="",
                wall_ms=(time.monotonic() - t0) * 1000,
                isolated=True,
                error=f"docker wall timeout after {request.limits.wall_timeout_seconds}s",
            )
        except FileNotFoundError:
            return CommandOutcome(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="",
                wall_ms=(time.monotonic() - t0) * 1000,
                isolated=False,
                error="docker binary not found on PATH",
            )
        return CommandOutcome(
            success=result.returncode == 0,
            exit_code=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            wall_ms=(time.monotonic() - t0) * 1000,
            isolated=True,
        )
```
REPLACE:
```python
    async def run(self, request: ContainerExec) -> CommandOutcome:
        check_at(self._admission, effect=EFFECT_SUBPROCESS, presented_id=None)  # AD-1335: the container's subprocess sink, in shadow; it blocks nothing (AD-1346 D176: no principal)
        name = f"{CONTAINER_NAME_START}{uuid.uuid4().hex}"
        stop = request.stop if request.stop is not None else threading.Event()
        deadline = request.deadline
        if deadline is None:
            deadline = time.monotonic() + request.limits.wall_timeout_seconds
        running = asyncio.get_running_loop().run_in_executor(None, self._run_sync, request, name, deadline, stop)
        try:
            return await asyncio.shield(running)
        except asyncio.CancelledError:
            stop.set()  # the worker thread ends the container: cancelling this await does not stop that thread
            raise

    def _run_sync(
        self, request: ContainerExec, name: str, deadline: float, stop: threading.Event,
    ) -> CommandOutcome:
        """AD-1335: one run on a worker thread. Making, starting and running its container all end at ``deadline``; only
        the removal comes after it."""
        began = time.monotonic()
        over = _over(deadline, stop)  # it may have waited long for its thread
        if over is not None:
            return _not_started(over, began)
        made = self._ask(self._build_args(request, name), deadline - began)
        if made.returncode != 0:
            logger.warning("AD-1335: docker made no container %s: %s", name, made.stderr.strip()[:300])
            if made.stderr == FileNotFoundError.__name__:
                return _not_started("docker binary not found on PATH", began)
            return _not_started("docker made no container for it, so nothing was started", began)
        output = _BoundedOutput(request.limits.max_output_bytes)
        proc: subprocess.Popen[bytes] | None = None
        readers: list[threading.Thread] = []
        error = _over(deadline, stop)  # making the container may have taken all of its time
        try:
            if error is None:
                proc = subprocess.Popen(  # noqa: S603 - args list, no shell
                    [self._docker, "start", "--attach", name],
                    env=trusted_command_env(),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
                for stream, pipe in enumerate((proc.stdout, proc.stderr)):
                    reader = threading.Thread(target=output.read, args=(pipe, stream), daemon=True)
                    reader.start()
                    readers.append(reader)
                error = _watch(proc, output, request.limits.wall_timeout_seconds, deadline, stop)
        except Exception as exc:  # whatever went wrong here, the container exists and is removed below
            logger.warning("AD-1335: the run of container %s failed: %s", name, type(exc).__name__)
            error = f"docker's process could not be run ({type(exc).__name__})"
        if proc is not None and error is not None:
            # The client first: a dead client cannot start the container after its removal was asked for.
            try:
                proc.kill()
                proc.wait(timeout=_KILL_WAIT_SECONDS)
            except (OSError, subprocess.TimeoutExpired):
                logger.warning("AD-1335: the docker process of container %s did not end when killed", name)
        # Without force docker refuses a container that still runs, so this also asks whether it ended by itself.
        ended = error is None and self._remove(name)
        gone = ended or self._remove(name, force=True)
        for reader in readers:
            reader.join(timeout=_KILL_WAIT_SECONDS)
        if error is None and output.over.is_set():
            error = output.too_much
        if error is None and not ended:
            error = "docker's client ended before its container did"
        exit_code = proc.returncode if proc is not None and error is None else -1
        return CommandOutcome(
            success=exit_code == 0,
            exit_code=exit_code,
            stdout=output.text(0) if error is None else "",
            stderr=output.text(1) if error is None else "",
            wall_ms=(time.monotonic() - began) * 1000,
            isolated=proc is not None,
            error=error,
            stopped=gone or proc is None,
        )

    def _remove(self, name: str, *, force: bool = False) -> bool:
        """AD-1335: whether this call removed container ``name``: docker ended with 0 and printed the name, which only the
        daemon that has the container can bring about."""
        done = self._ask([self._docker, "rm", *(["--force"] if force else []), "--volumes", name], _ANSWER_SECONDS)
        removed = done.returncode == 0 and done.stdout.strip() == name
        if not removed:
            logger.warning("AD-1335: docker did not remove container %s: %s", name, done.stderr.strip()[:300])
        return removed

    def _ask(self, args: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        """AD-1335: one docker call that runs nothing in a container. A call that cannot be made, or that gives no answer in
        ``timeout`` seconds, comes back with exit code -1 and the name of its exception as the error text."""
        try:
            return subprocess.run(  # noqa: S603 - args list, no shell
                args,
                env=trusted_command_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return subprocess.CompletedProcess(args, -1, "", type(exc).__name__)
```

**8.** SEARCH:
```python
  with ``--rm``, optional ``-v workspace:/workspace:rw`` (AD-799), and
```
REPLACE:
```python
  (AD-1335: as ``docker create``, ``start`` and ``rm`` on one name), with
  an optional ``-v workspace:/workspace:rw`` (AD-799), and
```

### U-4: new file `src/probos/security/build_sandbox.py`

```python
"""AD-1335 (#1557): the commands of a visiting build session, each in an isolated container or refused.

``make_build_sandboxes`` answers None with ``execution.build_sandbox_enabled`` off. With it on, the build dispatcher opens
one ``BuildSandbox`` for each build session, and the session's ``run_in_sandbox`` tool calls ``run_command``.

Nothing here starts a process itself. A command goes to a backend whose ``isolated`` is ``True`` (Docker when its CLI is
on PATH) or it is refused. The runtime's command policy gate (AD-1328) judges it first, as ``/bin/sh`` reads it, and an
``escalate`` refuses: a build session has no approval route and waits for nobody.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from probos.config_models.operations import ExecutionConfig
from probos.execution.command_gate import COMMAND_POLICY_UNAVAILABLE_MESSAGE, CommandPolicyGate
from probos.security.container_sandbox import (
    CommandOutcome,
    ContainerExec,
    DockerContainerSandbox,
    SandboxLimits,
)
from probos.security.secret_masking import SecretMasker, mask_before_cut

logger = logging.getLogger(__name__)

AUDIT_CATEGORY: Final = "build_sandbox_command"
MAX_COMMAND_CHARS: Final = 8_192
SHOWN_HEAD_CHARS: Final = 5_000
SHOWN_TAIL_CHARS: Final = 15_000
#: What a backend has after a command's deadline, or after a stop, to end its container and to say so. ``run_command``
#: waits for a backend no longer than the command's seconds and these. The Docker backend needs at most 40.1 of them.
CLEANUP_SECONDS = 45.0

BAD_COMMAND: Final = f"`command` must be one non-empty string of at most {MAX_COMMAND_CHARS} characters. Nothing was run."
NO_BACKEND: Final = (
    "No isolated container is available on this ship, so the command was not run, and nothing was run on the host. "
    "Do not repeat this call; finish the build without running commands."
)
NOT_CONFIRMED: Final = (
    "The command's container is not confirmed gone, so its result is not shown. This build can run no more commands."
)
SESSION_ENDED: Final = "This build can run no more commands. Nothing was run."

#: Docker's client gives each container the proxy settings of its own configuration file, which can hold credentials,
#: under both spellings of these names. It leaves alone a name the call sets, so each is set, to nothing.
_PROXY_NAMES: Final = ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY", "NO_PROXY", "ALL_PROXY")
_CONTAINER_ENV: Final = {
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTEST_ADDOPTS": "-p no:cacheprovider",
    **{spelling: "" for name in _PROXY_NAMES for spelling in (name, name.lower())},
}


def _docker_backend(admission: object) -> DockerContainerSandbox | None:
    docker = shutil.which("docker")
    return None if docker is None else DockerContainerSandbox(docker_binary=docker, admission=admission)


def _container_user() -> str | None:
    """The ship's own user and group on a POSIX host, whose private session directory the image's user cannot read."""
    getuid, getgid = getattr(os, "getuid", None), getattr(os, "getgid", None)
    return None if getuid is None or getgid is None else f"{getuid()}:{getgid()}"


def _container_gone(task: asyncio.Future[Any]) -> bool:
    """Whether a backend's run ended with an outcome that says its container is gone."""
    if not task.done() or task.cancelled() or task.exception() is not None:
        return False
    return getattr(task.result(), "stopped", False) is True


def _shown(text: str) -> str:
    """``text``, or its first and last part with a line that says how much is left out."""
    omitted = len(text) - SHOWN_HEAD_CHARS - SHOWN_TAIL_CHARS
    if omitted <= 0:
        return text
    return f"{text[:SHOWN_HEAD_CHARS]}\n[... {omitted} characters not shown ...]\n{text[-SHOWN_TAIL_CHARS:]}"


@dataclass(frozen=True)
class BuildSandboxes:
    """Opens one ``BuildSandbox`` for each build session. ``gate`` is the runtime's, with the policy loaded for the
    container's shell; None refuses every command. ``audit_log`` and ``backend`` are asked at each command."""

    config: ExecutionConfig
    gate: CommandPolicyGate | None
    masker: SecretMasker | None
    audit_log: Callable[[], Any]
    backend: Callable[[], Any]

    def open(self, *, build_id: str, session_dir: str, records: list[dict[str, Any]]) -> BuildSandbox:
        if self.audit_log() is None:
            logger.warning(
                "AD-1335: build %s may run sandboxed commands with no audit log (security_infra.audit_enabled is off); "
                "their records are on the build only", build_id,
            )
        return BuildSandbox(self, build_id=build_id, session_dir=session_dir, records=records)


def make_build_sandboxes(
    config: Any,
    *,
    gate: CommandPolicyGate | None,
    masker: SecretMasker | None,
    audit_log: Callable[[], Any],
    admission: object = None,
    backend: Callable[[], Any] | None = None,
) -> BuildSandboxes | None:
    """The sandboxes of ``config`` (the ``execution`` section), or None with the flag off. ``gate`` is the runtime's; it
    is asked to load its policy for the container's shell only with the flag on. Tests give a ``backend``."""
    if getattr(config, "build_sandbox_enabled", False) is not True:
        return None
    return BuildSandboxes(
        config=config,
        gate=gate if gate is not None and gate.prepare("build_sandbox") else None,
        masker=masker,
        audit_log=audit_log,
        backend=backend if backend is not None else lambda: _docker_backend(admission),
    )


class BuildSandbox:
    """The commands of one build session: one at a time, within the session's caps, each with its evidence.

    ``_stop`` is set when the session is over: by ``close``, or because a container is not confirmed gone. The request
    of a running command carries it, so the backend ends that command. ``_held_until`` is the one time at which waiting
    for the running command is over, for its caller and for ``close``.
    """

    def __init__(
        self, sandboxes: BuildSandboxes, *, build_id: str, session_dir: str, records: list[dict[str, Any]],
    ) -> None:
        self._sandboxes = sandboxes
        self._build_id = build_id
        self._session_dir = session_dir
        self._records = records
        self._lock = asyncio.Lock()
        self._stop = threading.Event()
        self._task: asyncio.Future[Any] | None = None
        self._count = 0
        self._spent = 0.0
        self._held_until = 0.0

    async def run_command(self, command: object) -> str:
        """The reply to one ``run_in_sandbox`` call."""
        if type(command) is not str or not command.strip() or len(command) > MAX_COMMAND_CHARS or "\x00" in command:
            return BAD_COMMAND
        async with self._lock:
            return await self._run_one(command)

    async def close(self) -> bool:
        """End the session's commands. True when no container of the session can still run."""
        self._stop.set()
        task = self._task
        if task is None:
            return True
        if not task.done():
            left = self._held_until - time.monotonic()
            await asyncio.wait({task}, timeout=max(0.0, min(CLEANUP_SECONDS, left)))
        if not task.done():
            task.cancel()
        return _container_gone(task)

    async def _run_one(self, command: str) -> str:
        refusal = self._cap_refusal()
        if refusal is not None:
            return refusal
        self._count += 1
        refusal, policy, state = self._judge(command)
        if refusal is not None:
            self._record(command, state=state, policy=policy)
            return refusal
        backend = self._sandboxes.backend()
        if getattr(backend, "isolated", False) is not True:
            self._record(command, state="refused_no_backend", policy=policy)
            return NO_BACKEND
        tier = str(backend.name)
        started = time.monotonic()
        request = self._request(command, started)
        held = request.limits.wall_timeout_seconds + CLEANUP_SECONDS
        self._held_until = started + held
        task = self._task = asyncio.create_task(backend.run(request))
        try:
            await asyncio.wait({task}, timeout=held)
            if not task.done():
                await self.close()
        except asyncio.CancelledError:
            self._stop.set()  # the session is over; ``close`` waits for the run
            self._record(command, state="session_ended", policy=policy, tier=tier)
            raise
        elapsed = time.monotonic() - started
        self._spent += elapsed
        if not _container_gone(task):
            self._stop.set()
            logger.warning("AD-1335: build %s: a container is not confirmed gone; its session runs nothing more", self._build_id)
            self._record(command, state="not_confirmed", policy=policy, tier=tier, elapsed=elapsed)
            return NOT_CONFIRMED
        return await self._reply(command, task.result(), policy=policy, tier=tier, elapsed=elapsed)

    def _cap_refusal(self) -> str | None:
        config = self._sandboxes.config
        if self._stop.is_set():
            return SESSION_ENDED
        if self._count >= config.build_sandbox_max_commands:
            return f"This build has used its {config.build_sandbox_max_commands} commands. Nothing was run."
        if self._spent >= config.build_sandbox_max_seconds:
            return f"This build's commands have used their {config.build_sandbox_max_seconds:g} seconds. Nothing was run."
        return None

    def _judge(self, command: str) -> tuple[str | None, dict[str, Any] | None, str]:
        """(the refusal or None, the policy's record or None without rules, the state of a refusal)."""
        gate = self._sandboxes.gate
        if gate is None:
            return COMMAND_POLICY_UNAVAILABLE_MESSAGE, None, "refused_policy_unavailable"
        try:
            verdict = gate.judge(command, site="build_sandbox", search_path=None)
            if verdict.runs:
                return None, verdict.record, ""
            refusal, record = str(verdict.refusal_message), verdict.record
        except Exception as exc:  # fail closed: what the policy cannot judge does not run
            logger.warning("AD-1335: the command policy could not judge a command (%s); refused", type(exc).__name__)
            return COMMAND_POLICY_UNAVAILABLE_MESSAGE, None, "refused_policy_unavailable"
        if verdict.decision == "escalate" and verdict.canonical is not None:
            refusal = f"{refusal} Reference: {verdict.canonical.key[:16]}."
        return refusal, record, "refused_policy"

    def _request(self, command: str, started: float) -> ContainerExec:
        """The request of a command handed over at ``started``. Its deadline is within the session's total too."""
        config = self._sandboxes.config
        seconds = min(config.build_sandbox_command_timeout_seconds, config.build_sandbox_max_seconds - self._spent)
        return ContainerExec(
            command=["-c", command],
            workspace_root=Path(self._session_dir),
            egress_policy="none",
            env=dict(_CONTAINER_ENV),
            limits=SandboxLimits(
                wall_timeout_seconds=seconds, max_output_bytes=config.build_sandbox_max_output_bytes,
            ),
            pull="never",
            entrypoint="/bin/sh",
            user=_container_user(),
            stop=self._stop,
            deadline=started + seconds,
        )

    async def _reply(
        self, command: str, outcome: CommandOutcome, *, policy: dict[str, Any] | None, tier: str, elapsed: float,
    ) -> str:
        if outcome.isolated is not True:
            self._record(command, state="not_isolated", policy=policy, elapsed=elapsed)
            return f"The command was not run in an isolated container: {outcome.error or 'the backend said so'}."
        state = "ended" if outcome.error else "completed"
        self._record(command, state=state, policy=policy, tier=tier, outcome=outcome, elapsed=elapsed)
        if outcome.error:
            return f"The command was ended: {outcome.error}. Its output is not shown."
        text = f"--- stdout ---\n{outcome.stdout}\n--- stderr ---\n{outcome.stderr}"
        masked = await mask_before_cut(self._sandboxes.masker, text)
        if masked.names:
            logger.warning("AD-1335: build %s: masked names=%s in a command's output", self._build_id, sorted(masked.names))
        return f"exit code {outcome.exit_code} after {elapsed:.1f} s\n{_shown(masked.text)}"

    def _record(
        self,
        command: str,
        *,
        state: str,
        policy: dict[str, Any] | None,
        tier: str = "none",
        outcome: CommandOutcome | None = None,
        elapsed: float = 0.0,
    ) -> None:
        """One command's evidence, on the build and in the audit log. It holds no command text and no output."""
        output = "" if outcome is None else outcome.stdout + outcome.stderr
        record = {
            "build_id": self._build_id,
            "sequence": self._count,
            "state": state,
            "tier": tier,
            "policy": policy,
            "exit_code": outcome.exit_code if outcome is not None and not outcome.error else None,
            "duration_ms": round(elapsed * 1000, 1),
            "output_bytes": len(output.encode("utf-8", "replace")),
            "command_sha256": hashlib.sha256(command.encode("utf-8", "replace")).hexdigest(),
            "command_chars": len(command),
        }
        self._records.append(record)
        audit = self._sandboxes.audit_log()
        if audit is None:
            return
        try:
            audit.append(category=AUDIT_CATEGORY, detail=json.dumps(record, sort_keys=True))
        except Exception as exc:  # AD-1247: an audit write does not fail the work it records
            logger.warning(
                "AD-1335: the audit record of command %d of build %s is not confirmed (%s); the build has it",
                self._count, self._build_id, type(exc).__name__,
            )
```

### U-5: `src/probos/cognitive/copilot_adapter.py` (seven blocks)

**1.** SEARCH:
```python
from probos.security.secret_masking import KeptRouteText, secret_masker_of
```
REPLACE:
```python
from probos.security.secret_masking import KeptRouteText, RouteTextMask, SecretMasker, secret_masker_of
```

**2.** SEARCH:
```python
class CopilotBuilderAdapter:
    """Wraps the GitHub Copilot SDK to execute build tasks as a visiting officer.
```
REPLACE:
```python
# -- AD-1335 (#1557): masking and the sandbox of a visiting session (outside the class, as BF-910 D16) --

_PRIMING_POLL_SECONDS = 0.025
_SANDBOX_TOOL = "run_in_sandbox"
_SANDBOX_INSTRUCTION = (
    f"\n- The {_SANDBOX_TOOL} tool runs a shell command, such as your tests, in an isolated container that sees only "
    "the current directory\n"
)
_SANDBOX_DESCRIPTION = (
    "Run one /bin/sh command in an isolated Linux container without network access, for example 'python -m pytest -q "
    "tests'. Its working directory is this session's directory, read and write. The container holds the files of this "
    "build and nothing else of ProbOS, so a test that imports another probos module cannot run in it. pytest is "
    "installed. Commands run one at a time, and each has a time limit and an output limit."
)


async def _ready_masker(masker: SecretMasker | None) -> SecretMasker | None:
    """``masker`` once its startup priming is over; the masker bounds that wait (AD-1337 S2)."""
    while masker is not None and masker.priming_pending():
        await asyncio.sleep(_PRIMING_POLL_SECONDS)
    return masker


def _masked_prompt(prompt: str, masker: SecretMasker | None) -> str:
    """The build prompt masked; ``prompt`` itself without a masker. A failed pass raises, so no session is opened."""
    mask = RouteTextMask(masker, route="copilot_prompt")
    text = mask(prompt)
    if not mask.settle():
        raise RuntimeError("AD-1335: secret masking failed, so the build prompt was not sent")
    return text


def _masked_handler(handler: Callable[..., Any], masker: SecretMasker) -> Callable[..., Any]:
    """``handler`` with its reply masked. The SDK sends an exception's text to the model, so one is answered by type."""

    async def masked(invocation: Any) -> Any:
        try:
            reply = await handler(invocation)
            mask = RouteTextMask(masker, route="copilot_tool_reply")
            text = await asyncio.to_thread(mask, reply.text_result_for_llm)
            mask.settle()
            return ToolResult(text_result_for_llm=text)
        except Exception as exc:
            logger.warning("AD-1335: a visiting session's tool failed: %s", type(exc).__name__)
            return ToolResult(text_result_for_llm=f"The tool failed: {type(exc).__name__}")

    return masked


def _sandbox_handler(sandbox: Any) -> Callable[..., Any]:
    async def run_in_sandbox(invocation: Any) -> Any:
        args = getattr(invocation, "arguments", None)
        command = args.get("command") if isinstance(args, dict) else None
        return ToolResult(text_result_for_llm=await sandbox.run_command(command))

    return run_in_sandbox


def _session_tools(tools: list[Any], masker: SecretMasker | None, sandbox: Any) -> list[Any]:
    """The session's tools: with a sandbox one more, and with a masker each reply masked."""
    if sandbox is not None:
        tools = [*tools, Tool(
            name=_SANDBOX_TOOL,
            description=_SANDBOX_DESCRIPTION,
            parameters={
                "type": "object",
                "properties": {"command": {"type": "string", "description": "The command line for /bin/sh"}},
                "required": ["command"],
            },
            handler=_sandbox_handler(sandbox),
        )]
    if masker is not None:
        for tool in tools:
            tool.handler = _masked_handler(tool.handler, masker)
    return tools


async def _settle_sandbox(sandbox: Any) -> None:
    """End the sandbox before the session directory is read: a container that may still run could change it meanwhile."""
    if sandbox is not None and not await sandbox.close():
        raise RuntimeError("AD-1335: a container of this build is not confirmed gone, so its files were not read")


def _session_files(cwd: Path, sandbox: Any) -> Iterable[Path]:
    """The entries of the session directory. After a sandbox, only those that stay inside it: a command can make a link."""
    if sandbox is None:
        return cwd.rglob("*")
    root = _session_root(str(cwd))
    kept: list[Path] = []
    for path in cwd.rglob("*"):
        if root is not None and _session_relative(root, str(path)) is not None:
            kept.append(path)
        else:
            logger.warning("AD-1335: not reading %r: it leads out of the session directory", path.name)
    return kept


class CopilotBuilderAdapter:
    """Wraps the GitHub Copilot SDK to execute build tasks as a visiting officer.
```

**3.** SEARCH:
```python
        instruction_work_dir: str | None = None,
        orders_dir: Path | None = None,
    ) -> None:
        self._codebase_index = codebase_index
```
REPLACE:
```python
        instruction_work_dir: str | None = None,
        orders_dir: Path | None = None,
        secret_masker: SecretMasker | None = None,
        sandbox: Any = None,
    ) -> None:
        self._codebase_index = codebase_index
        self._secret_masker = secret_masker  # AD-1335: None takes the runtime's, if there is one
        self._sandbox = sandbox  # AD-1335: a BuildSandbox, or None for a session that runs no command
```

**4.** SEARCH:
```python
            hardcoded_instructions=_VISITING_BUILDER_INSTRUCTIONS,
```
REPLACE:
```python
            hardcoded_instructions=_VISITING_BUILDER_INSTRUCTIONS + (_SANDBOX_INSTRUCTION if self._sandbox else ""),
```

**5.** SEARCH:
```python
            system_message["content"] = append_repository_instructions(
                system_message["content"], repository_instructions,
                KeptRouteText(secret_masker_of(self._runtime), route="repository_instructions"),
            )
            tools = self._build_mcp_tools()
            prompt = self._build_prompt(spec, file_contents)
```
REPLACE:
```python
            masker = await _ready_masker(self._secret_masker or secret_masker_of(self._runtime))  # AD-1335 (R29, R33)
            system_message["content"] = append_repository_instructions(
                system_message["content"], repository_instructions,
                KeptRouteText(masker, route="repository_instructions"),
            )
            tools = _session_tools(self._build_mcp_tools(), masker, self._sandbox)
            prompt = await asyncio.to_thread(_masked_prompt, self._build_prompt(spec, file_contents), masker)
```

**6.** SEARCH:
```python
            finally:
                await session.disconnect()
```
REPLACE:
```python
            finally:
                await session.disconnect()
            await _settle_sandbox(self._sandbox)
```

**7.** SEARCH:
```python
            for f in cwd.rglob("*"):
                try:
```
REPLACE:
```python
            for f in _session_files(cwd, self._sandbox):
                try:
```

### U-6: `src/probos/build_queue.py` (one block)

SEARCH:
```python
    file_footprint: list[str] = field(default_factory=list)
```
REPLACE:
```python
    file_footprint: list[str] = field(default_factory=list)
    # AD-1335: one record for each command the build's session had judged (build_sandbox.BuildSandbox._record).
    sandbox_commands: list[dict[str, Any]] = field(default_factory=list)
```

### U-7: `src/probos/build_dispatcher.py` (four blocks)

**1.** SEARCH:
```python
        self._admission = service

```
REPLACE:
```python
        self._admission = service

    _secret_masker: Any = None  # AD-1335 (set_visiting_session): None masks nothing
    _sandboxes: Any = None  # AD-1335: a BuildSandboxes; None gives a session no command

    def set_visiting_session(self, *, secret_masker: Any, sandboxes: Any) -> None:
        """AD-1335: late-bind the masker (ad-1337 R33) and the sandboxes of the sessions this dispatcher runs. Finalize
        calls it: the masker does not exist when the dispatcher is built."""
        self._secret_masker = secret_masker
        self._sandboxes = sandboxes

```

**2.** SEARCH:
```python
        session_dir: str | None = None
```
REPLACE:
```python
        session_dir: str | None = None
        sandbox: Any = None  # AD-1335
```

**3.** SEARCH:
```python
            adapter = CopilotBuilderAdapter(
                model=self._builder_model,
                cwd=session_dir,
                instruction_work_dir=worktree_info.path,
            )
```
REPLACE:
```python
            if self._sandboxes is not None:  # AD-1335: the session's commands, in a container that mounts session_dir
                sandbox = self._sandboxes.open(
                    build_id=build.id, session_dir=session_dir, records=build.sandbox_commands,
                )
            adapter = CopilotBuilderAdapter(
                model=self._builder_model,
                cwd=session_dir,
                instruction_work_dir=worktree_info.path,
                secret_masker=self._secret_masker,
                sandbox=sandbox,
            )
```

**4.** SEARCH:
```python
                try:
                    await remove_workdir_off_loop(Path(session_dir))
```
REPLACE:
```python
                try:
                    try:
                        # AD-1335: after a timeout or a cancellation a container can still have the directory mounted.
                        if sandbox is not None and not await sandbox.close():
                            logger.warning(
                                "build-dispatcher: a container of build %s is not confirmed gone; look for a "
                                "container named probos-sandbox-*", build.id,
                            )
                    finally:
                        await remove_workdir_off_loop(Path(session_dir))
```

### U-8: `src/probos/routers/build.py` (one block)

SEARCH:
```python
                "commit_hash": b.result.commit_hash if b.result else "",
            }
            for b in items
        ],
        "active_count": runtime.build_queue.active_count,
```
REPLACE:
```python
                "commit_hash": b.result.commit_hash if b.result else "",
                "sandbox_commands": b.sandbox_commands,  # AD-1335: the evidence of the session's commands
            }
            for b in items
        ],
        "active_count": runtime.build_queue.active_count,
```

### U-9: `src/probos/startup/finalize.py` (two blocks)

**1.** SEARCH:
```python
def _wire_secret_masker(*, runtime: Any) -> Any:
```
REPLACE:
```python
def _wire_visiting_sessions(*, runtime: Any, secret_masker: Any) -> None:
    """AD-1335 (#1557): hand the build dispatcher the masker (ad-1337 R33) and, with the flag on, the sandboxes."""
    if getattr(runtime, "build_dispatcher", None) is None:
        return
    from probos.security.build_sandbox import make_build_sandboxes

    runtime.build_dispatcher.set_visiting_session(
        secret_masker=secret_masker,
        sandboxes=make_build_sandboxes(
            runtime.config.execution,
            gate=getattr(runtime, "command_policy_gate", None),  # AD-1335: the runtime's one gate
            masker=secret_masker,
            audit_log=lambda: getattr(runtime, "audit_log", None),
            admission=getattr(runtime, "admission_service", None),
        ),
    )


def _wire_secret_masker(*, runtime: Any) -> Any:
```

**2.** SEARCH:
```python
    runtime.decomposer.secret_masker = secret_masker
```
REPLACE:
```python
    runtime.decomposer.secret_masker = secret_masker
    _wire_visiting_sessions(runtime=runtime, secret_masker=secret_masker)
```

### U-10: `docker/cowork-base/requirements.txt` (one block)

SEARCH:
```text
playwright==1.47.0
```
REPLACE:
```text
playwright==1.47.0
# Tests of a build session (AD-1335); the versions uv.lock has
pytest==9.0.3
pytest-asyncio==1.3.0
```

### U-11: `docker/cowork-base/smoke/cowork_smoke.py` (one block)

SEARCH:
```python
    "markdown", "bs4", "lxml", "yaml", "jinja2", "httpx", "requests", "playwright",
)
```
REPLACE:
```python
    "markdown", "bs4", "lxml", "yaml", "jinja2", "httpx", "requests", "playwright", "pytest", "pytest_asyncio",
)
```

### U-12: `docker/cowork-base/README.md` (one block; its text named an error that no code returns)

SEARCH:
```markdown
If this image is not present on the host, the `DockerContainerSandbox`
backend (AD-798) returns a `CommandOutcome` with
`error="image not found: probos/cowork-base:latest"` rather than
silently falling back to a different image. Operators see the gap and
can either pull/build the image or set a custom `container_image` on
the TaskSession.
```
REPLACE:
```markdown
The `DockerContainerSandbox` backend (AD-798) never falls back to a different
image. If this image is not present on the host, what happens is the caller's
choice (`ContainerExec.pull`): by default docker tries to pull it, and a build
session's commands (AD-1335) say `never`, so docker makes no container, the
command is refused and the ship's log has docker's error. Build the image first.

## AD-1335 - tests of a build session

With `execution.build_sandbox_enabled` on, the queued Copilot build session
runs commands in this image, without network and with only its own directory
mounted at `/workspace`. `/bin/sh` replaces the entrypoint, so no extra
package is installed.
```

### U-13: `pyproject.toml` (one block)

SEARCH:
```toml
    "github-copilot-sdk>=0.1.30",
```
REPLACE:
```toml
    "github-copilot-sdk>=0.1.30,<0.2",  # the adapter is written for 0.1 (AD-1335, #1557)
```

### U-14: `uv.lock` (one block)

SEARCH:
```toml
    { name = "github-copilot-sdk", marker = "extra == 'copilot'", specifier = ">=0.1.30" },
```
REPLACE:
```toml
    { name = "github-copilot-sdk", marker = "extra == 'copilot'", specifier = ">=0.1.30,<0.2" },
```

### U-15: `docs/development/config-profiles.yaml` (three blocks; then its generator)

**1.** SEARCH:
```yaml
  measured_at_commit: AD-1333 slice 2 (issue 1537) adds execution.ship_call_grants_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1333 slice 1 (issue 1537); every other count is unchanged
    (that entry measured 465, 245, 220, 86 and 159)
```
REPLACE:
```yaml
  measured_at_commit: AD-1335 (issue 1557) adds execution.build_sandbox_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1333 slice 2 (issue 1537); every other count is unchanged
    (that entry measured 466, 246, 220, 86 and 160)
```

**2.** SEARCH:
```yaml
  boolean_fields_reachable: 466
  default_false: 246
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 160
```
REPLACE:
```yaml
  boolean_fields_reachable: 467
  default_false: 247
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 161
```

**3.** SEARCH:
```yaml
- execution.allow_package_install
```
REPLACE:
```yaml
- execution.allow_package_install
- execution.build_sandbox_enabled
```

### T-1: new file `tests/test_ad1335_build_sandbox.py`

```python
"""AD-1335 (#1557) and the Copilot half of ad-1337 R29 (#1820): a visiting build session's commands and texts.

The seam tests run a queued build through the real dispatcher, adapter, permission handler, scan, executor and git, over
the SDK stand-in of ``test_bf896_dispatcher_confinement_seam``. The container backend is a stand-in, and the Docker
backend's own tests replace its two process calls.

Does not prove: a live container, that the image holds pytest (cowork-image.yml builds it), or a live SDK session.
"""

from __future__ import annotations

import ast
import asyncio
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from probos.build_queue import BuildQueue
from probos.cognitive import copilot_adapter as sdk
from probos.cognitive.builder import BuildSpec
from probos.config_models.operations import CommandPolicyConfig, ExecutionConfig
from probos.execution.command_gate import (
    CALL_SITES,
    COMMAND_POLICY_UNAVAILABLE_MESSAGE,
    CommandPolicyGate,
    call_site_dialect,
    serving_dialects,
)
from probos.execution.command_policy import self_test
from probos.routers.build import get_build_queue
from probos.security import build_sandbox, container_sandbox, secret_masking
from probos.security.container_sandbox import (
    CommandOutcome,
    ContainerExec,
    DockerContainerSandbox,
    InProcessContainerSandbox,
    SandboxLimits,
)
from probos.security.secret_masking import MASKING_FAILED_TEXT
from probos.startup import finalize
from tests import test_bf896_dispatcher_confinement_seam as seam
from tests.test_ad1200_repository_instruction_wire import _runtime
from tests.test_ad1337_render_seam import _raise_values, _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known
from tests.test_bf896_dispatcher_confinement_seam import sandbox as _session_tmp  # noqa: F401 -- autouse: temp root

ROOT = Path(__file__).resolve().parents[1]
VALUE = "tok-B7d2Lx9Pz4Wm8Rk3"
PLACEHOLDER = "<secret:github>"
COMMAND = "python -m pytest -q tests"
IMAGE = "probos/cowork-base:latest"
#: The names under which Docker's client would hand a container its own proxy settings.
PROXY_NAMES = (
    "HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "FTP_PROXY", "ftp_proxy", "NO_PROXY", "no_proxy",
    "ALL_PROXY", "all_proxy",
)
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def _outcome(
    stdout: str = "", stderr: str = "", *, code: int = 0, error: str | None = None, isolated: bool = True,
    stopped: bool = True,
) -> CommandOutcome:
    return CommandOutcome(code == 0, code, stdout, stderr, 1.0, isolated, error, stopped)


class _Backend:
    """An isolating backend: it records each request and answers with ``act``'s outcome, awaited if need be."""

    name = "fake"
    isolated = True

    def __init__(self, act: Callable[[ContainerExec], Any] | None = None) -> None:
        self.requests: list[ContainerExec] = []
        self._act = act

    async def run(self, request: ContainerExec) -> CommandOutcome:
        self.requests.append(request)
        answer = _outcome("ok\n") if self._act is None else self._act(request)
        return await answer if asyncio.iscoroutine(answer) else answer


class _Audit:
    def __init__(self, error: Exception | None = None) -> None:
        self.entries: list[tuple[str, str]] = []
        self._error = error

    def append(self, *, category: str, detail: str) -> None:
        if self._error is not None:
            raise self._error
        self.entries.append((category, detail))


def _rule(name: str, program: str, decision: str, **extra: Any) -> dict[str, Any]:
    rule = {"name": name, "pattern": [program], "decision": decision, "justification": f"{name} because", **extra}
    return {**rule, "alternative": "use the tool"} if decision == "forbid" else rule


def _config(*rules: dict[str, Any], **limits: Any) -> ExecutionConfig:
    policy = {"rules": list(rules), "unmatched_decision": "allow"} if rules else {}
    return ExecutionConfig(
        build_sandbox_enabled=True, command_policy=CommandPolicyConfig.model_validate(policy), **limits,
    )


def _gate(config: ExecutionConfig) -> CommandPolicyGate:
    """The runtime's gate as a Windows host builds it, on any host: without the policy of the container's shell."""
    return CommandPolicyGate(config.command_policy, platform="win32")


def _sandboxes(
    backend: Any, *rules: dict[str, Any], masker: Any = None, audit: Any = None, **limits: Any,
) -> build_sandbox.BuildSandboxes:
    config = _config(*rules, **limits)
    made = build_sandbox.make_build_sandboxes(
        config, gate=_gate(config), masker=masker, audit_log=lambda: audit,
        backend=backend if callable(backend) else lambda: backend,
    )
    assert made is not None
    return made


def _open(
    directory: Path, backend: Any, *rules: dict[str, Any], **kwargs: Any,
) -> tuple[build_sandbox.BuildSandbox, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    sandboxes = _sandboxes(backend, *rules, **kwargs)
    return sandboxes.open(build_id="b1", session_dir=str(directory), records=records), records


# --- one command -------------------------------------------------------------------------------------------------


async def test_a_command_sees_only_the_session_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 1000, raising=False)
    monkeypatch.setattr(os, "getgid", lambda: 1001, raising=False)
    backend = _Backend(lambda _request: _outcome("2 passed\n", "a warning\n", code=1))
    box, records = _open(tmp_path, backend)

    reply = await box.run_command(COMMAND)

    [request] = backend.requests
    assert (request.command, request.entrypoint) == (["-c", COMMAND], "/bin/sh")
    assert (request.workspace_root, request.egress_policy, request.pull) == (tmp_path, "none", "never")
    assert request.env == {
        "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_ADDOPTS": "-p no:cacheprovider", **dict.fromkeys(PROXY_NAMES, ""),
    }
    assert (request.user, request.image) == ("1000:1001", IMAGE)
    assert request.limits == SandboxLimits(wall_timeout_seconds=60.0, max_output_bytes=1024 * 1024)
    assert reply.startswith("exit code 1 after ") and "2 passed" in reply and "a warning" in reply
    assert [r["state"] for r in records] == ["completed"]


@pytest.mark.parametrize("case", ["none", "not-isolating", "no-docker"])
async def test_without_an_isolating_backend_nothing_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    launched: list[Any] = []

    def launch(*args: Any, **_kwargs: Any) -> Any:
        launched.append(args)
        raise AssertionError("a process was started on the host")

    if case == "no-docker":
        monkeypatch.setattr(build_sandbox.shutil, "which", lambda _name: None)
        config = _config()
        made = build_sandbox.make_build_sandboxes(config, gate=_gate(config), masker=None, audit_log=lambda: None)
        assert made is not None
        records: list[dict[str, Any]] = []
        box = made.open(build_id="b1", session_dir=str(tmp_path), records=records)
    else:
        box, records = _open(tmp_path, lambda: None if case == "none" else InProcessContainerSandbox())
    for owner, name in (
        (subprocess, "Popen"), (subprocess, "run"),
        (asyncio, "create_subprocess_exec"), (asyncio, "create_subprocess_shell"),
    ):
        monkeypatch.setattr(owner, name, launch)

    assert await box.run_command(COMMAND) == build_sandbox.NO_BACKEND
    assert launched == []
    assert [(r["state"], r["tier"]) for r in records] == [("refused_no_backend", "none")]


@pytest.mark.parametrize("decision", ["forbid", "escalate"])
async def test_the_policy_refuses_before_any_backend(tmp_path: Path, decision: str) -> None:
    asked: list[int] = []
    box, records = _open(tmp_path, lambda: asked.append(1), _rule("no-pip", "pip", decision))

    reply = await box.run_command("pip install left-pad")

    assert asked == [], "a backend was looked up for a refused command"
    assert "no-pip" in reply and "was not run" in reply
    [record] = records
    assert (record["state"], record["policy"]["decision"], record["policy"]["approval"]) == ("refused_policy", decision, None)
    assert record["policy"]["call_site"] == "build_sandbox"
    if decision == "escalate":
        assert "no approval was requested" in reply
        assert reply.endswith(f"Reference: {record['policy']['canonical_key'][:16]}.")


def test_the_sandbox_dialect_is_posix_on_every_platform() -> None:
    assert [call_site_dialect("build_sandbox", platform) for platform in ("win32", "linux", "darwin")] == ["posix"] * 3
    assert "build_sandbox" not in CALL_SITES
    assert serving_dialects("win32") == ("cmd", "powershell"), "startup tests no rule under posix there"


@pytest.mark.parametrize(("decision", "holds"), [("forbid", True), ("allow", False)], ids=["holds", "fails"])
def test_preparing_a_site_leaves_the_shells_as_they_were(
    caplog: pytest.LogCaptureFixture, decision: str, holds: bool,
) -> None:
    # /bin/sh compares the program of an allow rule as written, and that of a forbid rule in any case.
    gate = _gate(_config(_rule("dir-rule", "dir", decision, match=["DIR /w"])))

    def shells() -> list[Any]:
        return [gate.judge("DIR /w", site=site, search_path=None).record for site in CALL_SITES]

    before = shells()
    assert [record["dialect"] for record in before] == ["cmd", "powershell"], "premise: a Windows host's gate"

    assert [gate.prepare("build_sandbox"), gate.prepare("build_sandbox")] == [holds, holds]

    assert shells() == before
    loaded = [report.dialect for report in gate.self_test_reports]
    assert loaded == ["cmd", "powershell", *(["posix"] if holds else [])]
    warned = [message for message in caplog.messages if "every command of build_sandbox is refused" in message]
    assert len(warned) == (0 if holds else 2) and all("'dir-rule'" in message for message in warned)


def test_preparing_a_site_without_rules_builds_no_policy() -> None:
    gate = _gate(_config())
    assert gate.prepare("build_sandbox") is True
    assert (gate.self_test_reports, gate.digest) == ((), None)
    assert gate.judge(COMMAND, site="build_sandbox", search_path=None).runs


@pytest.mark.parametrize("case", ["self-test", "judge"])
async def test_a_policy_that_cannot_judge_refuses_every_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    if case == "self-test":
        # An allowed program is compared in any case on Windows, and as written under posix: the example fails there.
        rule = _rule("dir-only", "dir", "allow", match=["DIR /w"])
        config = _config(rule)
        assert self_test(config.command_policy, dialect="posix").passed is False, "premise"
        assert [report.dialect for report in _gate(config).self_test_reports] == ["cmd", "powershell"], "premise: it builds"
    else:
        rule = _rule("no-pip", "pip", "forbid")

        def broken(*_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("no answer")

        monkeypatch.setattr(CommandPolicyGate, "judge", broken)
    backend = _Backend()
    box, records = _open(tmp_path, backend, rule)

    assert await box.run_command(COMMAND) == COMMAND_POLICY_UNAVAILABLE_MESSAGE
    assert backend.requests == [] and [r["state"] for r in records] == ["refused_policy_unavailable"]


async def test_the_count_cap(tmp_path: Path) -> None:
    backend = _Backend()
    box, records = _open(tmp_path, backend, build_sandbox_max_commands=2)

    replies = [await box.run_command(COMMAND) for _ in range(3)]

    assert len(backend.requests) == 2 and "used its 2 commands" in replies[2]
    assert [r["sequence"] for r in records] == [1, 2], "a call past the cap ran nothing and leaves no record"


async def test_the_seconds_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [100.0]
    monkeypatch.setattr(build_sandbox, "time", SimpleNamespace(monotonic=lambda: clock[0]))

    def act(_request: ContainerExec) -> CommandOutcome:
        clock[0] += 50.0
        return _outcome()

    backend = _Backend(act)
    box, _records = _open(
        tmp_path, backend, build_sandbox_command_timeout_seconds=40.0, build_sandbox_max_seconds=60.0,
    )

    replies = [await box.run_command(COMMAND) for _ in range(3)]

    assert [r.limits.wall_timeout_seconds for r in backend.requests] == [40.0, 10.0]
    assert [r.deadline for r in backend.requests] == [140.0, 160.0], "each command ends within the session's total"
    assert "used their 60 seconds" in replies[2]


async def test_commands_run_one_at_a_time(tmp_path: Path) -> None:
    running, most = [0], [0]

    async def act(_request: ContainerExec) -> CommandOutcome:
        running[0] += 1
        most[0] = max(most[0], running[0])
        await asyncio.sleep(0.01)
        running[0] -= 1
        return _outcome()

    box, _records = _open(tmp_path, _Backend(act))
    await asyncio.gather(*(box.run_command(COMMAND) for _ in range(3)))
    assert most == [1]


async def test_an_ended_command_says_why(tmp_path: Path) -> None:
    box, records = _open(tmp_path, _Backend(lambda _r: _outcome("partial", error="docker wall timeout after 60.0s")))
    reply = await box.run_command(COMMAND)
    assert reply == "The command was ended: docker wall timeout after 60.0s. Its output is not shown."
    assert [(r["state"], r["exit_code"]) for r in records] == [("ended", None)]


async def test_a_backend_that_never_answers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(build_sandbox, "CLEANUP_SECONDS", 0.05)

    async def never(_request: ContainerExec) -> CommandOutcome:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    backend = _Backend(never)
    box, records = _open(tmp_path, backend, build_sandbox_command_timeout_seconds=0.01)

    async with asyncio.timeout(10):
        assert await box.run_command(COMMAND) == build_sandbox.NOT_CONFIRMED
        assert await box.run_command(COMMAND) == build_sandbox.SESSION_ENDED
        assert await box.close() is False
    assert len(backend.requests) == 1 and [r["state"] for r in records] == ["not_confirmed"]


@pytest.mark.parametrize("case", ["call", "close"])
async def test_a_call_is_held_no_longer_than_it_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    # A stand-in clock and a stand-in wait, for a backend that never answers. A command has 40 s here.
    clock, waits = [100.0], []

    async def wait(tasks: set[Any], *, timeout: float) -> tuple[set[Any], set[Any]]:
        waits.append(timeout)
        if case == "close" and len(waits) == 1:
            await asyncio.Event().wait()  # the session ends during the command
        clock[0] += timeout
        return set(), tasks

    async def never(_request: ContainerExec) -> CommandOutcome:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    monkeypatch.setattr(asyncio, "wait", wait)
    monkeypatch.setattr(build_sandbox, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    box, _records = _open(tmp_path, _Backend(never), build_sandbox_command_timeout_seconds=40.0)

    if case == "call":
        assert await box.run_command(COMMAND) == build_sandbox.NOT_CONFIRMED
        assert (clock, waits) == ([185.0], [85.0, 0.0]), "the call was held longer than 40 s and 45 s"
        await asyncio.sleep(0)
        return
    call = asyncio.create_task(box.run_command(COMMAND))
    while not waits:
        await asyncio.sleep(0)
    clock[0] += 10.0
    assert await box.close() is False
    assert waits == [85.0, 45.0], "the end of a session waits 45 s at most"
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call


async def test_a_backend_that_raises(tmp_path: Path) -> None:
    def act(_request: ContainerExec) -> CommandOutcome:
        raise RuntimeError(VALUE)

    box, records = _open(tmp_path, _Backend(act))
    assert await box.run_command(COMMAND) == build_sandbox.NOT_CONFIRMED
    assert await box.close() is False and [r["state"] for r in records] == ["not_confirmed"]


async def test_an_outcome_that_was_not_isolated_shows_no_output(tmp_path: Path) -> None:
    box, records = _open(tmp_path, _Backend(lambda _r: _outcome("from the host", isolated=False, error="no docker")))
    assert await box.run_command(COMMAND) == "The command was not run in an isolated container: no docker."
    assert [(r["state"], r["tier"]) for r in records] == [("not_isolated", "none")]


@pytest.mark.parametrize("command", [None, 7, "  ", "a\x00b", "x" * (build_sandbox.MAX_COMMAND_CHARS + 1)],
                         ids=["none", "number", "blank", "nul", "long"])
async def test_a_malformed_call_runs_nothing(tmp_path: Path, command: Any) -> None:
    backend = _Backend()
    box, records = _open(tmp_path, backend)
    assert await box.run_command(command) == build_sandbox.BAD_COMMAND
    assert backend.requests == [] and records == []


async def test_output_is_masked_before_it_is_cut(tmp_path: Path) -> None:
    lead = "x" * (build_sandbox.SHOWN_HEAD_CHARS - len("--- stdout ---\n") - 5)
    output = lead + VALUE + "y" * build_sandbox.SHOWN_TAIL_CHARS * 2
    box, _records = _open(tmp_path, _Backend(lambda _r: _outcome(output)), masker=_real_masker(tmp_path, github=VALUE))

    reply = await box.run_command(COMMAND)

    assert VALUE[:5] not in reply, "the cut left the first part of a known value"
    assert f"x{PLACEHOLDER[:5]}\n[... " in reply and "characters not shown" in reply


async def test_a_failed_pass_withholds_the_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    box, _records = _open(tmp_path, _Backend(lambda _r: _outcome(f"it is {VALUE}")), masker=masker)
    reply = await box.run_command(COMMAND)
    assert reply.startswith("exit code 0 after ") and reply.endswith(f"\n{MASKING_FAILED_TEXT}")


# --- evidence ----------------------------------------------------------------------------------------------------


async def test_each_command_leaves_a_record_without_its_text(tmp_path: Path) -> None:
    audit = _Audit()
    box, records = _open(
        tmp_path, _Backend(lambda _r: _outcome("four")), _rule("no-pip", "pip", "forbid"), audit=audit,
    )

    await box.run_command(COMMAND)
    await box.run_command("pip install left-pad")

    assert [(r["sequence"], r["state"], r["tier"], r["output_bytes"]) for r in records] == [
        (1, "completed", "fake", 4), (2, "refused_policy", "none", 0),
    ]
    assert set(records[0]) == {
        "build_id", "sequence", "state", "tier", "policy", "exit_code", "duration_ms", "output_bytes",
        "command_sha256", "command_chars",
    }
    assert [category for category, _detail in audit.entries] == ["build_sandbox_command"] * 2
    assert [json.loads(detail) for _category, detail in audit.entries] == records
    kept = json.dumps(records)
    assert "pytest" not in kept and "left-pad" not in kept and "four" not in kept


@pytest.mark.parametrize("case", ["fails", "absent"])
async def test_an_audit_log_that_fails_or_is_absent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    box, records = _open(tmp_path, _Backend(), audit=_Audit(RuntimeError("full")) if case == "fails" else None)
    assert (await box.run_command(COMMAND)).startswith("exit code 0")
    assert len(records) == 1
    warned = [r.getMessage() for r in caplog.records if r.name == build_sandbox.__name__]
    assert len(warned) == 1 and ("not confirmed" if case == "fails" else "no audit log") in warned[0]


async def test_the_queue_route_shows_the_records() -> None:
    queue = BuildQueue()
    build = queue.enqueue(BuildSpec(title="t", description="d"))
    build.sandbox_commands.append({"sequence": 1})
    answer = await get_build_queue(SimpleNamespace(build_queue=queue))
    assert [item["sandbox_commands"] for item in answer["items"]] == [[{"sequence": 1}]]


# --- the session, through the queue ------------------------------------------------------------------------------


async def _call(state: seam._Sdk, name: str, **arguments: Any) -> str:
    """What the SDK does with a tool call: the registered handler, with an invocation object."""
    [tool] = [tool for tool in state.configs[-1]["tools"] if tool.name == name]
    return (await tool.handler(SimpleNamespace(arguments=arguments))).text_result_for_llm


def _prompts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    sent: list[str] = []
    real = seam._FakeSession.send_and_wait

    async def send_and_wait(self: seam._FakeSession, prompt: dict[str, str], *, timeout: float) -> None:
        sent.append(prompt["prompt"])
        await real(self, prompt, timeout=timeout)

    monkeypatch.setattr(seam._FakeSession, "send_and_wait", send_and_wait)
    return sent


async def _build(
    monkeypatch: pytest.MonkeyPatch, repo: Path, state: seam._Sdk, backend: Any, *, masker: Any = None, audit: Any = None,
) -> Any:
    dispatcher, build, _calls = seam._prepare(monkeypatch, repo, state)
    sandboxes = None if backend is None else _sandboxes(backend, masker=masker, audit=audit)
    dispatcher.set_visiting_session(secret_masker=masker, sandboxes=sandboxes)
    await dispatcher._execute_build(build)
    return build


def _changed(repo: Path, build: Any) -> list[str]:
    assert build.status == "reviewing", build.error
    return seam._out(repo, "diff", "--name-only", "main", build.result.branch_name).splitlines()


@needs_git
async def test_with_the_flag_off_the_session_is_what_it_was(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, state = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk()

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._NEW, seam._NEW_MOD)
        s.ask(seam._Request(kind=seam._Kind.SHELL, full_command_text=COMMAND))
        s.ask(seam._Request(kind=seam._Kind.CUSTOM_TOOL, tool_name="run_in_sandbox"))

    state.script = session
    dispatcher, build, calls = seam._prepare(monkeypatch, repo, state)
    runtime = SimpleNamespace(
        build_dispatcher=dispatcher, config=SimpleNamespace(execution=ExecutionConfig()),
        command_policy_gate=object(),  # it has no ``prepare``: with the flag off nobody asks for it
    )
    finalize._wire_visiting_sessions(runtime=runtime, secret_masker=None)
    await dispatcher._execute_build(build)

    assert (calls[0]["secret_masker"], calls[0]["sandbox"]) == (None, None)
    [tool] = state.configs[0]["tools"]
    assert tool.name == "standing_orders_lookup"
    assert tool.handler.__func__ is sdk.CopilotBuilderAdapter._handle_standing_orders, "the handler was wrapped"
    assert "run_in_sandbox" not in state.configs[0]["system_message"]["content"]
    assert [(kind, verdict) for kind, _subject, verdict in state.requests] == [
        ("write", seam._APPROVED), ("shell", seam._DENIED), ("custom-tool", seam._DENIED),
    ]
    assert _changed(repo, build) == [seam._NEW] and build.sandbox_commands == []


@needs_git
async def test_a_shell_request_stays_denied_with_a_sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, state, backend = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk(), _Backend()

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._NEW, seam._NEW_MOD)
        s.ask(seam._Request(kind=seam._Kind.CUSTOM_TOOL, tool_name="run_in_sandbox"))
        s.ask(seam._Request(kind=seam._Kind.SHELL, full_command_text=COMMAND))

    state.script = session
    await _build(monkeypatch, repo, state, backend)

    assert [(kind, verdict) for kind, _subject, verdict in state.requests] == [
        ("write", seam._APPROVED), ("custom-tool", seam._APPROVED), ("shell", seam._DENIED),
    ]
    assert backend.requests == []
    assert "run_in_sandbox" in state.configs[0]["system_message"]["content"]


@needs_git
@pytest.mark.parametrize("refused", [False, True], ids=["committed", "refused"])
async def test_a_queued_build_runs_its_tests_and_then_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refused: bool,
) -> None:
    repo, state, audit = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk(), _Audit()
    seen: dict[str, Any] = {}

    def act(request: ContainerExec) -> CommandOutcome:
        assert request.workspace_root is not None
        seen["root"], seen["files"] = request.workspace_root, sorted(seam._snapshot(request.workspace_root))
        if refused:  # what the command writes meets the same write rule as what the session writes
            config = request.workspace_root / "src" / ".GiT" / "config"
            config.parent.mkdir()
            config.write_text("[core]\n", encoding="utf-8")
        return _outcome(f"1 passed; the key is {VALUE}\n")

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._A, seam._A_V2)
        s.write(seam._NEW, seam._NEW_MOD)
        seen["reply"] = await _call(state, "run_in_sandbox", command=COMMAND)

    state.script = session
    build = await _build(
        monkeypatch, repo, state, _Backend(act), masker=_real_masker(tmp_path, github=VALUE), audit=audit,
    )

    assert seen["root"] == state.session_dirs[0] and seen["files"] == [seam._A, seam._B, seam._NEW]
    assert "1 passed" in seen["reply"] and PLACEHOLDER in seen["reply"] and VALUE not in seen["reply"]
    assert [(r["build_id"], r["state"], r["tier"]) for r in build.sandbox_commands] == [(build.id, "completed", "fake")]
    assert [json.loads(detail) for _category, detail in audit.entries] == build.sandbox_commands
    if refused:
        assert build.status == "failed" and "Forbidden path (.git alias)" in build.error
        assert not build.result.commit_hash and seam._out(repo, "rev-list", "--all", "--count") == "1"
    else:
        assert _changed(repo, build) == [seam._A, seam._NEW]
        assert seam._show(repo, build.result.branch_name, seam._A) == seam._A_V2
    assert not state.session_dirs[0].exists()


@needs_git
async def test_a_command_still_running_at_the_end_is_ended_before_the_scan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, state, late = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk(), "src/probos/late.py"

    async def act(request: ContainerExec) -> CommandOutcome:
        assert request.stop is not None and request.workspace_root is not None
        while not request.stop.is_set():
            await asyncio.sleep(0.01)
        (request.workspace_root / late).write_text("LATE = 1\n", encoding="utf-8")  # its last write, seen by the scan
        return _outcome(error="its caller stopped it")

    backend, calls = _Backend(act), []

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._NEW, seam._NEW_MOD)
        calls.append(asyncio.create_task(_call(state, "run_in_sandbox", command=COMMAND)))
        while not backend.requests:
            await asyncio.sleep(0)

    state.script = session
    build = await _build(monkeypatch, repo, state, backend)

    assert _changed(repo, build) == [late, seam._NEW]
    assert "was ended: its caller stopped it" in await calls[0]


@needs_git
@pytest.mark.parametrize("case", ["stand-in", "docker"])
async def test_a_container_that_may_still_run_fails_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    repo, state, replies = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk(), []
    refs = seam._refs(repo)
    backend: Any = _Backend(lambda _r: _outcome(error="docker wall timeout", stopped=False))
    asked: list[Any] = backend.requests
    if case == "docker":  # the operator switches the daemon meanwhile: the new one has no such container
        asked = _Docker(monkeypatch, _Proc(b"1 passed\n"), switch="start").calls
        backend = DockerContainerSandbox()

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._NEW, seam._NEW_MOD)
        replies.extend([await _call(state, "run_in_sandbox", command=COMMAND) for _ in range(2)])

    state.script = session
    build = await _build(monkeypatch, repo, state, backend)

    assert replies == [build_sandbox.NOT_CONFIRMED, build_sandbox.SESSION_ENDED]
    assert len(asked) == (4 if case == "docker" else 1), "the second command reached the backend"
    assert build.status == "failed" and "not confirmed gone" in build.error
    assert seam._refs(repo) == refs


@needs_git
async def test_a_link_out_of_the_session_directory_is_not_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, state = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.py").write_text("HOST = 1\n", encoding="utf-8")

    def act(request: ContainerExec) -> CommandOutcome:
        assert request.workspace_root is not None
        linked = request.workspace_root / "src" / "probos" / "linked"
        if sys.platform == "win32":  # a junction needs no privilege
            import _winapi

            _winapi.CreateJunction(str(outside), str(linked))
        else:
            linked.mkdir()
            (linked / "leak.py").symlink_to(outside / "leak.py")
        assert (linked / "leak.py").read_text(encoding="utf-8") == "HOST = 1\n", "premise: the link leads out"
        return _outcome()

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._NEW, seam._NEW_MOD)
        await _call(state, "run_in_sandbox", command="ln -s /etc linked")

    state.script = session
    build = await _build(monkeypatch, repo, state, _Backend(act))

    assert _changed(repo, build) == [seam._NEW]
    assert (outside / "leak.py").read_text(encoding="utf-8") == "HOST = 1\n", "the cleanup followed the link"


# --- masking (ad-1337 R29 and R33) -------------------------------------------------------------------------------


class _Index:
    """A codebase index whose answers hold the value."""

    def read_source(self, _path: str, _start: Any, _end: Any) -> str:
        return f"KEY = '{VALUE}'\n"

    def query(self, _concept: str) -> dict[str, str]:
        return {"match": VALUE}

    def find_callers(self, _name: str) -> list[str]:
        raise RuntimeError(VALUE)


@pytest.mark.parametrize("source", ["given", "runtime", "none"])
async def test_the_prompt_and_the_replies_are_masked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    # "given" is the queued route (R33), "runtime" the direct one (builder.py passes its runtime).
    masker = None if source == "none" else _real_masker(tmp_path, github=VALUE)
    runtime = _runtime(tmp_path) if source == "runtime" else None
    if runtime is not None:
        runtime.secret_masker = masker
    state, replies = seam._Sdk(), []
    state.install(monkeypatch)
    prompts = _prompts(monkeypatch)

    async def session(_s: seam._FakeSession) -> None:
        replies.append(await _call(state, "codebase_read_source", file_path="a.py"))
        replies.append(await _call(state, "codebase_query", concept="key"))
        try:
            replies.append(await _call(state, "codebase_find_callers", method_name="run"))
        except RuntimeError as exc:
            replies.append(str(exc))

    state.script = session
    work = tmp_path / "work"
    work.mkdir()
    adapter = sdk.CopilotBuilderAdapter(
        cwd=str(work), codebase_index=_Index(), runtime=runtime,  # type: ignore[arg-type]
        secret_masker=masker if source == "given" else None,
    )
    spec = BuildSpec(title="t", description=f"Use {VALUE}.", target_files=["src/a.py"])
    files = {"src/a.py": f"KEY = '{VALUE}'\n"}
    await adapter.start()
    await adapter.execute(spec, files)
    await adapter.stop()

    assert len(prompts) == 1 and len(replies) == 3
    if masker is not None:
        assert [text for text in (*prompts, *replies) if VALUE in text] == []
        assert prompts[0] == adapter._build_prompt(spec, files).replace(VALUE, PLACEHOLDER)
        assert replies[:2] == [f"KEY = '{PLACEHOLDER}'\n", json.dumps({"match": PLACEHOLDER}, indent=2)]
        assert replies[2] == "The tool failed: RuntimeError"
    else:
        assert prompts[0] == adapter._build_prompt(spec, files)
        assert replies == [f"KEY = '{VALUE}'\n", json.dumps({"match": VALUE}, indent=2), VALUE]


@needs_git
async def test_a_failed_pass_opens_no_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, state = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk()
    masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    build = await _build(monkeypatch, repo, state, None, masker=masker)
    assert state.configs == [] and build.status == "failed" and "the build prompt was not sent" in build.error


async def test_the_session_waits_for_the_priming(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    state = seam._Sdk()
    state.install(monkeypatch)
    masker, answers = _real_masker(tmp_path, github=VALUE), [True, True, False]
    monkeypatch.setattr(masker, "priming_pending", lambda: answers.pop(0))
    adapter = sdk.CopilotBuilderAdapter(cwd=str(tmp_path), secret_masker=masker)
    await adapter.start()
    await adapter.execute(BuildSpec(title="t", description="d"), {})
    assert answers == [] and len(state.configs) == 1


@needs_git
async def test_finalize_hands_the_dispatcher_its_masker_and_sandboxes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, state = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk()
    dispatcher, build, calls = seam._prepare(monkeypatch, repo, state)
    masker, execution = _real_masker(tmp_path, github=VALUE), ExecutionConfig(build_sandbox_enabled=True)
    runtime = SimpleNamespace(build_dispatcher=dispatcher, config=SimpleNamespace(execution=execution))

    finalize._wire_visiting_sessions(runtime=runtime, secret_masker=masker)
    await dispatcher._execute_build(build)

    assert calls[0]["secret_masker"] is masker and type(calls[0]["sandbox"]) is build_sandbox.BuildSandbox
    finalize._wire_visiting_sessions(runtime=SimpleNamespace(build_dispatcher=None), secret_masker=masker)
    # The startup calls it once, with the masker it has just made.
    source = Path(finalize.__file__).read_text(encoding="utf-8")
    call = "\n    _wire_visiting_sessions(runtime=runtime, secret_masker=secret_masker)\n"
    assert source.count(call) == 1
    assert source.index("secret_masker = _wire_secret_masker(runtime=runtime)") < source.index(call)


@needs_git
async def test_finalize_hands_the_sandbox_the_runtimes_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, state, replies = seam._make_repo(tmp_path / "repo", seam._SEEDED), seam._Sdk(), []

    async def session(s: seam._FakeSession) -> None:
        s.write(seam._NEW, seam._NEW_MOD)
        replies.append(await _call(state, "run_in_sandbox", command="pip install left-pad"))

    state.script = session
    dispatcher, build, _calls = seam._prepare(monkeypatch, repo, state)
    execution = _config(_rule("no-pip", "pip", "forbid"))
    runtime = SimpleNamespace(
        build_dispatcher=dispatcher, config=SimpleNamespace(execution=execution), command_policy_gate=_gate(execution),
    )
    finalize._wire_visiting_sessions(runtime=runtime, secret_masker=None)
    await dispatcher._execute_build(build)

    assert len(replies) == 1 and "no-pip" in replies[0] and "was not run" in replies[0]
    [record] = build.sandbox_commands
    assert (record["state"], record["policy"]["call_site"], record["policy"]["dialect"]) == (
        "refused_policy", "build_sandbox", "posix",
    )
    assert _changed(repo, build) == [seam._NEW]


def test_the_models_command_opens_no_session() -> None:
    source = (ROOT / "src/probos/experience/commands/commands_llm.py").read_text(encoding="utf-8")
    used = {
        node.attr for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "adapter"
    }
    assert used == {"start", "list_available_models", "stop"}, "a session here needs a masker (AD-1335, R33)"


# --- the Docker backend ------------------------------------------------------------------------------------------


class _Proc:
    """A ``docker start --attach`` process that ends by itself, or only when killed."""

    def __init__(self, stdout: bytes = b"", stderr: bytes = b"", *, ends: bool = True, code: int = 0) -> None:
        self.stdout, self.stderr = io.BytesIO(stdout), io.BytesIO(stderr)
        self.returncode: int | None = None
        self.killed = False
        self._ends, self._code = ends, code

    def wait(self, timeout: float | None = None) -> int:
        if not self._ends and not self.killed:
            time.sleep(0.01)
            raise subprocess.TimeoutExpired("docker", timeout or 0.0)
        self.returncode = self._code
        return self._code

    def kill(self) -> None:
        self.killed = True


class _Slow(_Proc):
    """A client on a stand-in clock that ends only when killed, and with ``stuck`` not even then."""

    def __init__(self, clock: list[float], *, stuck: bool = False) -> None:
        super().__init__(ends=False)
        self._clock, self._stuck = clock, stuck

    def wait(self, timeout: float | None = None) -> int:
        if self.killed and not self._stuck:
            return super().wait(timeout)
        self._clock[0] += timeout or 0.0
        raise subprocess.TimeoutExpired("docker", timeout or 0.0)


class _Docker:
    """The ``docker`` command in place of the backend's two process calls, in its module only. Each of its two daemons
    knows the containers it made, and a removal is answered from what the daemon in use has, as docker's client does it.

    ``switch``: the call after which the client talks to the other daemon. ``outlives``: the container still runs when its
    client has ended. ``answers`` replaces the answer to a call. ``takes`` is what a call needs on ``clock``.
    """

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, proc: Any, *, switch: str = "", outlives: bool = False,
        answers: dict[str, Any] | None = None, takes: dict[str, float] | None = None, clock: list[float] | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.daemons: list[set[str]] = [set(), set()]
        self._proc, self._switch, self._outlives, self._used = proc, switch, outlives, 0
        self._answers = {} if answers is None else answers
        self._takes = {} if takes is None else takes
        self._clock = [0.0] if clock is None else clock
        self._started: set[str] = set()
        monkeypatch.setattr(container_sandbox, "subprocess", SimpleNamespace(
            Popen=self._popen, run=self._run, PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL,
            TimeoutExpired=subprocess.TimeoutExpired, SubprocessError=subprocess.SubprocessError,
            CompletedProcess=subprocess.CompletedProcess,
        ))
        if clock is not None:
            for module in (build_sandbox, container_sandbox):
                monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: clock[0]))

    @property
    def verbs(self) -> list[str]:
        return [self._verb(call) for call in self.calls]

    @staticmethod
    def _verb(args: list[str]) -> str:
        return "rm --force" if args[1:3] == ["rm", "--force"] else args[1]

    def _popen(self, args: list[str], **_kwargs: Any) -> Any:
        self.calls.append(args)
        if isinstance(self._proc, Exception):
            raise self._proc
        assert args[-1] in self.daemons[self._used], "premise: the container was made on this daemon"
        self._started.add(args[-1])
        if self._switch == "start":
            self._used = 1
        return self._proc

    def _run(self, args: list[str], *, timeout: float, **_kwargs: Any) -> Any:
        self.calls.append(args)
        verb = self._verb(args)
        name = args[args.index("--name") + 1] if verb == "create" else args[-1]
        ended = name not in self._started or self._proc.killed or self._proc.returncode is not None
        assert ended, "the container was removed while its client still ran"
        took = self._takes.get(verb, 0.0)
        self._clock[0] += min(took, timeout)
        if took > timeout:
            raise subprocess.TimeoutExpired("docker", timeout)
        answer = self._answers.get(verb)
        if isinstance(answer, Exception):
            raise answer
        return subprocess.CompletedProcess(args, *(answer or self._answer(verb, name)))

    def _answer(self, verb: str, name: str) -> tuple[int, str, str]:
        """(exit code, stdout, stderr) of docker's client. A forced removal of an unknown name is no error to it."""
        known = self.daemons[self._used]
        if verb == "create":
            known.add(name)
            return 0, "0f3c\n", ""
        if name not in known:
            return 0 if verb == "rm --force" else 1, "", f"Error response from daemon: No such container: {name}\n"
        if verb == "rm" and name in self._started and (self._outlives or self._proc.killed):
            return 1, "", f"Error response from daemon: cannot remove container {name}: container is running\n"
        known.remove(name)
        return 0, f"{name}\n", ""


async def test_the_docker_arguments_of_a_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 1000, raising=False)
    monkeypatch.setattr(os, "getgid", lambda: 1001, raising=False)
    docker = _Docker(monkeypatch, _Proc(b"3 passed\n"))
    box, _records = _open(tmp_path, DockerContainerSandbox())

    assert "3 passed" in await box.run_command(COMMAND)

    [args, start, removal] = docker.calls
    name = args[args.index("--name") + 1]
    assert name.startswith(container_sandbox.CONTAINER_NAME_START)
    assert (start, removal) == (["docker", "start", "--attach", name], ["docker", "rm", "--volumes", name])
    assert args == [
        "docker", "create", "--name", name, "--pull", "never", "--entrypoint", "/bin/sh", "--user", "1000:1001",
        "--network", "none", "-v", f"{tmp_path}:/workspace:rw", "-w", "/workspace", "--memory", "512m", "--cpus", "1.0",
        "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTEST_ADDOPTS=-p no:cacheprovider",
        *(part for proxy in PROXY_NAMES for part in ("-e", f"{proxy}=")), IMAGE, "-c", COMMAND,
    ]


async def test_a_docker_run_returns_both_streams(monkeypatch: pytest.MonkeyPatch) -> None:
    docker = _Docker(monkeypatch, _Proc(b"a\r\nb", b"bad \xff", code=3))
    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"]))
    assert (outcome.stdout, outcome.stderr, outcome.exit_code) == ("a\nb", "bad \ufffd", 3)
    assert (outcome.success, outcome.isolated, outcome.error, outcome.stopped) == (False, True, None, True)
    assert docker.verbs == ["create", "start", "rm"], "the end of the client does not prove the container's"
    assert docker.daemons == [set(), set()]


async def test_a_docker_client_that_ends_before_its_container(monkeypatch: pytest.MonkeyPatch) -> None:
    # It lost its connection. Its exit code is one that a failing command gives too, and the container still ran.
    docker = _Docker(monkeypatch, _Proc(b"partial", b"unexpected EOF", code=1), outlives=True)
    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"]))
    assert docker.verbs == ["create", "start", "rm", "rm --force"]
    assert outcome.error == "docker's client ended before its container did"
    assert (outcome.isolated, outcome.stopped, outcome.stdout, outcome.exit_code) == (True, True, "", -1)


@pytest.mark.parametrize(
    ("answer", "said"),
    [((1, "", "Error response from daemon: No such image: probos/cowork-base:latest\n"), "No such image"),
     (subprocess.TimeoutExpired("docker", 60.0), "TimeoutExpired")],
    ids=["refused", "no-answer"],
)
async def test_a_docker_that_makes_no_container_starts_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, answer: Any, said: str,
) -> None:
    docker = _Docker(monkeypatch, _Proc(b"never"), answers={"create": answer})
    box, records = _open(tmp_path, DockerContainerSandbox())
    assert await box.run_command(COMMAND) == (
        "The command was not run in an isolated container: docker made no container for it, so nothing was started."
    )
    assert docker.verbs == ["create"]
    assert [(r["state"], r["tier"]) for r in records] == [("not_isolated", "none")]
    warned = [r.getMessage() for r in caplog.records if r.name == container_sandbox.__name__]
    assert len(warned) == 1 and said in warned[0], "the operator reads docker's error in the log"
    assert await box.close() is True, "a stopped daemon must not fail the build"


async def test_a_command_does_not_start_when_its_session_is_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    takes = {"create": 59.0}
    docker = _Docker(monkeypatch, _Proc(b"ok\n"), takes=takes, clock=[100.0])
    box, records = _open(tmp_path, DockerContainerSandbox(), build_sandbox_max_seconds=60.0)

    assert (await box.run_command(COMMAND)).startswith("exit code 0 after 59.0 s")
    takes["create"] = 1.0  # docker makes the container in the last second that the session has
    assert await box.run_command(COMMAND) == (
        "The command was not run in an isolated container: its time was over before docker could start it."
    )
    assert "used their 60 seconds" in await box.run_command(COMMAND)

    assert docker.verbs == ["create", "start", "rm", "create", "rm --force"] and docker.daemons == [set(), set()]
    assert [r["state"] for r in records] == ["completed", "not_isolated"]
    assert await box.close() is True


@pytest.mark.parametrize("case", ["stopped", "late"])
async def test_a_run_that_is_over_before_it_begins_asks_docker_nothing(
    monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    docker, stop = _Docker(monkeypatch, _Proc()), threading.Event()
    if case == "stopped":
        stop.set()
    deadline = time.monotonic() - 1.0 if case == "late" else None
    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"], stop=stop, deadline=deadline))
    assert docker.calls == []
    assert (outcome.isolated, outcome.stopped, outcome.exit_code) == (False, True, -1)
    why = {"stopped": "its caller stopped it", "late": "its time was over before docker could start it"}
    assert outcome.error == why[case]


@pytest.mark.parametrize("deadline, ended_after_ms", [(None, 300.0), (0.15, 200.0)], ids=["its-limit", "given"])
async def test_a_docker_run_ends_at_its_own_limit(
    monkeypatch: pytest.MonkeyPatch, deadline: float | None, ended_after_ms: float,
) -> None:
    clock = [0.0]
    docker = _Docker(monkeypatch, _Slow(clock), takes={"create": 0.1}, clock=clock)
    limits = SandboxLimits(wall_timeout_seconds=0.25)

    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"], limits=limits, deadline=deadline))

    assert outcome.error == "docker wall timeout after 0.25s"
    assert outcome.wall_ms == pytest.approx(ended_after_ms), "the first look at the clock after the deadline ends the run"
    assert docker.verbs == ["create", "start", "rm --force"]


@pytest.mark.parametrize("case", ["making", "killed", "ended"])
async def test_docker_ends_a_run_within_the_time_it_is_given(monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    # Each docker call takes all the time it is given, and a client that is killed does not end.
    clock, limit = [0.0], 0.25
    proc = _Proc() if case == "ended" else _Slow(clock, stuck=True)
    takes = {"create": 1000.0} if case == "making" else {"rm": 1000.0, "rm --force": 1000.0}
    docker = _Docker(monkeypatch, proc, takes=takes, clock=clock)

    outcome = await DockerContainerSandbox().run(
        ContainerExec(command=["x"], limits=SandboxLimits(wall_timeout_seconds=limit)),
    )

    assert outcome.stopped is (case == "making")
    if case == "making":
        assert (docker.verbs, clock) == (["create"], [limit])
        return
    assert docker.verbs[2:] == (["rm", "rm --force"] if case == "ended" else ["rm --force"])
    client_over = 0.0 if case == "ended" else limit
    readers = 2 * container_sandbox._KILL_WAIT_SECONDS  # they are not on this clock
    assert clock[0] - client_over + readers <= build_sandbox.CLEANUP_SECONDS


class _NoThread(threading.Thread):
    def start(self) -> None:
        raise RuntimeError("can't start new thread")


@pytest.mark.parametrize("case", ["start", "reader"])
async def test_a_run_that_fails_after_its_container_was_made(monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    client = _Proc(ends=False)
    docker = _Docker(monkeypatch, client if case == "reader" else PermissionError("no"))
    if case == "reader":
        monkeypatch.setattr(container_sandbox, "threading", SimpleNamespace(
            Thread=_NoThread, Lock=threading.Lock, Event=threading.Event,
        ))

    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"]))

    why = "RuntimeError" if case == "reader" else "PermissionError"
    assert outcome.error == f"docker's process could not be run ({why})"
    assert (outcome.isolated, outcome.stopped, outcome.stdout, outcome.exit_code) == (case == "reader", True, "", -1)
    assert client.killed is (case == "reader")
    assert docker.verbs == ["create", "start", "rm --force"] and docker.daemons == [set(), set()]


@pytest.mark.parametrize(
    ("case", "why"),
    [("time", "docker wall timeout after 0.05s"), ("output", "it wrote more than 10 bytes of output"),
     ("stopped", "its caller stopped it")],
    ids=["time", "output", "stopped"],
)
async def test_a_docker_run_past_its_bounds_is_ended(monkeypatch: pytest.MonkeyPatch, case: str, why: str) -> None:
    clock = [0.0] if case == "time" else None
    proc = _Proc(b"x" * 100, ends=False) if clock is None else _Slow(clock)
    docker, stop = _Docker(monkeypatch, proc, clock=clock), threading.Event()
    if case == "stopped":
        asyncio.get_running_loop().call_later(0.05, stop.set)
    limits = SandboxLimits(
        wall_timeout_seconds=0.05 if case == "time" else 60.0, max_output_bytes=10 if case == "output" else None,
    )

    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"], limits=limits, stop=stop))

    name = docker.calls[0][docker.calls[0].index("--name") + 1]
    assert proc.killed and docker.calls[2:] == [["docker", "rm", "--force", "--volumes", name]]
    assert (outcome.error, outcome.stopped, outcome.stdout, outcome.exit_code) == (why, True, "", -1)


async def test_output_over_the_limit_of_a_finished_run(monkeypatch: pytest.MonkeyPatch) -> None:
    docker = _Docker(monkeypatch, _Proc(b"x" * 6, b"y" * 6))
    outcome = await DockerContainerSandbox().run(
        ContainerExec(command=["x"], limits=SandboxLimits(max_output_bytes=10)),
    )
    assert outcome.error == "it wrote more than 10 bytes of output" and outcome.stdout == outcome.stderr == ""
    assert outcome.stopped and docker.verbs == ["create", "start", "rm"]


async def test_a_cancelled_docker_run_removes_its_container(monkeypatch: pytest.MonkeyPatch) -> None:
    docker = _Docker(monkeypatch, _Proc(ends=False))
    task = asyncio.create_task(DockerContainerSandbox().run(ContainerExec(command=["x"])))
    async with asyncio.timeout(10):
        while len(docker.calls) < 2:
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        while len(docker.calls) < 3:
            await asyncio.sleep(0.01)
    assert docker.verbs == ["create", "start", "rm --force"]


@pytest.mark.parametrize("ends", [True, False], ids=["ended-by-itself", "killed"])
@pytest.mark.parametrize("case", ["removed", "another-daemon", "refused", "no-answer"])
async def test_whether_a_container_is_gone(monkeypatch: pytest.MonkeyPatch, case: str, ends: bool) -> None:
    answer = {"refused": (1, "", "daemon down"), "no-answer": subprocess.TimeoutExpired("docker", 15.0)}.get(case)
    answers = {} if answer is None else {"rm": answer, "rm --force": answer}
    switch = "start" if case == "another-daemon" else ""
    clock = [0.0]
    proc = _Proc() if ends else _Slow(clock)
    docker = _Docker(monkeypatch, proc, switch=switch, answers=answers, clock=clock)

    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"]))

    assert (outcome.isolated, outcome.stopped) == (True, case == "removed")
    assert len(docker.daemons[0]) == (0 if case == "removed" else 1), "the outcome and the daemon disagree"


async def test_a_docker_cli_that_does_not_start(monkeypatch: pytest.MonkeyPatch) -> None:
    docker = _Docker(monkeypatch, _Proc(), answers={"create": FileNotFoundError("docker")})
    outcome = await DockerContainerSandbox().run(ContainerExec(command=["x"]))
    assert (outcome.isolated, outcome.stopped, outcome.error) == (False, True, "docker binary not found on PATH")
    assert docker.verbs == ["create"], "nothing was made, so nothing is started or removed"


# --- config and the SDK range ------------------------------------------------------------------------------------


@pytest.mark.parametrize("field, bad", [
    ("build_sandbox_max_commands", 0), ("build_sandbox_command_timeout_seconds", 0.0),
    ("build_sandbox_command_timeout_seconds", 601.0), ("build_sandbox_max_seconds", 3601.0),
    ("build_sandbox_max_output_bytes", 1023),
])
def test_the_bounds_of_the_fields(field: str, bad: float) -> None:
    with pytest.raises(ValidationError):
        ExecutionConfig(**{field: bad})
    assert ExecutionConfig().build_sandbox_enabled is False


def test_the_sdk_range_is_capped_and_locked() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["optional-dependencies"]["copilot"] == ["github-copilot-sdk>=0.1.30,<0.2"]
    packages = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))["package"]
    asked = [
        entry["specifier"] for package in packages
        for entry in package.get("metadata", {}).get("requires-dist", []) if entry["name"] == "github-copilot-sdk"
    ]
    assert asked == [">=0.1.30,<0.2"]
    assert [p["version"] for p in packages if p["name"] == "github-copilot-sdk"] == ["0.1.32"]
```

### T-2: `tests/fixtures/ad1346_effect_census.py` (three blocks)

**1.** SEARCH:
```python
_CONTAINER_NAMES: Final = ("container_sandbox", "InProcessContainerSandbox", "DockerContainerSandbox", "get_container_sandbox")
```
REPLACE:
```python
#: AD-1335: ``build_sandbox.py`` imports the module and the Docker backend, so only the in-process names stay unreached.
_CONTAINER_NAMES: Final = ("InProcessContainerSandbox", "get_container_sandbox")
```

**2.** SEARCH:
```python
    ("src/probos/security/container_sandbox.py", "InProcessContainerSandbox.run"): (1, Unreached(_CONTAINER_NAMES, "a thread workspace command; no other src module names the module")),
    ("src/probos/security/container_sandbox.py", "DockerContainerSandbox.run"): (1, Unreached(_CONTAINER_NAMES, "a thread workspace command; no other src module names the module")),
```
REPLACE:
```python
    ("src/probos/security/container_sandbox.py", "InProcessContainerSandbox.run"): (1, Unreached(_CONTAINER_NAMES, "a thread workspace command; no other src module names the class or its factory")),
    # AD-1335: a build session's command, in a container; its backend is handed the service.
    ("src/probos/security/container_sandbox.py", "DockerContainerSandbox._run_sync"): (1, Sink("DockerContainerSandbox.run", "None", service=_COMPONENT_SERVICE)),
```

**3.** SEARCH:
```python
    ("src/probos/cognitive/builder.py", "_is_dirty_working_tree"): (2, System(SHIP, "git rev-parse and status of the build tree, fixed argv")),
```
REPLACE:
```python
    ("src/probos/cognitive/builder.py", "_is_dirty_working_tree"): (2, System(SHIP, "git rev-parse and status of the build tree, fixed argv")),
    ("src/probos/security/container_sandbox.py", "DockerContainerSandbox._ask"): (1, System(SHIP, "docker create and docker rm of the run's own container; neither runs its command (AD-1335)")),
```

### T-3: `tests/test_ad1346_admission_effect_census.py` (five blocks)

**1.** SEARCH:
```python
       12 sink launches in 8 rows, 19 system, 5 command-line and 3 unreached launches, and no pending one (AD-1346
       M3e2b).
```
REPLACE:
```python
       13 sink launches in 9 rows, 23 system, 5 command-line and 2 unreached launches, and no pending one (AD-1335).
```

**2.** SEARCH:
```python
    assert by_kind == {Sink: 12, System: 22, OutsideRuntime: 5, Pending: 0, Unreached: 3}, by_kind  # AD-1346 M3e2b;
```
REPLACE:
```python
    assert by_kind == {Sink: 13, System: 23, OutsideRuntime: 5, Pending: 0, Unreached: 2}, by_kind  # AD-1335: the Docker run is a sink, making and removing its container the ship's; AD-1346 M3e2b;
```

**3.** SEARCH:
```python
    assert sum(type(cover) is Sink for _count, cover in SUBPROCESS_SITES.values()) == 8
```
REPLACE:
```python
    assert sum(type(cover) is Sink for _count, cover in SUBPROCESS_SITES.values()) == 9
```

**4.** SEARCH:
```python
    assert sum(found.values()) == 42  # BF-957:
```
REPLACE:
```python
    assert sum(found.values()) == 43  # AD-1335: + DockerContainerSandbox._ask; BF-957:
```

**5.** SEARCH:
```python
        "src/probos/cognitive/builder.py",  # AD-1346 M3e2b
    }
```
REPLACE:
```python
        "src/probos/cognitive/builder.py",  # AD-1346 M3e2b
        "src/probos/security/container_sandbox.py",  # AD-1335
    }
```

### T-4: `tests/test_ad1346_admission_subprocess_plumbing.py` (one block)

SEARCH:
```python
        ("src/probos/security/container_sandbox.py", "DockerContainerSandbox.run"),
        ("src/probos/security/container_sandbox.py", "InProcessContainerSandbox.run"),
```
REPLACE:
```python
        ("src/probos/security/container_sandbox.py", "InProcessContainerSandbox.run"),  # AD-1335: Docker's is a sink
```

### T-5: `tests/test_ad1346_admission_service.py` (one block)

SEARCH:
```python
        "probos/workforce.py",  # AD-1346 M3e4d8
    }, sorted(importers)
```
REPLACE:
```python
        "probos/workforce.py",  # AD-1346 M3e4d8
        "probos/security/container_sandbox.py",  # AD-1335
    }, sorted(importers)
```

### T-6: `tests/test_bf892_spawn_env_guard.py` (one block)

SEARCH:
```python
    ("src/probos/security/container_sandbox.py", "DockerContainerSandbox.run"): (1, "docker CLI on the host; the container gets only -e"),
```
REPLACE:
```python
    ("src/probos/security/container_sandbox.py", "DockerContainerSandbox._ask"): (1, "docker CLI on the host: create and rm of one named container, which gets only -e (AD-1335)"),
    ("src/probos/security/container_sandbox.py", "DockerContainerSandbox._run_sync"): (1, "docker CLI on the host; the container gets only -e"),
```

### T-7: `tests/test_ad1270e1_config_facade.py` (one block)

SEARCH:
```python
    assert counts["field_definitions"] == 1938  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1335 (#1557) adds five ExecutionConfig.build_sandbox_* fields (1938 -> 1943).
    assert counts["field_definitions"] == 1943  # AD-1206 intentionally adds github_repository.
```

### T-8: `tests/test_ad1270e2e_operations_models.py` (one block)

SEARCH:
```python
        "ship_call_max_seconds": 120.0,
```
REPLACE:
```python
        "ship_call_max_seconds": 120.0,
        # AD-1335: a build session's commands in a container (off), and what one session may spend.
        "build_sandbox_enabled": False,
        "build_sandbox_max_commands": 20,
        "build_sandbox_command_timeout_seconds": 60.0,
        "build_sandbox_max_seconds": 180.0,
        "build_sandbox_max_output_bytes": 1048576,
```

### T-9: `tests/test_bf1008_c3_pinned_installs.py` (one block)

SEARCH:
```python
    "markdown", "beautifulsoup4", "lxml", "pyyaml", "jinja2", "httpx", "requests", "playwright",
})
```
REPLACE:
```python
    "markdown", "beautifulsoup4", "lxml", "pyyaml", "jinja2", "httpx", "requests", "playwright",
    "pytest", "pytest-asyncio",  # AD-1335
})
```

### T-10: `tests/test_bf1008_c4_cowork_image.py` (one block)

SEARCH:
```python
    assert len(smoke.IMPORTS) == len(pins) == 16, f"{len(smoke.IMPORTS)} imports for {len(pins)} pins"
```
REPLACE:
```python
    assert len(smoke.IMPORTS) == len(pins) == 18, f"{len(smoke.IMPORTS)} imports for {len(pins)} pins"
```

### T-11: `tests/test_ad1152_agentic_correlation.py` (one block; the golden file does not change)

SEARCH:
```python
    assert config["execution"].pop("ship_call_max_seconds") == 120.0
```
REPLACE:
```python
    assert config["execution"].pop("ship_call_max_seconds") == 120.0
    # AD-1335's build-session sandbox was added after this capture too. It is default off, and this agentic-loop
    # observation runs no build.
    assert config["execution"].pop("build_sandbox_enabled") is False
    assert config["execution"].pop("build_sandbox_max_commands") == 20
    assert config["execution"].pop("build_sandbox_command_timeout_seconds") == 60.0
    assert config["execution"].pop("build_sandbox_max_seconds") == 180.0
    assert config["execution"].pop("build_sandbox_max_output_bytes") == 1048576
```

### T-12: `tests/test_ad798_container_sandbox.py` (six blocks; each call gets a name, no assertion changes)

**1.** SEARCH:
```python
        ContainerExec(command=["echo", "x"], egress_policy="none")
    )
    assert "--network" in args
```
REPLACE:
```python
        ContainerExec(command=["echo", "x"], egress_policy="none"), "c1",
    )
    assert "--network" in args
```

**2.** SEARCH:
```python
        ContainerExec(command=["echo", "x"], workspace_root=tmp_path)
    )
    mount = f"{tmp_path}:/workspace:rw"
```
REPLACE:
```python
        ContainerExec(command=["echo", "x"], workspace_root=tmp_path), "c1",
    )
    mount = f"{tmp_path}:/workspace:rw"
```

**3.** SEARCH:
```python
            limits=SandboxLimits(memory_mb=256, cpu_quota=0.5),
        )
    )
```
REPLACE:
```python
            limits=SandboxLimits(memory_mb=256, cpu_quota=0.5),
        ),
        "c1",
    )
```

**4.** SEARCH:
```python
        ContainerExec(command=["echo"], env={"FOO": "bar", "BAZ": "qux"})
    )
    assert "-e" in args
```
REPLACE:
```python
        ContainerExec(command=["echo"], env={"FOO": "bar", "BAZ": "qux"}), "c1",
    )
    assert "-e" in args
```

**5.** SEARCH:
```python
        ContainerExec(command=["echo"], egress_policy="allowlist")
    )
    idx = args.index("--network")
```
REPLACE:
```python
        ContainerExec(command=["echo"], egress_policy="allowlist"), "c1",
    )
    idx = args.index("--network")
```

**6.** SEARCH:
```python
    args = sb._build_args(ContainerExec(command=["python", "-c", "print(1)"]))
```
REPLACE:
```python
    args = sb._build_args(ContainerExec(command=["python", "-c", "print(1)"]), "c1")
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1557 (YYYY-MM-DD), AD-1335 -- the queued Copilot build session can run its tests in an isolated container. #1557 is done. The Copilot half of `ad-1337 R29` and R33 are done on #1820, which stays open.**
- **Why.** The SDK runs an approved shell request on the host, so BF-896 denies them all and the session wrote code it could not test.
- **Change.** With `execution.build_sandbox_enabled` (default off) the session gets one tool, `run_in_sandbox`. Each command passes the command policy and then runs in Docker without network, with only the session's directory mounted, or it is refused. Time, output and count are capped, and a container that is not confirmed gone fails the build. The build prompt and the replies of the session's tools are masked on both build routes.
- **Shown by.** `tests/test_ad1335_build_sandbox.py`, with stand-ins for Docker and the SDK. No live container has run.
- **To use it.** Build `docker/cowork-base` again (it now holds pytest), then turn the flag on.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1335 -- a build session's commands run in a container or not at all (YYYY-MM-DD, #1557, #1820)

**Decision.** A shell request of the Copilot SDK stays denied in every mode, because the SDK would run an approved one on the host. The session gets a tool of ours instead. It runs a command only on a backend that says it isolates, today Docker, and never falls back.

**The runtime's one command policy gate judges for the container's shell.** AD-1328 lets only the runtime build the gate, so the sandbox is handed that gate and builds none. The new call site has the `posix` dialect on every platform and is not in `CALL_SITES`, whose dialects are tested at startup. With the flag on, the gate loads the policy for it afterwards (`CommandPolicyGate.prepare`), and a failure there is an answer, not an error. So a policy with an `allow` rule that holds only on Windows (an example in another case, a pin with only Windows paths) refuses these commands and does not stop startup. An `escalate` refuses and files nothing: the session waits for nobody.

**A container must be confirmed gone.** The host reads the session directory after the session. A container that may still run could change it, so the build fails instead. The proof is that docker reports its removal by name. The end of docker's client is no proof, and neither is "no such container", since the operator may have switched to another daemon. So the container is made first (`docker create`), then started, then removed with its anonymous volumes, and it is not made with `--rm`. A docker that makes no container has started nothing: the command is refused and the build goes on. The scan also skips a link that leads out of the directory.

**One deadline for a command.** Making, starting and running its container all end at one absolute time, which the session's total also bounds. The sandbox waits for a backend 45 seconds longer, and no longer whatever the backend does. Masking the reply comes after that and has no time limit.

**The image's entrypoint is replaced**, since it installs packages that a file in the workspace names, which the policy never saw. **The proxy variables are set to nothing**, since Docker's client would otherwise hand the container the operator's proxy settings, which can hold credentials.

```

## 9. Acceptance criteria

1. T-1 passes on C1; on the red-before tree its cases are as section 5 says.
2. G1 to G8 pass; only the files of section 7's census changed among existing tests, and the two tests that must not move pass with their files as on the base.
3. Each mutant of section 6 is killed by its test, and the control survives.
4. The repository checks of section 7 pass, and `architecture-baseline.yaml` does not move.
5. Each acceptance line of #1557 has its test (section 3).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
7. #1557 ends. On #1820, R33 and the Copilot half of R29 end; #1820 stays open.

## 10. Verified Against Codebase (2026-12-29, `G:\tmp\arch-oracle-1557`, Read and Grep)

```
src/probos/cognitive/copilot_adapter.py
  44 the masking import (slice 6)   58-60 ToolResult without the SDK   82-124 a handler's body outside the class
  255 _session_root   270 _session_relative follows links   297-306 shell is no approved kind   303-304 a custom tool by name
  391-882 the class, 492 lines   402-412 its parameters   491-494 the instructions   499-600 the tools   604-654 seven handlers
  658-702 the prompt   754-757 the guidance mask (slice 6)   787-788 disconnect   802 rglob   820, 839 the two reads
  880-882 an exception becomes the result's error
src/probos/build_dispatcher.py
  48 300 s   84-88 set_admission   174-175 the locals   205-212 mkdtemp, seed, the adapter with no runtime   354-368 the end
  40-423 fourteen methods
src/probos/build_queue.py                     9 Any is imported   38-53 QueuedBuild
src/probos/routers/build.py                   300-324 the queue route lists its fields by name
src/probos/cognitive/builder.py               2447 the direct route passes its runtime   3438 builder_write_refusal
  3815-3818 one refusal blocks the commit     3865 the commit
src/probos/cognitive/builder_paths.py         540-541 the .git alias rule   594-605 FIX_LOOP_PROTECTED_PATHS
src/probos/experience/commands/commands_llm.py   110-116 start, list_available_models, stop
src/probos/startup/finalize.py                997 _wire_secret_masker   5143-5154 the audit log   6257-6259 the masker
src/probos/startup/structural_services.py     126 the dispatcher   src/probos/runtime.py  3433-3435 set_admission
src/probos/security/secret_masking.py         221 secret_masker_of   285-296 one or two passes   299 mask_before_cut   336 RouteTextMask
  369 settle   538 priming_pending
src/probos/execution/command_gate.py          67-70 the call sites   135-141 call_site_dialect   144-151 serving_dialects
  87-92 the escalate text   278 no lookup without a search path   625-628 the self-test at construction   660-681 judge
src/probos/execution/command_policy.py        437 CommandPolicySelfTestError   1074-1077 a pin counts only when absolute there
  1553-1558 posix compares an allowed program as written, a restrictive rule folds case everywhere   1788 an unusable pin fails the self-test
src/probos/security/container_sandbox.py      68-94 the three types   154 the in-process name   218-293 the Docker backend
src/probos/config_models/operations.py        345 the anchor   410 command_policy
src/probos/tools/executor.py                  1085 the private priming wait
scripts/check_architecture_principles.py      187-188 500 lines, 15 methods   566, 568 both are "more than"
docker/cowork-base/requirements.txt 26, smoke/cowork_smoke.py 43-46, README.md 80-87
pyproject.toml 122-124   uv.lock 1189 version 0.1.32, 2997 the range
tests/fixtures/ad1346_effect_census.py 110, 127-128, 131   tests/test_ad1346_admission_effect_census.py 13, 220-223, 258-261
tests/test_ad1346_admission_subprocess_plumbing.py 187-191   tests/test_ad1346_admission_service.py 657-678
tests/test_bf892_spawn_env_guard.py 105   tests/test_ad1270e1_config_facade.py 1616
tests/test_ad1270e2e_operations_models.py 147   tests/test_bf1008_c3_pinned_installs.py 43-46   tests/test_bf1008_c4_cowork_image.py 179
docs/development/config-profiles.yaml 15-25, 1030   docs/development/dormant-class-baseline.yaml 409-420
tests/test_ad1152_agentic_correlation.py 54-63 the rule for a new default   351-356 the last ones taken out   675, 689 the digest and its comparison
docs/development/engineering-principles.md 88 create_task, never ensure_future
```

Read for the gate and the removal, 2026-12-29, in the staged candidate `G:\tmp\bld-ad1335-m3` (tree `91a875f8`, so with this contract's earlier blocks in it):

```
src/probos/execution/command_gate.py          53-63 the policy imports   600-607 the class docstring   628-632 one policy for each serving dialect
  653-655 dialects is serving_dialects   657-659 self_test_reports walks over the policies   661-662 dialect_for
  678-681 judge: no rules answers first, then self._policies[dialect], a KeyError for a dialect that is not loaded
src/probos/execution/command_policy.py        437-446 CommandPolicySelfTestError, a ValueError   1817-1824 it is raised by the constructor
  1787-1802 the failing rules are named   1553-1558 the case of an allowed program
src/probos/runtime.py                         683 the one construction of the gate
src/probos/startup/finalize.py                997-1011 _wire_visiting_sessions   2219, 2230 the form in which finalize hands the gate on
  6274-6277 the masker and then the wiring, once
src/probos/security/container_sandbox.py      257-268 a read error goes to the debug log   328-329 the branch without a name   382 its one caller
src/probos/security/secret_masking.py         299-312 mask_before_cut masks in asyncio.to_thread
src/probos/cognitive/copilot_adapter.py       423-437 the wrapper: 430 masks the reply in asyncio.to_thread, without a time limit
Callers of judge                              shell_command.py:190 and red_team.py:331, in their coroutines before the executor; tools.py:1566, reached
  from effect_broker.py:243-253 (a coroutine, no executor in the file), and 1597; build_sandbox.py:238. No call from a worker thread was
  found, and prepare does not rest on that (2.4)
tests/test_ad1328_s1_policy_evaluation.py     1069-1087 the names, the four rules and the spared files   1193 the test
tests/test_ad1328_s2a_startup_and_doctor.py   411-446 the test; an annotation, an import and an isinstance are no call (423-426, 440)
tests/test_ad798_container_sandbox.py         139, 149, 159, 173, 183, 192 the six calls; 19 test functions, none with cases
```

Copilot SDK 0.1.32, read at its tag on GitHub (`python/copilot/client.py`, `types.py`, `session.py`): each external tool request runs in its own task; a handler's exception is sent as `str(exc)`; `disconnect` drops the handlers and neither cancels nor awaits one that runs. Docker's own reference, `docker container run`: `--pull` is `missing` by default, `never` does not pull and gives an error; `--entrypoint` replaces the image's. `docker container rm`: `--force` removes a running container (SIGKILL), and the command prints the name it removed. [`--volumes`](https://docs.docker.com/reference/cli/docker/container/rm/) is "Remove anonymous volumes associated with the container", and a volume that was given a name "will not be removed". The page of [`docker container run`](https://docs.docker.com/reference/cli/docker/container/run/) says that `--rm` also removes the container's anonymous volumes, "similar to running `docker rm -v my-container`". [Running containers](https://docs.docker.com/engine/containers/run/), "Exit status": 125 is an error of the daemon, 126 and 127 a command that cannot be invoked or found, any other code the command's. [Proxy configuration](https://docs.docker.com/engine/cli/proxy/): the five settings, both spellings, and the warning about credentials. The page does not say which side wins when `--env` names one too; the source does.

Docker's client, read at tag `v27.5.1` through a page reader that quotes short excerpts:

```
cli/config/configfile/file.go      ParseProxyConfig: five settings, two spellings, each added only when the call has not set that key
cli/command/container/create.go    applies ParseProxyConfig too; --pull never with a missing image returns the error; calls ContainerCreate and
                                   never a start; prints the ID
cli/command/container/start.go     --attach: inspect, attach stdout and stderr, wait, then start; no stdin without --interactive; an error of the
                                   stream is returned before the exit status is read; else the container's status is the client's exit code
cli/command/container/rm.go        prints the argument as it was given, for each success; not found is an error without --force, and with it a line on
                                   stderr and success
cli/command/cli.go                 the context: --context, then "default" for --host or DOCKER_HOST, then DOCKER_CONTEXT, then currentContext
opts/env.go                        KEY= stays KEY=; KEY takes the value of the client's environment
moby daemon/delete.go              without force a running container is refused with a conflict error; with force it is killed first; an exited or never
                                   started one is removed without force; the answer comes after the container left the daemon's store
moby daemon/monitor.go             handleContainerExit marks the container stopped while it holds the container's lock
```

Docker's pages on the connection: [Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/) says that `DOCKER_HOST`, `DOCKER_CONTEXT`, `--context` and `--host` override the active context. The [CLI reference](https://docs.docker.com/reference/cli/docker/) says that `DOCKER_CONTEXT` overrides `DOCKER_HOST`; the source above has it the other way round. [Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/) says that the operator can toggle which daemon (Linux or Windows) the CLI talks to. [`docker container create`](https://docs.docker.com/reference/cli/docker/container/create/) makes a container "without starting it".

**Probe for the self-test rules** (plain Python, from any folder: `python probe.py <worktree>`; the author did not run it):

```python
import sys

sys.path.insert(0, sys.argv[1] + "/src")
from probos.config_models.operations import CommandPolicyConfig
from probos.execution.command_policy import self_test

BASE = {"justification": "probe"}
RULES = {
    "allow, example in upper case": {"name": "dir-only", "pattern": ["dir"], "decision": "allow", "match": ["DIR /w"]},
    "allow, pinned to a Windows path": {
        "name": "git-pinned", "pattern": ["git"], "decision": "allow",
        "host_executable": ["C:\\Program Files\\Git\\cmd\\git.exe"],
    },
    "forbid, example in upper case": {
        "name": "no-dir", "pattern": ["dir"], "decision": "forbid", "alternative": "a tool", "match": ["DIR /w"],
    },
}
for title, rule in RULES.items():
    policy = CommandPolicyConfig.model_validate({"rules": [{**BASE, **rule}], "unmatched_decision": "allow"})
    reports = {dialect: self_test(policy, dialect=dialect) for dialect in ("cmd", "powershell", "posix")}
    assert reports["cmd"].passed and reports["powershell"].passed, f"premise: {title} holds on Windows"
    assert reports["posix"].passed is title.startswith("forbid"), title
    print(title, "->", [failure.message for failure in reports["posix"].failures] or "holds under posix")
```

**Not verified.**
- That importing `probos.admission` from `container_sandbox.py` makes no import cycle. `execution/isolation.py:109` does the same. G1 shows it.
- That every version of `docker rm` prints the given name on success. The tags read for it are v27.5.1 here and v20.10.24 to v29.0.4 in the review. One that printed something else would fail each build that uses the tool, and never pass one wrongly.
- What `docker rm --volumes` answers when it removed the container and could not remove a volume. An error exit makes the removal unconfirmed, so the build fails; it never passes one wrongly.
- That a program in the image treats an empty proxy variable as no proxy. Without a network it makes no difference to a connection.
- That the wait of `docker start --attach` answers only when the container no longer counts as running. If it can answer sooner, the first removal is refused, the forced one succeeds, and the command is reported as `ended`.
- The time of the three docker calls and of a container's cold start.
- That a killed `docker start` client has no start request under way. The kill comes first so that none is sent later, and a container that docker reports as removed cannot be started.
- The live behaviour of the container, the mount and the user mapping on Windows and Linux. The first live run is the operator's, after the image is built.
- `tests/file_durations.json` was not read for a host time.

## 11. Absence Verified (2026-12-29, the same tree, Grep)

```
CLAIM: the new names are free
RUN:   AD-1335|run_in_sandbox|build_sandbox|sandbox_commands                       in src and tests
FOUND: none (docs, prompts and the dormant baseline only)

CLAIM: nothing in src uses the container backends today
RUN:   container_sandbox|ContainerSandbox|ContainerExec|CommandOutcome             in src
FOUND: code in container_sandbox.py only. Text in two more files, no import and no call: doctor/__init__.py:5 (a docstring that
       names AD-798) and task_sessions/browser.py:18, 134 (two docstrings). The dormant baseline lists the four classes

CLAIM: outside section 7's census no test or fixture compares the default ExecutionConfig or SystemConfig as a whole with
       something stored (searched in the candidate tree G:\tmp\bld-ad1335, whose config has the five fields)
RUN 1: default_config_sha256|config_sha256|config_digest|config_hash|_off_observation|ad1152_agentic_off_golden   in *.py, json, yaml, yml, ts, tsx, toml
FOUND: 4 files: test_ad1152_agentic_correlation.py and its golden (T-11); tests/trials/catalog.py:77 and catalog_v1.yaml:32, the
       name of a field that a trial run must record, with no digest
RUN 2: (ExecutionConfig|SystemConfig)\b.*(model_fields|model_dump|model_json_schema|__fields__)|(ExecutionConfig|SystemConfig)\(\)\.(model_dump|dict|json)   in *.py
FOUND: 32 lines. Fifteen dumps in the test_ad1270e2* files (operations: T-8; no commit of RUN 6 had to change another of them);
       test_ad1152:1215 and test_ad1328_s1_policy_models:679 are round trips; test_ad1054 reads os_activity;
       gen_config_reference.py:190 makes the reference page; the rest are comments or ask whether one name is there
RUN 3: \b(cfg|config|system_config|configuration|conf)\.model_dump                 in tests
FOUND: 19 lines. Whole configs: test_ad1152 (above), test_ad1185:105, 125 and test_ad1270f:732, 747, which compare two dumps of one
       run, test_ad1270_boot_camp_tracker_retired:94 and test_ad1355:176, which look for one absent name; the others dump one section
RUN 4: field names of this section, command_env_passthrough|max_concurrent_long_runs|ship_call_max_calls          in the whole tree
FOUND: 39 files. Outside src, prompts, the trackers and tests that use the field: config-facade-baseline.yaml and config-reference.md
       (generators), and ui/e2e/fixtures/ad1312s3-config-snapshot.json, a stored answer that ad1312s3-settings.spec.ts:141 feeds its
       page; it has no ship_call field either, so it follows no default
RUN 5: == 19[0-9][0-9]\b|field_definitions|== 46[0-9]\b|== 24[67]\b                in tests
FOUND: one count of fields, test_ad1270e1_config_facade.py (T-7); test_bf1030_flake_record.py:346 is an issue number
RUN 6: git show --stat e1943d10a, and 373faa177, the last two commits that added execution fields
FOUND: existing tests changed by both: test_ad1152, test_ad1270e1, test_ad1270e2e; the first also changed test_ad1337_render_seam.py
       (3 lines, not read)
HOLDS: yes, for what a search by name can find; the broad gate is the last word

CLAIM: nothing outside its module uses what this text changes in the backend
       (searched in the staged candidate G:\tmp\bld-ad1335-m2, tree 0b5459bfdf12)
RUN 1: container_sandbox|ContainerSandbox|ContainerExec|CommandOutcome|SandboxLimits|BACKSTOP_SECONDS|STOP_WAIT_SECONDS|_settle_sandbox   in *.py, counted
FOUND: 17 files. Of src beside the two modules: copilot_adapter.py (`_settle_sandbox`, which calls `close`), doctor and browser.py (text),
       runtime_sandbox.py and finalize.py:5228 (another class of the name SandboxLimits, as in test_ad456b)
RUN 2: \bstopped=|\.stopped\b|"stopped"|\bdeadline=|BACKSTOP_SECONDS|STOP_WAIT_SECONDS|_REMOVE_TIMEOUT|_run_sync|_build_args|\._remove\(|Sandbox\._remove|binary not found|did not answer
       in src/probos/security and tests/fixtures
FOUND: `stopped` is read at build_sandbox.py:96 only; the two waiting times at build_sandbox.py:45, 47, 180, 203; the function names in
       container_sandbox.py and tests/fixtures/ad1346_effect_census.py:130, 134 (T-2). crew_scope.py:194 is another "did not answer"
RUN 3: container_sandbox|ContainerExec\(   in tests/test_bf892*
FOUND: test_bf892_spawn_env.py uses the in-process backend; test_bf892_spawn_env_guard.py:105-106 are the rows of T-6
RUN 4: DockerContainerSandbox|subprocess|_build_args   in tests/test_ad798_container_sandbox.py
FOUND: six calls of `_build_args(request)` without a name, which T-12 changes; none starts a run
HOLDS: yes

CLAIM: no other caller of `_build_args` is without a name, so the `docker run --rm` branch can go
       (this claim and the next five: searched 2026-12-29 in the staged candidate G:\tmp\bld-ad1335-m3, tree 91a875f8)
RUN:   _build_args                                                                 in *.py, *.md and *.yaml of the whole tree
FOUND: code: container_sandbox.py:328 (the definition), 382 (with a name); the six calls of T-12; test_ad1335_build_sandbox.py:880, the
       test that goes. Text: this contract and prompts/bf-1008-c4-cowork-image-smoke-and-refresh.md, the record of a finished build
HOLDS: yes

CLAIM: with `_policy_gate` gone, build_sandbox.py uses neither CommandPolicyConfig nor CommandPolicySelfTestError; its other imports stay used
RUN 1: CommandPolicyGate|CommandPolicyConfig|CommandPolicySelfTestError|COMMAND_POLICY_UNAVAILABLE_MESSAGE|ExecutionConfig|command_policy\b   in build_sandbox.py
FOUND: CommandPolicyConfig at 26 (import) and 72 (`_policy_gate`); CommandPolicySelfTestError at 28 (import) and 76 (`_policy_gate`);
       ExecutionConfig at 109, CommandPolicyGate at 110 and the message at 236 and 244 stay
RUN 2: make_build_sandboxes|_policy_gate\(                                         in src, tests and scripts
FOUND: `_policy_gate` at build_sandbox.py:72 and 137 only. `make_build_sandboxes`: its definition (124), finalize.py:1005 and T-1's two calls
       (test_ad1335_build_sandbox.py:122, 173), which all pass `gate` now
HOLDS: yes

CLAIM: the gate has no method `prepare`, no test of AD-1328 calls one on it, and only the runtime builds a gate once `_policy_gate` is gone
RUN 1: def prepare|CommandPolicySelfTestError|return False                         in command_gate.py
FOUND: no `prepare`; the error's name in the class docstring (603) only; three `return False` (212, 488, 491), none with a comment
RUN 2: prepare\(                                                                   in tests/test_ad1328*.py
FOUND: test_ad1328_s2a_run_command_tool.py:706, 712, the effect adapter's method of that name
RUN 3: CommandPolicySelfTestError|self_test_reports|CommandPolicyGate\(            in src
FOUND: one construction beside `_policy_gate`'s, runtime.py:683; `self_test_reports` at its definition only, so nothing in src reads it
HOLDS: yes

CLAIM: no baseline and no script counts what the gate or the sandbox module holds
RUN:   build_sandbox|command_gate|container_sandbox                                in docs/development (yaml, json, md) and scripts
FOUND: the five field names (config-facade-baseline.yaml, config-profiles.yaml, config-reference.md), the dormant row of the in-process
       backend, and scripts/select_tests.py:294, a path in a list
HOLDS: yes, for what a search by name can find; the generators' --check is the last word

CLAIM: the shipped image declares no volume
RUN:   VOLUME                                                                      in docker
FOUND: none. `--volumes` matters for an operator's own image

CLAIM: finalize has no other text that M48 could hit
RUN:   getattr\(runtime, "command_policy_gate", None\)|AD-1335                      in finalize.py
FOUND: 2219 and 2230, without a comment; the wiring's docstring (998)
HOLDS: yes: the Old text of M48 ends with the comment that only U-9 has

CLAIM: three places build the adapter
RUN:   CopilotBuilderAdapter\(                                                     in src
FOUND: build_dispatcher.py:208, builder.py:2447, commands_llm.py:110

CLAIM: a Docker run has no name, no pull policy and no removal, and no code returns "image not found"
RUN:   --pull|--name|image not found|pull_policy                                   in src/probos
FOUND: none

CLAIM: the SDK's range stands in two files
RUN:   github-copilot-sdk                                                          in pyproject, uv.lock, requirements*, workflows, dependabot, scripts, docker
FOUND: pyproject.toml:123; uv.lock:1188 (the package), 2941, 2997

CLAIM: no test pins the README text that U-12 replaces
RUN:   image not found|Honest-degrade                                              in tests/test_ad815*, test_bf1008*, test_ad798*
FOUND: none

CLAIM: the approval path is not reached
RUN:   by reading: build_sandbox.py imports CommandPolicyGate and not probos.execution.command_escalation, which files
FOUND: holds; the test asserts approval is None in the record
```

## 12. Prior Art and Blind Spots

Technical references only. No code is copied.

- **Internal.** AD-798 (the backend), AD-1328 (the policy), BF-896 (the session's permission rule), BF-1139 (mask whole, then cut), AD-1247 and AD-1280 (one record for each run, a digest and no text), BF-910 D16 (a handler's body outside the adapter class) are the patterns used.
- **External.** The [Copilot SDK](https://github.com/github/copilot-sdk/tree/v0.1.32/python) offers a post-tool-use hook that can change a tool's result. It could mask the replies of the SDK's own `read` tool; not adopted here (below). [Docker's reference](https://docs.docker.com/reference/cli/docker/container/run/) gave the pull, entrypoint and removal behaviour. `docs/research/reference-projects.md` was not reviewed: the design was ruled on before this draft.

| Blind spot the issue does not name | Outcome |
|---|---|
| a missing image is pulled from a public registry | `pull="never"`, tested |
| the image's entrypoint installs packages a workspace file names | replaced, tested |
| a command makes a link that the host's scan follows into a commit | skipped, tested |
| a container that outlives its timeout, or its client, writes while the host reads | removed by name after every run; not confirmed gone fails the build, tested |
| the operator switches the Docker context or daemon during a command | only a reported removal counts, so the other daemon's "no such container" fails the build, tested through the queue |
| making the container uses up the session's time | one deadline for all of it; the container is not started, tested |
| Docker is installed and its daemon is not running | it makes no container; the command is refused and the build goes on, tested |
| Docker's client adds the operator's proxy settings to the container | the ten names are set to nothing, tested as arguments |
| the runtime's gate would test a policy written for Windows under `/bin/sh` at startup, and an `allow` rule can fail there (2.4) | the site is not in `CALL_SITES`; the gate loads the policy for it only with the flag on, and a failure refuses the commands, tested |
| a gate of the sandbox's own would be a second owner of the policy | the sandbox is handed the runtime's gate; AD-1328's two censuses hold it, and a test runs from finalize to the refusal |
| a removal without `--rm` leaves the container's anonymous volumes | `docker rm --volumes`, tested as an argument |
| a handler's exception text reaches the model | the type name only, with a masker, tested |
| the session's private directory and the image's user | `--user`, tested as an argument |

**Recorded, not verified, and outside the acceptance.**
- **The SDK's own `read` tool** gives the session its seeded files without a mask. The reach is each file of the build. The mask on the prompt does not cover it; what would cover the whole path is the SDK's post-tool-use hook. Section 13 files it.
- **A masked prompt can put a placeholder in the code.** A model that copies a whole file from the prompt writes `<secret:NAME>` where the value was. The diff shows it at review. A credential in a source file is the defect behind it.
- **The fix loop may edit the sandbox.** `FIX_LOOP_PROTECTED_PATHS` names `copilot_adapter.py` and not `build_sandbox.py` or `container_sandbox.py`. #1557 forbids a change to `builder_paths.py`, so it is filed in section 13.
- **Disk use.** Nothing bounds what a command writes to the session directory.
- **A `docker create` that is stopped at the deadline** can leave a container that was made and never started. It holds no running process; `docker ps -a` shows it.
- **A daemon that hangs while it makes the container** holds the command to its deadline. If the session ends more than 45 s before that, the build fails although nothing ran. Reach: a hung daemon at the end of a session. Smallest repair: end the `docker create` call when the caller stops the run.
- **A container left on a daemon** after a switch, or after ProbOS died during a command, is not looked for again. It has no network and its name starts with `probos-sandbox-`. The WARNING names it after a switch.
- **An operator's `docker container prune`** between the end of a command and its removal makes the removal unconfirmed, and the build fails.
- **Masking a reply has no time limit** (2.5), and **a failed read of an output pipe is not reported** (section 3, Limits). A review probe showed each with stand-ins. Section 13 files both.
- **A `posix` line in `probos doctor`'s report on the policy:** considered, deferred. The warning at startup names the rule and its example.
- **Stronger isolation** (`--cap-drop`, `--pids-limit`, a read-only root): considered, deferred. No acceptance line asks for it.

## 13. Text for GitHub

**Pull request paragraph:**

> The queued Copilot build session can now run its own tests (AD-1335, #1557). With `execution.build_sandbox_enabled`, which is off by default, the session gets one more tool, `run_in_sandbox`. A command is judged first by the ship's one command policy gate, as `/bin/sh` reads it; then it runs in a Docker container without network that mounts only the session's directory, or it is refused. Shell requests of the SDK stay denied in every mode, since it would run them on the host. Time, output and the number of commands are capped, and a build whose container is not confirmed gone ends as failed. Each judged command leaves a record on the build and in the audit log, without its text. The same change masks known credential values in the build prompt and in the replies of the session's tools, on the queued and the direct route (#1820: the Copilot half of `ad-1337 R29`, and R33). The Copilot SDK's range is now below 0.2; the locked version is the same. The tests use stand-ins for Docker and the SDK: no live container has run. ProbOS itself is not in the image, so a test that imports another `probos` module cannot run there.

**Comment for #1557 (after the merge, with its end):**

> Done on main. Each acceptance line has its test in `tests/test_ad1335_build_sandbox.py`; the contract's section 3 has the map. To use it: build `docker/cowork-base` again, since the image now holds pytest, and set `execution.build_sandbox_enabled`. Until the image is on the host, or while the Docker daemon is not running, each command is refused, docker's own error is in the ship's log, and the build goes on. A command's time limit includes making and starting its container. On Windows, a command policy with an `allow` rule that does not hold for `/bin/sh` refuses each command too, and a warning at startup names the rule. Switching the Docker context or daemon while a command runs ends that build as failed, and the container stays on the first daemon; its name starts with `probos-sandbox-`. The first run with a live Docker is still to be done. Two known limits, a reply whose masking has no time limit and an output pipe whose read fails unnoticed, are items on #1820. MXC (AD-1334) can be a second backend later; nothing here waits for it.

**Comment for #1820 (after the merge; tick `ad-1337 R33`):**

> `ad-1337 R33` is done on main, and so is the Copilot half of R29: the dispatcher hands its adapter the masker, and the build prompt and the replies of the session's own tools are masked. The other half of R29's repair is R31, the native and one-pass prompts, which stays open. `commands_llm.py:110` needs no masker: it opens no session, and a test pins that.
>
> Four new items (check that the numbers are free). The first two were shown by a review's probes with stand-ins, without a live Docker; the other two were found by reading and not run:
>
> - [ ] **ad-1335 R34 (P2; reach: injected only, busy worker threads): masking a sandbox reply has no time limit, so the SDK's tool call can outlast the sandbox's bound.** Evidence: `run_command` returns on time, and then `copilot_adapter.py:430` hands the masking to the event loop's shared worker threads, where a docker call that the sandbox has given up on can still hold a place. In the probe the sandbox answered at 105 s of a stand-in clock and the call went on waiting until a worker was free. A finished command's output waits for the same threads inside `run_command` (`build_sandbox.py`, `_reply`). Smallest repair: one time limit for the masking of a reply, and a set text without the output when it is over.
> - [ ] **ad-1335 R35 (P2; reach: injected only, a pipe whose read fails): a command whose output was cut short is recorded as `completed`.** Evidence: `_BoundedOutput.read` (`container_sandbox.py:267`) writes the read error to the debug log and drops it. In the probe a pipe gave some bytes and then an `OSError`; the record said `completed` with exit code 0, and the session got the partial output without a word about the missing part. Smallest repair: the reader keeps the error, and a run that ended by itself is then reported as `ended`, without its output. A pipe that ends because its client was killed needs no report.
> - [ ] **ad-1337 R36 (P2; reach: ordinary, each file a Copilot build changes): the SDK's own `read` tool gives the session its seeded files without a mask.** What must come first: a file of the build that holds a known value. Smallest repair that covers the path: the SDK's post-tool-use hook, which can change a tool's result. Nearest neighbour: R29.
> - [ ] **AD-1335 follow-up (P3, Low; reach: a build whose spec names these files and whose tests fail once): the unreviewed test repair loop may edit `security/build_sandbox.py` and `security/container_sandbox.py`.** The list of paths that loop may not write (`builder_paths.py:594`) has `copilot_adapter.py`, which holds the session's permission rule, and not these two. Smallest repair: two entries and their two self-test lines.

## 14. Review brief: properties to verify

1. No path from a session's command to a host process other than the `docker` CLI: with no isolating backend, with a policy refusal and with a malformed call, no process API is called.
2. `build_session_permission_handler` and `_permission_verdict` are unchanged, and `shell` is denied with the flag on.
3. The request always has `egress_policy="none"`, `pull="never"`, `/bin/sh`, one mount and the twelve variables of 2.3, of which the ten proxy names are empty; the session chooses the command text and nothing else.
4. Once docker has made a container, each way out of the run asks docker to remove it by name: a normal end, a client that died or could not be started, a reader that could not be started, a timeout, an output overrun, a stop, a cancellation. `stopped` is `True` only when nothing was started or docker reported that removal; "no such container" is not one. A docker that makes no container starts nothing and does not fail the build.
5. The host reads the session directory only after `close` said that no container can still run, and reads no entry that leads out of it.
6. Output is masked whole before it is cut. With no masker and no sandbox, the tools, handlers, prompt and instructions are what they were.
7. Records hold no command text and no output, and a failing audit log does not fail a command.
8. An `escalate` files nothing, `CALL_SITES` is unchanged, the sandbox judges through the runtime's gate, and startup does not depend on whether the policy holds under `posix`.
9. `CopilotBuilderAdapter` is at most 500 lines and `BuildDispatcher` has at most 15 methods.
10. `uv.lock` changes by one line and no locked version moves.
11. A command is ended at its deadline: the smaller of its configured seconds and what the session has left, counted from the moment the sandbox hands it over. No constant is added, and a container whose making reaches the deadline is not started.
12. `test_ad1152_agentic_correlation` passes with its golden unchanged.
13. When a backend never answers, `run_command` returns at most the command's seconds plus 45 s after that same moment, and `close` waits at most 45 s and never past it. Masking the reply is outside this bound (2.5; recorded in section 13).
14. Both AD-1328 censuses (section 7) pass with their files byte-identical to the base, and `src/probos` has one construction of the gate.
15. On a Windows host with rules, a sandbox command is judged as `posix` through the runtime's gate. A policy that fails there refuses every command and does not stop startup.
16. `prepare` does not change the verdicts of the two shell sites, and with the flag off nobody calls it.
17. Every removal carries `--volumes`. The proof of removal (4) and the 40.1 s that the Docker backend needs at most after a deadline are what they were.
18. No caller of `_build_args` is without a name, and the assertions of the six AD-798 tests are not weaker.
19. Files outside the delta below have the content of tree `91a875f8`, and the repairs of the findings F1 to F4 and R2-1 to R2-4 still hold.

**Scope of the next review: the whole candidate, the delta first.** Two shared contracts change: `CommandPolicyGate` has a public method that another module calls, and `make_build_sandboxes` has one more required argument. Either is enough under **Adversarial Review Before Every Commit** in `.github/copilot-instructions.md`. Section 11 has the search for the consumers.

*The delta against tree `91a875f8641268bc1e6201b351ead722dd131743`:* `command_gate.py` (U-2), `container_sandbox.py` (U-3: two lines of code and a docstring), `build_sandbox.py` (U-4: the gate and three texts), `finalize.py` (U-9: one argument), T-1, T-12, `DECISIONS.md` (U-K2) with whatever the ledger's generator makes of it, and this contract. Compare the blob ids of all other files and read none that is equal.

| Properties | What round four needs |
|---|---|
| 2, 5, 6, 9, 10, 12 | they rest on files that do not change (`copilot_adapter.py`, `build_dispatcher.py`, `uv.lock`, the configuration and T-11) and, for 5 and 6, on `close` and `_reply` in U-4, whose text does not change: equal blobs and an equal text of those two functions are enough |
| 1, 3, 7, 11, 13 | they rest on functions whose text does not change, in files that do (`_run_one`, `_request`, `_record`, `_run_sync`): show that the text is the same |
| 4, 8 | verify again: the arguments of the removal, and who owns the policy |
| 14 to 19 | new: verify |
