# BF-1033 (#1981): the stasis record's Duration, Shutdown and Resume come from one interval

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07 -- read-only consult (bf1033), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08: (1) the tracker blocks P-1 and D-1 anchor on the top of their files, because entries were added above the AD-628i S2 entry the consult anchored on; (2) the test helper `_phase_four` also turns `config.archive` off, as the Phase 4 test of `tests/test_bf1018_vessel_clock.py` does, because Phase 4 otherwise opens the Ship's Archive and each of the ten tests that call it left that connection open (a ResourceWarning for each; checked by running the file); (3) after review round 1 of the build: the Duration line of the record names a measured interval that lies inside one whole second `0s (0 s)` instead of "not measured" (O-3, T9); the session record's shutdown time is converted to a float once, where the record is accepted, so an integer no float can hold leaves a first boot as it did before this change, instead of ending Phase 4 (C-2, C-2a, C-4, the T6 cases `record-time-a-numeric-string` and `record-time-too-large-for-a-float`); and the initial `stasis_duration = 0.0` that Phase 4 now always overwrites is deleted (C-2a); no other block changed.
**Status:** Ready to build from main `8ee7bf45` (tree `8ab6d3d8`); the 24 code and test blocks also apply unchanged on the later main. Re-verify the anchors in "Check again at build time".
**Number:** BF-1033 (#1981), already allocated. This item allocates none.
**Dependencies:** BF-1018 (#1927, merged 2026-12-07): the vessel clock this record reads.
**Estimated tests:** 9 new test functions (16 cases) in `tests/test_bf1033_stasis_record_one_instant.py`; 2 new assertions in `tests/test_issue1419_failed_start_rollback.py`; 1 runtime field added to a test namespace in `tests/test_bf923_episodic_recall_callers.py`.

---

## 1. Problem

The warm-boot orientation's "STASIS RECORD (AUTHORITATIVE ...)" (`cognitive/orientation.py:421-430`) shows a Duration that is shorter than the span between its own Shutdown and Resume stamps. The crew (seven agents) saw it after the 2026-11-29 restarts: Duration 47 s, Shutdown 01:04:38, Resume 01:05:40.

At the base the three values come from three different places:
- **Duration** is the vessel clock's boot stasis (`startup/cognitive_services.py:647-651`; the early `time.time() - shutdown_time_utc` at `:634` is overwritten at `:651` whenever the clock records an interval). The interval runs from the later of the clock's last-alive mark and the session record's shutdown time (`substrate/vessel_clock.py:190-201`) to the wall time read in Phase 4 (`:180`).
- **Shutdown** is the session record's `shutdown_time_utc` (`startup/finalize.py:4424-4427`).
- **Resume** is a `datetime.now()` taken in finalize, at the end of boot (`startup/finalize.py:4428`).

So Duration is short by:
- the boot time from Phase 4 to finalize (11 to 36 s in the issue's live series), and
- after a clean stop, the length of the stop itself: `shutdown()` writes the session record first (`startup/shutdown.py:1051-1083`) and the clock's final mark last (`:2055-2058`), so the clock's interval starts after the Shutdown shown.

After a hard kill, Duration runs from the last heartbeat while Shutdown shows the clean stop before the crashed session: the record disagrees with itself by the crashed session's uptime.

The All Hands "Stasis Recovery" post (`startup/finalize.py:6712-6725`) has the same split: its duration is the clock's, its "Previous session ended" is the session record's.

## 2. Solution

The record shows one interval. Phase 4 already holds it (`boot_stasis`); it now hands it on:
`init_cognitive_services` -> `CognitiveServicesResult.stasis_interval` -> `runtime._stasis_interval` -> finalize.

- **Shutdown** is the interval's start, **Resume** its end, each cut to the whole second. **Duration** is Resume minus Shutdown in those whole seconds, so the rendered record agrees with itself exactly. The Duration line also shows the seconds: `Duration: 1m 2s (62 s)`.
- **"Resume"** means the end of the stasis in the vessel clock's ledger: the instant Phase 4 starts the clock, early in boot. The record says so. The `started` EventLog row comes later, by the rest of the boot.
- **Finalize reads no clock** for the record or for the All Hands post.
- **Clock failure.** When the clock cannot start, Phase 4 builds the interval from the session record's shutdown time to one `time.time()` it reads there.
- **No measurable stasis.** When no stasis can be measured (a shutdown time that is not finite, or not before the resume instant), there is no interval: `_stasis_duration` is 0.0, the record says "not measured" and shows no stamps, and the post says "not measured" and "unknown".
- **A stasis inside one whole second.** An interval whose two ends fall in the same whole second was measured: the record shows both stamps and `Duration: 0s (0 s)`, and the post says `Stasis duration: 0s.` The record says "not measured" only when it carries neither a Duration nor a Resume stamp.

Heavier designs rejected:
- **Resume at boot complete.** It needs the ledger's stasis end moved or a second instant kept, and the ledger already ages memory from the Phase 4 instant.
- **A new resume-instant service on the runtime.** The interval object already carries both ends.
- **Rewriting the session record format.** That is BF-1041's scope.

## 3. Decisions

- **D1. Resume is the clock's stasis end (Phase 4).** The record, the ledger and `_stasis_duration` share it.
- **D2. Shutdown is the interval's start:** the later of the clock's last-alive mark and the session record's shutdown time. The session record's time alone is rejected: with Duration measured from it, a crashed session's uptime returns to the record, against BF-1018.
- **D3. Whole seconds.** `stasis_record_fields` cuts both ends to the second and takes their difference. `_stasis_duration` stays the exact `interval.seconds` for its other readers (they differ by under 1 s).
- **D4. A record without a numeric `shutdown_time_utc`, or with an integer no float can hold, keeps the boot a first boot.** This was true before through a TypeError, KeyError or OverflowError in the subtraction, and is now an explicit check; the time is converted to a float once, there.
- **D5. Clock-failure fallback** from the session record's shutdown time to one Phase 4 instant, when that time is finite and earlier.
- **D6. No interval means no stamps.** The record and the post say "not measured". Phase 4 logs a warning when the boot is a stasis recovery with no interval.
- **D7. The BF-1018 boot line is byte-identical** and is logged only when the clock recorded the interval. The restart series of #1927 reads it.

## 4. Consumers (each reads the interval after this change)

| Consumer | file:line at base | Shows | After |
|---|---|---|---|
| Warm-boot STASIS RECORD | `finalize.py:4421-4449`, `orientation.py:421-430` | Duration, Shutdown, Resume | `stasis_record_fields(runtime._stasis_interval)` |
| All Hands "Stasis Recovery" post | `finalize.py:6712-6725` | duration, previous session end | `stasis_recovery_announcement(runtime._stasis_interval)` |
| AD-502 detection log | `cognitive_services.py:636` | early duration | says the stasis is measured once the clock starts |
| BF-1018 boot line | `cognitive_services.py:652` | clock's duration | unchanged text; argument `boot_stasis.seconds` |
| `_stasis_duration` | `runtime.py:3116` | seconds | `interval.seconds` or 0.0 |
| Violin lesson | `finalize.py:482` | `stasis_s_at_boot > 0` | the same value |
| HXI scalars | `runtime.py:2435` (`_build_hxi_system_scalars`) | `temporal.stasis_duration` | the same value; no UI reader (Absence A5) |
| Proactive context | `proactive.py:1918-1919` | `context["stasis_duration"]` | the same value; no reader by name in `src/` (Absence A1) |
| Vessel clock ledger | `vessel_clock.py:166-226` | the interval | unchanged; it is the source |
| EventLog `stopping` / `started` | `shutdown.py:1109`, `finalize.py:6699` | their own instants | unchanged; not stasis measures |

## 5. Tests

| # | Test | Crosses |
|---|---|---|
| T1 | `test_the_record_fields_come_from_one_interval_and_agree_to_the_second` | `stasis_record_fields` |
| T2 | `test_with_no_interval_the_record_says_not_measured_and_shows_no_stamps` | fields -> `build_orientation` -> render |
| T3 | `test_a_slow_boot_after_phase_four_does_not_move_the_record_and_it_agrees_with_itself` | Phase 4 (real clock, ledger under tmp_path) -> runtime fields -> `_orient_crew_after_stasis` -> rendered text |
| T4 | `test_the_record_starts_at_the_clocks_last_mark_when_a_clean_stop_wrote_it_after_the_session_record` | the same chain; heartbeat source |
| T5 | `test_a_clock_that_cannot_start_leaves_a_record_from_the_session_record_to_one_instant` | the same chain; fallback |
| T6 | `test_no_measurable_stasis_leaves_no_interval_and_a_zero_duration` (8 cases) | Phase 4 |
| T7 | `test_a_first_boot_reports_no_stasis_even_when_the_clock_recorded_one` | Phase 4 |
| T8 | `test_the_all_hands_post_shows_the_same_interval_as_the_record` | `stasis_recovery_announcement` |
| T9 | `test_an_interval_inside_one_whole_second_is_a_measured_zero_in_the_record_and_the_post` | `stasis_record_fields` -> `build_orientation` -> render; `stasis_recovery_announcement` |
| E1 | `test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start` (edited) | real `ProbOSRuntime.start()`: the runtime holds the interval |
| E2 | `test_the_warm_boot_orientation_tells_each_agent_its_own_episode_count` (namespace gains `_stasis_interval=None`) | unchanged assertions |

**Determinism.** Every wall time is the constant epoch `B0`. The vessel clock takes `wall_fn`; Phase 4's own `time` module attribute is patched to the same wall. Finalize reads no clock, so a Resume taken from any real clock in finalize would not equal `B0 + 62`.

**Focused check.**
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1033_stasis_record_one_instant.py tests/test_orientation.py tests/test_bf923_episodic_recall_callers.py tests/test_bf1018_vessel_clock.py tests/test_issue1419_failed_start_rollback.py tests/test_bf235_stale_identity_cache.py tests/test_temporal_context.py tests/test_new_crew_auto_welcome.py tests/test_bf984_rebuild_binding.py tests/test_bf941_fresh_start_window.py tests/test_bf938_ad607_binding.py tests/test_bf907_trust_identity.py tests/test_bf141_session_record.py tests/test_bf103_episode_id_mismatch.py tests/test_ad838c_dynamic_install.py tests/test_ad641d_deliberation.py tests/test_ad600_transactive_memory.py tests/test_ad1378_s2_wiring.py tests/test_ad1360_s1_cycle_trace.py tests/test_ad1340_s1_erasure.py tests/test_ad1270a_startup_receipts.py tests/test_ad1133_live_crew_session_refresh.py -q -n 0
```
The set is every file under `tests/` that names `_orient_crew_after_stasis`, `render_warm_boot_orientation`, `stasis_duration`, `stasis_interval`, `init_cognitive_services`, `CognitiveServicesResult`, `stasis_record_fields` or `_previous_session` (ripgrep: 21 files plus 2 helper modules under `tests/fixtures/`, which their importers cover), plus the new file. Its limit: callers of `finalize_startup` that name none of these symbols are left to the broad gate (the post's call site, M18).

## 6. Implementation

### Section 1: `src/probos/startup/cognitive_services.py`

**C-1** (imports: math and StasisInterval)

SEARCH:
```python
import asyncio
import json
import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from probos.startup.results import CognitiveServicesResult
from probos.substrate.identity import generate_pool_ids
from probos.substrate.vessel_clock import VesselClock
```
REPLACE:
```python
import asyncio
import json
import logging
import math
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from probos.startup.results import CognitiveServicesResult
from probos.substrate.identity import generate_pool_ids
from probos.substrate.vessel_clock import StasisInterval, VesselClock
```

**C-2** (detection takes no duration; a non-numeric shutdown time stays a first boot)

SEARCH:
```python
            stasis_duration = time.time() - previous_session["shutdown_time_utc"]
            lifecycle_state = "stasis_recovery"
```
REPLACE:
```python
            # BF-1033: a record whose shutdown time is missing, not a number, or an integer too large for a
            # float leaves this boot a first boot (KeyError, TypeError or OverflowError, logged below). The
            # stasis is measured once, after the clock starts.
            if not isinstance(previous_session["shutdown_time_utc"], (int, float)):
                raise TypeError("the session record's shutdown_time_utc is not a number")
            _shutdown_wall = float(previous_session["shutdown_time_utc"])
            lifecycle_state = "stasis_recovery"
```

**C-2a** (the record's shutdown time is declared with the lifecycle state; the initial duration is deleted)

SEARCH:
```python
    lifecycle_state = "first_boot"
    stasis_duration = 0.0
    previous_session = None
```
REPLACE:
```python
    lifecycle_state = "first_boot"
    previous_session = None
    _shutdown_wall: float | None = None  # BF-1033: the session record's shutdown time, set where the record is accepted
```

**C-3** (the AD-502 detection line no longer logs a duration)

SEARCH:
```python
 stasis duration: %s", format_duration(stasis_duration))
```
REPLACE:
```python
 the session record was read; the stasis is measured once the vessel clock starts")
```

**C-4** (one interval for the ledger, the record and the duration)

SEARCH:
```python
    # BF-1018: record this boot's stasis once. It starts at the later of the clock's last heartbeat
    # and the session record's shutdown time, so a crash that left a stale record no longer
    # inflates it; several stases in a row add one ledger row each.
    _recorded_shutdown = previous_session.get("shutdown_time_utc") if isinstance(previous_session, dict) else None
    try:
        boot_stasis = await vessel_clock.start(
            previous_shutdown_wall=float(_recorded_shutdown) if isinstance(_recorded_shutdown, (int, float)) else None,
        )
        if lifecycle_state == "stasis_recovery" and boot_stasis is not None:
            stasis_duration = boot_stasis.seconds
            logger.info("BF-1018: vessel-active clock recorded a stasis of %s", format_duration(stasis_duration))
    except Exception:
        logger.warning(
            "BF-1018: vessel clock failed to start; this boot's stasis is not excluded from memory ages, "
            "which may be partly wall-clock, and may never be recorded",
            exc_info=True,
        )
```
REPLACE:
```python
    # BF-1018: record this boot's stasis once. It starts at the later of the clock's last heartbeat
    # and the session record's shutdown time, so a crash that left a stale record no longer
    # inflates it; several stases in a row add one ledger row each.
    # BF-1033: the same interval is the stasis record the crew read. Shutdown is its start, Resume its
    # end (the instant the clock starts here, early in boot) and Duration its length; finalize renders
    # it from runtime._stasis_interval and reads no clock of its own.
    stasis_interval: StasisInterval | None = None
    try:
        boot_stasis = await vessel_clock.start(previous_shutdown_wall=_shutdown_wall)
        if lifecycle_state == "stasis_recovery" and boot_stasis is not None:
            stasis_interval = boot_stasis
            logger.info("BF-1018: vessel-active clock recorded a stasis of %s", format_duration(boot_stasis.seconds))
    except Exception:
        logger.warning(
            "BF-1018: vessel clock failed to start; this boot's stasis is not excluded from memory ages, "
            "which may be partly wall-clock, and may never be recorded",
            exc_info=True,
        )
        # BF-1033: without the clock, the record runs from the session record's shutdown time to one
        # instant read here. A numeric shutdown time is what made this boot a stasis recovery above.
        _resume_wall = time.time()
        if _shutdown_wall is not None and math.isfinite(_shutdown_wall) and _shutdown_wall < _resume_wall:
            stasis_interval = StasisInterval(_shutdown_wall, _resume_wall, "session_record")
            logger.info(
                "BF-1033: stasis of %s measured from the session record, without the vessel clock",
                format_duration(stasis_interval.seconds),
            )
    stasis_duration = stasis_interval.seconds if stasis_interval is not None else 0.0
    if lifecycle_state == "stasis_recovery" and stasis_interval is None:
        logger.warning(
            "BF-1033: stasis recovery with no measured stasis: the last mark before this boot is not "
            "a finite time earlier than the boot; the stasis record shows no Duration, Shutdown or Resume"
        )
```

**C-5** (the result carries the interval)

SEARCH:
```python
        stasis_duration=stasis_duration,
        previous_session=previous_session,
```
REPLACE:
```python
        stasis_duration=stasis_duration,
        previous_session=previous_session,
        stasis_interval=stasis_interval,  # BF-1033: the one interval the stasis record shows
```

### Section 2: `src/probos/startup/results.py`

**S-1** (type import)

SEARCH:
```python
    from probos.substrate.scaler import PoolScaler
```
REPLACE:
```python
    from probos.substrate.scaler import PoolScaler
    from probos.substrate.vessel_clock import StasisInterval  # BF-1033
```

**S-2** (the result field)

SEARCH:
```python
    stasis_duration: float
    previous_session: dict[str, Any] | None
    semantic_layer: "SemanticKnowledgeLayer | None"
    activation_tracker: Any = None  # AD-567d
```
REPLACE:
```python
    stasis_duration: float
    previous_session: dict[str, Any] | None
    semantic_layer: "SemanticKnowledgeLayer | None"
    activation_tracker: Any = None  # AD-567d
    stasis_interval: "StasisInterval | None" = None  # BF-1033: the one interval the stasis record shows
```

### Section 3: `src/probos/runtime.py`

**R-1** (type import)

SEARCH:
```python
    from probos.records_history_watch import RecordsHistoryWatch  # BF-1009
```
REPLACE:
```python
    from probos.records_history_watch import RecordsHistoryWatch  # BF-1009
    from probos.substrate.vessel_clock import StasisInterval  # BF-1033
```

**R-2** (declared attribute)

SEARCH:
```python
    _stasis_duration: float
    _previous_session: dict | None
```
REPLACE:
```python
    _stasis_duration: float
    _previous_session: dict | None
    _stasis_interval: StasisInterval | None
```

**R-3** (initial value)

SEARCH:
```python
        self._stasis_duration: float = 0.0
        self._previous_session: dict | None = None
```
REPLACE:
```python
        self._stasis_duration: float = 0.0
        self._previous_session: dict | None = None
        self._stasis_interval: StasisInterval | None = None  # BF-1033: set at Phase 4
```

**R-4** (Phase 4 wiring)

SEARCH:
```python
        self._stasis_duration = cog.stasis_duration
        self._previous_session = cog.previous_session
```
REPLACE:
```python
        self._stasis_duration = cog.stasis_duration
        self._previous_session = cog.previous_session
        self._stasis_interval = cog.stasis_interval  # BF-1033: the record's one interval
```

### Section 4: `src/probos/cognitive/orientation.py`

**O-1** (imports)

SEARCH:
```python
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from probos.utils import format_duration
```
REPLACE:
```python
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from probos.utils import format_duration

if TYPE_CHECKING:
    from probos.substrate.vessel_clock import StasisInterval
```

**O-2** (the record fields and the All Hands text, from one interval)

SEARCH:
```python
class OrientationService:
    """Builds structured orientation context for agent cognitive grounding."""
```
REPLACE:
```python
def stasis_record_fields(interval: StasisInterval | None) -> tuple[float, str, str]:
    """BF-1033: the stasis record's Duration (seconds), Shutdown and Resume (UTC stamps), from one interval.

    Shutdown is the interval's start and Resume its end, each cut to the whole second it falls in.
    Duration is Resume minus Shutdown in those whole seconds, so the rendered record agrees with
    itself to the second. With no interval nothing was measured: ``(0.0, "", "")``.
    """
    if interval is None:
        return 0.0, "", ""
    shutdown_s = math.floor(interval.start_wall)
    resume_s = math.floor(interval.end_wall)
    return float(resume_s - shutdown_s), _utc_stamp(shutdown_s), _utc_stamp(resume_s)


def _utc_stamp(wall_s: int) -> str:
    return datetime.fromtimestamp(wall_s, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def stasis_recovery_announcement(interval: StasisInterval | None) -> str:
    """BF-1033: the All Hands stasis-recovery text, from the same interval as the warm-boot stasis record."""
    seconds, began, ended = stasis_record_fields(interval)
    duration = format_duration(seconds) if ended else "not measured"
    return (
        "All hands: The ship has returned from stasis. "
        f"Stasis duration: {duration}. "
        f"Stasis began: {began or 'unknown'}; ended: {ended or 'unknown'}. "
        "All crew identities and memories are intact. "
        "Resume normal operations."
    )


class OrientationService:
    """Builds structured orientation context for agent cognitive grounding."""
```

**O-3** (Duration shows its whole seconds; no "brief period")

SEARCH:
```python
        dur_str = format_duration(ctx.stasis_duration_seconds) if ctx.stasis_duration_seconds > 0 else "a brief period"
```
REPLACE:
```python
        # BF-1033: the whole seconds follow the rounded form, so a reader can check Duration = Resume - Shutdown.
        # An interval inside one whole second has Duration 0 and a Resume stamp: it was measured.
        if ctx.stasis_duration_seconds > 0 or ctx.stasis_resume_utc:
            dur_str = f"{format_duration(ctx.stasis_duration_seconds)} ({int(ctx.stasis_duration_seconds)} s)"
        else:
            dur_str = "not measured (this boot recorded no stasis interval)"
```

**O-4** (what Shutdown and Resume mean)

SEARCH:
```python
            f"  Duration: {dur_str}",
        ]
        if ctx.stasis_shutdown_utc:
            stasis_lines.append(f"  Shutdown: {ctx.stasis_shutdown_utc}")
        if ctx.stasis_resume_utc:
            stasis_lines.append(f"  Resume: {ctx.stasis_resume_utc}")
```
REPLACE:
```python
            f"  Duration: {dur_str}",
        ]
        if ctx.stasis_shutdown_utc:
            stasis_lines.append(
                f"  Shutdown: {ctx.stasis_shutdown_utc} (the last moment the vessel was known to be running)"
            )
        if ctx.stasis_resume_utc:
            stasis_lines.append(
                f"  Resume: {ctx.stasis_resume_utc} (when the stasis ended, early in boot; "
                "Duration is Resume minus Shutdown)"
            )
```

### Section 5: `src/probos/startup/finalize.py`

**F-1** (datetime and format_duration have no remaining reader)

SEARCH:
```python
from collections.abc import Awaitable
from datetime import datetime, timezone
from types import MethodType
from typing import TYPE_CHECKING, Any, Callable

from probos.startup.results import FinalizationResult
from probos.tools.browser.lifecycle import BrowserActor, BrowserAuthorityBasis, BrowserOwnerRegistry
from probos.utils import format_duration
```
REPLACE:
```python
from collections.abc import Awaitable
from types import MethodType
from typing import TYPE_CHECKING, Any, Callable

from probos.startup.results import FinalizationResult
from probos.tools.browser.lifecycle import BrowserActor, BrowserAuthorityBasis, BrowserOwnerRegistry
```

**F-2** (import the record fields)

SEARCH:
```python
    from probos.cognitive.orientation import count_agent_episodes
```
REPLACE:
```python
    from probos.cognitive.orientation import count_agent_episodes, stasis_record_fields
```

**F-3** (the record from the one interval; no clock read)

SEARCH:
```python
        # BF-144: Compute authoritative stasis timestamps (once, before agent loop)
        _shutdown_str = ""
        _resume_str = ""
        if runtime._previous_session and "shutdown_time_utc" in runtime._previous_session:
            _shutdown_str = datetime.fromtimestamp(
                runtime._previous_session["shutdown_time_utc"], tz=timezone.utc
            ).strftime("%Y-%m-%d %H:%M:%S UTC")
            _resume_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
```
REPLACE:
```python
        # BF-144 / BF-1033: the stasis record's Duration, Shutdown and Resume come from the one interval
        # Phase 4 measured (runtime._stasis_interval), so Duration is Resume minus Shutdown however
        # long the boot ran after Phase 4. Nothing here reads a clock.
        _stasis_s, _shutdown_str, _resume_str = stasis_record_fields(runtime._stasis_interval)
```

**F-4** (Duration passed to the record)

SEARCH:
```python
                    stasis_duration=runtime._stasis_duration,
```
REPLACE:
```python
                    stasis_duration=_stasis_s,  # BF-1033: Resume minus Shutdown, in whole seconds
```

**F-5** (the All Hands post: its inputs)

SEARCH:
```python
                        dur = format_duration(runtime._stasis_duration)
                        prev = runtime._previous_session
                        shutdown_str = datetime.fromtimestamp(
                            prev["shutdown_time_utc"], tz=timezone.utc
                        ).strftime("%Y-%m-%d %H:%M:%S UTC") if prev else "unknown"
```
REPLACE:
```python
                        # BF-1033: the post shows the same interval as the warm-boot stasis record.
                        from probos.cognitive.orientation import stasis_recovery_announcement
```

**F-6** (the All Hands post: its text)

SEARCH:
```python
                        body = (
                            f"All hands: The ship has returned from stasis. "
                            f"Stasis duration: {dur}. "
                            f"Previous session ended: {shutdown_str}. "
                            f"All crew identities and memories are intact. "
                            f"Resume normal operations."
                        )
```
REPLACE:
```python
                        body = stasis_recovery_announcement(runtime._stasis_interval)
```

### Section 6: `tests/test_bf923_episodic_recall_callers.py`

**T-1** (the warm-boot runtime namespace gains the interval)

SEARCH:
```python
        callsign_registry=None,
        _previous_session=None,
        _stasis_duration=3600.0,
    )
```
REPLACE:
```python
        callsign_registry=None,
        _previous_session=None,
        _stasis_duration=3600.0,
        _stasis_interval=None,  # BF-1033: finalize renders the record from this; None reads "not measured"
    )
