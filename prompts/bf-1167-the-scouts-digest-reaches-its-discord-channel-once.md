# BF-1167: the scout's digest reaches its Discord channel, once

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; revised after the round 1 review of the candidate; revised after the round 2 review of the candidate; revised after the round 3 review of the candidate
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1419, first item of its comment `8173356378` (a register: it stays open).
**Dependencies:** none. Ships in one batch with BF-1168; the two share no source file. **Base:** tree `3426c5ed155c7eb0a167852c34cbdf4886d5b9d4`, read at `G:\tmp\bld-evs3`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1167, given by the orchestrator, who claims it on #2173 when the build starts.
**Kind:** four source files, one new test file, one existing test file, one test data file. **Size:** 5 edit blocks in `src/`, 3 in the tests, 2 tracker blocks, 1 new file of 4 test functions (5 cases).

Design: holds: `cognitive/scout.py:602-604` already asks for `runtime.channel_adapters` and `adapter.running`, the two names AD-394 specified; this change gives both names their definitions and leaves the scout as it is.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

After each scan that classifies something, the scout builds a digest and calls `_deliver_discord` (`scout.py:319`, `:597-619`). That method asks the runtime for `channel_adapters` and the adapter for `running`. Nothing in `src/` defines the first, and no adapter has the second, so the method returns before it sends. `serve` starts the Discord adapter and hands it to the task scheduler only (`__main__.py:1029-1031`).

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes, on reading; run R1 of section 4 is the probe. The register's sentence "so `scout_channel_id` has no effect" is **too strong**, and the difference shapes the repair:

| Question | Answer |
|---|---|
| Does the scout's own delivery ever send under `probos serve` | No. The `getattr` default gives an empty dict, so `adapter` is None (`scout.py:602-605`) |
| What else reads the setting | `startup/dreaming.py:327-333`: with a channel set, and whether or not Discord is on, it schedules the text `/scout`, 60 s after boot and then daily, **with that channel as the reply channel** |
| Does that second path work | Yes when the Discord adapter runs, as far as reading shows. The scheduler sends the task's reply through the list `serve` gave it (`task_scheduler.py:177-191`). The reply is what the natural-language route answers to `/scout`: the model's own reply, its reflection, or the scan's result (`utils/response_formatter.py:31-47`). So the channel can receive a reply 60 s after each start and then daily, which may or may not be the digest |
| Which scans get no automatic scout-owned digest delivery | Today, all of them (first row); the scheduled one has the scheduler's reply instead. The daily duty (`config/system.yaml:1044-1051`) has neither. `/scout` typed in the shell, the HXI or Discord returns the command's own reply where it was typed, so an admitted `!scout` typed in the named channel can show the digest there (`discord_adapter.py:322-343`, `channels/base.py:372-375`, `commands_knowledge.py:136-155`); that reply depends on neither `_deliver_discord` nor `scout_channel_id` |
| Who else reads `channel_adapters` | No one in `src/`, `ui/src` or `scripts/`. `tests/test_scout.py:293` sets it on a double, with `running=True` |
| Is it on | `config/system.yaml:1124-1131` enables Discord and names a channel. It needs a token to start |
| Severity | Low (P3), as the register says: the report file and the Bridge notifications are complete without it |

The guard scan of BF-925 had already listed this name: `tests/fixtures/guard_name_allowlist.txt:21` says that `channel_adapters` "has no production definition".

**The trap.** Giving the scout its adapter and changing nothing else would, with the Discord adapter running, post the scheduled scan twice: once by the scout, once as the scheduler's reply.

### 2.2 The repair

**Where the adapters live.**

| # | Option | Correct and safe | Fit, reversibility, cost |
|---|---|---|---|
| 1 | **Chosen.** The runtime declares `channel_adapters`, a dict by channel name; `serve` fills it with the started adapters; the adapter base gets a read-only `running` | Once `serve` has filled the dict, a scan with a digest finds the adapter it started. One that was stopped, or whose connection ended in the logged crash, is not used (`discord_adapter.py:259`, `:162` clear the flag); section 2.3 records the exits that leave it set | AD-394's own names; `scout.py` and its tests do not change; one short edit in each file |
| 2 | The scout asks the task scheduler for the adapter | The same | The scheduler becomes the owner of the ship's adapters and gains a method for one caller; `scout.py` changes |
| 3 | Take the scout's delivery out and leave the scheduler's reply as the only path | The duty's scan, which marks repositories as seen, stays silent; what is posted depends on the model's wording | Smallest, and it removes a specified feature |
| 4 | Only point the scout at `task_scheduler._channel_adapters` and `_started` | The same as 1 | Reads two private names across modules |

