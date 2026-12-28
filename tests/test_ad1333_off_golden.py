"""AD-1333 (#1537): with ``execution.ship_call_enabled`` off, ``ship.py`` and ``run_python`` are what they were.

Every test here passes on the tree before the change too.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from probos.config import ExecutionConfig
from probos.execution.fetch_broker import SANDBOX_HELPER_SOURCE
from probos.execution.isolation import ExecutionRequest, ExecutionResult, SubprocessSandbox
from probos.tools.code_execution_tool import CodeExecutionTool
from tests.test_sandbox_fetch_broker import _RecordingFetcher, _runtime

#: ``ship.py`` as AD-1221 generates it.
HELPER = '''"""ProbOS sandbox helpers (AD-1221). Generated per run \u2014 do not edit."""

import json
import os
import socket

__all__ = ["fetch", "FetchError"]


class FetchError(RuntimeError):
    """The ship declined or could not complete the fetch."""


def fetch(url, method="GET"):
    """Fetch a URL through the ship's governed HTTP path.

    Returns a dict with `status_code`, `headers`, `body`, `body_length`,
    `truncated` and `total_bytes`. Raises FetchError if the ship declined.

    The request is performed by the ship, not by this process: it passes the
    same SSRF checks, per-domain rate limiting and audit as any other fetch.
    The response comes back here, inside the sandbox, so a large document can
    be parsed and reduced locally instead of being carried through the
    conversation.
    """
    host = os.environ.get("PROBOS_FETCH_HOST")
    port = os.environ.get("PROBOS_FETCH_PORT")
    token = os.environ.get("PROBOS_FETCH_TOKEN")
    if not (host and port and token):
        raise FetchError(
            "the ship's fetch relay is not available in this run"
        )

    request = json.dumps(
        {"token": token, "url": url, "method": method}
    ).encode("utf-8") + b"\\n"

    with socket.create_connection((host, int(port)), timeout=120) as sock:
        sock.sendall(request)
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)

    raw = b"".join(chunks)
    if not raw:
        raise FetchError("the ship's fetch relay returned nothing")
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        raise FetchError("the ship's fetch relay returned a malformed reply")

    if isinstance(payload, dict) and payload.get("error"):
        raise FetchError(str(payload["error"]))
    if isinstance(payload, dict) and payload.get("success") is False:
        raise FetchError(str(payload.get("error") or "fetch failed"))
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return payload["data"]
    return payload
'''


async def _seen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, fetch: bool,
) -> tuple[ExecutionRequest, dict[str, str], dict[str, Any]]:
    """What the sandbox was asked to run, the files beside the script, and the tool's output."""
    requests: list[ExecutionRequest] = []
    files: dict[str, str] = {}

    async def run(self: SubprocessSandbox, request: ExecutionRequest) -> ExecutionResult:
        requests.append(request)
        files.update({path.name: path.read_text(encoding="utf-8") for path in Path(request.workdir).iterdir()})
        return ExecutionResult(success=True, stdout="hi\n", exit_code=0)

    monkeypatch.setattr(SubprocessSandbox, "run", run)
    cfg = ExecutionConfig(
        enabled=True, scratch_dir=str(tmp_path / "scratch"), stage_thread_artifacts=False, fetch_broker_enabled=fetch,
    )
    tool = CodeExecutionTool(runtime=_runtime(cfg, _RecordingFetcher() if fetch else None))
    result = await tool.invoke({"code": "print('hi')"}, {"agent_id": "agent"})
    assert result.error is None
    [request] = requests
    return request, files, result.output


def test_the_helper_is_what_it_was() -> None:
    assert SANDBOX_HELPER_SOURCE == HELPER


async def test_with_the_fetch_relay_the_run_gets_that_helper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    request, files, _ = await _seen(tmp_path, monkeypatch, fetch=True)

    assert files == {"ship.py": HELPER}
    assert set(request.env or {}) == {"PROBOS_FETCH_HOST", "PROBOS_FETCH_PORT", "PROBOS_FETCH_TOKEN"}
    assert request.import_workdir is True


async def test_without_it_the_run_gets_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    request, files, _ = await _seen(tmp_path, monkeypatch, fetch=False)

    assert files == {} and request.env is None and request.import_workdir is False


async def test_the_result_has_the_same_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, output = await _seen(tmp_path, monkeypatch, fetch=False)

    # ``audit`` says how durable the audit record is, which depends on this rig and not on the change.
    assert set(output) - {"audit"} == {
        "stdout", "stderr", "exit_code", "success", "timed_out", "artifacts", "artifact_details",
    }


def test_the_tool_does_not_speak_of_ship_call() -> None:
    tool = CodeExecutionTool(runtime=_runtime(ExecutionConfig(enabled=True), None))

    assert "ship.call" not in tool.description and "ship.call" not in json.dumps(tool.input_schema)