```

### Section 7: `tests/test_issue1419_failed_start_rollback.py`

**T-2** (a real start holds the one interval)

SEARCH:
```python
        assert 0.0 <= second._stasis_duration < 3600.0  # a day old if the stamp had not been refreshed
```
REPLACE:
```python
        assert 0.0 <= second._stasis_duration < 3600.0  # a day old if the stamp had not been refreshed
        # BF-1033: the runtime holds the one interval Phase 4 measured, and the duration is its length.
        assert second._stasis_interval is not None
        assert second._stasis_interval.seconds == second._stasis_duration
```

### Section 8: `tests/test_bf1033_stasis_record_one_instant.py` (N-1, new file, full)

```python
"""BF-1033 (#1981): the stasis record's Duration, Shutdown and Resume come from one interval.

Phase 4 measures the interval once: the vessel clock's boot stasis or, when the clock cannot start,
the session record's shutdown time to one instant read there. Finalize renders the record from that
interval and reads no clock, so Duration is Resume minus Shutdown however long the boot runs after
Phase 4. Every store lives under tmp_path and every wall time is a constant epoch, so no test waits
on real time.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.orientation import OrientationService, stasis_record_fields, stasis_recovery_announcement
from probos.config import SystemConfig
from probos.startup.cognitive_services import init_cognitive_services
from probos.startup.finalize import _orient_crew_after_stasis
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, StasisInterval, VesselClock

B0 = 1_800_000_000.0  # a constant wall epoch on a whole second, so every expected stamp is exact
_STAMP = "%Y-%m-%d %H:%M:%S"
_RECORD = re.compile(
    r"Duration: [^\n]*\((?P<seconds>\d+) s\)\n"
    r"  Shutdown: (?P<shutdown>[0-9-]+ [0-9:]+) UTC[^\n]*\n"
    r"  Resume: (?P<resume>[0-9-]+ [0-9:]+) UTC"
)


class _Wall:
    """A settable wall clock, read by the vessel clock and by Phase 4's own wall reads."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class _ClockThatCannotStart:
    """A vessel clock whose ledger cannot be opened: ``start()`` raises, as a database failure does."""

    async def start(self, *, previous_shutdown_wall: float | None = None) -> None:
        raise OSError("BF-1033 test: the ledger cannot be opened")

    async def stop(self) -> None:
        return None