**Who posts the scheduled scan.**

| # | Option | Result |
|---|---|---|
| a | **Chosen.** The scheduled task names no channel; the scout posts | At most one automatic delivery per scheduled scan, and what it carries is the digest |
| b | Leave the task's channel | Two posts for one scan |
| c | The scout posts only for its duty | One post per scan, but the scheduled one stays the model's wording, and the scout must learn who asked |

What (a) gives up: when the scheduled text starts no scan, or its scan finds nothing new or fails, the channel no longer gets the scheduler's reply. The scan's report file and its log lines are as before.

**What a vessel notices.** Three conditions, each on its own. This change edits none of them; what it changes is that the third can now be met:

- **The adapter starts** when Discord is enabled (or `serve --discord` is given), a token is set and discord.py loads (`__main__.py:985-994`, `discord_adapter.py:92-106`). `scout_channel_id` plays no part.
- **The daily `/scout` is scheduled** when `scout_channel_id` is not 0 (`startup/dreaming.py:327`). Whether Discord is enabled plays no part.
- **The scout delivers its digest** when a running adapter stands under the key `"discord"` and `scout_channel_id` is not 0 (`scout.py:602-613`).

| Discord | `scout_channel_id` | Starts | Scheduled | Posted in Discord by the scout or the scheduler, command replies aside | Against today |
|---|---|---|---|---|---|
| on | set | the adapter, given a token | `/scout`, daily, with no reply channel | the digest of each scan that produces one, while the adapter runs and is connected | the digest arrives; the scheduler's daily reply no longer does |
| on | 0 | the adapter, given a token | nothing | nothing | no difference |
| off | set | no Discord adapter | `/scout`, daily, with no reply channel | nothing | no difference in Discord; see below |
| off | 0 | no Discord adapter | nothing | nothing | no difference |

"On" without a token starts no adapter, so it behaves as "off". The scout's daily duty depends on neither setting and scans in all four. No new setting.

One difference outside Discord, in the third row: today the scheduler offers its reply to the first adapter in its list, whichever that is (`task_scheduler.py:188-191`). With Discord off and Slack or the webhook on, that adapter gets the reply with Discord's channel number: the webhook adapter only logs it (`webhook_adapter.py:45-54`), and the Slack adapter asks Slack to post to a channel of that number (`slack_adapter.py:163-181`). With no reply channel on the task, that attempt no longer happens.

### 2.3 Out of scope, recorded

- The scheduled text `/scout` goes through the natural-language route, not the slash-command handler, so whether it starts a scan depends on the model. As today; the duty does not depend on it.
- With both the duty and the scheduled task on, the scout can scan twice a day, and again after each restart. A scan that finds nothing new posts only when the model's answer is not blank and misses the phrase `act` looks for (`scout.py:566`); unless that answer holds report blocks, the digest then reads "No significant findings today." This is BF-935's recorded limit L9, and with a working delivery it can be seen in Discord. A scan whose repositories all score under the filter's 3 (`scout.py:274`) posts the same text.
- `!scout` typed in the scout's own channel by a sender the bot admits shows the digest of a scan that has one twice: the scout's post, and the command's reply to the person who asked.
- **"Once" means one delivery, not one Discord message.** `format_digest` has no length cap (`scout.py:164-204`), and the Discord adapter cuts a text over 2,000 characters into pieces and sends them one after another (`discord_adapter.py:27-59`, by `split_for_wire`, `dm_reply.py:754`). A piece that fails stops the rest; those already sent stay, and the scout logs one WARNING (`scout.py:616-619`).
- **`running` means that the connection task was launched, not that the bot is logged in or knows its channels** (`discord_adapter.py:131-135`).
- **`_started` can stay true after the connection task has ended.** In `_run_with_error_handling` (`discord_adapter.py:138-163`) only the logged-crash branch clears it (`:162`). The replacement client and its handlers are built inside the exception handler (`:155-159`) with no outer `finally`, so an exception there ends the task with the flag set; the plain return after `_bot.start()` (`:144`) does not clear it either. `running` then stays true and the scout tries a dead adapter: the channel lookup finds nothing and the adapter logs a WARNING, or the send fails and the scout logs one. The scan itself still succeeds. This is an existing lifecycle gap that this change makes visible to one caller, not a defect of the change. Smallest repair, for its own item: clear `_started` on every exit of that wrapper (a `finally`), and check `stop()` with it, which returns at once when the flag is false (`:173-174`).
- `task_scheduler._channel_adapters` is still set from outside the class. As today.

