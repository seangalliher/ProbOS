"""AD-798 + AD-799 + AD-800: container sandbox + per-thread workspace + egress policy.

A *command-shaped* sandbox surface complementary to the existing
``security.runtime_sandbox.RuntimeSandbox`` (which bounds in-process
coroutines). Where RuntimeSandbox guards CPU/memory of code we wrote,
``ContainerSandbox`` guards externally-executed commands — agent skills
that shell out, builder test runs in a project workspace, third-party
tool invocations.

Three backends:

* ``DockerContainerSandbox`` — real isolation. Spawns ``docker run``
  (AD-1335: as ``docker create``, ``start`` and ``rm`` on one name), with
  an optional ``-v workspace:/workspace:rw`` (AD-799), and
  ``--network none`` | ``--network bridge`` | custom (AD-800). Returns
  a ``CommandOutcome`` carrying stdout/stderr/exit_code/wall_ms.
* ``InProcessContainerSandbox`` — fallback when docker is not present
  or not configured. Uses ``subprocess.run`` via
  ``loop.run_in_executor`` (per the WindowsSelectorEventLoop +
  shell_command.py:_run_sync convention). NO isolation — honest about
  it via ``isolated=False`` flag on the outcome. The caller decides if
  that's acceptable.

Both implement the ``ContainerSandbox`` Protocol. Factory
``get_container_sandbox(config)`` returns docker when configured + the
``docker`` binary is on PATH; otherwise honest-degrades to in-process
with a single startup warning.

EgressPolicy (AD-800):
    * ``"none"`` — ``--network none`` in docker; rejected in in-process
      backend (in-process cannot enforce egress; we refuse to silently
      give the caller something weaker than they asked for).
    * ``"bridge"`` — default docker network; in-process backend allows
      the host network with isolated=False.
    * ``"allowlist"`` — docker backend uses a custom user-defined
      network with iptables egress rules (operator pre-creates the
      network; we just attach to it). v1 substrate accepts the value
      but defers the network-create automation to AD-800a.

Per-thread workspace (AD-799):
    * Pairs with the AD-791 ``chat_threads.workspace_root`` column.
    * When set on a ``ContainerExec`` request, docker mounts that path
      as ``/workspace`` (read-write). In-process backend chdir's into
      it.
    * Path must resolve under the operator's configured workspace_root
      (no traversal escapes) — enforced at the
      ``resolve_thread_workspace`` helper.
"""

from __future__ import annotations

import asyncio
import logging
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

EgressPolicy = Literal["none", "bridge", "allowlist"]


@dataclass(frozen=True)
class SandboxLimits:
    wall_timeout_seconds: float = 60.0
    memory_mb: int = 512
    cpu_quota: float = 1.0
    # AD-1335: the bytes of both output streams together, in the Docker backend. A run that writes more is ended.
    max_output_bytes: int | None = None


@dataclass(frozen=True)
class ContainerExec:
    """A single command execution request."""

    command: list[str]
    workspace_root: Path | None = None
    egress_policy: EgressPolicy = "bridge"
    image: str = "probos/cowork-base:latest"
    env: dict[str, str] = field(default_factory=dict)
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


@dataclass(frozen=True)
class CommandOutcome:
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    wall_ms: float
    isolated: bool
    error: str | None = None
    # AD-1335: False when the run's container is not confirmed gone, so it may still write.
    stopped: bool = True


@runtime_checkable
class ContainerSandbox(Protocol):
    """Command-shaped sandbox. Async surface; implementations run
    blocking subprocess work in a thread executor.
    """

    async def run(self, request: ContainerExec) -> CommandOutcome:
        ...

    @property
    def name(self) -> str:
        ...


# ---------------- Workspace resolution (AD-799) ----------------


class WorkspaceEscapeError(ValueError):
    """Requested workspace path escapes the operator's configured root."""