class _CrewMember:
    """A crew agent as the warm-boot loop reads it (the shape tests/test_bf923_episodic_recall_callers.py uses)."""

    agent_type = "counselor"
    id = "counselor-0"
    sovereign_id = None
    callsign = "Troi"

    def __init__(self) -> None:
        self.orientation_text = ""

    def set_orientation(self, rendered: str, ctx: Any) -> None:
        self.orientation_text = rendered


def _stamp(wall_s: float) -> str:
    return datetime.fromtimestamp(wall_s, tz=timezone.utc).strftime(_STAMP) + " UTC"


def _epoch(stamp: str) -> float:
    return datetime.strptime(stamp, _STAMP).replace(tzinfo=timezone.utc).timestamp()


def _record_in(text: str) -> tuple[int, float, float]:
    """The rendered record's Duration in whole seconds, and its Shutdown and Resume as epoch seconds."""
    found = _RECORD.search(text)
    assert found is not None, text
    return int(found["seconds"]), _epoch(found["shutdown"]), _epoch(found["resume"])


async def _leave_mark(ledger: Path, at: float) -> None:
    """An earlier run of the vessel clock that persisted its last-alive mark at ``at``."""
    earlier = VesselClock(db_path=str(ledger), wall_fn=lambda: at)
    await earlier.start()
    await earlier.stop()