### 2.4 Consumers and tests

| Who | What happens |
|---|---|
| `cognitive/scout.py:597-619` | no change; both of its names now exist |
| `cognitive/task_scheduler.py` | no change; other tasks with a channel are delivered as before |
| `tests/test_scout.py:280-299` | no change; its double already has both names |
| `tests/test_ad1136_discord_end_to_end.py` | gains one case: the real `serve`, the real adapter, the real scout |
| `tests/fixtures/guard_name_allowlist.txt:21` | **changes**: `test_bf925_guard_names` fails on an entry whose name is now defined, so the line goes |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, the four files under `src/probos/`, the new test, the existing test, the allow-list. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #1419.`

C1's subject: `scout: post each scan's digest to its Discord channel, once (#1419)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; any fifth file under `src/`.

### Q-1: `src/probos/channels/base.py` (one block, base `:139-142`)

SEARCH:
```python
    async def stop(self) -> None:
        """Disconnect from the platform and clean up resources."""
        ...
```
REPLACE:
```python
    async def stop(self) -> None:
        """Disconnect from the platform and clean up resources."""
        ...

    @property
    def running(self) -> bool:
        """The adapter's started flag, not a check of its connection (BF-1167: the scout asks it).

        For Discord: true once the connection task has been started, false after ``stop()`` or after the logged crash of
        that task. It does not follow every other end of the task.
        """
        return self._started
```

### Q-2: `src/probos/runtime.py` (two blocks, base `:184-185`, `:1191-1192`)

SEARCH:
```python
    from probos.capability_request import CapabilityRequestStore
    from probos.clearance_grants import ClearanceGrantStore
```
REPLACE:
```python
    from probos.capability_request import CapabilityRequestStore
    from probos.channels.base import ChannelAdapter  # BF-1167
    from probos.clearance_grants import ClearanceGrantStore
```

SEARCH:
```python
        # --- Task Scheduler ---
        self.task_scheduler: TaskScheduler | None = None
```
REPLACE:
```python
        # --- Task Scheduler ---
        self.task_scheduler: TaskScheduler | None = None

        # --- Channel adapters by channel name (BF-1167): `probos serve` fills it with the ones it started ---
        self.channel_adapters: dict[str, ChannelAdapter] = {}
```

### Q-3: `src/probos/__main__.py` (one block, base `:1029-1031`)

SEARCH:
```python
    # Wire channel adapters into task scheduler for delivery (AD-284)
    if adapters and runtime.task_scheduler:
        runtime.task_scheduler._channel_adapters = adapters
```
REPLACE:
```python
    # BF-1167: the scout asks the runtime for the Discord adapter by its channel name.
    runtime.channel_adapters = {adapter.channel_name: adapter for adapter in adapters}

    # Wire channel adapters into task scheduler for delivery (AD-284)
    if adapters and runtime.task_scheduler:
        runtime.task_scheduler._channel_adapters = adapters
```

### Q-4: `src/probos/startup/dreaming.py` (one block, base `:326-333`)

SEARCH:
```python
    # Schedule daily scout scan (AD-394)
    if config.channels.discord.scout_channel_id:
        task_scheduler.schedule(
            text="/scout",
            delay_seconds=60,
            interval_seconds=86400,
            channel_id=str(config.channels.discord.scout_channel_id),
        )
```
REPLACE:
```python
    # Schedule daily scout scan (AD-394). BF-1167: the scout posts its own digest, so the task names no channel; its
    # reply would be a second post of the same scan.
    if config.channels.discord.scout_channel_id:
        task_scheduler.schedule(
            text="/scout",
            delay_seconds=60,
            interval_seconds=86400,
        )
```

### T-1: new file `tests/test_bf1167_the_scouts_digest_reaches_discord.py`

```python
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
```

### T-2: `tests/test_ad1136_discord_end_to_end.py` (two blocks: one more case over the real `serve`)

SEARCH:
```python
from probos.channels.discord_adapter import DiscordAdapter
from probos.config import DiscordConfig, SystemConfig
```
REPLACE:
```python
from probos.channels.discord_adapter import DiscordAdapter
from probos.cognitive.scout import ScoutAgent
from probos.config import DiscordConfig, SystemConfig
```

SEARCH:
```python
    if line is None:
        assert "Discord" not in out
    else:
        assert line in out
```
REPLACE:
```python
    if line is None:
        assert "Discord" not in out
    else:
        assert line in out


def test_the_scouts_digest_reaches_the_channel_the_config_names(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """BF-1167 (#1419): the adapter ``serve`` starts is the one the scout finds, up to the channel's own ``send``."""
    made = _library(monkeypatch)
    monkeypatch.delenv("PROBOS_DISCORD_TOKEN", raising=False)
    channel = _Channel()
    config = _config(enabled=True, token="t", scout_channel_id=channel.id)

    async def _deliver_a_digest(ship: Any) -> None:
        ship.config = config
        made[0].servers[channel.id] = channel
        await ScoutAgent(agent_id="scout-1167", runtime=ship)._deliver_discord([], "2026-12-30")

    _run_serve(monkeypatch, tmp_path, [], config, _deliver_a_digest)
    assert len(channel.posted) == 1
    assert channel.posted[0].startswith("**ProbOS Scout Report -- 2026-12-30**")
```

### T-3: `tests/fixtures/guard_name_allowlist.txt` (one block: the entry goes, its name is defined now)

SEARCH:
```text
src/probos/cognitive/scout.py | channel_adapters | finding | self._runtime.channel_adapters has no production definition
src/probos/cognitive/swe_harness/tools.py | system_self_model | finding | self._runtime.system_self_model has no production definition
```
REPLACE:
```text
src/probos/cognitive/swe_harness/tools.py | system_self_model | finding | self._runtime.system_self_model has no production definition
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1167 (YYYY-MM-DD), #1419 -- the scout's digest reaches its Discord channel, once.**
- **Why.** The scout asked the runtime for `channel_adapters` and the adapter for `running`. Nothing defined the first and no adapter had the second, so the scout's own delivery returned before it sent.
- **Change.** The runtime declares the dict, `serve` fills it with the adapters it started, and the adapter base has `running`. For each scan that produces a digest the scout makes one automatic delivery, which Discord may split into several messages; one that fails is not tried again. The daily scheduled `/scout` no longer carries a reply channel, so the scheduler's reply to it ends, whether it went to Discord or to the first Slack or webhook adapter in the scheduler's list. What a person's own `/scout` command returns is as before.
- **Reach.** The digest: a vessel with a running Discord adapter and a `scout_channel_id`, for the scout's daily duty, the scheduled scan and a scan a person asks for. The scheduler's change: every vessel with a `scout_channel_id`, with or without Discord.
- **Shown by.** `tests/test_bf1167_the_scouts_digest_reaches_discord.py`, and one case over the real `serve` in `tests/test_ad1136_discord_end_to_end.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1167 -- the runtime holds the started channel adapters, and the scout posts its own digest (YYYY-MM-DD, #1419)

**Decision.** `runtime.channel_adapters` maps a channel name to the adapter `probos serve` started, and `ChannelAdapter.running` is that adapter's started flag. For Discord it is true once the connection task has been started and false after `stop()` or after the logged crash of that task; it does not follow every other end of the task. The scheduled `/scout` names no reply channel, so the scheduler's reply to it ends, whether it went to Discord or to the first Slack or webhook adapter in its list. The scout makes the one automatic delivery of a scan's digest, which Discord may split into several messages.

**Rejected.** Leaving the scheduled task's channel in place: with Discord running, the scout and the scheduler would each post the same scan. Asking the task scheduler for the adapter: it delivers replies and does not own the ship's channels.

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file and T-2's two blocks | `PY -m pytest tests/test_bf1167_the_scouts_digest_reaches_discord.py tests/test_ad1136_discord_end_to_end.py -n 0 -q -rf` | 3 failed (section 5), every other case passes |
| R2 | C1 | the same | all pass |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 to G5 of section 7 | all pass |

In R1 two cases fail on an empty list of posts, and one with `AttributeError` for `channel_adapters`. If `test_a_scan_posts_its_digest_to_the_named_channel` passes on F0, the item is not a defect: stop, and bring the output to the Architect.

## 5. Tests

| Case | On F0 |
|---|---|
| T-1 `test_a_scan_posts_its_digest_to_the_named_channel` | **red** |
| T-1 `test_a_new_runtime_holds_no_adapter_and_its_scout_still_scans` | **red** |
| T-1 `test_nothing_is_posted_when[the-adapter-has-stopped]` | passes: it pins what stays |
| T-1 `test_nothing_is_posted_when[no-channel-is-named]` | passes: it pins what stays |
| T-1 `test_the_scheduled_scan_is_posted_once` | passes: today the scheduler posts, afterwards the scout does. M5 is what turns it red |
| T-2 `test_the_scouts_digest_reaches_the_channel_the_config_names` | **red** |

T-1: 4 functions, 5 cases: 2 red, 3 green. T-2: 1 function, 1 case: red.

**The clock.** Nothing waits. The scheduled task is due 60 s after boot; the test runs it by hand, long before its own loop would.

**Traced by reading:** a runtime that is not started has `_data_dir` (`runtime.py:678`), and the report chain writes under it, in `tmp_path`; it has no process-chain registry yet, so `act` uses the module's chain and says so in one WARNING (`scout.py:572-579`); the finding's score is 3.5, over the filter's 3 and under the 4 that notifies (`scout.py:274`, `:308`); `init_dreaming` schedules nothing else, so the list holds one task (`dreaming.py:321-333`); `asyncio_mode` is `auto`. Importing a helper from another test module has a precedent (`tests/test_bf1124_oversized_result_is_announced_on_every_ship.py:28`).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the Q blocks. Each mutant runs T-1's file and `tests/test_ad1136_discord_end_to_end.py`.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/channels/base.py` | `return self._started` | `return False` | `test_a_scan_posts_its_digest_to_the_named_channel`, `test_the_scheduled_scan_is_posted_once`, `test_the_scouts_digest_reaches_the_channel_the_config_names` |
| M2 | `src/probos/channels/base.py` | `return self._started` | `return True` | `test_nothing_is_posted_when[the-adapter-has-stopped]` |
| M3 | `src/probos/__main__.py` | `runtime.channel_adapters = {adapter.channel_name: adapter for adapter in adapters}` | `runtime.channel_adapters = {}` | `test_the_scouts_digest_reaches_the_channel_the_config_names` |
| M4 | `src/probos/__main__.py` | `{adapter.channel_name: adapter for adapter in adapters}` | `{type(adapter).__name__: adapter for adapter in adapters}` | `test_the_scouts_digest_reaches_the_channel_the_config_names` |
| M5 | `src/probos/startup/dreaming.py` | `interval_seconds=86400,` | `interval_seconds=86400, channel_id=str(config.channels.discord.scout_channel_id),` | `test_the_scheduled_scan_is_posted_once` |
| M6 | `src/probos/runtime.py` | `self.channel_adapters: dict[str, ChannelAdapter] = {}` | `self.unread_adapters: dict[str, ChannelAdapter] = {}` | `test_a_new_runtime_holds_no_adapter_and_its_scout_still_scans` |
| control | `src/probos/channels/base.py` | `(BF-1167: the scout asks it)` | `(BF-1167; the scout asks it)` | none |

Six mutants and the control; none is slow.

**Campaign of record:** one run, with C1's tree id and the sha256 of the four source files, T-1's file and T-2's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 scout and scheduler | `test_bf1167_the_scouts_digest_reaches_discord`, `test_ad1136_discord_end_to_end`, `test_scout`, `test_bf935_scout_within_run_dedup`, `test_bf935_scout_report_display`, `test_bf208_scout_duty_perceive`, `test_bf214_scout_seen_deferral`, `test_ad647_process_chains`, `test_task_scheduler`, `test_bf877_unapproved_design_is_refused` |
| G2 adapters | `test_channel_base`, `test_discord_adapter`, `test_ad472_channel_adapters`, `test_ad807_discord_refresh`, `test_bf914_channel_allow_lists`, `test_bf903_channel_and_mcp`, `test_bf802_adapter_egress`, `test_callsign_routing`, `test_bf1057_s2a_captain_entry_points`, `test_ad1248_slice_b` |
| G3 startup | `test_ad1326_startup_wiring`, `test_ad1375_s1b_recall_and_practice`, `test_ad1426_s2_episode_contradictions`, `test_bf941_cold_start_detector`, `test_bf165_stasis_cluster`, `test_ad1324_srp_layout`, `test_ad1270_boot_camp_lifecycle`, `test_issue2116_g1_dream_events` |
| G4 `serve` and readers of the sources | `test_ad708e_mdns_discovery`, `test_bf207_shutdown_episodic_integrity`, `test_bf781_isolation_claims`, `test_bf141_session_record`, `test_ad1341_s1_reset_and_erase`, `test_ad521_swe_pipeline_separation`, `test_ad828_startup_incomplete` |
| G5 censuses | `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad680_public_runtime_api`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_egress_census`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**Census.** 85 files under `tests/` name one of the changed source files or read its source by one of the forms I searched; G1 to G5 are the ones that touch what moves here. The others were not opened one by one: recorded, not verified. The broad gate runs them. `runtime.py` is on `select_tests.py`'s always-full list (`:310`), so a selected gate would be a full one.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_store_registry.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) One scan gives at most one automatic delivery (a long digest is several messages), on the duty's path and on the scheduled one. (b) With no channel named, or no running adapter, the scout sends nothing and the scan still succeeds; a command's reply is separate. (c) `serve` fills the dict with started adapters only. (d) Other scheduled tasks that name a channel are still delivered. (e) The allow-list lost one line and no other.

## 8. Pull request paragraph

> **The scout's digest now reaches its Discord channel (#1419).**
>
> BF-1167. The scout looked for the Discord adapter under two names that nothing defined, so its own delivery never sent. The runtime now holds the adapters that `probos serve` started, and an adapter has a `running` flag: set when it is started, cleared when it is stopped or its connection task ends in the logged crash. On a vessel that runs the Discord adapter and names a `scout_channel_id`, the daily scheduled `/scout` used to post the ship's reply to that channel; it no longer does, so the scout's post is the one automatic delivery of a scan's digest. A digest over 2,000 characters arrives as several messages. **What the Captain will notice:** on such a vessel the scout's digests start to arrive in that channel, and the scheduler's daily reply stops. With Discord off and a `scout_channel_id` set, the scheduler's reply to the first Slack or webhook adapter stops too. To stop the automatic digests, set `scout_channel_id: 0` and restart; the scheduled `/scout` then ends too, and the scout's own daily duty goes on. A vessel that does not run the Discord adapter, or has `scout_channel_id` 0, gets no automatic scout-owned digest delivery in Discord, as before. An admitted `!scout` still gets its command's reply, which can be a digest, whatever `scout_channel_id` says. Refs #1419.

## 9. Comment for #1419 (after the merge; fill the brackets from the runs)

> The scout's Discord digest (first item of the comment of 2026-12-29) is done.
>
> BF-1167, pull request [number], merge commit [commit]. **Changed:** the runtime holds the adapters `serve` started, by channel name, and an adapter has a `running` flag (set when it is started, cleared when it is stopped or its connection task ends in the logged crash); the scout needed no edit. **Corrected:** the item says that `scout_channel_id` has no effect. It had one: when it is not 0, a daily `/scout` is scheduled, whether or not Discord is on, and with the Discord adapter running the ship's reply went to that channel. The task is still scheduled on the same condition, but it no longer names the channel. **Now:** with the Discord adapter running and a channel named, the scout delivers a scan's digest there by itself, once (a long digest is several messages). Without a running Discord adapter, or with `scout_channel_id` 0, there is no automatic scout-owned digest delivery, as before; an admitted `!scout` still gets its command's reply, which can be a digest. **Proven:** with the real `serve`, the real Discord adapter over a stub library and the real scout, the digest arrives. [3] of [6] new cases failed before the change, and each of [6] mutants turned the tests named for it red. This register stays open for its other items.

**The edit of the checklist line.** The line stands in comment `8173356378` of #1419, **not** in the issue body (I searched the body: neither line is there). Edit that comment, this line only:

- `- [ ] **The scout's Discord digest is never delivered.**` becomes `- [x] **The scout's Discord digest is never delivered.**`.
- After its last sentence (`so `scout_channel_id` has no effect.`) append: ` **Repaired YYYY-MM-DD by BF-1167, a slice of this issue (pull request #[number], merge commit [commit]).** With the Discord adapter running and a channel named, the scout delivers a scan's digest to that channel by itself, once (a long one is several messages).`

The allow-list's head says its `finding` rows are registered on #1523 (R1). If a list there names `channel_adapters`, tick it with the same link.

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eight paths, and four under `src/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] No text from sections 8 and 9, and no tracker block of 3.1, holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] The line of section 9 is ticked in the comment; #1419 is still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 10 SEARCH/REPLACE blocks (Q-1 one, Q-2 two, Q-3 one, Q-4 one, T-2 two, T-3 one, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks (and 1 in section 9's edit); T-1 4 functions, 5 cases (2 red, 3 green); T-2 1 function, 1 case (1 red); mutants 6 (M1 to M6), control 1, slow 0.

## 11. What this does not change

`cognitive/scout.py`, what a scan finds, stores or notifies, the digest's text, the duty and its interval, the condition that starts the Discord adapter, the condition and the times of the scheduled task (it loses its reply channel and nothing else), the task scheduler, the Discord adapter's own file, who may talk to the bot, the settings and their defaults, and every other item of #1419.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `3426c5ed155c7eb0a167852c34cbdf4886d5b9d4` at `G:\tmp\bld-evs3`)

| Claim | Evidence |
|---|---|
| The scout asks for the two names, then for the channel, then sends | `cognitive/scout.py:597-619` |
| The chain calls the delivery on every classified scan, and the duty reaches it | `cognitive/scout.py:300-321`, `:560-584`; `config/system.yaml:1044-1051` |
| `serve` builds the adapters, keeps the started ones and gives the list to the scheduler | `__main__.py:983-1031` |
| The scheduled scan and its reply channel | `startup/dreaming.py:326-333` |
| Adapter start and the scheduled scan have separate conditions | `__main__.py:985-994` (Discord on, and a token); `startup/dreaming.py:327` (the channel alone) |
| The scheduler sends the task's reply, to the first adapter that raises nothing | `cognitive/task_scheduler.py:163-195` |
| The duty is due again after a restart | `duty_schedule.py:152-154`, `:189`, `:203` |
| The started flag, set and cleared | `channels/base.py:127`; `channels/discord_adapter.py:135`, `:162`, `:259` |
| Every adapter `serve` builds has `channel_name` | `channels/base.py:122`; `channels/discord_adapter.py:82`; `channels/slack_adapter.py:50` (the webhook adapter keeps the base's empty name, so it stands under `""`) |
| Core modules may import any layer, and the import is for types only | `tests/test_layer_boundaries.py:56`, `:145-150`; `runtime.py:160` |
| The allow-list check fails on an entry whose name is defined | `tests/test_bf925_guard_names.py:193-196` |
| AD-394 specified both names and the scheduled task's channel | `prompts/archive/ad-394-scout-agent.md:141-143`, `:205-211` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `src/` sets `channel_adapters` on the runtime | Grep `channel_adapters` over `*.py`, `*.ts`, `*.tsx`, `*.yaml`, `*.yml`, `*.json`, `*.ps1` | in `src/`: the scout's read, `serve`'s `_channel_adapters` and the scheduler's own list | yes |
| No adapter has `running` | Grep `\.running\b` and `"running"` in `src/probos/channels`; `def running` in `src/probos` | none in `channels`; four other classes elsewhere | yes |
| No other code reads `scout_channel_id` | Grep over the same file types | the scout, `dreaming.py`, the field | yes |
| No test pins the scheduled scan or its channel | Grep `/scout\b` and `scout_channel_id` in `tests/` | the command's tests, the field's default, two doubles | yes |

## 15. Prior Art and Blind Spots

No outside search: the question is which object of this repository holds an adapter. AD-394 specified the delivery; AD-284 gave the scheduler its list; AD-1136 (#1055) recorded this item and built the test harness that T-2 uses; BF-925 (#1655) had listed the name; BF-935 (#1674) recorded limit L9.

- **A blind spot of the tests, named.** `tests/test_scout.py` hands the scout a double that has both names, so it could not show that no real object did. T-1 uses a real runtime and the real adapter base; T-2 uses what `serve` builds.
- **Considered, deferred.** A public way to give the scheduler its adapters; deciding a nothing-new scan from the search and not from the model's words (BF-935 L9).
