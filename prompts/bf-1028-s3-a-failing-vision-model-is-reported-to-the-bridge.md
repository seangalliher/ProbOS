# BF-1028 slice 3 -- a vision model that keeps failing is reported to the Bridge, and a frame dropped as busy is no baseline

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Status:** v1.1a, ready for the rebuild and review round 2 (what changed: section 16). Item 1 of a batch of two; the other is slice 2 of BF-1026 (#1960), `prompts/bf-1026-s2-frames-and-notices-follow-the-call.md`. This file holds the batch's commit order (section 3).
**Issue:** #1963, the vision-health alert and follow-up 2 of slice 1. The last slice of the issue.
**Dependencies:** BF-1028 slices 1 and 2 (merged). No code of the other item.
**Base:** `G:\tmp\bld-gateb-base` = `origin/main` + AD-1379 slice 2 + BF-1145 + Gate A. Every line number is a reading of that tree. Gate B touches `cognitive_agent.py`, `own_trace.py`, `agent_work_runner.py` and `compose.py`; this item touches none of them.
**Number:** BF-1028, already in use. No new number.
**Size:** two product files (6 blocks), one new test file with 20 nodes. No setting, event type, wire field, stored format or UI file.
**Text:** ASCII. Three stems and the ledger's status words stay out of prose, tracker and commit text; identifiers inside code (`pytest.fixture`) are the declared exception.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded.

## 1. Problem

On 2026-11-29 the vision model answered `!!!!!!!!` eight times in one minute. Slice 1 discards such an answer, counts it and logs it. Nobody is told: the count is in `GET /api/perception/budget`, and the log line is one of many. The crew then have no new sight and the Captain does not know why.

Follow-up 2 of slice 1: a frame that arrives while the model is busy is first admitted by the supervisor and then dropped. It has become the novelty baseline although nobody described it, so the same scene afterwards counts as already seen until the baseline ages out.

## 2. Decisions

### 2.1 What triggers the alert

| Rank | Option | Verdict |
|---|---|---|
| **1** | Three unusable answers one after another, ambient and forced counted together | **chosen**: needs no clock and no window; the issue's incident had eight in a row; a single bad answer stays quiet |
| 2 | The counter that exists, `_unusable_descriptions` | wrong shape: it counts since start and never goes back, so three bad answers in three weeks would raise it |
| 3 | A share of the last N answers | catches a model that fails half the time, for a ring of outcomes and two numbers to choose; nothing measured asks for it |
| 4 | Three within some minutes | reads the clock, needs a census row, and adds nothing to a run without a usable answer in it |

An answer is unusable when `is_usable_description` refuses it. `_describe` returns the empty text for a failed or timed-out call, so an unreachable model server counts too. The threshold is a constant, not a setting: no one has asked to tune it.

### 2.2 How often it speaks

| Rank | Option | Verdict |
|---|---|---|
| **1** | Once for each run, and `BridgeAlertService`'s cooldown and the Captain's mute, dismiss and done marks on top | **chosen**: a run that lasts all day is one thread |
| 2 | The cooldown alone | a standing failure posts again every 300 s: the failure of K-14 in #1419, where an alert goes out on each heartbeat |
| 3 | Once for each start of the ship | a second failure a week later is silent |

A usable answer ends a run. A run that the service held back, or whose post failed, is asked about again at the next unusable answer, so a second failure that begins inside the cooldown is told once the cooldown is over. Each run has a number, and a post that ends after its run did changes nothing in a later run (section 16). The remaining bound, stated: a model that fails three times and recovers, over and over, can post once in 300 s; the Captain can mute the key `vision_health`.

### 2.3 What it says, to whom, and by which path

The path of the other Bridge alerts: a `check_*` method of `BridgeAlertService` builds it, `WardRoomRouter.deliver_bridge_alert` posts it. `perception/` has no alert of its own today (section 11). The severity is ADVISORY: a thread in the ship's channel and an info notification to the Captain. ALERT would ask him to act, and a model server can recover by itself, as it did in the incident.

The post is awaited in the frame's own handling, after the baseline is forgotten, outside the describe lock. An `Exception` from it is logged and the frame handling goes on.

| Rejected | Why |
|---|---|
| A new event type or a field in a route | a wire change is the Captain's; the alert path needs none |
| A background task for the post | more structure (a held task, a drain at stop) for a post that happens once in a run |
| A model reload | declined in `queue11`; the model server is not the ship's |
| A "works again" notice | nothing asks for it; the next description shows it |

### 2.4 The `busy` baseline

| Rank | Option | Verdict |
|---|---|---|
| **1** | While a describe is in flight, an ambient frame is not offered to the supervisor | **chosen**: the supervisor's baseline and its last admission time stay as they were, so the next frame it may admit is compared with that baseline. The baseline is the frame being described when that one is ambient; during a forced describe it can be an earlier ambient frame |
| 2 | Call `forget_baseline()` on the drop, as slice 1 does | the next frame then scores 1.0 whatever it shows, which passes the notice threshold of 0.50 and makes the scene prominent: the narrating the Captain tuned away (BF-632) |
| 3 | Save the baseline and put it back | a new method on three strategies for what option 1 gives by order |
| 4 | Leave it | the changed scene waits up to 30 s |

Two effects, both intended. The minimum interval no longer restarts at a dropped frame; it still applies, so a changed frame that arrives inside it is `throttled`. In the operator's list such a frame has one entry, `busy` with score 0.0, where it had its admission and `busy`, or `throttled`, or `low_novelty`. A forced frame keeps its two entries. `admit` awaits nothing, so the lock cannot change between the new check and the one that drops the frame.

## 3. Operation order and commits (the whole batch)

| Step | What |
|---|---|
| C0 | the two contracts. Subject: `prompts: the contracts of BF-1028 slice 3 and BF-1026 slice 2` |
| F0-A | write P-3's file only, on the unchanged product: 17 failed, 3 passed |
| C1 | **this item**: P-1 to P-3. Subject: `perception: a vision model that keeps failing raises one Bridge alert`. Body ends `Refs #1963.` |
| F0-B | write the other item's test file only, on C1: 13 failed, 9 passed |
| C2 | the other item, its section 3 |
| C3 | trackers of both items and the ledger pair. Subject: `trackers: BF-1028 slice 3 and BF-1026 slice 2` |
| gate | one broad gate on C3, then one pull request |

**Order, ranked.** This item first: it does not decide who sees a frame, so if the routing item needs more rounds this one can go alone. The reverse order works as well; no block of one item anchors on text of the other. **Two files, not one:** each is reviewed, revised and pinned by hash alone.

**May not:** arm a switch, add a setting, touch `ui/`, the supervisor, or a stored format.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0-A other than 17 failed and 3 passed; an existing test that needs a change.

## 4. Tests

New file `tests/test_bf1028_s3_a_failing_vision_model_is_reported.py`: 13 functions, 20 nodes; 17 red on the base, 3 green controls (A6's two nodes and B3, green by design). The consumer, supervisor, alert service, its clock seam, the Ward Room router and the working memory are real; the model and the Ward Room are stand-ins. By reading, not run.

| Node | Proves | Base |
|---|---|---|
| A1 (3) | marks, an empty answer and a failed call: two are quiet, the third posts one thread and one info notification, and ten more over ten hours of the service's clock post nothing | red |
| A2 | a usable answer ends the run; a later run is told again | red |
| A3 | a run that begins inside the cooldown is told after it | red |
| A4 (2) | the post fails (the store refuses, the channel lookup raises): the frame handling goes on, and a later answer tries again | red |
| A5 | the Captain's mute holds it back, and lifting the mute lets it through | red |
| A6 (2) | no alert service, or no router: the frames go on and nothing fails | green |
| A7 | forced describes count | red |
| A8 | the model recovers while the post waits: the next run is told | red |
| A9 | the frame is cancelled while the post waits: the run is told later | red |
| A10 (2) | the model recovers while the post waits, the next run is told, and then the older post is refused or cancelled: the next run is not told a second time | red |
| B1 (3) | per strategy, with no minimum interval: the scene dropped as busy is described when the model is free, scored against the scene described before it | red |
| B2 | a frame during a describe has one entry, `busy`, 0.0 | red |
| B3 | a forced frame during a describe keeps `forced` and `busy` | green |

A8, A9 and A10's two nodes wait at most 10 s for the post; on the base, and under S12, they end by that limit.

**Existing tests that pin what changes: none found.** Read: `test_bf1028_junk_vision_output_is_discarded.py` (at most two unusable answers in a test; its lists hold no `busy`), `test_ad733a_vision_consumer.py:574-619` (counts describes during one in flight), `test_bf666_force_describe_cache_expiry.py:1094` (no describe in flight then). `_build_runtime` gives a `MagicMock` runtime; `check_vision_health` of a `MagicMock` iterates as empty, so no existing test posts anything.

**The 35 tests that scan the source tree**, those that could trip:

| Test | What I read |
|---|---|
| `test_ad1375_s1a_conclusions_and_census` | its three regexes (`:28-32`) want a clock minus a stored time, `.age_seconds()`, or `next_due`/`next_review_at` against now. No new line reads a clock; the cooldown's clock lines are the service's present ones. No row. Probe: `files\audit\census_wall_age_probe.py <worktree>` |
| `test_ad1270b_architecture_fitness` | both classes are listed for lines and methods (`architecture-baseline.yaml:347-352, 835-840`), and the file stores no sizes; no task is created |
| `test_ad1195_eventlog_pair_freeze`, `test_events` | no new event name in code: the router logs `alert.alert_type` |
| `test_ad1360_s2b_direct_producer_guard` | `Episode(` stays in `_anchor_episode` |
| `test_bf925_guard_names` | the two `getattr` names are declared in `runtime.py:516, 518` |
| `test_layer_boundaries`, `test_ad1343_*`, `test_ad1346_*` | no new import, send, store or file write |
| the others | the files changed here are not named in them (Grep in section 10) |

Run all 35 once, on C2.

## 5. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

`C` = `src/probos/perception/consumer.py`, `A` = `src/probos/bridge_alerts.py`. Counts are red nodes of the new test file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| S1 | C | `_UNUSABLE_RUN_FOR_ALERT = 3` | `_UNUSABLE_RUN_FOR_ALERT = 2` | 8: A1 (3), A2, A8, A9, A10 (2) |
| S2 | C | `if self._unusable_in_a_row < _UNUSABLE_RUN_FOR_ALERT or self._unusable_run_raised:` | `if self._unusable_in_a_row < _UNUSABLE_RUN_FOR_ALERT:` | 5: A1 (3), A10 (2) |
| S3 | C | `self._unusable_in_a_row = 0  # a usable answer ends the run` | `pass` | 1: A2 |
| S4 | C | `self._unusable_run_raised = False  # and the next run is raised again` | `pass` | 5: A2, A3, A8, A10 (2) |
| S5 | C | `self._unusable_run_raised = True  # before the post: a usable answer during it starts a new run` | `pass` | 5: A1 (3), A10 (2) |
| S6 | C | `posted = await router.deliver_bridge_alert(alert)` | `posted = self._unusable_run_raised = await router.deliver_bridge_alert(alert)` | 2: A8, A10 refused |
| S7 | C | `posted = await router.deliver_bridge_alert(alert)` | `posted = bool(await router.deliver_bridge_alert(alert)) or True` | 1: A4 refused |
| S8 | C | `if not posted and run == self._unusable_run:` | `if False:` | 5: A3, A4 (2), A5, A9 |
| S9 | C | `except Exception:  # BF-1028 S3: the frame handling goes on` | `except ValueError:` | 1: A4 raises |
| S10 | C | `if not alerts or not router:` | `if not alerts:` | 1: A6 no router |
| S11 | C | `if not alerts or not router:` | `if not router:` | 1: A6 no service |
| S12 | C | `await self._note_unusable_answer()` | `pass` | 13: A1 (3), A2, A3, A4 (2), A5, A7, A8, A9, A10 (2) |
| S13 | C | `await self._note_unusable_answer()` | `await self._note_unusable_answer() if not is_forced else None` | 1: A7 |
| S14 | C | `elif self._describe_lock.locked():` | `elif False:` | 4: B1 (3), B2 |
| S15 | C | `novelty_score = 0.0  # not scored` | `novelty_score = 1.0` | 1: B2 |
| S16 | A | `if not self._should_emit("vision_health"):` | `if False:` | 2: A3, A5 |
| S17 | A | `severity=AlertSeverity.ADVISORY,  # an info notification to the Captain` | `severity=AlertSeverity.INFO,` | 3: A1 |
| S18 (control) | C | `# and the next run is raised again` | `# the next run is raised again` | 0 |
| S19 | C | `if not posted and run == self._unusable_run:` | `if not posted:` | 2: A10 |
| S20 | C | `self._unusable_run += 1` | `pass` | 2: A10 |

## 6. Generated and baseline files

None from the product change: no setting, so the config reference, the profile classification and the facade baseline stay byte for byte. With C3: the ledger pair, by its generator.

## 7. Focused commands

Interpreter of the build host, `-n 0`.

- F1-A: the new file; `test_bf1028_junk_vision_output_is_discarded.py`, `test_bf1026_ambient_vision_live.py`, `test_ad733a_vision_consumer.py`, `test_ad733b_proactive_observer.py`, `test_ad733c1_force_describe.py`, `test_ad733c6_engaged_budget_enforcement.py`, `test_ad733_frame_endpoint.py`, `test_ad741_integration.py`, `test_ad742a_vision_fast_tier.py`, `test_ad742b_face_embedding_identity.py`, `test_ad742c_per_agent_camera.py`, `test_ad742d_pluggable_supervisor.py`, `test_ad742e_vision_budget.py`, `test_ad742f_wm_persistence.py`, `test_ad744_explicit_share.py`, `test_ad746_source_binding.py`, `test_ad746_vision_aggregator.py`, `test_ad746a_force_describe_mirror.py`, `test_ad978_group_perception.py`, `test_ad986a_987_group_memory_enrichment.py`, `test_ad1360_s2b_entry_chains.py`, `test_bf1028_s2_a_call_agent_hears_what_the_captain_holds_up.py`, `test_bf1086_shared_frame_bindings.py`, `test_bf617_shared_meeting_vision.py`, `test_bf620_shared_meeting_vision_restart.py`, `test_bf624_stale_meeting_vision_refresh.py`, `test_bf666_force_describe_cache_expiry.py`, `test_bf869_fused_frame_refs.py`, `test_bf932_s1_scene_refresh_background.py`, `test_dm_camera_hook_deadline.py`, `test_wave171_acceptance.py`.
- F1-B: `test_bridge_alerts.py`, `test_bf1009_records_history_alert.py`, `test_bf069_llm_health.py`, `test_ad1270_night_orders_delivery.py`.
- The 35 of `g1-tests.txt`, once, on C2.

## 8. Premises to run first (plain scripts on the built candidate, scratch folder)

| # | Ask | Expected |
|---|---|---|
| PA1 | the two scenes of B1 through the three strategies, second scene against the first | allowed, novelty between 0.3 and 1.0 for each (I computed about 0.5, 0.5 and 0.67) |
| PA2 | `list(MagicMock().check_vision_health(3))` | `[]` |
| PA3 | a real `BridgeAlertService` with an injected clock: `check_vision_health(3)` twice, then 301 s later | one alert, none, one alert |
| PA4 | the census probe on C1 | no line without a row |
| PA5 | round 1's `alert_seams.py` and `aggregator_run_isolation.py` on C1, unchanged | each stops at its own assertion that the defect is there: the first at `total == 2` (one post), the second at `not s.c._unusable_run_raised` (still true after the older refusal) |

PA1 is the one to run before anything else.

## 9. Implementation

### P-1: `src/probos/perception/consumer.py` (five blocks, base `:48`, `:300`, `:766-767`, `:813-814`, `:1123`)

SEARCH:
```python
_FORCE_DESCRIBE_SOURCE = "force_describe"
```
REPLACE:
```python
_FORCE_DESCRIBE_SOURCE = "force_describe"

#: BF-1028 S3 (#1963): this many unusable answers one after another are raised as a Bridge alert.
_UNUSABLE_RUN_FOR_ALERT = 3
```

SEARCH:
```python
        self._unusable_descriptions: int = 0
```
REPLACE:
```python
        self._unusable_descriptions: int = 0
        # BF-1028 S3: the unusable answers since the last usable one, the number of that run, whether it was raised.
        self._unusable_in_a_row: int = 0
        self._unusable_run: int = 0
        self._unusable_run_raised: bool = False
```

SEARCH:
```python
        else:
            decision = self._supervisor.admit(frame_bytes)
```
REPLACE:
```python
        elif self._describe_lock.locked():
            # BF-1028 S3 (#1963): this frame is dropped below. The supervisor does not see it, so its baseline and its
            # last admission time stay as they were.
            novelty_score = 0.0  # not scored
        else:
            decision = self._supervisor.admit(frame_bytes)
```

SEARCH:
```python
                self._supervisor.forget_baseline()  # an unchanged scene is still undescribed
            return None
```
REPLACE:
```python
                self._supervisor.forget_baseline()  # an unchanged scene is still undescribed
            await self._note_unusable_answer()
            return None
        self._unusable_in_a_row = 0  # a usable answer ends the run
        self._unusable_run += 1
        self._unusable_run_raised = False  # and the next run is raised again
```

SEARCH:
```python
    async def _describe(self, sha: str) -> str:
```
REPLACE:
```python
    async def _note_unusable_answer(self) -> None:
        """BF-1028 S3 (#1963): count one more unusable answer, and raise the run as a Bridge alert when it is due.

        Due: the run holds ``_UNUSABLE_RUN_FOR_ALERT`` answers and was not raised. ``check_vision_health`` applies the
        cooldown and the Captain's marks (AD-580). When it gives no alert, or the post fails, the next unusable answer
        of the same run asks again. A post that fails after its run ended changes nothing in a later run.
        """
        self._unusable_in_a_row += 1
        if self._unusable_in_a_row < _UNUSABLE_RUN_FOR_ALERT or self._unusable_run_raised:
            return
        alerts = getattr(self._runtime, "bridge_alerts", None)
        router = getattr(self._runtime, "ward_room_router", None)
        if not alerts or not router:
            return
        posted = False
        run = self._unusable_run
        self._unusable_run_raised = True  # before the post: a usable answer during it starts a new run
        try:
            for alert in alerts.check_vision_health(self._unusable_in_a_row):
                posted = await router.deliver_bridge_alert(alert)
        except Exception:  # BF-1028 S3: the frame handling goes on
            logger.warning(
                "BF-1028: the vision-health alert was not posted; if this run of failures goes on, the next unusable "
                "answer asks again", exc_info=True,
            )
        finally:
            if not posted and run == self._unusable_run:  # a later run keeps its own mark
                self._unusable_run_raised = False

    async def _describe(self, sha: str) -> str:
```

### P-2: `src/probos/bridge_alerts.py` (one block, base `:1223`)

SEARCH:
```python
    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```
REPLACE:
```python
    def check_vision_health(self, unusable_in_a_row: int) -> list[BridgeAlert]:
        """BF-1028 S3 (#1963): the vision model's last ``unusable_in_a_row`` answers held no usable description.

        ``VisionConsumer._note_unusable_answer`` decides when that is worth an alert; ``_should_emit`` applies AD-580 and
        the cooldown.
        """
        if not self._should_emit("vision_health"):
            return []
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,  # an info notification to the Captain
            source="vision_consumer",
            alert_type="vision_model_unusable",
            title="Vision Model Gives No Usable Description",
            detail=(
                f"The vision model's last {unusable_in_a_row} answers held no usable description; a call that failed or "
                "timed out counts as one. Nothing was stored from them, so crew who use the camera get no new scene from "
                "these frames. Check the server that runs the model; ProbOS does not restart it. "
                "GET /api/perception/recent lists recent frames, these with the reason unusable_description."
            ),
            department=None,
            dedup_key="vision_health",
        )
        self._record(a)
        return [a]

    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```

### P-3: `tests/test_bf1028_s3_a_failing_vision_model_is_reported.py` (new file)

```python
"""BF-1028 slice 3 (#1963): a vision model that keeps failing is raised on the Bridge, and a busy drop is no baseline.

The consumer, supervisor, alert service, Ward Room router, working memory and attachment store are real. The model and
the Ward Room are stand-ins, and the alert service's clock is set by the test.
"""

from __future__ import annotations

import asyncio
import logging
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from probos.bridge_alerts import BridgeAlertService
from probos.perception.consumer import VisionConsumer, get_or_create_working_memory, reset_working_memories_for_tests
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.types import IntentMessage, LLMResponse
from tests.test_ad733a_vision_consumer import _build_runtime, _make_jpeg, _store_frame
from tests.test_bf1009_records_history_alert import _EventLog, _real_router, _WardRoom

JUNK = "!" * 31
MUG = "A mug."
SESSION = "s-bf1028-s3"
COOLDOWN = 300.0  # the alert service's default


@pytest.fixture(autouse=True)
def _fresh_module_state() -> Iterator[None]:
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()
    yield
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class _Room(_WardRoom):
    """The Ward Room behind the real router. ``gate`` keeps a post waiting; ``no_channels`` makes the lookup raise."""

    def __init__(self) -> None:
        super().__init__()
        self.gate: asyncio.Event | None = None
        self.entered = asyncio.Event()
        self.no_channels = False

    async def get_channel_by_type(self, channel_type: str) -> Any:
        if self.no_channels:
            raise RuntimeError("the channel table cannot be read")
        return await super().get_channel_by_type(channel_type)

    async def create_thread(self, **kwargs: Any) -> Any:
        if self.gate is not None:
            self.entered.set()
            await self.gate.wait()
        return await super().create_thread(**kwargs)


async def _ship(tmp_path: Path, *answers: str | Exception, strategy: str = "always") -> SimpleNamespace:
    """One observer (Ezri), one stored frame, a model that gives ``answers`` in turn, and the alert path."""
    runtime = _build_runtime(tmp_path)
    runtime.profile_store = None
    runtime.llm_client.complete = AsyncMock(side_effect=[
        answer if isinstance(answer, Exception) else LLMResponse(content=answer, model="vision-fake")
        for answer in answers
    ])
    clock, room = _Clock(), _Room()
    notified: list[dict[str, Any]] = []
    runtime.bridge_alerts = BridgeAlertService(cooldown_seconds=COOLDOWN, clock=clock)
    runtime.ward_room_router = _real_router(room, _EventLog(), notified)
    consumer = VisionConsumer(
        runtime, min_interval_seconds=0.0, baseline_max_age_seconds=0.0, supervisor_strategy_name=strategy,
    )
    consumer.register_observer("ezri")
    sha = await _store_frame(runtime, _make_jpeg())
    return SimpleNamespace(runtime=runtime, consumer=consumer, clock=clock, room=room, notified=notified, sha=sha)


async def _send(ship: SimpleNamespace, sha: str, **params: Any) -> None:
    message = {"attachment_ref": sha, "session_id": SESSION, **params}
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=message))


async def _frames(ship: SimpleNamespace, count: int) -> None:
    for _ in range(count):
        await _send(ship, ship.sha)


def _posts(ship: SimpleNamespace) -> int:
    return len(ship.room.threads)


def _rows() -> list[str]:
    return [row.description for row in get_or_create_working_memory("ezri").entries()]


@pytest.mark.parametrize(
    "answer", [JUNK, "", RuntimeError("the model server is down")], ids=["marks", "empty", "failed_call"],
)
async def test_three_unusable_answers_in_a_row_are_raised_once(tmp_path: Path, answer: str | Exception) -> None:
    """A1."""
    ship = await _ship(tmp_path, *[answer] * 13)
    await _frames(ship, 2)
    assert _posts(ship) == 0

    await _frames(ship, 1)

    [post] = ship.room.threads
    assert post["title"] == "[ADVISORY] Vision Model Gives No Usable Description"
    assert post["channel_id"] == "ship-channel"
    assert "last 3 answers" in post["body"]
    assert [note["notification_type"] for note in ship.notified] == ["info"]
    for _ in range(10):
        ship.clock.now += 3600.0
        await _frames(ship, 1)
    assert _posts(ship) == 1
    assert _rows() == []


async def test_a_usable_answer_ends_the_run(tmp_path: Path) -> None:
    """A2."""
    ship = await _ship(tmp_path, JUNK, JUNK, MUG, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK)
    await _frames(ship, 5)
    assert _posts(ship) == 0
    await _frames(ship, 1)
    assert _posts(ship) == 1

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 4)

    assert _posts(ship) == 2


async def test_a_run_inside_the_cooldown_is_raised_after_it(tmp_path: Path) -> None:
    """A3."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK, JUNK)
    await _frames(ship, 3)
    assert _posts(ship) == 1
    await _frames(ship, 4)
    assert _posts(ship) == 1

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 1)

    assert _posts(ship) == 2


@pytest.mark.parametrize("trouble", ["refused", "raises"])
async def test_a_post_that_fails_is_tried_again_and_the_frames_go_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, trouble: str,
) -> None:
    """A4: the router reports a refused post as False, and passes on what a channel lookup raises."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, JUNK, MUG)
    ship.room.locked = trouble == "refused"
    ship.room.no_channels = trouble == "raises"
    with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
        await _frames(ship, 3)
    assert _posts(ship) == 0
    assert [record for record in caplog.records if "dropped frame" in record.getMessage()] == []

    ship.room.locked = ship.room.no_channels = False
    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 2)

    assert _posts(ship) == 1
    assert _rows() == [MUG]


async def test_the_captains_mute_holds_it_back(tmp_path: Path) -> None:
    """A5."""
    ship = await _ship(tmp_path, *[JUNK] * 6)
    ship.runtime.bridge_alerts.mute_alert("vision_health")
    await _frames(ship, 5)
    assert _posts(ship) == 0

    ship.runtime.bridge_alerts.unmute_alert("vision_health")
    await _frames(ship, 1)

    assert _posts(ship) == 1


@pytest.mark.parametrize("missing", ["bridge_alerts", "ward_room_router"])
async def test_without_an_alert_path_the_frames_go_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, missing: str,
) -> None:
    """A6: the control."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, JUNK, MUG)
    setattr(ship.runtime, missing, None)
    with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
        await _frames(ship, 5)
    assert [record for record in caplog.records if record.exc_info] == []
    assert _rows() == [MUG]


async def test_forced_describes_count(tmp_path: Path) -> None:
    """A7."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK)
    for _ in range(3):
        ship.consumer.record_uploaded_frame(ship.sha, SESSION, time.time())
        assert await ship.consumer.force_describe_current_frame(SESSION, timeout_s=30.0) is None
    assert _posts(ship) == 1


async def _third_answer_waits_in_the_post(ship: SimpleNamespace) -> asyncio.Task[None]:
    await _frames(ship, 2)
    ship.room.gate = asyncio.Event()
    third = asyncio.create_task(_frames(ship, 1))
    await asyncio.wait_for(ship.room.entered.wait(), 10.0)
    return third


async def test_a_recovery_during_the_post_starts_a_new_run(tmp_path: Path) -> None:
    """A8."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK)
    third = await _third_answer_waits_in_the_post(ship)
    await _frames(ship, 1)
    ship.room.gate.set()
    await third
    ship.room.gate = None
    assert _posts(ship) == 1

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 3)

    assert _posts(ship) == 2


async def test_a_run_whose_post_is_cancelled_is_raised_later(tmp_path: Path) -> None:
    """A9: a forced describe is cancelled at its caller's deadline, whatever step it is in."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, JUNK)
    third = await _third_answer_waits_in_the_post(ship)
    third.cancel()
    with pytest.raises(asyncio.CancelledError):
        await third
    ship.room.gate = None
    assert _posts(ship) == 0

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 1)

    assert _posts(ship) == 1


@pytest.mark.parametrize("ending", ["refused", "cancelled"])
async def test_an_older_post_that_fails_leaves_the_next_run_told(tmp_path: Path, ending: str) -> None:
    """A10: the model recovers while the post waits, the next run is told, and only then does the older post fail."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK, JUNK)
    older = await _third_answer_waits_in_the_post(ship)
    gate, ship.room.gate = ship.room.gate, None
    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 4)
    assert _posts(ship) == 1

    if ending == "refused":
        ship.room.locked = True
        gate.set()
        await older
        ship.room.locked = False
    else:
        older.cancel()
        with pytest.raises(asyncio.CancelledError):
            await older
    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 1)

    assert _posts(ship) == 1


def _other_scene() -> bytes:
    """Left half black, right half white: unlike the plain red frame in brightness, layout and colour."""
    image = Image.new("RGB", (16, 16), (0, 0, 0))
    image.paste((255, 255, 255), (8, 0, 16, 16))
    out = BytesIO()
    image.save(out, "JPEG", quality=90)
    return out.getvalue()


async def _busy_ship(tmp_path: Path, strategy: str) -> SimpleNamespace:
    """The model is at work on the first scene until ``free`` is set; ``other`` is a second scene."""
    ship = await _ship(tmp_path, strategy=strategy)
    started, ship.free, ship.asked = asyncio.Event(), asyncio.Event(), []

    async def _answer(request: Any) -> LLMResponse:
        ship.asked.append(request)
        started.set()
        await ship.free.wait()
        return LLMResponse(content=MUG, model="vision-fake")

    ship.runtime.llm_client.complete = _answer
    ship.other = await _store_frame(ship.runtime, _other_scene())
    ship.first = asyncio.create_task(_send(ship, ship.sha))
    await asyncio.wait_for(started.wait(), 10.0)
    return ship


def _decisions(ship: SimpleNamespace) -> list[tuple[str, float]]:
    """The operator's list, newest first."""
    return [(entry["reason"], entry["novelty_score"]) for entry in ship.consumer.recent_decisions()]


@pytest.mark.parametrize("strategy", ["ahash", "motion", "scene_change"])
async def test_a_scene_dropped_as_busy_is_described_when_the_model_is_free(tmp_path: Path, strategy: str) -> None:
    """B1: compared with the described scene, so the score is not the 1.0 of no baseline. No minimum interval here."""
    ship = await _busy_ship(tmp_path, strategy)
    await _send(ship, ship.other)
    assert _decisions(ship)[0][0] == "busy"
    ship.free.set()
    await ship.first

    await _send(ship, ship.other)

    reason, score = _decisions(ship)[0]
    assert reason == "novel"
    assert 0.3 < score < 1.0
    assert len(ship.asked) == 2


async def test_a_frame_during_a_describe_has_one_entry(tmp_path: Path) -> None:
    """B2."""
    ship = await _busy_ship(tmp_path, "ahash")
    await _send(ship, ship.other)
    assert _decisions(ship) == [("busy", 0.0), ("first_frame", 1.0)]
    ship.free.set()
    await ship.first


async def test_a_forced_frame_during_a_describe_keeps_its_two_entries(tmp_path: Path) -> None:
    """B3: the control."""
    ship = await _busy_ship(tmp_path, "ahash")
    await _send(ship, ship.other, force=True)
    assert _decisions(ship) == [("busy", 1.0), ("forced", 1.0), ("first_frame", 1.0)]
    ship.free.set()
    await ship.first
```

### P-K1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1963 (YYYY-MM-DD), BF-1028 slice 3 -- a vision model that keeps failing is reported to the Bridge.**
- **Why.** When the local vision model answered with junk, the ship discarded it and told nobody, so the crew had no new sight and the Captain did not know why.
- **Change.** Three unusable answers in a row post one advisory in the ship's channel, with an info notification to the Captain. It is raised at most once for each run of failures; the alert cooldown and the Captain's mute apply (key `vision_health`).
- **Also.** An ambient frame that arrives while the model is at work is dropped, and the supervisor's baseline and last admission time stay as they were. The next frame it may admit is compared with that baseline; the minimum interval applies as before.
- **Not built.** A reload of the model.
- **Contract.** `prompts/bf-1028-s3-a-failing-vision-model-is-reported-to-the-bridge.md`. Tests: `tests/test_bf1028_s3_a_failing_vision_model_is_reported.py`.

```

### P-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C3)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1963 -- BF-1028 slice 3: a run of failures is one alert (YYYY-MM-DD, #1963)
- **The rule.** Three unusable vision answers in a row make a run, and a usable answer ends it. A run is told at most once; if the alert service holds it back or the post fails, the next unusable answer of that run asks again. A post that fails after its run ended changes nothing in a later run.
- **An advisory, not an alert.** The model server can recover by itself, and the ship does not restart it.
- **An ambient frame that arrives during a describe is not shown to the supervisor.** Its baseline and minimum interval stay as they were. Forgetting the baseline instead would score the next admitted frame 1.0, above the notice threshold, whatever it shows.
- **Rejected.** The count since start as a trigger, the cooldown as the only limit, a new event type.

```

## 10. Verified Against Codebase (2026-12-27, `G:\tmp\bld-gateb-base`)

| Claim | Evidence |
|---|---|
| The consumer counts and logs an unusable answer, and forgets the baseline for an ambient one | `perception/consumer.py:801-814` |
| A failed call gives the empty text | `consumer.py:1204-1209` |
| `busy` is decided after `admit` | `consumer.py:766-779, 786-793` |
| `admit` sets the baseline and the time together, and awaits nothing | `perception/supervisor.py:76-126, 191-218, 271-299, 401-402` |
| `forget_baseline` leads to a score of 1.0 | `supervisor.py:111-115, 207-210, 287-290` |
| The notice threshold is 0.50 | `perception/observer.py:41, 132` |
| The baseline ages out at 30 s by default | `consumer.py:259` |
| The alert service: suppression, detection stamp, cooldown | `bridge_alerts.py:214-233, 243-272`; 300 s at `config_models/emergence.py:111` |
| The router posts, tells the Captain for ADVISORY, returns a bool, and passes on what a channel lookup raises | `ward_room_router.py:1282-1387` |
| The runtime names | `runtime.py:516, 518, 3530, 3898` |
| No alert service without a Ward Room | `startup/communication.py:629-634` |
| K-14: the alert goes out on each heartbeat | `gh issue view 1419 --comments`, the K-14 line |
| `asyncio_mode = "auto"` | `pyproject.toml:194` |

**Read only, not run:** each test outcome and mutant count; PA1's three scores.

## 11. Absence Verified (2026-12-27)

| Claim | Run | Found | Holds |
|---|---|---|---|
| `perception/` raises no Bridge alert | Grep `BridgeAlert\(\|bridge_alerts\|deliver_bridge_alert\|BRIDGE_ALERT` in `src/probos/**/*.py` | no path under `perception/` | yes |
| No test pins a `busy` entry | Grep `busy\|_describe_lock\|recent_decisions` in the vision test files | `busy` only in the thread-store doubles of `test_bf1028_s2_*`; `recent_decisions` in four files, without `busy` | yes, for the files named |
| The 35 scanning tests name neither changed file | Grep `perception/consumer\|perception\.consumer\|bridge_alerts\.py\|deliver_bridge_alert` in them | `test_ad1360_s2b_direct_producer_guard.py:41` (the episode site), `test_ad1195_eventlog_pair_freeze.py:140` (a comment), `test_ad742a_vision_fast_tier.py:231, 252` (imports) | yes, apart from these; none reads a changed line |
| No name `vision_health` or `vision_model_unusable` in the product | Grep both in `src/probos/**/*.py` and `tests/**/*.py` | only `test_ad732_vision_tier.py:400`, inside a test's name (`vision_healthy`) | yes |

## 12. Prior Art and Blind Spots

- **Internal:** BF-1009 ("raised means posted": adopted), BF-1017 (a standing advisory: heavier, not needed for one key), AD-576 (alerts on a change of state), BF-632 and AD-1060 (the quiet scene), BF-304 (single flight), #1419 K-14.
- **External:** none searched. This is wiring between two parts of the ship with no outside analogue; `docs/research/reference-projects.md` was not examined.
- **Blind spots looked at:** a recovery while the post waits (A8); a cancelled post (A9); an older post that fails after the next run was told (A10); a second failure inside the cooldown (A3); a failed post that spends the cooldown (A4: the next try is 300 s later).
- **Considered, later:** a "works again" notice; a rate of failures; a mark in the preview panel (#2034).

## 13. Acceptance criteria

- [ ] 20 nodes pass; 17 were red before the change; each mutant of section 5 has the stated count.
- [ ] The issue's text "repeated failures raise a visible vision-health alert": A1.
- [ ] No setting, event type, route field or UI file changes.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 5 `P-` headings (P-1 to P-3, P-K1, P-K2): 8 SEARCH/REPLACE blocks (consumer 5, bridge_alerts 1, PROGRESS 1, DECISIONS 1) and 1 new file. Paths in C1: 3. Placeholders: the date, twice. Mutants 19 (S1 to S17: 8, 5, 1, 5, 5, 2, 1, 5, 1, 1, 1, 13, 1, 4, 1, 2, 3; S19 and S20: 2, 2), controls 1 (S18).

## 14. PR paragraph, tracking, what this does not change

> **#1963, BF-1028 slice 3.** When the vision model fails three times in a row (junk, an empty answer or a failed call), the ship posts one advisory in its channel and tells the Captain. It is raised at most once for each run of failures, under the alert cooldown and the Captain's mute. An ambient frame that arrives while the model is at work no longer becomes the novelty baseline and no longer restarts the minimum interval; the next frame the supervisor may admit is compared with the baseline that was there. Refs #1963.

**Tracking.** P-K1, P-K2 and the ledger pair. After the merge: record the slice on #1963. With B1 and B2 on #1754 and the preview item on #2034 (`queue11`), nothing of #1963 is left to build; the Captain's look at a failing model is optional, because it needs a broken model server.

**Not changed:** what counts as usable, the count since start, the DM path, the supervisor's code, who receives a frame (the other item).

## 15. Review brief (GPT Diff Reviewer)

Verify these properties of C1. (1) A run of unusable answers leads to at most one post, whatever its length, and a usable answer ends the run. (2) After a post that failed, was cancelled, or was held back by the alert service, a later unusable answer of the same run asks again. (3) A usable answer that arrives while a post waits leaves the next run free to be told, and however that older post ends, the next run is told at most once. (4) An `Exception` in the alert path does not change what the frame handling does; a cancellation passes on. (5) An ambient frame that arrives while a describe is in flight leaves the supervisor's baseline and interval as they were, and a forced frame is listed as before. (6) The alert text says only what the code does. (7) No new clock read. Section 2.2 states the one remaining bound (one post in 300 s for a model that fails and recovers over and over), and section 16 the cases of a late post; report them only if the code exceeds them.

## 16. Revision 1 (v1.1, 2026-12-27, after review round 1)

Round 1 gave this item two findings, F2 (P2) and F3 (P3). Both are repaired. The premise PA1 was measured there: 0.50, 0.49 and 0.67.

### F2: who owns a pending post

| State | Written by |
|---|---|
| `_unusable_in_a_row` | +1 at each unusable answer; 0 at a usable one |
| `_unusable_run` (new) | +1 at a usable answer: the number of the run that begins there |
| `_unusable_run_raised` | True when an attempt starts; False at a usable answer; False when an attempt of the **same** run ends without a post |

An attempt keeps the run's number from before its first await. How an attempt of an older run can end:

| The older attempt | Effect on the run that is current |
|---|---|
| is refused, raises or is cancelled | none: the numbers differ (A10; v1 cleared the mark here) |
| succeeds | none: success writes nothing (A8) |

**Mechanism, ranked.** (1) The run's number, compared in the `finally`: chosen, one integer and one comparison. (2) An object in place of the flag, one for each attempt: one field fewer, but the flag's type changes and the mutants S4 to S6 with it. (3) Cancel the older post at a usable answer: a held task, and it can cancel a post that is already stored. (4) Await the post under the describe lock: a slow Ward Room would stop all sight.

**What stays.** An older post that succeeds late gives that run its one thread, which can arrive within 300 s of the next run's thread: the service measures the cooldown when it gives the alert, not when the thread is stored. An older post that fails after the recovery is not tried again, because its run is over. A post that never returns keeps its own run silent, not the next one. Two attempts of one run cannot overlap, because the mark is set before the first await. With source fusion on, the aggregator reaches the same method through `_handle`; there is no second path (PA5).

### F3: what the text may say

Checked, each added text about the baseline, the next frame or the alert:

| Text | Outcome |
|---|---|
| P-1, comment at the busy branch | changed: names the supervisor's baseline and last admission time |
| P-1, comment at the state, docstring and WARNING of `_note_unusable_answer` | changed for F2: "of the same run", "if this run of failures goes on" |
| P-1, the other four comments | kept: they say what the next line does |
| P-2, docstring and alert text | kept: they promise nothing about a next frame |
| P-3, module docstring and B2, B3 | kept; B1's docstring now says that the ship has no minimum interval |
| P-K1 ("is described next"), P-K2 ("a scene that did not change") | changed |
| 2.4 row 1 and its paragraph, the B1 row of section 4, the PR paragraph | changed |
| 2.4 rows 2 to 4, section 15 (5) | kept |

### Blocks and counts

P-1: four of its five blocks (state, busy branch, usable answer, `_note_unusable_answer`); the constant is unchanged. P-2 unchanged. P-3: A10 added, B1's docstring. P-K1 and P-K2. No SEARCH text changed.

Nodes 18 to 20, functions 12 to 13, red on the base 15 to 17, controls 3 as before. Mutants 17 to 19: S19 and S20 are new; S8 has a new Old text and the same count; S1, S2, S4, S5 and S12 each gain A10's two nodes, S6 gains A10 refused. S3, S7, S9 to S11 and S13 to S17 were read against A10 and keep their counts. F0-B follows the other contract: 13 and 9.

The counts are readings, not runs. The least certain is S6: under it A10 refused is red because the refusal writes False into the newer run, and A10 cancelled stays green because the assignment is never reached.

v1.1a: the F0-B figures follow the other contract's v1.2 (13 failed, 9 passed).