async def _phase_four(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Any, wall: _Wall) -> Any:
    """Phase 4 alone, with the Ship's Archive off (the way tests/test_bf1018_vessel_clock.py runs it), its wall reads on ``wall``."""
    monkeypatch.setattr(
        "probos.startup.cognitive_services.time",
        SimpleNamespace(time=wall, perf_counter=time.perf_counter),
    )
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    return await init_cognitive_services(
        config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
        trust_network=object(), hebbian_router=object(), episodic_memory=None, intent_bus=object(),
        working_memory=object(), event_log=object(), workflow_cache=object(), qa_reports={},
        submit_intent_with_consensus_fn=lambda *args, **kwargs: None,
        register_designed_agent_fn=lambda *args, **kwargs: None,
        unregister_designed_agent_fn=lambda *args, **kwargs: None,
        create_designed_pool_fn=lambda *args, **kwargs: None,
        set_probationary_trust_fn=lambda *args, **kwargs: None,
        add_skill_to_agents_fn=lambda *args, **kwargs: None,
        create_pool_fn=lambda *args, **kwargs: None,
        vessel_clock=clock,
    )


async def _rendered_record(result: Any) -> str:
    """Finalize's warm-boot orientation for one crew member, from the fields Phase 4 gives the runtime."""
    crew = _CrewMember()
    runtime = SimpleNamespace(
        _orientation_service=OrientationService(config=SystemConfig()),
        registry=SimpleNamespace(all=lambda: [crew]),
        ontology=None,
        episodic_memory=None,
        trust_network=None,
        callsign_registry=None,
        _lifecycle_state=result.lifecycle_state,
        _previous_session=result.previous_session,
        _stasis_duration=result.stasis_duration,
        _stasis_interval=result.stasis_interval,
    )
    assert await _orient_crew_after_stasis(runtime=runtime) == 1
    return crew.orientation_text


