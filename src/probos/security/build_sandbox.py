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
