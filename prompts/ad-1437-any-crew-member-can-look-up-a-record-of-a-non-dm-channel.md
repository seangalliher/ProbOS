# AD-1437: any crew member can look up a record of a channel that is not a DM

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; renumbered from AD-1436 to AD-1437 by the orchestrator (a pattern-limited replace of the number in names and text); wording repaired after review round 1 (F1 recorded, F2) and again after round 2 (three wording findings) by `claude-architect` (Claude Code, Opus 5.6), 2026-12-30: no block, test or mutant changed
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2315 (epic #2310). It ends when its four "Done when" lines hold (section 10).
**Dependencies:** none. May ship in one batch with BF-1169 (#2313) and BF-1170 (#2314); no source or test file is shared. **Base:** commit `5b10cd0a26bf289d68df5bd47e90a23cb0b39359`, tree `83841b07e64d5f436ce621e67325c7904cc89742`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1437, the next free AD by `scripts/ad_ceiling.py` run from an up-to-date tree (ceiling AD-1436: the live-call guidance of #2262 on main; the first run read a stale checkout and said AD-1435, so this item was drafted as AD-1436 and renumbered). An AD, not a BF: the lookup does what AD-1347 S4 decided, and the Captain has now changed the rule. BF-1171 stays unused.
**Kind:** one source file, one new test file, two existing test files. **Size:** 3 edit blocks in `src/`, 13 in the tests, 2 tracker blocks, 1 new file of 6 test functions (8 cases).

Design: holds: the lookup is the one place that decides who sees a record (`ward_room/lookup.py:792-803`), and every DM is stored with the type `dm` (`ward_room/channels.py:46-53`), so one condition there carries the Captain's rule.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

A crew member who has the id of an Engineering thread and is not in Engineering is told that no such record exists. The Captain wants it scoped "like it would be for a person on a ship": any crew member may read any channel that is not a direct message, on request; records marked above the reader's clearance stay shut, and a direct message stays shut to anyone who is not in it (section 2.2 says who is).

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

Yes.

| Question | Answer |
|---|---|
| Where the rule is | `WardRoomRecordLookup._visible` (`ward_room/lookup.py:792-803`): a member of the record's channel, or in a DM an author too |
| Who calls it | One path: `WardRoomService.lookup_record` (`service.py:477`) from the chain's `ward_room_lookup` step (`cognitive/sub_tasks/query.py:417-462`), which takes the asker from the chain's own context only and masks secrets before it renders |
| Which channels are not DMs | `ship`, `department` and `custom` (`models.py:19`). BF-923 already calls them "open to the crew" (`channels.py:46-53`) |
| Does membership do a second job | **Yes, and the issue does not mention it.** `_requester` (`:764-777`) refuses a blank id, a visitor and an unknown sovereign id, and accepts any other string. Outside a DM, membership was the only thing that kept an unknown string, or the word `captain`, from reading. If the rule simply stops asking for membership, that goes too |
| Does the Ward Room carry a classification | No (section 14). Records do, and `RecordsStore.read_entry` enforces it (`knowledge/records_store.py:1605-1646`). AD-679's router is built and not used. So "a record above the reader's clearance stays shut" is held by a gate that this change does not touch; T-1 holds the two together |

**What the lookup is.** It reads one thread or post by its id (at least the first 8 characters). It does not list or search a channel; that is #2318. The issue's line "can read that department's channel on request" is met record by record.

### 2.2 The rule, and how

Ranked by correctness, safety, compatibility, fit, reversibility and cost:

1. **Chosen: a record outside a DM is open to anyone aboard, and "aboard" means a member of at least one channel that is not a DM.** Startup puts every crew agent in the ship-wide channels (`startup/communication.py:568-589`), so every crew member is aboard. A string that belongs to nobody is not. It uses the channel reader the lookup already has.
2. Hand the lookup a crew test from the runtime (`is_crew_agent`). A sharper word for "crew", but it needs a new argument through `WardRoomService` and startup files that the waiting batches edit, for the same answer.
3. Drop the membership test for non-DM channels. Smallest, and it lets any unknown string read every department.
4. Make everyone a member of every channel. The issue rules it out: members get live notices.

**In a DM nothing changes:** its members read it, and so does an author of the thread or of a post in it; nobody else does. Being aboard does not open it. The authors count because the Captain DM channels that the proactive loop (AD-485) and the two notifiers create start with no membership rows: they use `create_channel`, which subscribes neither party (`tests/test_ad1347_s4_ward_room_lookup.py:231-242`, unchanged). The generic `get_or_create_dm_channel` subscribes both parties when it creates a channel. A record that stays shut is still reported in the same words as one that does not exist, except where the lookup's own incomplete-search warning applies; that exception is older than this change and is recorded in section 11.

**The word `captain` still opens no channel that is not a DM:** it is a member of none. In a DM the rule above (member or author) applies to it as to any other id. The Captain reads channels and DMs in the HXI (`routers/wardroom.py:151-224`), which this lookup does not change, and a name is not proof (#2322).

No setting is added: the Captain decided the rule, and a revert is one commit.

### 2.3 Out of scope, recorded

- Listing or searching a channel: #2318.
- `config/ontology/communication.yaml:17` describes a department channel as "Scoped to a single department's crew". It is still true of posts and notices; the sentence can be sharpened with #2318.
- `tools/event_log_access.py` is not widened, and `cross_agent_recall_enabled` (AD-979d) stays off, as the issue says.
- A crew member in no channel at all finds nothing outside the DMs it wrote in. Startup makes that case impossible for crew; T-2 keeps it as the outsider.

### 2.4 Consumers and tests

`tests/test_ad1347_s4_ward_room_lookup.py` holds the old rule in five tests: one asserts it (`:189-208`), four use a Medical record as their "record that the asker may not see" (`:293-317`, `:455-480`, `:483-507`, `:543-562`). The second kind keeps its point, which is that a hidden record changes nothing the asker sees (apart from the incomplete-search warning, section 11); the hidden record moves into a DM. `tests/test_bf1020_s2_whole_post_lookup.py:407-441` uses a Medical member as "anyone else"; it takes a stranger, and the Medical member now reads the post.

Stay as they are: the DM tests (`:211-242`), the author who is in no channel (`:245`), the unknown and the visiting asker and the word `captain` (`:255-279`); `test_ad1347_s4_chain_lookup.py:133-149`, whose outsider is in no channel.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, Q-1 and T-1 to T-3, subject `AD-1437: any crew member can look up a record of a channel that is not a DM (#2315)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #2315.`

No generated document changes.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; any other file under `src/`.

### Q-1: `src/probos/ward_room/lookup.py` (three blocks, base `:9-11`, `:185-187`, `:793-803`)

SEARCH:
```python
ones the asker may see, by AD-621's rule: a member of the record's channel sees it, and
in a DM channel an author of the thread or of a post in it does too (AD-485's Captain
DM channels are created with no membership rows). A record the asker may not see is
```
REPLACE:
```python
ones the asker may see (AD-1437, #2315). A record in a ship, department or custom channel is
open to anyone aboard, whatever the rank or department: a member of at least one channel that
is not a DM. A DM record is open to a member of that channel and to an author of the thread
or of a post in it (AD-485's Captain DM channels are created with no membership rows), and
to no one else. Reading makes nobody a member. A record the asker may not see is
```

SEARCH:
```python
    """``ChannelManager.get_channel``: a channel by id, or None."""

    async def get_channel(self, channel_id: str) -> Any: ...
```
REPLACE:
```python
    """``ChannelManager``'s two reads: a channel by id, or None; and the channels an agent is a member of."""

    async def get_channel(self, channel_id: str) -> Any: ...

    async def list_channels(self, agent_id: str | None = None) -> list[Any]: ...
```

SEARCH:
```python
        """AD-621's rule for each candidate; an unknown channel is visible to no one."""
        visible: list[LookupMatch] = []
        for candidate in candidates:
            channel = await self._channels.get_channel(candidate.channel_id)
            if channel is None:
                continue
            members = await self._members.get_channel_subscriber_ids(candidate.channel_id)
            in_dm = channel.channel_type == _DM_CHANNEL_TYPE and requester in candidate.participants
            if requester in members or in_dm:
                visible.append(LookupMatch(candidate=candidate, channel_name=channel.name))
        return visible
```
REPLACE:
```python
        """AD-1437's rule for each candidate; an unknown channel is visible to no one."""
        visible: list[LookupMatch] = []
        aboard: bool | None = None  # asked at most once a call, and only for a record outside a DM
        for candidate in candidates:
            channel = await self._channels.get_channel(candidate.channel_id)
            if channel is None:
                continue
            if channel.channel_type == _DM_CHANNEL_TYPE:
                members = await self._members.get_channel_subscriber_ids(candidate.channel_id)
                allowed = requester in members or requester in candidate.participants
            else:
                if aboard is None:
                    aboard = await self._aboard(requester)
                allowed = aboard
            if allowed:
                visible.append(LookupMatch(candidate=candidate, channel_name=channel.name))
        return visible

    async def _aboard(self, requester: str) -> bool:
        """Whether ``requester`` is a member of any channel that is not a DM, as startup makes every crew agent.

        ``_requester`` accepts any string that is no sovereign id, so this is what keeps an id that belongs to nobody,
        and the word ``captain``, from reading the ship's channels.
        """
        channels = await self._channels.list_channels(requester)
        return any(channel.channel_type != _DM_CHANNEL_TYPE for channel in channels)
```

### T-1: new file `tests/test_ad1437_crew_read_open_channels.py`

```python
"""AD-1437 (#2315): a crew member looks up a record of any channel that is not a DM.

A real ``WardRoomService`` over SQLite in ``tmp_path``, asked through the chain's own QUERY step, and a real
``RecordsStore`` for the record above a reader's clearance. No model runs.
Does not prove: listing or searching a channel (#2318), or how a chain decides to look a record up.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.sub_task import SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.query import _query_ward_room_lookup
from probos.config_models.crew import WardRoomConfig
from probos.config_models.knowledge import RecordsConfig
from probos.knowledge.records_store import RecordsStore
from probos.ward_room.lookup import LOOKUP_FOUND, LOOKUP_NOT_FOUND
from probos.ward_room.service import WardRoomService

FORGE = "forge-1"  # Engineering
LAFORGE = "laforge-1"  # Engineering
CHAPEL = "chapel-1"  # Medical
WORF = "worf-1"  # the ship-wide channel only
GUEST = "guest-1"  # a member of one DM and of nothing else
_SPEC = SubTaskSpec(sub_task_type=SubTaskType.QUERY, name="lookup", context_keys=("ward_room_lookup",))


@asynccontextmanager
async def _ship(tmp_path: Path, events: list[Any] | None = None) -> AsyncIterator[Any]:
    """A started Ward Room with its crew subscribed; ``events`` collects what it emits."""
    heard = events if events is not None else []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "wr.db"), emit_event=lambda *args, **kwargs: heard.append(args),
    )
    await ward_room.start()
    try:
        engineering = await ward_room.get_channel_by_department("engineering")
        medical = await ward_room.get_channel_by_department("medical")
        all_hands = next(channel for channel in await ward_room.list_channels() if channel.name == "All Hands")
        for agent_id, channel in ((FORGE, engineering), (LAFORGE, engineering), (CHAPEL, medical), (WORF, all_hands)):
            await ward_room.subscribe(agent_id, channel.id)
        yield ward_room
    finally:
        await ward_room.stop()


async def _read(ward_room: Any, reader: str, ref: str) -> tuple[str, str]:
    """What the chain's lookup step answers ``reader``: the outcome and the text."""
    answer = await _query_ward_room_lookup(
        SimpleNamespace(ward_room=ward_room), _SPEC, {"ward_room_lookup_ref": ref, "_agent_id": reader},
    )
    return answer["ward_room_lookup_outcome"], answer["ward_room_lookup"]


async def _engineering_thread(ward_room: Any, body: str = "Relay 4 is at 93 percent.") -> str:
    """The first 8 characters of the id of a new Engineering thread by FORGE."""
    engineering = await ward_room.get_channel_by_department("engineering")
    thread = await ward_room.create_thread(engineering.id, FORGE, "Plasma relay", body, author_callsign="Forge")
    return thread.id[:8]


async def test_a_crew_member_outside_a_department_reads_its_record_live_and_archived(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        archive = tmp_path / "ward_room_archive"
        await ward_room.start_prune_loop(WardRoomConfig(prune_interval_seconds=3600.0), archive)
        await ward_room.stop_prune_loop()
        ref = await _engineering_thread(ward_room)

        for stage in ("live", "archived"):
            if stage == "archived":
                await ward_room.prune_old_threads(
                    retention_days=-1, retention_days_endorsed=-1,
                    archive_path=str(archive / "ward_room_archive_2026-10.jsonl"),
                )
            for reader in (CHAPEL, WORF):
                outcome, text = await _read(ward_room, reader, ref)
                assert outcome == LOOKUP_FOUND, (stage, reader)
                assert "Relay 4 is at 93 percent." in text and "#Engineering" in text


async def test_any_crew_member_reads_a_custom_channels_record(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel("Warp theory", "custom", FORGE)
        thread = await ward_room.create_thread(channel.id, FORGE, "Field notes", "Open notes.", author_callsign="Forge")

        outcome, text = await _read(ward_room, CHAPEL, thread.id[:8])

    assert outcome == LOOKUP_FOUND and "Open notes." in text


async def test_a_direct_message_stays_shut_to_everyone_but_its_two_members(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.get_or_create_dm_channel(FORGE, LAFORGE, "Forge", "LaForge")
        thread = await ward_room.create_thread(channel.id, FORGE, "[DM]", "Between us.", author_callsign="Forge")
        ref = thread.id[:8]

        for reader in (FORGE, LAFORGE):
            assert (await _read(ward_room, reader, ref))[0] == LOOKUP_FOUND, reader
        for reader in (CHAPEL, WORF, GUEST, "captain"):
            outcome, text = await _read(ward_room, reader, ref)
            assert outcome == LOOKUP_NOT_FOUND and "Between us." not in text, reader


@pytest.mark.parametrize("reader", ["stranger-1", "captain", GUEST])
async def test_an_id_that_is_in_no_open_channel_reads_none(tmp_path: Path, reader: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await ward_room.get_or_create_dm_channel(GUEST, FORGE, "Guest", "Forge")
        ref = await _engineering_thread(ward_room)

        outcome, text = await _read(ward_room, reader, ref)

    assert outcome == LOOKUP_NOT_FOUND and "Relay 4" not in text


async def test_a_record_above_the_readers_clearance_stays_shut_when_a_thread_names_it(tmp_path: Path) -> None:
    store = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "records"), auto_commit=False))
    await store.initialize()
    await store.write_entry(
        author=FORGE, path="reports/core-margin.md", content="Margin 4 percent.", message="report",
        classification="department", department="engineering",
    )
    await store.write_entry(
        author=FORGE, path="notebooks/forge/doubts.md", content="I doubt it.", message="note", classification="private",
    )
    async with _ship(tmp_path) as ward_room:
        ref = await _engineering_thread(ward_room, "See reports/core-margin.md and notebooks/forge/doubts.md.")

        outcome, text = await _read(ward_room, CHAPEL, ref)

    assert outcome == LOOKUP_FOUND and "reports/core-margin.md" in text
    assert "Margin 4 percent." not in text and "I doubt it." not in text
    assert await store.read_entry("reports/core-margin.md", CHAPEL, "medical") is None
    assert await store.read_entry("reports/core-margin.md", LAFORGE, "engineering") is not None
    assert await store.read_entry("notebooks/forge/doubts.md", CHAPEL, "medical") is None
    assert await store.read_entry("notebooks/forge/doubts.md", LAFORGE, "engineering") is None


async def test_a_lookup_sends_no_live_notice_and_makes_nobody_a_member(tmp_path: Path) -> None:
    events: list[Any] = []
    async with _ship(tmp_path, events) as ward_room:
        ref = await _engineering_thread(ward_room)
        members = await ward_room.get_all_channel_members()
        unread = await ward_room.get_unread_counts(CHAPEL)
        sent = len(events)
        assert sent > 0, "premise: a new thread is announced"

        outcome, _text = await _read(ward_room, CHAPEL, ref)

        assert outcome == LOOKUP_FOUND
        assert len(events) == sent
        assert await ward_room.get_all_channel_members() == members
        assert await ward_room.get_unread_counts(CHAPEL) == unread
```

### T-2: `tests/test_ad1347_s4_ward_room_lookup.py` (eleven blocks)

**Block 1**, base `:104-107`: the helper takes an author, because an author of a DM record may see it.

SEARCH:
```python
def _archive_line(thread_id: str, channel_id: str, *, body: str = "archived body") -> str:
    """One record in the writer's shape (``ThreadManager.prune_old_threads``, ``json.dumps`` defaults)."""
    return json.dumps({
        "thread_id": thread_id, "channel_id": channel_id, "author_id": FORGE,
```
REPLACE:
```python
def _archive_line(thread_id: str, channel_id: str, *, body: str = "archived body", author: str = FORGE) -> str:
    """One record in the writer's shape (``ThreadManager.prune_old_threads``, ``json.dumps`` defaults)."""
    return json.dumps({
        "thread_id": thread_id, "channel_id": channel_id, "author_id": author,
```

**Blocks 2 to 4**, base `:189`, `:201`, `:207`: the test that asserts the old rule.

SEARCH:
```python
async def test_a_department_thread_is_invisible_outside_its_members_and_reads_as_absent(tmp_path: Path) -> None:
```
REPLACE:
```python
async def test_a_department_thread_is_open_to_the_crew_and_reads_as_absent_to_anyone_else(tmp_path: Path) -> None:
```

SEARCH:
```python
        for outsider in (CHAPEL, WORF):
```
REPLACE:
```python
        for outsider in (WORF, "captain"):
```

SEARCH:
```python
        assert (await wr.lookup_record(LAFORGE, ref)).outcome == LOOKUP_FOUND, stage
```
REPLACE:
```python
        for crew in (LAFORGE, CHAPEL):  # AD-1437 (#2315): a Medical member reads it too
            assert (await wr.lookup_record(crew, ref)).outcome == LOOKUP_FOUND, (stage, crew)
```

**Blocks 5 to 7**, base `:298-301`, `:304`, `:312-315`: the hidden record is a DM's; Chapel, a party to it, sees both.

SEARCH:
```python
    medical = await wr.get_channel_by_department("medical")
    archive.mkdir(parents=True, exist_ok=True)
    (archive / MONTH).write_text(
        _archive_line("abcdef01-0000-4000-8000-00000000000a", engineering.id)
```
REPLACE:
```python
    dm = await wr.get_or_create_dm_channel(CHAPEL, LAFORGE, "Chapel", "LaForge")
    archive.mkdir(parents=True, exist_ok=True)
    (archive / MONTH).write_text(
        _archive_line("abcdef01-0000-4000-8000-00000000000a", engineering.id)
```

SEARCH:
```python
        + _archive_line("abcdef02-0000-4000-8000-00000000000b", medical.id, body="medical record"),
```
REPLACE:
```python
        + _archive_line("abcdef02-0000-4000-8000-00000000000b", dm.id, body="private record", author=CHAPEL),
```

SEARCH:
```python
    assert forge.outcome == LOOKUP_FOUND and chapel.outcome == LOOKUP_FOUND
    assert "engineering record" in render_lookup(forge) and "medical record" not in render_lookup(forge)
    assert "medical record" in render_lookup(chapel)
```
REPLACE:
```python
    assert forge.outcome == LOOKUP_FOUND and chapel.outcome == LOOKUP_AMBIGUOUS
    assert "engineering record" in render_lookup(forge) and "private record" not in render_lookup(forge)
    assert len(chapel.matches) == 2, "a party to the DM sees both"
```

**Block 8**, base `:460-462`, and **block 9**, base `:463` (the end of the line): four hidden archived records.

SEARCH:
```python
    medical = await wr.get_channel_by_department("medical")
    archive.mkdir(parents=True, exist_ok=True)
    hidden_lines = "".join(
```
REPLACE:
```python
    dm = await wr.get_or_create_dm_channel(CHAPEL, LAFORGE, "Chapel", "LaForge")
    archive.mkdir(parents=True, exist_ok=True)
    hidden_lines = "".join(
```

SEARCH (the tail of the line at `:463`):
```python
-0000-4000-8000-00000000000{n}", medical.id)
```
REPLACE:
```python
-0000-4000-8000-00000000000{n}", dm.id, author=CHAPEL)
```

**Block 10**, base `:487-488`: four hidden live threads.

SEARCH:
```python
    medical = await wr.get_channel_by_department("medical")
    made = [await wr.create_thread(medical.id, CHAPEL, f"Medical {n}", "sickbay", author_callsign="Chapel") for n in range(4)]
```
REPLACE:
```python
    dm = await wr.get_or_create_dm_channel(CHAPEL, LAFORGE, "Chapel", "LaForge")
    made = [await wr.create_thread(dm.id, CHAPEL, f"Private {n}", "sickbay", author_callsign="Chapel") for n in range(4)]
```

**Block 11**, base `:548-552`: the uncounted record.

SEARCH:
```python
    medical = await wr.get_channel_by_department("medical")
    archive.mkdir(parents=True, exist_ok=True)
    (archive / MONTH).write_text(
        "".join(_archive_line(f"abcdef0a-0000-4000-8000-00000000000{n}", engineering.id) for n in range(6))
        + _archive_line("abcdef0a-0000-4000-8000-0000000000ff", medical.id),
```
REPLACE:
```python
    dm = await wr.get_or_create_dm_channel(CHAPEL, LAFORGE, "Chapel", "LaForge")  # its record is the one not counted
    archive.mkdir(parents=True, exist_ok=True)
    (archive / MONTH).write_text(
        "".join(_archive_line(f"abcdef0a-0000-4000-8000-00000000000{n}", engineering.id) for n in range(6))
        + _archive_line("abcdef0a-0000-4000-8000-0000000000ff", dm.id, author=CHAPEL),
```

### T-3: `tests/test_bf1020_s2_whole_post_lookup.py` (two blocks, base `:407`, `:433-439`)

SEARCH:
```python
async def test_a_long_post_is_read_whole_in_sections_by_a_member_and_not_found_for_anyone_else(
```
REPLACE:
```python
async def test_a_long_post_is_read_whole_in_sections_by_the_crew_and_not_found_for_anyone_else(
```

SEARCH:
```python
    outsider = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": 4000, "_agent_id": CHAPEL},
    )
    absent = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC,
        {"ward_room_lookup_ref": "ffff0000", "ward_room_lookup_offset": 4000, "_agent_id": CHAPEL},
    )
```
REPLACE:
```python
    medical = await _query_ward_room_lookup(  # AD-1437 (#2315): a crew member of another department reads it
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": 4000, "_agent_id": CHAPEL},
    )
    assert medical["ward_room_lookup_outcome"] == LOOKUP_FOUND
    assert medical["ward_room_lookup"].split("\n")[-1] == sections[1]

    outsider = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": 4000, "_agent_id": "stranger-1"},
    )
    absent = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC,
        {"ward_room_lookup_ref": "ffff0000", "ward_room_lookup_offset": 4000, "_agent_id": "stranger-1"},
    )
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

**AD-1437 (YYYY-MM-DD), #2315 -- any crew member can look up a record of a channel that is not a DM.**
- **Why.** A crew member with the id of another department's thread was told that it does not exist. The Captain wants it scoped as it would be for a person on a ship.
- **Change.** The Ward Room lookup opens a record of a ship, department or custom channel to anyone aboard: a member of at least one such channel. A direct message stays with its members and its authors.
- **Reach.** Reading by id, on request. Nobody is subscribed and no notice is sent. Ship's Records keep their classification gate. Listing a channel is #2318.
- **Shown by.** `tests/test_ad1437_crew_read_open_channels.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1437 -- open channels are open to the crew, on request (YYYY-MM-DD, #2315)

**Decision.** The Captain (2026-12-29): any crew member may read any channel that is not a direct message, whatever the rank or department. The lookup by id carries the rule; membership still decides who gets notices.

**Who is crew here.** A member of at least one channel that is not a DM, which startup makes every crew agent. Membership was also what kept an unknown id out, so the rule may not simply stop asking.

**Rejected.** No test at all for open channels (any string could read them); a crew test handed in from the runtime (more wiring, the same answer); subscribing everyone to everything (live notices).

**Changes.** AD-1347 S4's rule for channels that are not DMs. Its DM rule stands.

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1437_crew_read_open_channels.py -n 0 -q -rf` | 4 failed, 4 passed (section 5) |
| R2 | C1 | the same | 8 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

T-1 uses nothing that this change adds, so F0 needs no block of Q-1. In R1 each red case must fail where the outcome is compared (`not_found` for `found`). A failure in the set-up says nothing: stop, and bring the output to the Architect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_a_crew_member_outside_a_department_reads_its_record_live_and_archived` | **red** |
| `test_any_crew_member_reads_a_custom_channels_record` | **red** |
| `test_a_direct_message_stays_shut_to_everyone_but_its_two_members` | green |
| `test_an_id_that_is_in_no_open_channel_reads_none` (3: `stranger-1`, `captain`, `guest-1`) | green |
| `test_a_record_above_the_readers_clearance_stays_shut_when_a_thread_names_it` | **red** |
| `test_a_lookup_sends_no_live_notice_and_makes_nobody_a_member` | **red** |

Six functions, 8 cases: 4 red, 4 green. T-2 and T-3 keep their number of tests; no assertion was dropped. In T-2's second changed test Chapel's answer is asserted as two matches where it was one.

**What the clearance case shows.** The first half (a Medical member finds the Engineering thread) is new. The second half (the files that the thread names stay shut to her) is the records gate, unchanged; the test holds the two side by side, so a later change cannot open the first by loosening the second.

**Traced by reading.** The department channels and "All Hands" exist after `start()` (`channels.py:76-145`); `subscribe` needs no admission (`service.py:521-523`); `get_or_create_dm_channel`, which T-1 uses, subscribes both parties (`channels.py:283-286`); a DM name keeps the first 8 characters of each id, and the ids here differ in them; the prune call and the archive directory are those of `tests/test_ad1347_s4_ward_room_lookup.py:93-101`. In T-2's blocks 5 to 11 Forge is neither a member nor an author of the DM, which is why the archived lines take Chapel as author. The store needs `git` on the path, as its other tests do.

**The clock.** Nothing waits: the prune loop is started and stopped only to name the archive directory.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in the file after the blocks. Each mutant changes `src/probos/ward_room/lookup.py` and runs T-1's file, `test_ad1347_s4_ward_room_lookup` and `test_bf1020_s2_whole_post_lookup`. T-2's changed tests are named by their base lines.

| # | Old | New | Red (at least) |
|---|---|---|---|
| M1 | `                allowed = aboard` | `                allowed = requester in await self._members.get_channel_subscriber_ids(candidate.channel_id)` | T-1's four red cases; T-2 `:189`; T-3's test |
| M2 | `            if channel.channel_type == _DM_CHANNEL_TYPE:` | `            if False:` | `test_a_direct_message_stays_shut_to_everyone_but_its_two_members`; T-2 `:293`, `:455`, `:483`, `:543` |
| M3 | `        return any(channel.channel_type != _DM_CHANNEL_TYPE for channel in channels)` | `        return True` | `test_an_id_that_is_in_no_open_channel_reads_none` (3 cases); T-2 `:189`; T-3's test |
| M4 | the text of M3's Old | `        return bool(channels)` | `test_an_id_that_is_in_no_open_channel_reads_none[guest-1]` |
| M5 | `allowed = requester in members or requester in candidate.participants` | `allowed = requester in members` | `test_an_author_in_a_captain_dm_channel_with_no_membership_rows_sees_its_own_thread` |
| M6 | `                    aboard = await self._aboard(requester)` | `                    aboard = await self._aboard(requester); await self._members.subscribe(requester, candidate.channel_id)` | `test_a_lookup_sends_no_live_notice_and_makes_nobody_a_member` |
| control | `asked at most once a call` | `asked once a call at most` | none |

Six mutants and the control; none is slow.

**Campaign of record:** one run, with C1's tree id and the sha256 of the source file and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the lookup and its readers | `test_ad1437_crew_read_open_channels`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_bf1020_s2_whole_post_lookup`, `test_bf1020_s3_episode_sources`, `test_bf1020_s4_notification_replies`, `test_bf922_output_grounding`, `test_ad1337_s6_guidance_evidence_and_inner_prompts`, `test_bf934_s1_decision_routing`, `test_bf934_s3_intended_actions_ledger`, `test_bf1057_s2b_handoff_parsers` |
| G2 censuses | `test_ad1346_admission_store_writes`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

`test_ad1346_admission_store_writes.py:177` lists `WardRoomRecordLookup` among the classes that write nothing: still true. Tests that read every file under `src/probos` were not opened one by one; the broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) No branch lets a DM record out to someone who is neither a member nor an author. (b) An asker who is in no open channel gets the same words for a hidden record and for a missing one, except where the lookup's own incomplete-search warning applies; that exception is older than this change and is recorded in section 11. (c) The lookup writes nothing. (d) The chain step still takes the asker from its own context, never from `params`. (e) T-2's edits keep each test's point.

## 8. Pull request paragraph

> **Any crew member can look up a record of a channel that is not a direct message (AD-1437, #2315).** For a channel that is not a direct message, the Ward Room lookup answered only that channel's members, so a crew member who had the id of another department's thread was told that it does not exist. By the Captain's decision it now answers anyone aboard for ship, department and custom channels, live or archived. Direct messages stay with their members and authors, an id that belongs to nobody still finds nothing, and secrets are masked as before. Reading subscribes no one and sends no notice. Ship's Records keep their own classification gate. Listing or searching a channel is #2318. Refs #2315.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**For #2315:**

> Done by pull request [number], merge commit [commit] (AD-1437). **Changed:** a crew member can look up a thread or post of any channel that is not a direct message, by its id, live or archived, whatever the rank or department. **Unchanged:** through the lookup, a direct message is read by its members and its authors and by nobody else (you read them in the HXI, as before); a record marked above the reader's clearance stays shut in Ship's Records; secrets are masked; nobody is subscribed and no notice is sent. **Two limits to know:** Ward Room posts carry no classification of their own, so an open channel is open; and the lookup needs an id. Browsing a channel is #2318.

The Reality Stream epic's checklist line `- [ ] #2315` is ticked by the orchestrator after the merge.

## 10. Acceptance criteria

- [ ] **Issue line 1:** a crew member outside a department can read that department's channel on request, with a test (T-1, first case). By record id; browsing is #2318, and the comment says so.
- [ ] **Issue line 2:** nobody but its members and the Captain can read a direct message, with a test. As built: through the lookup a DM's members and its authors read it and nobody else does (T-1, third case; the author half is the unchanged `test_an_author_in_a_captain_dm_channel_with_no_membership_rows_sees_its_own_thread`); the Captain reads in the HXI, which this lookup does not change.
- [ ] **Issue line 3:** a record above the reader's clearance stays shut, with a test (T-1, clearance case).
- [ ] **Issue line 4:** turning this on sends no extra live notices, with a test (T-1, last case).
- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows five paths, and one under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 18 SEARCH/REPLACE blocks (Q-1 three, T-2 eleven, T-3 two, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks; T-1 6 functions, 8 cases (4 red, 4 green); mutants 6 (M1 to M6), control 1, slow 0.

**What the Captain would notice:** when a crew member is given the id of another department's thread, the answer now quotes that thread instead of saying that it cannot be found. Notices, unread counts and direct messages stay as they are.

## 11. What this does not change

Who may post, membership and notices, the DM rule (members and authors), the HXI's Ward Room routes, secret masking, Ship's Records and their classification, visiting officers (still refused), `tools/event_log_access.py`, `cross_agent_recall_enabled`, the archive and its bounds, and any setting.

**The incomplete-search warning (review round 1, F1; P2, injected-only, older than this change; recorded).** The lookup decides whether a scan (live, or of the archive) was complete before it filters that scan's matches by visibility, and adds a warning to its reply, "not found" included, when one was not. A scan is incomplete when a raw-match bound is reached (the live thread query, the live post query and the archive scan each have their own), or when the archive is not known or not read in full. Some of this depends on the reference asked for: a reached bound does, and so does a whole archive line (ended by a newline, within the size cap) that is not a valid record, which counts only when it holds an id that starts with the reference. A hidden reference and a missing one can therefore differ by that warning, as they could before this change.

What is hidden has narrowed. Before this change it was a record outside a DM when the asker was not a member of its channel, and a DM record when the asker was neither a member of that DM nor an author of the thread or of a post in it. For anyone aboard only the second kind is left. A record of a channel that no longer exists is hidden from everyone, before and after.

The service makes its thread and post ids with uuid4, and normal use is not expected to reach a bound. That is an operating assumption, not a guarantee: uuid4 does not limit how many ids share a prefix, and the archive reader takes the ids in the JSONL files as they stand. The repair goes to the follow-up issue.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `83841b07e64d5f436ce621e67325c7904cc89742`)

| Claim | Evidence |
|---|---|
| The rule, and what an asker id must be | `ward_room/lookup.py:764-777`, `:792-803` |
| The one caller; the asker comes from the context; the masking | `service.py:477-485`; `cognitive/sub_tasks/query.py:441-457` |
| An agent's channels by membership | `ward_room/channels.py:147-181` |
| Every DM has the type `dm` | `ward_room/channels.py:46-53`, `:269-286` |
| Startup subscribes every crew agent | `startup/communication.py:568-589` |
| The records gate | `knowledge/records_store.py:1627-1646` |
| A DM's author reads it without a membership row | `tests/test_ad1347_s4_ward_room_lookup.py:231-242` |
| Captain DM channels made with `create_channel` get no membership rows; the generic call subscribes both parties | `proactive.py:5150`, `capability_request_notifier.py:116`, `task_completion_notifier.py:129`; `ward_room/channels.py:183-225`, `:283-286` |
| The raw-match bounds, one for each live query and one for the archive scan | `ward_room/lookup.py:54`, `:243-251`, `:366-367` |
| An archive that is not known makes the search incomplete, for a missing reference too | `ward_room/lookup.py:326-327`; `tests/test_ad1347_s4_ward_room_lookup.py:389-399` |
| A whole archive line that is not a valid record counts only when it holds an id that starts with the reference | `ward_room/lookup.py:351-364` |
| Each scan's completeness is judged before its matches are filtered by visibility, and the warning is added to any reply | `ward_room/lookup.py:511`, `:779-790` |
| Thread and post ids are made with uuid4 | `ward_room/threads.py:574`, `ward_room/messages.py:243` |
| The tests that hold the old rule | section 2.4's lines |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Ward Room records carry no classification | Grep `classification\|clearance` in `src/probos/ward_room` | nothing | yes |
| AD-679's router is not used on this path | read `startup/finalize.py:4894-4898` | built, and recorded there as not invoked (BF-927) | yes |
| Nothing else builds the lookup or its channel reader | Grep `WardRoomRecordLookup\(\|ChannelReader` in `*.py` | the class, the protocol, `service.py:479` | yes: the protocol's new method needs no other change |
| No writer makes a DM channel of another type | BF-923's docstring (`channels.py:49-52`) and its list of writers | `dm` in all four | yes; the three Captain-DM writers were read in the round 2 repair (`proactive.py:5150-5153`, `capability_request_notifier.py:116-119`, `task_completion_notifier.py:129-132`) |

## 15. Prior Art and Blind Spots

No outside search: the Captain gave the rule, and the epic's proposal (first comment of #2310) holds the research. BF-923 already treats every channel that is not a DM as open to the crew.

- **Membership was the identity check.** Found by reading, not named in the issue; `_aboard` and three cases of T-1 answer it.
- **More matches, more often.** A reader now counts records of all open channels, so 8 characters of an id can match twice where they matched once. The answer then lists both, as today, and longer ids still settle it.
- **A record of a channel that no longer exists** stays invisible to everyone, as before.
- **Private talk in an open channel.** Crew who used a department channel as if it were private can now be read by others. That is the Captain's rule; whether the crew are told is his to say. Considered, deferred: a line in the crew's orientation with #2318.