def test_the_record_fields_come_from_one_interval_and_agree_to_the_second() -> None:
    seconds, shutdown, resume = stasis_record_fields(StasisInterval(B0 + 0.9, B0 + 62.2, "heartbeat"))
    assert (shutdown, resume) == (_stamp(B0), _stamp(B0 + 62))
    assert seconds == 62.0  # the two stamps' difference; the interval itself is 61.3 s


def test_with_no_interval_the_record_says_not_measured_and_shows_no_stamps() -> None:
    assert stasis_record_fields(None) == (0.0, "", "")
    service = OrientationService(config=SystemConfig())
    agent = SimpleNamespace(callsign="Troi", agent_type="counselor", rank="Lieutenant", _birth_timestamp=None)
    text = service.render_warm_boot_orientation(service.build_orientation(agent, lifecycle_state="stasis_recovery"))
    assert "  Duration: not measured" in text
    assert "Shutdown:" not in text and "Resume:" not in text


async def test_a_slow_boot_after_phase_four_does_not_move_the_record_and_it_agrees_with_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 + 0.9}))
    wall = _Wall(B0 + 62.2)
    clock = VesselClock(db_path=str(tmp_path / VESSEL_CLOCK_DB), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        wall.t += 600.0  # the boot runs ten more minutes before finalize orients the crew
        text = await _rendered_record(result)
    finally:
        await clock.stop()
    assert result.lifecycle_state == "stasis_recovery"
    assert result.stasis_interval == StasisInterval(B0 + 0.9, B0 + 62.2, "session_record")
    assert result.stasis_duration == pytest.approx(61.3)
    seconds, shutdown, resume = _record_in(text)
    assert (shutdown, resume) == (B0, B0 + 62)  # Phase 4's instant, not one read later in the boot
    assert seconds == resume - shutdown == 62


async def test_the_record_starts_at_the_clocks_last_mark_when_a_clean_stop_wrote_it_after_the_session_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """shutdown() writes session_last.json first and the clock's final mark last."""
    ledger = tmp_path / VESSEL_CLOCK_DB
    await _leave_mark(ledger, B0 + 10.8)
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 + 3.0}))
    wall = _Wall(B0 + 70.3)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        text = await _rendered_record(result)
    finally:
        await clock.stop()
    assert result.stasis_interval == StasisInterval(B0 + 10.8, B0 + 70.3, "heartbeat")
    seconds, shutdown, resume = _record_in(text)
    assert (shutdown, resume) == (B0 + 10, B0 + 70)  # not the session record's B0 + 3
    assert seconds == resume - shutdown == 60


