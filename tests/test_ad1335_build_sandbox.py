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