def resolve_thread_workspace(
    *, configured_root: Path, thread_workspace: str | None
) -> Path | None:
    """Resolve ``thread_workspace`` under ``configured_root``.

    Returns ``None`` when ``thread_workspace`` is empty / None. Raises
    :class:`WorkspaceEscapeError` if the resolved path escapes
    ``configured_root`` (e.g. ``../../etc``). The directory is created
    if it doesn't exist (workspaces are persistent per-thread).
    """
    if not thread_workspace:
        return None
    root = Path(configured_root).resolve()
    candidate = (root / thread_workspace).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise WorkspaceEscapeError(
            f"workspace '{thread_workspace}' escapes configured root {root}"
        ) from exc
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


# ---------------- In-process backend ----------------


class InProcessContainerSandbox:
    """No-isolation fallback. Honest about it (``isolated=False``).

    Rejects ``egress_policy="none"`` because we cannot enforce egress
    from in-process. Honesty over silent-weaken: caller asked for no
    egress; we don't have a way to provide it; we refuse rather than
    pretend.
    """

    name = "inprocess"
    isolated = False  # AD-1335: a caller that needs isolation reads this before it runs anything

    async def run(self, request: ContainerExec) -> CommandOutcome:
        if request.egress_policy == "none":
            return CommandOutcome(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="",
                wall_ms=0.0,
                isolated=False,
                error="InProcessContainerSandbox cannot enforce egress_policy='none'; install docker",
            )
        loop = asyncio.get_running_loop()
        cwd = str(request.workspace_root) if request.workspace_root else None
        # BF-892 (#1543): the command allowlist, then request.env as the caller's
        # explicit extension -- never the runtime's environment.
        env = {**build_command_env(), **request.env}
        t0 = time.monotonic()
        try:
            result = await loop.run_in_executor(
                None,
                lambda: subprocess.run(  # noqa: S603 - args list, no shell
                    request.command,
                    capture_output=True,
                    text=True,
                    cwd=cwd,
                    env=env,
                    timeout=request.limits.wall_timeout_seconds,
                ),
            )
        except subprocess.TimeoutExpired:
            return CommandOutcome(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="",
                wall_ms=(time.monotonic() - t0) * 1000,
                isolated=False,
                error=f"wall timeout after {request.limits.wall_timeout_seconds}s",
            )
        except FileNotFoundError as exc:
            return CommandOutcome(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="",
                wall_ms=(time.monotonic() - t0) * 1000,
                isolated=False,
                error=f"command not found: {exc}",
            )
        return CommandOutcome(
            success=result.returncode == 0,
            exit_code=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            wall_ms=(time.monotonic() - t0) * 1000,
            isolated=False,
        )


# ---------------- Docker backend ----------------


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
        # AD-800: egress policy → network flag.
        if request.egress_policy == "none":
            args += ["--network", "none"]
        elif request.egress_policy == "bridge":
            args += ["--network", "bridge"]
        elif request.egress_policy == "allowlist":
            # Operator pre-creates a network with iptables egress rules.
            # AD-800a will automate this; v1 substrate just attaches.
            args += ["--network", "probos-egress-allowlist"]
        # AD-799: workspace mount.
        if request.workspace_root is not None:
            args += ["-v", f"{request.workspace_root}:/workspace:rw", "-w", "/workspace"]
        # Resource limits.
        args += [
            "--memory", f"{request.limits.memory_mb}m",
            "--cpus", f"{request.limits.cpu_quota}",
        ]
        for k, v in request.env.items():
            args += ["-e", f"{k}={v}"]
        args.append(request.image)
        args += list(request.command)
        return args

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


# ---------------- Factory ----------------


def get_container_sandbox(*, prefer_docker: bool = True) -> ContainerSandbox:
    """Return the best available ContainerSandbox.

    When ``prefer_docker`` is True (default) and ``docker`` is on PATH,
    returns :class:`DockerContainerSandbox`. Otherwise returns the
    in-process fallback with a single startup warning so the operator
    knows isolation is degraded.
    """
    if prefer_docker and shutil.which("docker"):
        logger.info("ContainerSandbox: using docker backend (AD-798)")
        return DockerContainerSandbox()
    logger.warning(
        "ContainerSandbox: docker not available; using in-process fallback "
        "(no isolation, AD-798 honest-degrade). Install Docker for sandboxing."
    )
    return InProcessContainerSandbox()
