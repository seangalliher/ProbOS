"""BF-1167 (#1419): a scout scan posts its digest to the channel ``scout_channel_id`` names, once.

The contract is ``prompts/bf-1167-the-scouts-digest-reaches-its-discord-channel-once.md``. Real objects: the runtime (not
started), the scout and its report chain, ``init_dreaming`` and its task scheduler. The adapter records what it is asked
to send. ``tests/test_ad1136_discord_end_to_end.py`` holds the case over the real ``serve`` and the real Discord adapter.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from probos.channels.base import ChannelAdapter, ChannelConfig
from probos.cognitive.scout import ScoutAgent
from probos.config import SystemConfig
from probos.runtime import ProbOSRuntime
from tests.test_ad1326_startup_wiring import _booted

_CHANNEL = 4242
_DECISION = {
    "intent": "scout_search",
    "duty": {"duty_id": "scout_report"},
    "llm_output": (
        "===SCOUT_REPORT===\nREPO: a/x\nSTARS: 100\nURL: https://github.com/a/x\nCLASS: absorb\nRELEVANCE: 4\n"
        "CREDIBILITY: 3\nRELIABILITY: 3\nSUMMARY: s\nINSIGHT: i\n===END===\n"
    ),
}


class _Adapter(ChannelAdapter):
    """A channel adapter that records what it sends."""

    channel_name = "discord"

    def __init__(self, runtime: ProbOSRuntime) -> None:
        super().__init__(runtime, ChannelConfig(enabled=True))
        self.sent: list[tuple[str, str]] = []

    async def start(self) -> None:
        self._started = True

    async def stop(self) -> None:
        self._started = False

    async def send_response(self, channel_id: str, response: str, **kwargs: Any) -> None:
        self.sent.append((channel_id, response))


def _runtime(tmp_path: Path, channel: int = _CHANNEL) -> ProbOSRuntime:
    config = SystemConfig.model_validate({"channels": {"discord": {"scout_channel_id": channel}}})
    return ProbOSRuntime(config=config, data_dir=tmp_path / "data")


async def _started_adapter(runtime: ProbOSRuntime) -> _Adapter:
    """What ``serve`` leaves on the runtime: a started adapter under its channel's name."""
    adapter = _Adapter(runtime)
    await adapter.start()
    runtime.channel_adapters = {"discord": adapter}
    return adapter


async def _scan(runtime: ProbOSRuntime) -> str:
    """Run the scout's report chain over one classified repository; return the digest it reports."""
    outcome = await ScoutAgent(agent_id="scout-1167", runtime=runtime).act(_DECISION)
    assert outcome["success"] is True and "a/x" in outcome["result"], "premise: the scan has a digest"
    return outcome["result"]


async def test_a_scan_posts_its_digest_to_the_named_channel(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    adapter = await _started_adapter(runtime)

    digest = await _scan(runtime)

    assert adapter.sent == [(str(_CHANNEL), digest)]


async def test_a_new_runtime_holds_no_adapter_and_its_scout_still_scans(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    assert runtime.channel_adapters == {}
    await _scan(runtime)


@pytest.mark.parametrize(
    ("channel", "stopped"), [(_CHANNEL, True), (0, False)], ids=["the-adapter-has-stopped", "no-channel-is-named"],
)
async def test_nothing_is_posted_when(tmp_path: Path, channel: int, stopped: bool) -> None:
    runtime = _runtime(tmp_path, channel)
    adapter = await _started_adapter(runtime)
    if stopped:
        await adapter.stop()

    await _scan(runtime)

    assert adapter.sent == []


async def test_the_scheduled_scan_is_posted_once(tmp_path: Path) -> None:
    """The scout and the scheduler both hold the adapter, as under ``serve``; one scan gives one post."""
    runtime = _runtime(tmp_path)
    adapter = await _started_adapter(runtime)

    async def answer(_text: str, **_kwargs: Any) -> dict[str, Any]:
        return {"response": await _scan(runtime)}

    async with _booted(tmp_path, runtime.config) as booted:
        scheduler = booted.task_scheduler
        scheduler._process_fn, scheduler._channel_adapters = answer, [adapter]
        [task] = scheduler.list_tasks()
        await scheduler._execute_task(task)

    assert task.intent_text == "/scout" and task.last_result is not None, "premise: the scheduled scan ran"
    assert adapter.sent == [(str(_CHANNEL), task.last_result["response"])]