async def test_a_clock_that_cannot_start_leaves_a_record_from_the_session_record_to_one_instant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 + 0.9}))
    wall = _Wall(B0 + 62.2)
    result = await _phase_four(tmp_path, monkeypatch, _ClockThatCannotStart(), wall)
    wall.t += 600.0
    text = await _rendered_record(result)
    assert result.lifecycle_state == "stasis_recovery"
    assert result.stasis_interval == StasisInterval(B0 + 0.9, B0 + 62.2, "session_record")
    seconds, shutdown, resume = _record_in(text)
    assert (shutdown, resume, seconds) == (B0, B0 + 62, 62)


@pytest.mark.parametrize(
    ("shutdown", "clock_starts", "earlier_mark", "lifecycle"),
    [
        pytest.param(B0 + 100.0, True, None, "stasis_recovery", id="record-after-the-boot"),
        pytest.param(B0 + 1.0, True, B0 + 100.0, "stasis_recovery", id="clock-mark-after-the-boot"),
        pytest.param(B0 + 100.0, False, None, "stasis_recovery", id="record-after-the-boot-no-clock"),
        pytest.param(-math.inf, False, None, "stasis_recovery", id="record-at-minus-infinity-no-clock"),
        pytest.param(None, False, None, "first_boot", id="no-record-no-clock"),
        pytest.param("yesterday", True, None, "first_boot", id="record-time-not-a-number"),
        pytest.param(str(int(B0 - 60)), True, None, "first_boot", id="record-time-a-numeric-string"),
        pytest.param(10**400, True, None, "first_boot", id="record-time-too-large-for-a-float"),
    ],
)
async def test_no_measurable_stasis_leaves_no_interval_and_a_zero_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    shutdown: Any, clock_starts: bool, earlier_mark: float | None, lifecycle: str,
) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    if earlier_mark is not None:
        await _leave_mark(ledger, earlier_mark)
    if shutdown is not None:
        (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": shutdown}))
    wall = _Wall(B0 + 50.0)
    clock: Any = VesselClock(db_path=str(ledger), wall_fn=wall) if clock_starts else _ClockThatCannotStart()
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
    finally:
        await clock.stop()
    assert result.lifecycle_state == lifecycle
    assert result.stasis_interval is None
    assert result.stasis_duration == 0.0


async def test_a_first_boot_reports_no_stasis_even_when_the_clock_recorded_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    await _leave_mark(ledger, B0 + 5.0)  # a run that never wrote a session record
    wall = _Wall(B0 + 100.0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        assert clock.boot_stasis == StasisInterval(B0 + 5.0, B0 + 100.0, "heartbeat")  # premise: the ledger has one
    finally:
        await clock.stop()
    assert result.lifecycle_state == "first_boot"
    assert result.stasis_interval is None
    assert result.stasis_duration == 0.0


def test_the_all_hands_post_shows_the_same_interval_as_the_record() -> None:
    body = stasis_recovery_announcement(StasisInterval(B0 + 0.9, B0 + 62.2, "heartbeat"))
    assert "Stasis duration: 1m 2s." in body
    assert f"Stasis began: {_stamp(B0)}; ended: {_stamp(B0 + 62)}." in body
    unmeasured = stasis_recovery_announcement(None)
    assert "Stasis duration: not measured." in unmeasured
    assert "Stasis began: unknown; ended: unknown." in unmeasured


def test_an_interval_inside_one_whole_second_is_a_measured_zero_in_the_record_and_the_post() -> None:
    interval = StasisInterval(B0 + 0.1, B0 + 0.8, "heartbeat")
    seconds, shutdown, resume = stasis_record_fields(interval)
    assert (seconds, shutdown, resume) == (0.0, _stamp(B0), _stamp(B0))  # premise: measured, inside one second
    service = OrientationService(config=SystemConfig())
    agent = SimpleNamespace(callsign="Troi", agent_type="counselor", rank="Lieutenant", _birth_timestamp=None)
    ctx = service.build_orientation(
        agent, lifecycle_state="stasis_recovery",
        stasis_duration=seconds, stasis_shutdown_utc=shutdown, stasis_resume_utc=resume,
    )
    text = service.render_warm_boot_orientation(ctx)
    assert f"  Duration: 0s (0 s)\n  Shutdown: {shutdown}" in text
    assert "not measured" not in text
    assert "Stasis duration: 0s." in stasis_recovery_announcement(interval)
```

### Section 9: `PROGRESS.md`

**P-1** (the entry at the top; the SEARCH is the title line, which occurs once: `# ProbOS Progress` is `PROGRESS.md:1`)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1033 (2026-12-07), #1981 -- the warm-boot stasis record's Duration, Shutdown and Resume come from one interval, so Duration is Resume minus Shutdown.**
- **Cause.** Duration was the vessel clock's boot stasis (Phase 4), Shutdown the session record's time and Resume a clock read at the end of boot. Duration was short by the boot after Phase 4 and, after a clean stop, by the stop itself (the clock's final mark is written after the session record); after a hard kill, Shutdown showed the clean stop before the crashed session.
- **Change.** Phase 4 hands its one interval to the runtime (`CognitiveServicesResult.stasis_interval`, `runtime._stasis_interval`). Shutdown is its start, Resume its end (when the clock started, early in boot) and Duration their difference in whole seconds, also shown as `(N s)`; finalize reads no clock. The All Hands stasis post uses the same interval. Without the clock the interval runs from the session record's shutdown time to one instant read in Phase 4; with no measurable stasis the record says "not measured".
- **Unchanged.** The vessel clock and its ledger, `session_last.json`, the EventLog `stopping` and `started` rows, and the BF-1018 boot line.
- **Tests.** `tests/test_bf1033_stasis_record_one_instant.py`; a real start's interval in `tests/test_issue1419_failed_start_rollback.py`. The Captain restarts the vessel after the merge. Contract `prompts/bf-1033-stasis-record-one-resume-instant.md`.
```

### Section 10: `DECISIONS.md`

**D-1** (the decision directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1033 -- the stasis record is one interval: Shutdown its start, Resume its end, Duration their difference (2026-12-07, #1981)

- **Resume.** The end of the vessel clock's boot stasis: the instant Phase 4 starts the clock, early in boot. The ledger that ages memory (BF-1018) ends the stasis there, so the record and the ledger agree. Rejected: boot complete, which differs from the ledger by the boot again; process start, an instant nothing else uses.
- **Shutdown.** The interval's start, the later of the clock's last-alive mark and the session record's shutdown time. Rejected: the session record's time with Duration measured from it, which returns a crashed session's uptime to the record.
- **Whole seconds.** Both ends are cut to the second and Duration is their difference, so the rendered record agrees with itself exactly; the record also shows Duration in seconds.
- **No clock.** When the clock cannot start, Phase 4 measures from the session record's shutdown time to one instant it reads. A shutdown time that is not finite or not before that instant gives no interval, and the record says "not measured".
- **For BF-1041.** `source == "heartbeat"` does not mean an unclean stop: a clean stop writes the clock's final mark after the session record. An unclean stop needs its own flag.
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | C-2: delete the `isinstance(previous_session["shutdown_time_utc"], (int, float))` check | T6 `record-time-a-numeric-string` (lifecycle: `float()` accepts the string, so only the check rejects it) |
| M2 | C-4: delete `and boot_stasis is not None` | T6 `clock-mark-after-the-boot` (AttributeError -> fallback builds an interval) |
| M3 | C-4: delete `lifecycle_state == "stasis_recovery" and` in the clock branch | T7 |
| M4 | C-4: delete `and _shutdown_wall < _resume_wall` | T6 `record-after-the-boot-no-clock` |
| M5 | C-4: delete `and math.isfinite(_shutdown_wall)` | T6 `record-at-minus-infinity-no-clock` (format_duration raises on an infinite length) |
| M6 | C-4: delete `_shutdown_wall is not None and` | T6 `no-record-no-clock` (TypeError from `math.isfinite(None)`) |
| M7 | C-4: remove the fallback's `stasis_interval = StasisInterval(...)` | T5 |
| M8 | C-4: `stasis_duration = 0.0` unconditionally | T3 (`approx(61.3)`) |
| M9 | C-5: drop `stasis_interval=stasis_interval` | T3, T4, T5 |
| M10 | R-4: drop `self._stasis_interval = cog.stasis_interval` | E1 (`_stasis_interval is not None`) |
| M11 | O-2: `stasis_record_fields` returns `interval.seconds` as Duration | T1 (61.3 != 62), T3 |
| M12 | O-2: delete the `interval is None` return | T2 (AttributeError) |
| M13 | O-3: `> 0` becomes `>= 0` | T2 (`not measured`) |
| M14 | O-3: drop the `({int(...)} s)` part | T3, T4, T5 (record pattern) |
| M15 | F-3: Shutdown from `runtime._previous_session`, Resume from a clock read | T3 (Resume), T4 (Shutdown B0 + 3) |
| M16 | F-4: `stasis_duration=runtime._stasis_duration` | T3 (61 s vs stamps 62 s), T4 (59 vs 60) |
| M17 | O-2: `stasis_recovery_announcement` drops `if ended` | T8 (`not measured`) |
| M18 | F-5/F-6: the post's call site reverted inside `finalize_startup` | not killed by a test (the post sits deep inside `finalize_startup`); review property 3 and the live check |
| M19 | O-3: the measured test returns to `ctx.stasis_duration_seconds > 0` alone | T9 (`0s (0 s)`) |
| M20 | C-2: `_shutdown_wall = float(previous_session["shutdown_time_utc"])` becomes `_shutdown_wall = previous_session["shutdown_time_utc"]` | T6 `record-time-too-large-for-a-float` (Phase 4 no longer leaves a first boot: the int reaches the clock and the fallback's `math.isfinite`, which raise OverflowError) |

## 8. What This Does NOT Change

- `substrate/vessel_clock.py`, its ledger schema and heartbeat; `startup/shutdown.py` and both `__main__.py` session-record writers; the `session_last.json` format.
- The EventLog `stopping` and `started` rows (their own instants; Resume precedes `started` by the boot after Phase 4, and the record says Resume is early in boot).
- The BF-1018 boot line `BF-1018: vessel-active clock recorded a stasis of %s` (the #1927 restart series reads it).
- `OrientationService.build_orientation` signature and `OrientationContext` fields.
- Lifecycle detection for a missing, unreadable, non-numeric or unrepresentable record (stays `first_boot`).
- BF-1041 (#2068): the clean flag, the unclean wording, the bounded estimate. AD-1375 (#1932): the stasis history.
- Registry counts stay `declarations=28, store modules=75, undeclared=47, baselined=47` (no store). Architecture counts stay `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`: no class gains a method (three module functions in `orientation.py`), the new imports go to Substrate (allowed to every layer) under `TYPE_CHECKING`, and the change adds no connection or task.

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `8ee7bf45`; every `.py` parses.
2. The focused check (section 5) passes; T1-T9 and E1, E2 pass.
3. M1-M17, M19 and M20 are each killed by the test named in section 7.
4. One broad gate with a receipt (the orchestrator's).
5. After the merge and the Captain's restart, the live check in section 12 holds.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
1. The rendered record's Shutdown, Resume and Duration all derive from `runtime._stasis_interval`; `_orient_crew_after_stasis` reads no clock and neither `_previous_session` nor `_stasis_duration`.
2. Phase 4 reads at most one wall instant for the interval: the clock's own, or one `time.time()` in the clock-failure branch.
3. The All Hands stasis post's text comes from `stasis_recovery_announcement(runtime._stasis_interval)` and nothing else.
4. `_stasis_duration` equals `_stasis_interval.seconds`, or 0.0 when the interval is None.
5. The BF-1018 boot line is byte-identical and is logged only when the clock recorded the interval.
6. A record whose `shutdown_time_utc` is missing, not a number, or an integer no float can hold leaves the boot `first_boot`; Phase 4 never raises for a value of the record.
7. No ledger, session-record or EventLog write changes.

## 10. Verified Against Codebase (2026-12-07, base `8ee7bf45`)

- `src/probos/startup/cognitive_services.py`: imports 9-18 (no `math`; `VesselClock` only at :18); default clock 347-348; tracker clock :360; detection 627-640 (`:634` early subtraction, `:636` AD-502 line with a non-ASCII dash before " stasis duration"); BF-1018 block 642-658; result 823-838 (`stasis_duration=` :837, `previous_session=` :838). `time.` used only at :147, :150 (`perf_counter`) and :634.
- `src/probos/substrate/vessel_clock.py`: `StasisInterval` 73-87 (frozen, `seconds`); `start()` 166-226 (`now` :180, marks and `max` 190-197, `begin < now` :200, `_boot_stasis` :225); `stop()` final mark 228-242.
- `src/probos/startup/shutdown.py`: `shutdown()` :954; session record :1051-1083 (`shutdown_time_utc` :1078); `stopping` :1109; clock stop :2055-2058.
- `src/probos/__main__.py`: records written before `runtime.stop()` at 755-771 and 1030-1044.
- `src/probos/startup/finalize.py`: `from datetime import datetime, timezone` :13; `format_duration` :19 (used only at :6713); `_orient_crew_after_stasis` :4403; import :4412; record 4421-4449; `started` :6699; post 6712-6725 (title :6718 has a non-ASCII dash; outside every SEARCH).
- `src/probos/cognitive/orientation.py`: imports 15-20; context fields 44-47; `count_agent_episodes` 128-147; `class OrientationService` :150-151; render 417-440 (`dur_str` :422; Shutdown/Resume 427-430).
- `src/probos/startup/results.py`: `PoolScaler` TYPE_CHECKING import :69; `CognitiveServicesResult` 113-139 (`stasis_duration` :130).
- `src/probos/runtime.py`: `from __future__ import annotations` :3; TYPE_CHECKING :159, anchor :180; annotations 632-634; init 1604-1607; Phase 4 3073-3117; `_build_hxi_system_scalars` :2409 (`stasis_duration` :2435).
- `src/probos/proactive.py:1918-1919`; `src/probos/crew_utils.py:69-76` (`is_crew_agent` legacy set when the ontology is None).
- `src/probos/utils/__init__.py:4-21` (`format_duration`: seconds below 60 as `Ns`, below 3600 as `Mm Ss`).
- Tests read: `tests/test_bf923_episodic_recall_callers.py:288-331`; `tests/test_issue1419_failed_start_rollback.py:2585-2643`; `tests/test_bf1018_vessel_clock.py:1-60, 484-529`; `tests/test_ad600_transactive_memory.py:172-206`; `tests/test_orientation.py:180-193, 398-493`; `tests/test_bf235_stale_identity_cache.py:88-229`.
- `pyproject.toml:181` `asyncio_mode = "auto"`.
- `DECISIONS.md:38` (the BF-1018 boot line is what the restart series reads); `PROGRESS.md:1-3`; `DECISIONS.md:11-13`.

## 11. Absence Verified (2026-12-07)

- **A1. CLAIM:** finalize is the only `src/` reader of the stasis record fields, `_previous_session` and `_stasis_duration` outside runtime and proactive.
  - RUN: ripgrep `stasis_resume_utc|stasis_shutdown_utc|_stasis_duration|_previous_session\b` over `src/probos`.
  - FOUND: proactive.py:1918-1919; runtime.py:633-634, 1604-1605, 2435, 3116-3117; orientation.py:46-47, 163-164, 240-241, 427-430; finalize.py:482, 4424-4426, 4447-4449, 6713-6714.
  - HOLDS: yes.
- **A2. CLAIM:** no test asserts the replaced texts.
  - RUN: ripgrep `Stasis recovery detected|vessel-active clock recorded|Previous session ended|STASIS RECORD|_resume_str|_shutdown_str|a brief period` over `tests`.
  - FOUND: only `STASIS RECORD` at test_bf923_episodic_recall_callers.py:330 and test_orientation.py:389.
  - HOLDS: yes.
- **A3. CLAIM:** nothing patches `finalize.datetime` or `finalize.format_duration`.
  - RUN: ripgrep `finalize\.datetime|finalize\.timezone|finalize\.format_duration` over `tests`.
  - FOUND: none.
  - HOLDS: yes.
- **A4. CLAIM:** after F-3, F-5 and F-6, `datetime`, `timezone` and `format_duration` have no reader in finalize.
  - RUN: ripgrep `\bdatetime\b|\btimezone\b` and `format_duration` over finalize.py.
  - FOUND: :13, :4425, :4426, :4428, :6715, :6716; and :19, :6713.
  - HOLDS: yes; F-1 removes both imports.
- **A5. CLAIM:** no UI code reads `stasis_duration`.
  - RUN: ripgrep `stasis_duration|stasis_resume|shutdown_time_utc` outside `src`, `tests`, `prompts`, `docs`.
  - FOUND: ui/e2e/fixtures/issue1375_work_state.json (a recorded payload), progress and decision archives.
  - HOLDS: yes.
- **A6. CLAIM:** no `src/` code reads `context["stasis_duration"]` by name.
  - RUN: ripgrep `"stasis_duration"|\['stasis_duration'\]|stasis_duration"\)` over `src/probos`.
  - FOUND: proactive.py:1919 (the write), runtime.py:2435.
  - HOLDS: yes.

## 12. Check again at build time

- **Anchors.** Each SEARCH occurs once in its file at the build base. `cognitive_services.py:634` and `:636`, `finalize.py:4421-4428`, `:4447` and `:6713-6725` are still where section 10 places them. `tests/test_bf923_episodic_recall_callers.py:318-321` and `tests/test_issue1419_failed_start_rollback.py:2639` are unchanged.
- **Imports.** `finalize.py` still uses `datetime`, `timezone` and `format_duration` only at the lines in A4; if a new reader appeared, keep the import.
- **Tracker anchors.** P-1 and D-1 anchor on the title line of `PROGRESS.md` and on the ASCII part of the Era V heading of `DECISIONS.md` (each occurs once), so they hold whatever entry is newest. Each new entry goes directly under its title or heading.
- **Live check (after merge and restart):**
  1. The All Hands "Stasis Recovery" thread reads "Stasis duration: X. Stasis began: A; ended: B."
  2. The last `stasis_interval` row in `%LOCALAPPDATA%\ProbOS\data\vessel_clock.db` has floor(`start_wall`) = A and floor(`end_wall`) = B.
  3. `probos.log` has `BF-1018: vessel-active clock recorded a stasis of X`.
  4. A crew member quoting the STASIS RECORD shows Shutdown A, Resume B and Duration `(N s)` with N = B - A.
  5. `system started` is later than B by the boot after Phase 4 (expected).

## 13. Prior Art and Blind Spots

- **Internal prior work, absorbed.**
  - AD-502 (stasis detection, `prompts/archive/ad-502-temporal-context-injection.md`).
  - BF-144 (the structured record, `prompts/archive/bf-144-stasis-duration-confabulation.md`): computes the stamps once before the agent loop; kept.
  - BF-1018 (`prompts/bf-1018-vessel-active-clock.md`, `DECISIONS.md` BF-1018): the interval is the ledger row; this change only displays it.
- **External prior art:** not searched. This is a BF on ProbOS-specific boot plumbing with no outside analogue, so the design review for new capabilities does not apply.
- **Blind spot: the stop's own length.** Not in the issue: since BF-1018 the clean-stop interval starts at the clock's final mark, seconds after `stopping`. The record now shows that start and says what it is.
- **Blind spot: the post.** The All Hands post had the same split, and it now uses the interval.
- **Blind spot: the source is not a clean flag.** After a clean stop the interval's source is `heartbeat` (D-1, For BF-1041).
- **Considered, deferred.** Showing both the session record's time and the stasis start. It returns the two-number confusion; BF-1041 owns any unclean-stop line.
