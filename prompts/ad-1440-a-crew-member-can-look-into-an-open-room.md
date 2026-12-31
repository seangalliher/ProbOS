# AD-1440: a crew member can look into an open Ward Room channel and see its newest threads

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Amended 2026-12-31**, after the first build: G4 showed a census row that the draft had read wrongly, so T-5 is added; no other block, no case and no mutant changed. **Amended again 2026-12-31**, after review round 1: section 2.5 decides its five findings, and S-1, S-3, S-5, S-7, T-1, the mutants and the claims follow it. **Amended a third time 2026-12-31**, after review round 2: the claims about requests and about the 3,000 say what they rest on, and T-1 gains one assertion; no other executable line changed (section 2.5). The build of round 1 stood on commit `bd997892df5f0cc21c2659dd952ceb0ff0b79aaf`; between it and the base below no file of C1 changed. **Owning issue:** #2338 (part of the epic #2310). **This change ends it (section 9).**
**Dependencies:** AD-1437 (#2315), AD-1438 (#2311), BF-1174 (#2312) and BF-1180 (#2337), merged and in the base. **Base:** `origin/main`, commit `9a9603aaea7dfa3cb96e788f9cd0e3836b407612`, tree `6dafa0a5c315ff5d2011c7c70e6d109f74c6c9ae` (2026-12-31). SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1440, reserved by the orchestrator (ceiling AD-1439, held by #2344). An enhancement, so an AD.
**Kind:** one slice. Seven changed source files, one hand-edited document, two generated documents, one new test file, four changed test files, one setting (off). **Size:** 30 edit blocks in `src/`, 4 in `docs/`, 4 in existing tests, 2 tracker blocks, 1 new test file (18 test functions, 27 cases).

Design: holds: `WardRoomRecordLookup._visible` is the one place that decides who may read a Ward Room record, and it takes any candidate that names a channel. The listing asks it about the room itself and does not edit it, so the two answers cannot drift apart. The look takes the place of the one lookup that a think may already make, so it adds no step beyond that one, and the look itself makes no model call. The findings of review round 1 are a log line, a bound, a wording and the reach of a test; none of them traces back to this choice.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Since AD-1437 any crew member may read any thread or post outside a direct message, if it already has the id. Nothing tells it which ids there are. A crew member sees the activity of its own channels only, so a department it does not belong to is open in name and shut in practice.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

It holds. Each claim of the issue, on the base:

| Claim | Holds? | Evidence |
|---|---|---|
| `ward_room/lookup.py` gives one thread or post by id, under AD-1437's rule | yes | `lookup.py:200-205` (an id only), `:813-839` |
| `browse_threads` and `GET /activity` list threads across channels and are the HXI's route | yes, and more: `browse_threads` also serves four internal readers (`behavioral_metrics.py:140`, `dreaming.py:2497`, `emergence_metrics.py:390`, `social_memory.py:102`) | `ward_room/service.py:414-420`; `routers/wardroom.py:438-451` |
| No crew path to a listing | yes | section 14 |

**What the issue does not say.**

- `browse_threads` with named channels checks no visibility, and `list_threads` and `browse_threads` both select whole bodies. Neither fits here.
- `ward_room_lookup` is an action in the two ANALYZE prompts and no tool. It runs only when the think also intends a post, a reply, an endorsement or a DM (`cognitive_agent.py:6911`), and once per think (`:6225`). A look has the same two limits. So a crew member cannot look and stay silent, and it cannot look and open in the same think.
- What a look showed is in the prompt of that one think. A later think opens a thread by its id if the crew member wrote the id down, in its post or in a memory of it.

### 2.2 The design

**Question 1: where the listing lives, how it reuses the rule, what a room is.** Ranked:

1. **Chosen: a method of the same class, `WardRoomRecordLookup.list_room`, which asks `_visible` about a stand-in record for the room.** The stand-in names the channel, an empty author and no participants. The rule is not edited, so every answer of the lookup stays as it is.
2. Split the channel part of `_visible` into a function that both call. It is the tidier shape, and it edits a rule that a review has settled, for no difference in behaviour.
3. `browse_threads` with the room's id. No visibility check, whole bodies, and an internal reader's defaults.
4. A second check beside the listing. The issue rules it out.

**A room is a channel that is not a direct message and not archived, asked for by its name.** A leading `#`, letter case and extra spaces do not matter. A channel id is not taken: it looks like a record id and goes to the lookup by id, as today. **Never listable:** a direct message, also for its two members; an archived channel. The Ward Room has no other private or restricted kind today (`ward_room/channels.py:46-53`). A name that is missing, a direct message, an archived room, and a room the asker may not read all get the same words, so the answer does not say which it was.

**Question 2: what a listing returns.** Ranked:

1. **Chosen: for each thread the first 8 characters of its id, the author, when it was opened, its last activity, its reply count and its title cut to 80 characters.** The author's name is cut to 24 characters. No post text. The title is what makes a list worth reading, and it is what the lookup's own list of several matches shows today.
2. The four fields of the issue only. Ids without a title give a crew member nothing to choose by.
3. The first line of each opening post as well. It is content of a room the asker did not open, up to 12 times in one prompt.

| Question | Answer |
|---|---|
| Bound | 12 threads. It is the default and the hard maximum: there is no argument for it |
| Order | `last_activity`, newest first, then `id`. A post raises `last_activity` (`ward_room/messages.py:256`) |
| Not listed | "Not listed: N", from a count in the same SELECT, so list and count are of one moment |
| Age | the two stored times in UTC. A relative age would count a stasis (BF-1018), and the prompt that reads the list has the present time |
| Frame | one line of the lookup's kind: quoted as stored, not your memory, not a verdict. Each line names its author. COMPOSE puts the list under its own heading |
| Masking | title, author name and id, and the room's name go through the lookup's own `masked_lookup`, whole, before anything is cut |
| Retention | live threads only. A pruned thread is in neither the list nor the count, and still opens by its id |
| Then | the 8 characters go to `ward_room_lookup`, unchanged. The listed ids are noted for the content firewall as a found record's are (BF-1020 S2), so a post that cites them is not labelled |

**Question 3: where it is offered.** Ranked:

1. **Chosen: the same action and the same key.** While the setting is on, a `ward_room_lookup_ref` that is not an id is a room's name. A think makes one lookup or one look and never both, so the extra step is bounded by the check that is there.
2. A new action `ward_room_look` with its own key and dispatch. Two more JSON keys in each prompt, a second step in one think, and a row in the action table.
3. A tool. Tools belong to the agentic loop, and the chain that serves the Ward Room does not offer them.

**The setting: `ward_room.room_listing_enabled`, a strict boolean, off.** It is read once per think, in the routed chain, into the observation. The ANALYZE paragraph and the QUERY step both follow that one value, so a think that is offered a look is not answered as if the setting were off. A value in the intent's parameters is not read. Off: both ANALYZE prompts are byte for byte what they were, and a room's name is answered as a malformed id, as today. The COMPOSE prompt and EVALUATE's given text are the base's for a fresh observation; one that is used again keeps an earlier look's answer, as it keeps an earlier lookup's on the base (2.5, F5). `config/system.yaml` gets no line: off is the default.

| Document that a new setting changes | How |
|---|---|
| `docs/development/config-reference.md` | generated: `PY scripts/gen_config_reference.py` |
| `docs/development/config-facade-baseline.yaml` | generated: `PY scripts/check_config_facade.py --update-baseline` |
| `docs/development/config-profiles.yaml` | by hand (D-1): every boolean that is off by default needs a row, and `scripts/check_config_profiles.py` checks the counts. AD-1438 avoided it with a mode string; one switch needs no mode |

**Question 4: looking is not joining.** Ranked: (1) **chosen: four reads and nothing else, held by a test that compares every row of every table and every emitted event;** (2) the same with a list of forbidden calls: it misses the write that nobody thought of.

| Read | Writes? |
|---|---|
| `ChannelManager.list_channels()`: all channels, to find the name | no (`channels.py:147-181`) |
| `ChannelManager.get_channel` in `_visible` | no |
| `ChannelManager.list_channels(asker)` in `_aboard` | no |
| one SELECT on `threads` | no |

The read position moves in `update_last_seen`, which this does not call (BF-1174). It does not use `get_unread_counts` or the router. One thing changes in memory: the ids noted for the firewall, for an hour, as for a found record.

**Question 5: the measure of #1972.** That epic asks for the cost first, because reactions were most of the ship's model calls. Ranked:

1. **Chosen: the cost of one look is held by tests, the use is one log line per look, and both are stated to the Captain (section 9).**
2. A counter with a route. A new surface to answer what one search in the log answers.
3. A shadow mode that offers it and throws the answer away. It costs the same prompt text and tells the crew something false.

| Cost while on | Value | Held by |
|---|---|---|
| Model calls of the look itself | 0 | a test runs the whole chain, all five kinds of step, and counts the requests of three thinks with one draft that cites no id: with no lookup, with a lookup by id and with a look. 4, 4 and 4 at trust 0.9, where EVALUATE and REFLECT ask the model; 2, 2 and 2 at trust 0.5, where the chain's low band leaves those two calls out |
| Steps per look | 1 QUERY step, in place of a lookup by id | the same test compares the names of the steps that ran |
| Text in every ANALYZE prompt of a routed think | one paragraph and five words, about 420 characters | a test: at most 450 |
| Text in the COMPOSE prompt of a think that looked | at most 3,000 characters while no count in the list has more than ten digits | a test with a full list whose names and titles are all over their bounds and whose reply counts have ten digits |

**The arithmetic of the 3,000.** Heading and framing 211. The list's own first line 99, its count line 135 and the last line 13, plus the digits of the count twice. Twelve thread lines of 171 with a title of 80, plus an author of 24 and the digits of the reply count. Fourteen line ends. While no count has more than ten digits that is 211 + 99 + 145 + 23 + 12 * 205 + 14 = 2,952. **Why that premise is accepted:** the Ward Room starts a thread's reply count at 0 and adds 1 for each post, and nothing else in the product writes it (section 14). The column has no limit of its own: an injected count of nineteen digits in each line gives about 3,043 characters, and only the renderer's 12,000 stops a longer one. That goes to #2333.

**What the count of requests does not say.** 4 and 2 are the counts for a draft that cites no id and that EVALUATE approves, with the chain's exemptions as they are. Cited ids can change the count. At trust 0.9 a draft that cites two ids the list gave goes on to the model calls of EVALUATE and REFLECT (4 requests); after a miss EVALUATE stops the same draft before its call, and REFLECT then asks nothing (2). The case of the draft holds both.

**What cannot be measured before it is on:** how often the crew looks, and whether it posts more because of it. The log line `AD-1440: Ward Room look by` counts the first; the Captain can compare the second.

**Question 6: AD-1440, one slice.** The method without the offer would be code that nothing reaches, and the offer without the method cannot run.

**Heavier designs left out:** search in a room, a next page, a list of rooms, a listing of the archive, a relative age that leaves out a stasis. None is in the issue.

### 2.3 Out of scope, and the room that is left

- **#2318 (open rooms).** It names this listing as one of its two reads. A crew member that asks for a wrong name gets no list of names; the paragraph names two rooms and the crew knows the departments. Listing the rooms belongs there.
- **Looking without a post, and a look and an open in one think.** Both are limits of `ward_room_lookup` and need a decision about the number of steps (#1972). One line on #2310.
- **The direct message chain and the single call.** They do not offer `ward_room_lookup` today, so they do not offer this.
- **A visiting officer.** It is refused, as for a lookup by id.

### 2.4 Consumers and tests

| Consumer | Effect |
|---|---|
| ANALYZE (the thread and the situation prompt) | one paragraph, and five words in the definition of `ward_room_lookup_ref`, while on; nothing while off |
| the QUERY step `ward_room_lookup` | a branch for a reference that is no id, only while on; an offset sent with a room's name is not read |
| COMPOSE | its own heading for a list; the heading for a record is unchanged |
| EVALUATE's grounding (BF-922) | the list counts as given text, as a found record does; a miss does not, because it repeats what the model asked for |
| the content firewall (AD-529) | ids that a look listed are grounded for its reader for an hour |
| `LookupResult` | one more field with a default, two more outcomes |
| the settings' censuses | three existing tests name the new field (T-2 to T-4) |
| the census of the Ward Room's hand-offs, `tests/test_ad1346_admission_store_writes.py` | it names the function that hands `_messages` to `WardRoomRecordLookup`. S-2 moves that call from `lookup_record` to `_record_lookup`, so one row changes its function (T-5) |

**Why the census row moves and the code does not.** Ranked: (1) **chosen: T-5.** One call still hands the sub-store on, for both readers. The census stays an exact set of two rows, with the same callee and attribute, and its check that the callee's module names none of the four write methods stays as it is. (2) A second construction in `list_room`: the row for `lookup_record` stays, a third row comes in, "the two calls" is false in two places of that file, and the same four arguments stand twice. (3) One public method for both reads, so that the call stays in `lookup_record`: it spares a test row and makes one method mean two things; S-2, S-3 and two mutants would change. (4) One lookup object built in `start` and kept: its handles would outlive a stop, and the row changes all the same.

**Read for this and unchanged:** `tests/test_ad1437_crew_read_open_channels.py`; `tests/test_ad1347_s4_chain_lookup.py`, whose stand-in Ward Room has `lookup_record` only: it is still what an id reaches. Neither names the function that builds the lookup.

### 2.5 The findings of review rounds 1 and 2

All five of round 1 (F1 to F5) hold on the candidate it reviewed.

**F1, an offset made the BF-1020 S2 log line repeat the asked name. Decided: a room has no sections, so the step reads no offset for it.** The step decides once whether the reference is a room's name and sets the offset to 0 if it is, before it asks the Ward Room, so a miss and a missing Ward Room are covered too. While the setting is on, that line is then written for ids only. Rejected: masking the name in that line. It changes the base's line while the setting is off, and it keeps a line about sections for a list that has none. While the setting is off the line is the base's, with whatever the model sent; that is for #2333.

**F2, a long author's name broke the 3,000. Ranked:** (1) **chosen: the shown author is cut to 24 characters after masking,** as title and room are cut to 80. The arithmetic is in question 5. It also puts a name with a line break on one line. Only a listing reaches the code, so nothing changes while off; undoing it is one constant. (2) State the true ceiling, 12,000 (`MAX_RENDER_CHARS`). Correct and free, but one long name then costs four times the text the Captain is told to expect, and the cut at 12,000 drops ids and the count. (3) Drop whole lines until the text fits. The list would then hold fewer threads than its count line says, or need a second pass.

**F3, the cost evidence stopped at COMPOSE. Ranked:** (1) **chosen: the real EVALUATE and REFLECT handlers and the real sub-task settings are in the rig, every step that runs is recorded by name, and a draft that cites listed ids goes through EVALUATE.** Both handlers take a model client and a runtime, as COMPOSE does, and BF-922's file already runs them with this runtime, so the measured think is the whole chain. Its stand-in for trust must be given: without one the score is 0.5, the low band, and both leave their model calls out, which would have hidden the second half of the cost. (2) Narrow the claims to COMPOSE and drive `composer_world_text` alone. Cheaper, and it leaves the figure the Captain asked for unmeasured. (3) Both rigs side by side: two sets of numbers for one claim.

**F4, the prompt that offers a look still said "id only". Decided: the paragraph names itself as the exception to that rule, and the definition of `ward_room_lookup_ref` gets the words ", or an open channel's name".** Both come from the one value, so the text while off stays the base's. Rejected: the paragraph alone, which leaves a definition further down that contradicts it; two complete templates, which would drift apart.

**F5, an observation that is used again keeps an earlier answer after the setting is turned off. Recorded, not repaired here.** The lookup by id does the same on the base, the review reached it only by handing the chain a kept observation, and it goes to #2333. The claims about "off" now say what holds for a fresh observation.

**Round 2: three claims, no production behaviour.** All three hold. The requests are equal for a draft that cites no id, not for every draft; the case of the draft now holds the other count too. The 3,000 rests on counts of at most ten digits, and each place that gives it says so; a bound without that premise goes to #2333. The length of the full list was filled in as 2,936 and is 2,935 by count; a length that a run is to give is no longer filled in.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-7, D-1 and T-1 to T-5, and the two generated documents, subject `AD-1440: a crew member can look into an open Ward Room channel (#2338)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2338.`

**Generated documents, after the blocks of C1:** `PY scripts/gen_config_reference.py`, then `PY scripts/check_config_facade.py --update-baseline`. Expected: one new row in the reference; in the baseline one new field, the digests of `WardRoomConfig` and `SystemConfig`, and the count of fields. Anything else in that diff is a stop.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 to T-5, that needs a change to pass; an import cycle.

### S-1: `src/probos/ward_room/lookup.py` (15 blocks)

S-1.1, the module's docstring (base `:22`).

SEARCH:
```python
A search that stops at a bound says so. Read-only: it writes nothing and emits no event.
```
REPLACE:
```python
A search that stops at a bound says so. Read-only: it writes nothing and emits no event.

AD-1440 (#2338): ``list_room`` lists the newest live threads of one room by the room's name: id, author, times, reply
count and title, and no post text. A room is a channel that is neither a DM nor archived. ``_visible`` decides about
the room as it decides about a record in it. At most ``MAX_ROOM_THREADS`` are listed, and the rest are counted.
```

S-1.2, the bound (base `:57`).

SEARCH:
```python
MAX_LISTED = 4
```
REPLACE:
```python
MAX_LISTED = 4
#: AD-1440 (#2338): threads of a room one look lists; no caller can ask for more.
MAX_ROOM_THREADS = 12
#: AD-1440: characters of an author's name in that list. With 80 for the room's name and for each title, a full list
#: under COMPOSE's heading is at most 2,952 characters while no count in it has more than ten digits.
MAX_ROOM_AUTHOR_CHARS = 24
```

S-1.3, two outcomes (base `:79`).

SEARCH:
```python
LOOKUP_UNAVAILABLE = "unavailable"
```
REPLACE:
```python
LOOKUP_UNAVAILABLE = "unavailable"
LOOKUP_LISTED = "listed"  # AD-1440: a room's threads
LOOKUP_NO_ROOM = "no_room"  # AD-1440: no such room, or none this asker may look into; the two read the same
```

S-1.4 (base `:82`).

SEARCH:
```python
    LOOKUP_INVALID_REF, LOOKUP_REFUSED, LOOKUP_UNAVAILABLE,
```
REPLACE:
```python
    LOOKUP_INVALID_REF, LOOKUP_REFUSED, LOOKUP_UNAVAILABLE,
    LOOKUP_LISTED, LOOKUP_NO_ROOM,
```

S-1.5 (base `:88`).

SEARCH:
```python
KIND_POST = "post"
```
REPLACE:
```python
KIND_POST = "post"
KIND_ROOM = "room"  # AD-1440: what the visibility check is asked about for a look
```

S-1.6, the SELECT and the frame (base `:121`).

SEARCH:
```python
_RENDER_STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
```
REPLACE:
```python
_RENDER_STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
# AD-1440 (#2338): the threads and their count in one statement, so both are of one moment. No body is read.
_ROOM_THREADS_SQL = (
    "SELECT id, author_id, author_callsign, title, created_at, last_activity, reply_count, COUNT(*) OVER () "
    "FROM threads WHERE channel_id = ? ORDER BY last_activity DESC, id LIMIT ?"
)
_ROOM_FRAME = "Threads of an open Ward Room channel, quoted as stored. They are not your memory and not a verdict."
```

S-1.7, the two types (base `:166-167`).

SEARCH:
```python
@dataclass(frozen=True)
class LookupResult:
```
REPLACE:
```python
@dataclass(frozen=True)
class RoomThread:
    """AD-1440 (#2338): one live thread as a look lists it, without any post text."""

    thread_id: str
    author_id: str
    author_callsign: str
    title: str
    created_at: float | None
    last_activity: float | None
    reply_count: int


@dataclass(frozen=True)
class RoomListing:
    """AD-1440: a room's newest threads, at most ``MAX_ROOM_THREADS``, and how many live threads the room holds."""

    channel_name: str
    threads: tuple[RoomThread, ...]
    total: int


@dataclass(frozen=True)
class LookupResult:
```

S-1.8, the field (base `:173-175`).

SEARCH:
```python
    complete: bool = True

    def __post_init__(self) -> None:
```
REPLACE:
```python
    complete: bool = True
    listing: RoomListing | None = None  # AD-1440: what a look into a room found

    def __post_init__(self) -> None:
```

S-1.9 (base `:183`).

SEARCH:
```python
            raise ValueError("AD-1347: only a found or ambiguous lookup holds matches")
```
REPLACE:
```python
            raise ValueError("AD-1347: only a found or ambiguous lookup holds matches")
        if (self.outcome == LOOKUP_LISTED) != (self.listing is not None):
            raise ValueError("AD-1440: a listed lookup, and no other, holds a listing")
```

S-1.10, the read, the name and the stand-in (base `:318`).

SEARCH:
```python
def scan_archive(archive_dir: Any, ref: str) -> tuple[list[LookupCandidate], bool]:
```
REPLACE:
```python
async def live_room_threads(db: Any, channel_id: str) -> tuple[tuple[RoomThread, ...], int]:
    """AD-1440 (#2338): a channel's threads with the newest activity, and how many it holds. No visibility check."""
    async with db.execute(_ROOM_THREADS_SQL, (channel_id, MAX_ROOM_THREADS)) as cursor:
        rows = [row async for row in cursor]
    threads = tuple(
        RoomThread(
            thread_id=_text(row[0]),
            author_id=_text(row[1]),
            author_callsign=_text(row[2]),
            title=_text(row[3]),
            created_at=_number(row[4]),
            last_activity=_number(row[5]),
            reply_count=int(row[6] or 0),
        )
        for row in rows
    )
    return threads, int(rows[0][7]) if rows else 0


def _room_name(text: str) -> str:
    """AD-1440: a channel's name as names are compared: no leading ``#``, single spaces, one letter case."""
    return " ".join(text.split()).lstrip("#").strip().casefold()


def _room_candidate(channel_id: str) -> LookupCandidate:
    """AD-1440: the room itself, as ``_visible`` is asked about it: a record in it that nobody wrote."""
    return LookupCandidate(
        kind=KIND_ROOM, source=SOURCE_LIVE, thread_id="", channel_id=channel_id, title="", author_id="",
        author_callsign="", body="", created_at=None, posts=(), participants=frozenset(), post_count=0,
    )


def room_listing_enabled(runtime: Any) -> bool:
    """AD-1440 (#2338): whether a think may look into a room. Only a literal True counts; no runtime or setting is off."""
    config = getattr(getattr(runtime, "config", None), "ward_room", None)
    return getattr(config, "room_listing_enabled", False) is True


def scan_archive(archive_dir: Any, ref: str) -> tuple[list[LookupCandidate], bool]:
```

S-1.11, masking (base `:502`).

SEARCH:
```python
    return replace(result, ref=ref, matches=listed + result.matches[MAX_LISTED:])
```
REPLACE:
```python
    listing = result.listing
    if listing is not None:  # AD-1440 (#2338): a room's name and its threads' titles and authors, by the same rule
        listing = replace(
            listing,
            channel_name=shown(listing.channel_name),
            threads=tuple(
                replace(
                    thread,
                    author_id=shown(thread.author_id),
                    author_callsign=shown(thread.author_callsign),
                    title=shown(thread.title),
                )
                for thread in listing.threads
            ),
        )
    return replace(result, ref=ref, matches=listed + result.matches[MAX_LISTED:], listing=listing)
```

S-1.12, the text (base `:528`).

SEARCH:
```python
    elif result.outcome == LOOKUP_REFUSED:
```
REPLACE:
```python
    elif result.outcome == LOOKUP_LISTED and result.listing is not None:
        text = "\n".join(_listing_lines(result.listing))
    elif result.outcome == LOOKUP_NO_ROOM:  # AD-1440: the same words for a DM, an archived room and a missing one
        text = (
            f"'{result.ref}' is neither a Ward Room id (8 to 36 characters, such as 51d91a7d) nor an open room you can "
            "look into, such as #Engineering."
        )
    elif result.outcome == LOOKUP_REFUSED:
```

S-1.13 (base `:539`).

SEARCH:
```python
def _match_lines(match: LookupMatch, offset: int | None) -> list[str]:
```
REPLACE:
```python
def _listing_lines(listing: RoomListing) -> list[str]:
    """AD-1440 (#2338): a room's threads, one line each: the id's first 8 characters, who, when, replies, title."""
    room = f"#{_clip(listing.channel_name, 80)}"
    if not listing.threads:
        return [_ROOM_FRAME, f"{room} has no live threads."]
    lines = [
        _ROOM_FRAME,
        f"Live threads in {room}: {listing.total}. Listed, newest activity first: {len(listing.threads)}.",
    ]
    for thread in listing.threads:
        author = _clip(_who(thread.author_callsign, thread.author_id), MAX_ROOM_AUTHOR_CHARS)
        lines.append(
            f"- [{thread.thread_id[:8]}] {author}, "
            f"opened {_utc(thread.created_at)}, last activity {_utc(thread.last_activity)}, "
            f"replies: {thread.reply_count}: {_clip(thread.title, 80)}"
        )
    more = listing.total - len(listing.threads)
    if more > 0:
        lines.append(f"Not listed: {more}.")
    return lines


def _match_lines(match: LookupMatch, offset: int | None) -> list[str]:
```

S-1.14, the ids a look gives (base `:648-651`).

SEARCH:
```python
    the first lists no replies: each is a record of the same thread that the visibility check returned. Every other
    outcome gives nothing, the ambiguous one included.
    """
    if result.outcome != LOOKUP_FOUND or not result.matches:
```
REPLACE:
```python
    the first lists no replies: each is a record of the same thread that the visibility check returned. A look into a
    room gives the ids of the threads it listed (AD-1440). Every other outcome gives nothing, the ambiguous one included.
    """
    if result.listing is not None:
        return tuple(f"thread {thread.thread_id}" for thread in result.listing.threads)
    if result.outcome != LOOKUP_FOUND or not result.matches:
```

S-1.15, the look (base `:785`).

SEARCH:
```python
    def _requester(self, requester_id: object) -> str | None:
```
REPLACE:
```python
    async def list_room(self, requester_id: object, room: object) -> LookupResult:
        """AD-1440 (#2338): the newest live threads of the room ``room`` names, if ``requester_id`` may read them.

        It asks ``_visible``, the rule of ``lookup``, about the room. Four reads and no write: nobody becomes a member,
        no read position moves and nothing is emitted. A bad input is a typed outcome, never a raise.
        """
        asker = self._requester(requester_id)
        asked = room if isinstance(room, str) else ""
        ref = _clip(asked, MAX_REF_CHARS + 4)
        channel: Any = None
        if asker is None:
            result = LookupResult(LOOKUP_REFUSED, "")
        elif self._db is None or self._channels is None or self._members is None:
            result = LookupResult(LOOKUP_UNAVAILABLE, ref)
        else:
            channel = await self._open_room(asked)
            visible = await self._visible(asker, [_room_candidate(channel.id)]) if channel is not None else []
            if visible:
                threads, total = await live_room_threads(self._db, channel.id)
                result = LookupResult(LOOKUP_LISTED, ref, listing=RoomListing(visible[0].channel_name, threads, total))
            else:
                result = LookupResult(LOOKUP_NO_ROOM, ref)
        listing = result.listing
        # The one count of looks (#1972). It has the room's id and never the text that was asked for.
        logger.info(
            "AD-1440: Ward Room look by %s: %s (room %s, %d of %d threads listed)",
            asker or "<refused>", result.outcome, channel.id if listing is not None else "-",
            len(listing.threads) if listing is not None else 0, listing.total if listing is not None else 0,
        )
        return result

    async def _open_room(self, asked: str) -> Any | None:
        """The channel ``asked`` names, neither a DM nor archived; the oldest when two names compare equal."""
        name = _room_name(asked)
        if not name:
            return None
        for channel in await self._channels.list_channels():
            if channel.channel_type != _DM_CHANNEL_TYPE and not channel.archived and _room_name(channel.name) == name:
                return channel
        return None

    def _requester(self, requester_id: object) -> str | None:
```

### S-2: `src/probos/ward_room/service.py` (1 block)

Base `:493-499`.

SEARCH:
```python
        lookup = WardRoomRecordLookup(
            db=self._db, channels=self._channels, members=self._messages,
            identity_registry=self._identity_registry,
        )
        result = await lookup.lookup(requester_id, ref, archive_dir=self._archive_dir)
        self._lookup_grounding.note(requester_id, lookup_grounding(result))  # BF-1020 S2: for this reader's posts
        return result
```
REPLACE:
```python
        result = await self._record_lookup().lookup(requester_id, ref, archive_dir=self._archive_dir)
        self._lookup_grounding.note(requester_id, lookup_grounding(result))  # BF-1020 S2: for this reader's posts
        return result

    async def list_room(self, requester_id: str, room: str) -> LookupResult:
        """AD-1440 (#2338): the newest threads of an open room by its name, as ``requester_id`` may see them. Reads only."""
        result = await self._record_lookup().list_room(requester_id, room)
        self._lookup_grounding.note(requester_id, lookup_grounding(result))  # the ids it listed, for this reader's posts
        return result

    def _record_lookup(self) -> WardRoomRecordLookup:
        return WardRoomRecordLookup(
            db=self._db, channels=self._channels, members=self._messages,
            identity_registry=self._identity_registry,
        )
```

### S-3: `src/probos/cognitive/sub_tasks/query.py` (3 blocks)

S-3.1, the docstring (base `:426`).

SEARCH:
```python
    decides what the agent may see. Returns
```
REPLACE:
```python
    decides what the agent may see. AD-1440 (#2338): while ``_ward_room_rooms_offered`` is
    True, a reference that is not an id is a room's name, and the answer is that room's
    newest threads, for which no offset is read; the switch too is read from the context
    only. Returns
```

S-3.2, the import and the offset (base `:436-439`).

SEARCH:
```python
    from probos.ward_room.lookup import LOOKUP_UNAVAILABLE, LookupResult, masked_lookup, parse_offset, render_lookup

    # BF-1020 S2 (#1931): the section ANALYZE asked for, from the context only (never ``params``).
    offset = parse_offset(context.get("ward_room_lookup_offset"))
```
REPLACE:
```python
    from probos.ward_room.lookup import (
        LOOKUP_UNAVAILABLE,
        LookupResult,
        masked_lookup,
        normalize_ref,
        parse_offset,
        render_lookup,
    )

    # AD-1440 (#2338): not an id, so a room's name. A list has no sections, so an offset sent with it is not read, and
    # the BF-1020 S2 line below, which repeats the reference, is not reached for a name the model gave.
    a_room = context.get("_ward_room_rooms_offered") is True and normalize_ref(ref) is None
    # BF-1020 S2 (#1931): the section ANALYZE asked for, from the context only (never ``params``).
    offset = 0 if a_room else parse_offset(context.get("ward_room_lookup_offset"))
```

S-3.3 (base `:447`).

SEARCH:
```python
            result = await ward_room.lookup_record(requester, ref)
```
REPLACE:
```python
            if a_room:
                result = await ward_room.list_room(requester, ref)
            else:
                result = await ward_room.lookup_record(requester, ref)
```

### S-4: `src/probos/cognitive/cognitive_agent.py` (1 block)

Base `:6777`, in the routed chain. The value is always assigned, so an observation that is used again carries no older value of the setting. What an earlier look answered is not removed (2.5, F5).

SEARCH:
```python
        observation["_ward_room_lookup_fired"] = False  # AD-1347 S4 (once per chain)
```
REPLACE:
```python
        observation["_ward_room_lookup_fired"] = False  # AD-1347 S4 (once per chain)
        from probos.ward_room.lookup import room_listing_enabled  # at use, as sub_tasks/query.py imports the lookup

        # AD-1440 (#2338): one answer per think; ANALYZE's paragraph and the lookup step both read it.
        observation["_ward_room_rooms_offered"] = room_listing_enabled(_rt)
```

### S-5: `src/probos/cognitive/sub_tasks/analyze.py` (5 blocks)

S-5.1 (base `:56`).

SEARCH:
```python
def _build_thread_analysis_prompt(
```
REPLACE:
```python
def _format_room_look(context: dict) -> str:
    """AD-1440 (#2338): the lines that offer a look into an open room, or "" while the setting is off."""
    if context.get("_ward_room_rooms_offered") is not True:
        return ""
    return (
        "   One exception to the id rule: to see what is in an open Ward Room channel, member or\n"
        "   not, add \"ward_room_lookup\" the same way and give the channel's name, such as\n"
        "   \"#Engineering\" or \"#All Hands\", as ward_room_lookup_ref in place of the id. You\n"
        "   get its newest threads with their ids; a later turn can read one by its id. Looking\n"
        "   makes you no member and sends no notice. (AD-1440)\n"
    )


def _room_ref_words(context: dict) -> str:
    """AD-1440: what the definition of ward_room_lookup_ref adds to "the thread or post id"; "" while off."""
    return ", or an open channel's name" if context.get("_ward_room_rooms_offered") is True else ""


def _build_thread_analysis_prompt(
```

S-5.2, the thread prompt (base `:196`).

SEARCH:
```python
        f"   then provide ward_room_lookup_ref below. (AD-1347)\n"
```
REPLACE:
```python
        f"   then provide ward_room_lookup_ref below. (AD-1347)\n"
        f"{_format_room_look(context)}"
```

S-5.3, the situation prompt (base `:423`).

SEARCH:
```python
        "   use it, then provide ward_room_lookup_ref below. (AD-1347)\n"
```
REPLACE:
```python
        "   use it, then provide ward_room_lookup_ref below. (AD-1347)\n"
        f"{_format_room_look(context)}"
```

S-5.4, the field's definition in the thread prompt (base `:227`, the f-string).

SEARCH:
```python
        f"   \"ward_room_lookup\", the thread or post id. Omit or set to null\n"
```
REPLACE:
```python
        f"   \"ward_room_lookup\", the thread or post id{_room_ref_words(context)}. Omit or set to null\n"
```

S-5.5, the same in the situation prompt (base `:457`, the plain string, which becomes an f-string; it holds no brace).

SEARCH:
```python
        "   \"ward_room_lookup\", the thread or post id. Omit or set to null\n"
```
REPLACE:
```python
        f"   \"ward_room_lookup\", the thread or post id{_room_ref_words(context)}. Omit or set to null\n"
```

### S-6: `src/probos/cognitive/sub_tasks/compose.py` (4 blocks)

S-6.1, the heading (base `:512-513`).

SEARCH:
```python
    _wr_lookup = context.get("_ward_room_lookup_context", "")
    if _wr_lookup:
```
REPLACE:
```python
    _wr_lookup = context.get("_ward_room_lookup_context", "")
    from probos.ward_room.lookup import LOOKUP_LISTED  # at use, as query.py imports it

    if _wr_lookup and context.get("_ward_room_lookup_outcome") == LOOKUP_LISTED:  # AD-1440 (#2338)
        parts.append(
            "## Ward Room (an open room you looked into)\n\n"
            "You asked what is in this room. The list is quoted as stored; cite it as the "
            "Ward Room's list, not as your memory. To read a thread, look its id up in a later turn.\n\n"
            + _wr_lookup
        )
    elif _wr_lookup:
```

S-6.2, the docstring of `composer_world_text` (base `:595`).

SEARCH:
```python
    record outcome (found; ambiguous, whose reference starts every listed id): a failed
```
REPLACE:
```python
    record outcome (found; ambiguous, whose reference starts every listed id) and for a
    room's list (listed, AD-1440), whose ids the Ward Room gave: a failed
```

S-6.3 (base `:601`).

SEARCH:
```python
    from probos.ward_room.lookup import LOOKUP_AMBIGUOUS, LOOKUP_FOUND  # at use, as query.py imports it
```
REPLACE:
```python
    from probos.ward_room.lookup import LOOKUP_AMBIGUOUS, LOOKUP_FOUND, LOOKUP_LISTED  # at use, as query.py imports it
```

S-6.4 (base `:604`).

SEARCH:
```python
    if context.get("_ward_room_lookup_outcome") not in (LOOKUP_FOUND, LOOKUP_AMBIGUOUS):
```
REPLACE:
```python
    if context.get("_ward_room_lookup_outcome") not in (LOOKUP_FOUND, LOOKUP_AMBIGUOUS, LOOKUP_LISTED):
```

### S-7: `src/probos/config_models/crew.py` (1 block)

Base `:331`, the last field of `WardRoomConfig`.

SEARCH:
```python
    message_receipts_enabled: bool = False  # AD-1229: offer agents the read-only message_receipts tool (their own DMs: delivered, replied)
```
REPLACE:
```python
    message_receipts_enabled: bool = False  # AD-1229: offer agents the read-only message_receipts tool (their own DMs: delivered, replied)
    room_listing_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1440: when on, the analysis step of a crew member's think may name an open Ward Room channel in place "
            "of a record id, and the one lookup of that think then lists the channel's newest threads. The look itself "
            "makes no model call; the thread and situation analysis prompts gain about 420 characters. Off: neither "
            "prompt offers it, and a channel name is answered as a malformed id."
        ),
    )
```

### D-1: `docs/development/config-profiles.yaml` (4 blocks, by hand)

D-1.1 (base `:15-17`).

SEARCH:
```yaml
  measured_at_commit: BF-1170 (issue 2314) turns group_chat.conversation_trust_enabled off in
    config/system.yaml, which moves one flag from the armed count to the never-armed count of AD-1379
    slice 3a (issue 1945); every other count is unchanged (that entry measured 468, 248, 220, 86 and 162)
```
REPLACE:
```yaml
  measured_at_commit: AD-1440 (issue 2338) adds ward_room.room_listing_enabled, off by default and
    armed nowhere, to the counts of BF-1170 (issue 2314); every other count is unchanged (that entry
    measured 468, 248, 220, 85 and 163)
```

D-1.2 (base `:21-22`).

SEARCH:
```yaml
  boolean_fields_reachable: 468
  default_false: 248
```
REPLACE:
```yaml
  boolean_fields_reachable: 469
  default_false: 249
```

D-1.3 (base `:25`).

SEARCH:
```yaml
  default_false_never_armed: 163
```
REPLACE:
```yaml
  default_false_never_armed: 164
```

D-1.4 (base `:561`, after the row of `ward_room.message_receipts_enabled`).

SEARCH:
```yaml
- path: music.enabled
```
REPLACE:
```yaml
- path: ward_room.room_listing_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it adds a paragraph to the thread and
    situation analysis prompts and lets the crew read into rooms it does not belong to, and it is
    the Captain's decision after he reads the measured cost on issue 2338.
    tests/test_ad1440_look_into_an_open_room.py shows that the look itself makes no model call,
    changes nothing in the Ward Room and lists no direct message, and that neither analysis
    prompt offers it while it is off.
  external_dependency: null
  requires:
  - ward_room.enabled
  conflicts_with: []
- path: music.enabled
```

### T-1: new file `tests/test_ad1440_look_into_an_open_room.py`

```python
"""AD-1440 (#2338): a crew member looks into an open Ward Room channel by its name.

A real ``WardRoomService`` over SQLite in ``tmp_path``, asked through the QUERY step's own function. Four tests run the
whole routed chain, QUERY to REFLECT, with the real handlers and settings; their stand-ins are the model client, the
runtime and its trust score. No model runs. Does not prove: how often a crew member looks, whether it posts more because
of it, or what a real model makes of the offer.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple

import aiosqlite
import pytest
from pydantic import ValidationError

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks import AnalyzeHandler, ComposeHandler, EvaluateHandler, QueryHandler, ReflectHandler
from probos.cognitive.sub_tasks.analyze import _build_situation_review_prompt, _build_thread_analysis_prompt
from probos.cognitive.sub_tasks.compose import composer_world_text
from probos.cognitive.sub_tasks.query import _query_ward_room_lookup
from probos.config import SystemConfig
from probos.config_models.crew import WardRoomConfig
from probos.types import LLMResponse
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.service import WardRoomService
from tests.test_ad1337_render_seam import _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known
from tests.test_ad1347_s4_ward_room_lookup import _Identities
from tests.test_bf922_output_grounding import _ChainRuntime
from tests.test_bf1020_s2_whole_post_lookup import LABEL, _Trust

FORGE = "forge-1"  # Engineering
LAFORGE = "laforge-1"  # Engineering
CHAPEL = "chapel-1"  # Medical
WORF = "worf-1"  # the ship-wide channel only
GUEST = "guest-1"  # a member of one DM and of nothing else
VISITOR = "0f8b6d3e-5c1a-4b7d-9e2f-3a6c8d1b4e70"
UNMAPPED = "7c2e9a14-6d3b-4f58-8a07-1b9e4d6f2c35"
VALUE = "tok-R5x8Wm2Qz6Lp4Kd9"
MARK = "(AD-1440)"
HEADING = "## Ward Room (an open room you looked into)"
ID_RULE = (  # as both ANALYZE prompts have it on the base
    '   Add "ward_room_lookup" ONLY when you need the text of one\n'
    "   Ward Room thread or post whose id you know (at least its first\n"
    '   8 characters, as in "thread 51d91a7d"), including one pruned\n'
    "   from the Ward Room. List it with the "
)
ID_FIELD = '   "ward_room_lookup", the thread or post id. Omit or set to null\n'  # as both have it on the base
NAME_TOO = ", or an open channel's name"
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


async def _look(
    ward_room: Any, reader: str, ref: str, *, offered: bool = True, masker: Any = None, offset: object = None,
) -> tuple[str, str]:
    """What the chain's lookup step answers ``reader``: the outcome and the text."""
    answer = await _query_ward_room_lookup(
        SimpleNamespace(ward_room=ward_room, secret_masker=masker),
        _SPEC,
        {
            "ward_room_lookup_ref": ref, "ward_room_lookup_offset": offset,
            "_agent_id": reader, "_ward_room_rooms_offered": offered,
        },
    )
    return answer["ward_room_lookup_outcome"], answer["ward_room_lookup"]


async def _engineering_thread(ward_room: Any, title: str = "Plasma relay", callsign: str = "Forge") -> Any:
    """A new Engineering thread by FORGE."""
    engineering = await ward_room.get_channel_by_department("engineering")
    return await ward_room.create_thread(
        engineering.id, FORGE, title, "Relay 4 is at 93 percent.", author_callsign=callsign,
    )


async def _every_row(database: Path) -> dict[str, list[str]]:
    """Every row of every table, each as text."""
    async with aiosqlite.connect(database) as db:
        names = [row[0] for row in await db.execute_fetchall("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return {
            name: sorted(repr(tuple(row)) for row in await db.execute_fetchall(f'SELECT * FROM "{name}"'))
            for name in names
        }


class _Model:
    """One answer for each step that asks, in order: ANALYZE, COMPOSE, EVALUATE, REFLECT. It keeps the user prompts."""

    def __init__(self, analysis: dict[str, Any], reply: str) -> None:
        self._answers = [
            json.dumps(analysis),
            reply,
            json.dumps({"pass": True, "score": 0.9, "criteria": {}, "recommendation": "approve"}),
            json.dumps({"output": reply, "revised": False, "reflection": ""}),
        ]
        self.prompts: list[str] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.prompts.append(request.prompt)
        return LLMResponse(
            content=self._answers.pop(0), tier="fast", model="test-model",
            prompt_tokens=5, completion_tokens=5, tokens_used=10, usage_reported=True,
        )


class _Think(NamedTuple):
    """One routed think: the user prompt of each model request, the steps that ran, the observation, the decision."""

    prompts: list[str]
    steps: list[str]
    observation: dict[str, Any]
    decision: dict[str, Any]


async def _think(
    ward_room: Any, *, setting: bool, room: str | None, trust: float = 0.9, reply: str = "Acknowledged.",
) -> _Think:
    """CHAPEL's whole routed think about a Medical thread; ``room`` is the reference ANALYZE gives, or None for none.

    At trust 0.9 EVALUATE and REFLECT each ask the model, unless EVALUATE stops the draft for ids it was not given.
    At 0.5, the chain's low band, neither does (AD-639).
    """
    medical = await ward_room.get_channel_by_department("medical")
    thread = await ward_room.create_thread(
        medical.id, LAFORGE, "Status", "What is the status?", author_callsign="LaForge",
    )
    actions = ["ward_room_reply"] if room is None else ["ward_room_reply", "ward_room_lookup"]
    model = _Model({
        "contribution_assessment": "RESPOND",
        "intended_actions": actions,
        "ward_room_lookup_ref": room,
        "composition_brief": {"situation": "Status request"},
    }, reply)
    config = SystemConfig.model_validate({"ward_room": {"room_listing_enabled": setting}})
    runtime = _ChainRuntime(
        ward_room=ward_room, config=config, trust_network=SimpleNamespace(get_score=lambda _agent_id: trust),
    )
    agent: Any = CognitiveAgent(
        agent_id=CHAPEL, instructions="Report observed facts.", llm_client=model, runtime=runtime,
    )
    agent.agent_type = "medical_officer"
    agent.callsign = "Chapel"
    agent.department = "medical"
    steps: list[str] = []

    def recorded(handler: Any) -> Any:
        async def run(spec: SubTaskSpec, context: dict[str, Any], prior_results: list[Any]) -> Any:
            steps.append(spec.name)
            return await handler(spec, context, prior_results)

        return run

    executor = SubTaskExecutor(config=config.sub_task)
    executor.register_handler(SubTaskType.QUERY, recorded(QueryHandler(runtime)))
    executor.register_handler(SubTaskType.ANALYZE, recorded(AnalyzeHandler(llm_client=model, runtime=runtime)))
    executor.register_handler(SubTaskType.COMPOSE, recorded(ComposeHandler(llm_client=model, runtime=runtime)))
    executor.register_handler(SubTaskType.EVALUATE, recorded(EvaluateHandler(llm_client=model, runtime=runtime)))
    executor.register_handler(SubTaskType.REFLECT, recorded(ReflectHandler(llm_client=model, runtime=runtime)))
    agent.set_sub_task_executor(executor)
    observation: dict[str, Any] = {
        "intent": "ward_room_notification",
        "intent_id": "ad1440",
        "context": "LaForge: What is the status?",
        "params": {
            "thread_id": thread.id, "channel_id": medical.id, "channel_name": "Medical", "is_dm_channel": False,
            "author_id": LAFORGE, "author_callsign": "LaForge", "title": "Status", "text": "What is the status?",
        },
    }
    decision = await agent._execute_chain_with_intent_routing(observation)
    assert decision is not None, "premise: the chain ran to its end"
    return _Think(model.prompts, steps, observation, decision)


@pytest.mark.parametrize("room", ["#Engineering", "engineering", "  #  ENGINEERING "], ids=["hash", "plain", "spaced"])
async def test_a_crew_member_outside_a_department_lists_its_threads_and_opens_one_by_its_id(
    tmp_path: Path, room: str,
) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _engineering_thread(ward_room)
        await ward_room.create_post(thread.id, LAFORGE, "Confirmed on my side.", author_callsign="LaForge")

        outcome, text = await _look(ward_room, CHAPEL, room)

        assert outcome == "listed"
        assert "#Engineering" in text and "Forge" in text and "replies: 1: Plasma relay" in text
        assert "Relay 4 is at 93 percent." not in text and "Confirmed on my side." not in text
        shown = re.search(r"\[([0-9a-f]{8})\]", text)
        assert shown is not None and thread.id.startswith(shown.group(1))
        opened, record = await _look(ward_room, CHAPEL, shown.group(1))
        assert opened == "found" and "Relay 4 is at 93 percent." in record


async def test_a_listing_is_bounded_newest_activity_first_and_counts_the_rest(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        for number in range(14):
            await _engineering_thread(ward_room, f"Report {number:02d}")
        async with aiosqlite.connect(tmp_path / "wr.db") as db:
            for number in range(14):
                opened = 1_760_000_000.0 + number * 60
                active = 1_760_003_600.0 if number == 0 else opened  # the oldest thread has the newest activity
                await db.execute(
                    "UPDATE threads SET created_at = ?, last_activity = ? WHERE title = ?",
                    (opened, active, f"Report {number:02d}"),
                )
            await db.commit()

        outcome, text = await _look(ward_room, CHAPEL, "#Engineering")

    assert outcome == "listed"
    assert re.findall(r"Report (\d\d)", text) == ["00", *(f"{number:02d}" for number in range(13, 2, -1))]
    assert "Live threads in #Engineering: 14. Listed, newest activity first: 12." in text
    assert text.endswith("Not listed: 2.")
    assert "opened 2025-10-09 08:53 UTC, last activity 2025-10-09 09:53 UTC, replies: 0: Report 00" in text


async def test_a_direct_message_is_never_listed(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.get_or_create_dm_channel(FORGE, LAFORGE, "Forge", "LaForge")
        await ward_room.create_thread(channel.id, FORGE, "Between us", "Quietly.", author_callsign="Forge")

        for reader in (FORGE, LAFORGE, CHAPEL, "captain"):
            _, missing = await _look(ward_room, reader, "#Holodeck 9")
            for ref in (channel.name, f"#{channel.name}"):
                outcome, text = await _look(ward_room, reader, ref)
                assert outcome == "no_room", (reader, ref)
                assert text.replace(ref, "X") == missing.replace("#Holodeck 9", "X"), (reader, ref)
        for room in await ward_room.list_channels():
            if room.channel_type != "dm":
                outcome, text = await _look(ward_room, FORGE, room.name)
                assert outcome == "listed" and "Between us" not in text, room.name


@pytest.mark.parametrize("reader", [VISITOR, UNMAPPED, ""], ids=["visitor", "unmapped", "blank"])
async def test_a_visitor_an_unmapped_id_and_a_blank_are_refused_as_the_lookup_refuses_them(
    tmp_path: Path, reader: str,
) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _engineering_thread(ward_room)
        ward_room._identity_registry = _Identities({}, frozenset({VISITOR}))

        looked = await _look(ward_room, reader, "#Engineering")
        by_id = await _look(ward_room, reader, thread.id[:8])

    assert looked == by_id and looked[0] == "refused"


@pytest.mark.parametrize("reader", ["stranger-1", "captain", GUEST])
async def test_an_id_that_is_in_no_open_channel_sees_no_room(tmp_path: Path, reader: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await ward_room.get_or_create_dm_channel(GUEST, FORGE, "Guest", "Forge")
        await _engineering_thread(ward_room)

        outcome, text = await _look(ward_room, reader, "#Engineering")

    assert outcome == "no_room" and "Plasma relay" not in text


async def test_looking_changes_nothing_and_tells_nobody(tmp_path: Path) -> None:
    events: list[Any] = []
    async with _ship(tmp_path, events) as ward_room:
        await _engineering_thread(ward_room)
        async with aiosqlite.connect(tmp_path / "wr.db") as db:
            await db.execute("UPDATE memberships SET last_seen = 0")  # any later position would differ
            await db.commit()
        rows, sent = await _every_row(tmp_path / "wr.db"), list(events)
        assert rows["memberships"] and rows["threads"], "premise: the tables that matter are read"

        for reader in (CHAPEL, FORGE):  # not a member, and a member with something unread
            assert (await _look(ward_room, reader, "#Engineering"))[0] == "listed"

        assert await _every_row(tmp_path / "wr.db") == rows
        assert events == sent


async def test_an_archived_room_is_not_listed(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel("Warp theory", "custom", FORGE)
        await ward_room.create_thread(channel.id, FORGE, "Field notes", "Open notes.", author_callsign="Forge")
        assert (await _look(ward_room, CHAPEL, "#Warp theory"))[0] == "listed"

        await ward_room.archive_channel(channel.id)
        outcome, text = await _look(ward_room, CHAPEL, "#Warp theory")

    assert outcome == "no_room" and "Field notes" not in text


async def test_credentials_in_a_listing_are_masked(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel(f"Room {VALUE}", "custom", FORGE)
        await ward_room.create_thread(
            channel.id, FORGE, "t" * 69 + " " + VALUE, "Open notes.", author_callsign=VALUE,
        )

        outcome, text = await _look(
            ward_room, CHAPEL, f"#Room {VALUE}", masker=_real_masker(tmp_path, github=VALUE),
        )

    assert outcome == "listed"
    assert "Live threads in #Room <secret:github>: 1." in text
    assert "] <secret:github>, opened " in text
    assert text.endswith("t" * 69 + " <secret...")  # masked whole, then cut to 80 characters
    assert VALUE[:5] not in text


@pytest.mark.parametrize(("trust", "requests"), [(0.5, 2), (0.9, 4)], ids=["low-trust", "high-trust"])
async def test_a_look_costs_one_step_and_no_model_call_more(tmp_path: Path, trust: float, requests: int) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _engineering_thread(ward_room, "Report 11", "LaForge")

        plain = await _think(ward_room, setting=True, room=None, trust=trust)
        by_id = await _think(ward_room, setting=True, room=thread.id, trust=trust)
        looked = await _think(ward_room, setting=True, room="#Engineering", trust=trust)

    assert by_id.observation["_ward_room_lookup_outcome"] == "found"
    assert looked.observation["_ward_room_lookup_outcome"] == "listed"
    assert len(plain.prompts) == len(by_id.prompts) == len(looked.prompts) == requests  # the draft cites no id
    before, after = ["query-thread-context", "analyze-thread"], ["compose-reply", "evaluate-reply", "reflect-reply"]
    assert plain.steps == before + after
    assert looked.steps == by_id.steps == [*before, "ward-room-lookup", *after]
    assert MARK in looked.prompts[0] and HEADING not in plain.prompts[1] and HEADING not in by_id.prompts[1]
    assert "Report 11" in looked.prompts[1].split(HEADING, 1)[1]


async def test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count(tmp_path: Path) -> None:
    name = "Sensors " + "s" * 292
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel(name, "custom", FORGE)
        marks = {
            (await ward_room.create_thread(
                channel.id, FORGE, f"Report {number:02d} " + "x" * 300, "Open notes.", author_callsign="C" * 300,
            )).id[:8]
            for number in range(14)
        }
        async with aiosqlite.connect(tmp_path / "wr.db") as db:
            await db.execute("UPDATE threads SET reply_count = 9999999999")  # ten digits, as the ceiling counts them
            await db.commit()

        looked = await _think(ward_room, setting=True, room=f"#{name}")

    prompt, last = looked.prompts[1], "\nNot listed: 2."
    start = prompt.index(HEADING)
    section = prompt[start : prompt.index(last, start) + len(last)]
    listed = re.findall(r"\n- \[([0-9a-f]{8})\]", section)
    assert len(listed) == 12 and set(listed) <= marks
    assert ": 14. Listed, newest activity first: 12." in section
    assert len(section) <= 3000


async def test_a_draft_may_cite_the_ids_a_look_listed_and_not_those_of_a_miss(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        marks = [(await _engineering_thread(ward_room, f"Report {number}")).id[:8] for number in range(12)]
        ids = [mark for mark in marks if cited_ids(mark)][:2]  # a mark of digits alone is no id to EVALUATE
        assert len(ids) == 2, "premise: two of twelve marks hold a letter"
        reply = f"Per {ids[0]} and {ids[1]}, the relay is in hand."

        listed = await _think(ward_room, setting=True, room="#Engineering", reply=reply)
        missed = await _think(ward_room, setting=True, room=f"{ids[0]} {ids[1]}", reply=reply)

    assert listed.decision["llm_output"] == reply and len(listed.prompts) == 4
    assert missed.observation["_ward_room_lookup_outcome"] == "no_room"
    assert all(mark in missed.prompts[1] for mark in ids), "premise: COMPOSE read both ids in the miss"
    assert missed.decision["_suppression_reason"] == "confabulation_detected"
    assert len(missed.prompts) == 2  # the same draft and trust: stopped before EVALUATE's and REFLECT's model calls


async def test_while_the_setting_is_off_a_room_name_is_answered_as_before(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        await _engineering_thread(ward_room)

        prompts, _, observation, _ = await _think(ward_room, setting=False, room="#Engineering")

    assert len(prompts) == 4
    assert MARK not in prompts[0]
    assert observation["_ward_room_lookup_outcome"] == "invalid_ref"
    assert "'#Engineering' is not a Ward Room id" in prompts[1] and "Plasma relay" not in prompts[1]


@pytest.mark.parametrize(
    "build", [_build_thread_analysis_prompt, _build_situation_review_prompt], ids=["thread", "situation"],
)
def test_the_offer_adds_one_paragraph_to_each_analyze_prompt(build: Any) -> None:
    _, off = build({"context": "test", "params": {}}, [], "Forge", "Engineering")
    _, on = build({"context": "test", "params": {}, "_ward_room_rooms_offered": True}, [], "Forge", "Engineering")

    assert off.count(ID_RULE) == off.count(ID_FIELD) == 1  # the base's words, as they were
    assert MARK not in off and on.count(MARK) == 1
    start = on.index("   One exception to the id rule: ")
    end = on.index(MARK) + len(MARK) + 1
    assert on[:start].endswith("ward_room_lookup_ref below. (AD-1347)\n"), "it follows the rule it widens"
    assert "ward_room_lookup_ref in place of the id" in on[start:end]
    rest = on[:start] + on[end:]
    assert rest.count(ID_FIELD.replace(". Omit", f"{NAME_TOO}. Omit")) == 1  # the field's definition is widened too
    assert rest.replace(NAME_TOO, "") == off
    assert len(on) - len(off) <= 450


async def test_ids_a_listing_gave_are_grounded_for_its_reader(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        firewall = ContentFirewall(trust_network=_Trust())
        ward_room._messages.set_content_firewall(firewall)
        ward_room._threads.set_content_firewall(firewall)
        marks = [(await _engineering_thread(ward_room, f"Report {number}")).id[:8] for number in range(12)]
        ids = [mark for mark in marks if cited_ids(mark)][:2]  # a mark of digits alone is no id to the firewall
        assert len(ids) == 2, "premise: two of twelve marks hold a letter"
        body = f"I read [{ids[0]}] and [{ids[1]}]."
        all_hands = next(channel for channel in await ward_room.list_channels() if channel.name == "All Hands")

        assert (await _look(ward_room, CHAPEL, "#Engineering"))[0] == "listed"

        unread = await ward_room.create_thread(all_hands.id, WORF, "Notes", body)
        assert unread.body.startswith(LABEL), "premise: nothing else grounds the two ids"
        assert (await ward_room.create_thread(all_hands.id, CHAPEL, "Notes", body)).body == body

    context = {"_ward_room_lookup_context": "The list names 7f3a9c2e."}
    assert "7f3a9c2e" in composer_world_text({**context, "_ward_room_lookup_outcome": "listed"}, [])
    assert "7f3a9c2e" not in composer_world_text({**context, "_ward_room_lookup_outcome": "no_room"}, [])


async def test_an_empty_room_says_so_and_a_stopped_ward_room_lists_nothing(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        outcome, text = await _look(ward_room, FORGE, "#Medical")
        assert outcome == "listed" and text.endswith("#Medical has no live threads.")

        await ward_room.stop()
        assert (await _look(ward_room, FORGE, "#Medical"))[0] == "unavailable"


def test_the_setting_is_off_by_default_and_takes_only_a_boolean() -> None:
    assert WardRoomConfig().room_listing_enabled is False
    assert WardRoomConfig.model_validate({"room_listing_enabled": True}).room_listing_enabled is True
    with pytest.raises(ValidationError):
        WardRoomConfig.model_validate({"room_listing_enabled": "yes"})


async def test_each_look_leaves_one_line_in_the_log(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    async with _ship(tmp_path) as ward_room:
        await _engineering_thread(ward_room)
        with caplog.at_level(logging.INFO, logger="probos.ward_room.lookup"):
            await _look(ward_room, CHAPEL, "#Engineering")
            await _look(ward_room, CHAPEL, "#Quiet words")

    lines = [record.getMessage() for record in caplog.records if "AD-1440: Ward Room look by" in record.getMessage()]
    assert len(lines) == 2
    assert lines[0].startswith("AD-1440: Ward Room look by chapel-1: listed (room ")
    assert lines[0].endswith(", 1 of 1 threads listed)")
    assert lines[1] == "AD-1440: Ward Room look by chapel-1: no_room (room -, 0 of 0 threads listed)"


@pytest.mark.parametrize("offset", [7, "later"], ids=["number", "refused"])
async def test_an_offset_sent_with_a_room_is_not_read_and_no_log_repeats_the_asked_name(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, offset: object,
) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel(f"Vault {VALUE}", "custom", FORGE)
        await ward_room.create_thread(channel.id, FORGE, "Notes", "Open notes.", author_callsign="Forge")
        masker = _real_masker(tmp_path, github=VALUE)
        caplog.clear()
        with caplog.at_level(logging.INFO):  # every logger, not the lookup's alone
            for ref, outcome in ((f"#Vault {VALUE}", "listed"), (f"#Vault nine {VALUE}", "no_room")):
                plain = await _look(ward_room, CHAPEL, ref, masker=masker)
                assert plain[0] == outcome
                assert await _look(ward_room, CHAPEL, ref, masker=masker, offset=offset) == plain
                await _look(None, CHAPEL, ref, masker=masker, offset=offset)  # no Ward Room to ask

    said = "\n".join(record.getMessage() for record in caplog.records)
    assert said.count("AD-1440: Ward Room look by chapel-1") == 4
    assert "Vault" not in said and VALUE not in said
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

Base `:1619`.

SEARCH:
```python
    assert counts["field_definitions"] == 1945  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1440 (#2338) adds WardRoomConfig.room_listing_enabled (1945 -> 1946).
    assert counts["field_definitions"] == 1946  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

Base `:296`.

SEARCH:
```python
    assert config["ward_room"].pop("message_receipts_enabled") is False
```
REPLACE:
```python
    assert config["ward_room"].pop("message_receipts_enabled") is False
    # AD-1440 (#2338) adds the switch of the room listing after this capture. Off, no prompt changes.
    assert config["ward_room"].pop("room_listing_enabled") is False
```

### T-4: `tests/test_ad1270e2g_crew_models.py` (1 block)

Base `:243`.

SEARCH:
```python
                          'message_receipts_enabled': False},
```
REPLACE:
```python
                          'message_receipts_enabled': False,
                          'room_listing_enabled': False},
```

### T-5: `tests/test_ad1346_admission_store_writes.py` (1 block)

Base `:172`, the first row of `_HAND_OFFS`. Nothing else in this file changes: the second row, `_CALLEE_MODULES` and the test stay the base's.

SEARCH:
```python
    (_SERVICE, "WardRoomService.lookup_record", "WardRoomRecordLookup", "_messages"),
```
REPLACE:
```python
    # AD-1440 (#2338): ``lookup_record`` and ``list_room`` share this one call.
    (_SERVICE, "WardRoomService._record_lookup", "WardRoomRecordLookup", "_messages"),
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

**AD-1440 (YYYY-MM-DD), #2338 -- a crew member can look into an open Ward Room channel.** Ends #2338. Off by default.
- **Why.** Since AD-1437 any crew member may open any record outside a direct message, but only by an id it already has. Nothing told it which ids there are.
- **Change.** While `ward_room.room_listing_enabled` is on, the lookup that a think may already make also takes a channel's name, such as `#Engineering`. It answers with the 12 threads of the newest activity (id, author, times, reply count, title, no post text) and says how many are not listed. Any of them opens by its id in a later think.
- **Same rule.** The visibility check of the lookup by id decides, unedited. A direct message is never listed, also not to its members. A visiting officer and an unknown identity get what the lookup gives them.
- **Looking is not joining.** Four reads and no write: no membership, no read position, no notice.
- **Cost, before it is turned on.** The look itself makes no model call. In the test, a whole think whose draft cites no id makes as many requests with a look as without (4 at trust 0.9, 2 in the low trust band). Cited ids can change that: at trust 0.9 a draft that cites two ids from the list makes 4, and the same draft after a look that found no room is stopped at 2. One step in place of a lookup by id, about 420 characters in the thread and situation analysis prompts, at most 3,000 in the writing prompt of a think that looked while no count in the list has more than ten digits. How often the crew would look is not known; each look that reaches the Ward Room leaves one log line, without the name that was asked for.
- **Limits.** A look needs a think that also intends to post, reply, endorse or send a DM, and a think cannot look and open in one go. Both are as for the lookup by id.
- **Shown by.** `tests/test_ad1440_look_into_an_open_room.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1440 -- a look into a room is the lookup by id, asked with a name (YYYY-MM-DD, #2338)

**Decision.** `ward_room_lookup` takes the name of an open Ward Room channel in place of an id and lists its newest threads. It is the same action, the same key and the same one step in a think, so a think makes a lookup or a look and never both. It is off until the Captain turns `ward_room.room_listing_enabled` on; while off, the two analysis prompts are the ones from before, and a name is answered as a malformed id.

**One rule.** `WardRoomRecordLookup._visible` decides about a room as it decides about a record in it. A new way to read the Ward Room for the crew asks that function and does not state the rule again.

**What a list shows.** Id, author, the time it was opened, the last activity, reply count and title, for at most 12 live threads, with the number that is not listed. Never a post's text. Room and title are cut to 80 characters and the author to 24, after masking, so a full list under its heading stays within 3,000 characters while no count in it has more than ten digits. A list has no sections, so an offset sent with a name is not read. Times are the stored UTC times: an age would count a stasis (BF-1018).

**What a list does not say.** A direct message, an archived room, a room that does not exist and a room the asker may not read get the same answer.

**Looking is not joining.** The listing writes nothing. `browse_threads` is not used: with named channels it checks no visibility, and it reads whole bodies.

**Rejected.** A new action with its own key (a second step in a think); a tool (the chain that serves the Ward Room offers none); a counter for the use (one log line per look that reaches the Ward Room answers it); a caller-chosen number of threads.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1440_look_into_an_open_room.py -n 0 -q -rf` | 23 failed, 4 passed (section 5) |
| R2 | C1 | the same | 27 passed |
| R3 | C1 | the three files of T-2 to T-4 and `tests/test_ad1185_config_profiles.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G4 of section 7 (T-5's file is in G4) | all pass |

What the red cases of R1 fail on: the base answers a room's name with `invalid_ref`, so each outcome differs from `listed` or `no_room`; no prompt has the paragraph; the setting is an unknown attribute; no log line exists. Of the new ones: the full list fails because its heading is not in the prompt, and the draft that cites listed ids fails because EVALUATE stops it, so `llm_output` is `[NO_RESPONSE]`; its later assertions, the 2 requests after the miss among them, are not reached. An import error, a failure on a line marked "premise", or a count of requests that differs says nothing: stop, and bring the output to the Architect.

**Two numbers to read from R2 for section 9:** what the offer adds to each analysis prompt (`len(on) - len(off)`) and the length of the full list's section (`len(section)`). The tests hold them to 450 and 3,000, and a passing run prints neither: in a scratch worktree of C1, set each of the two bounds in T-1's file to 0, run the two functions, and read the numbers from the failed assertions. By count from the source, which is no result, they are 420 and 2,935.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_a_crew_member_outside_a_department_lists_its_threads_and_opens_one_by_its_id` (`hash`, `plain`, `spaced`) | 3 | **red** | 1 |
| `test_a_listing_is_bounded_newest_activity_first_and_counts_the_rest` | 1 | **red** | scope 1 |
| `test_a_direct_message_is_never_listed` | 1 | **red** | 2 |
| `test_a_visitor_an_unmapped_id_and_a_blank_are_refused_as_the_lookup_refuses_them` (`visitor`, `unmapped`, `blank`) | 3 | green | 3 |
| `test_an_id_that_is_in_no_open_channel_sees_no_room` (`stranger-1`, `captain`, `guest-1`) | 3 | **red** | 3 |
| `test_looking_changes_nothing_and_tells_nobody` | 1 | **red** | 4 |
| `test_an_archived_room_is_not_listed` | 1 | **red** | scope 2 |
| `test_credentials_in_a_listing_are_masked` | 1 | **red** | scope 5 |
| `test_a_look_costs_one_step_and_no_model_call_more` (`low-trust`, `high-trust`) | 2 | **red** | 5 |
| `test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count` | 1 | **red** | 5 |
| `test_a_draft_may_cite_the_ids_a_look_listed_and_not_those_of_a_miss` | 1 | **red** | scope 5 |
| `test_while_the_setting_is_off_a_room_name_is_answered_as_before` | 1 | green | 5 |
| `test_the_offer_adds_one_paragraph_to_each_analyze_prompt` (`thread`, `situation`) | 2 | **red** | 5 |
| `test_ids_a_listing_gave_are_grounded_for_its_reader` | 1 | **red** | scope 5 |
| `test_an_empty_room_says_so_and_a_stopped_ward_room_lists_nothing` | 1 | **red** | scope 1 |
| `test_the_setting_is_off_by_default_and_takes_only_a_boolean` | 1 | **red** | 5 |
| `test_each_look_leaves_one_line_in_the_log` | 1 | **red** | 5 |
| `test_an_offset_sent_with_a_room_is_not_read_and_no_log_repeats_the_asked_name` (`number`, `refused`) | 2 | **red** | scope 5 |

Eighteen functions, 27 cases: 23 red and 4 green on the base. The four green ones pin what must not change: a refusal, and the answer while the setting is off.

**What review round 1 changed in the first 22 cases.** Three functions: the cost of a look (one case became two, all five kinds of step run, and the steps are recorded instead of read from a flag), the answer while off (four requests in place of two, because EVALUATE and REFLECT now ask) and the offer in the prompts (the base's words, and the field's definition). The other twelve are untouched. Review round 2 added one assertion to the case of the draft (2 requests after the miss) and no case.

**The chain crosses in one test.** `test_a_draft_may_cite_the_ids_a_look_listed_and_not_those_of_a_miss` goes from the setting through the model's JSON, the dispatch, the QUERY step, the real Ward Room, COMPOSE, EVALUATE's check and REFLECT to the text the crew member would post. The cost test adds the ANALYZE prompt.

**Traced by reading.** 1,760,000,000 is 2025-10-09 08:53:20 UTC. The masked title is 69 letters, a space and `<secret:github>`, 85 characters, cut to 77 and three dots: `<secret` is what is left of the mark. Twelve random marks with fewer than two that hold a letter have a chance under one in 10^16.

**The clock.** Nothing sleeps or polls. The times that a case compares are written into the database by the test.

**Not covered here:** whether a real model uses the offer well; the proactive chain end to end (its prompt is covered, and the dispatch is the same code); a think that EVALUATE and REFLECT exempt for another reason than trust (the Captain's message, a mention, a direct message, boot camp), where both leave their calls out as in the low band.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks. In the Red column a test without a case list means all its cases. All red names are in T-1's file; no existing test file is needed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/ward_room/lookup.py` | `channel.channel_type != _DM_CHANNEL_TYPE and not channel.archived` | `not channel.archived` | `test_a_direct_message_is_never_listed` |
| M2 | `src/probos/ward_room/lookup.py` | `and not channel.archived and _room_name(channel.name) == name` | `and _room_name(channel.name) == name` | `test_an_archived_room_is_not_listed` |
| M3 | `src/probos/ward_room/lookup.py` | `visible = await self._visible(asker, [_room_candidate(channel.id)]) if channel is not None else []` | `visible = [LookupMatch(_room_candidate(channel.id), channel.name)] if channel is not None else []` | `test_an_id_that_is_in_no_open_channel_sees_no_room` |
| M4 | `src/probos/ward_room/lookup.py` | `asker = self._requester(requester_id)` | `asker = requester_id if isinstance(requester_id, str) else None` | `test_a_visitor_an_unmapped_id_and_a_blank_are_refused_as_the_lookup_refuses_them` |
| M5 | `src/probos/ward_room/lookup.py` | `ORDER BY last_activity DESC, id LIMIT ?` | `ORDER BY created_at DESC, id LIMIT ?` | `test_a_listing_is_bounded_newest_activity_first_and_counts_the_rest` |
| M6 | `src/probos/ward_room/lookup.py` | `MAX_ROOM_THREADS = 12` | `MAX_ROOM_THREADS = 14` | `test_a_listing_is_bounded_newest_activity_first_and_counts_the_rest`, `test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count` |
| M7 | `src/probos/ward_room/lookup.py` | `COUNT(*) OVER ()` | `1` | `test_a_listing_is_bounded_newest_activity_first_and_counts_the_rest`, `test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count` |
| M8 | `src/probos/ward_room/lookup.py` | `title=shown(thread.title),` | `title=thread.title,` | `test_credentials_in_a_listing_are_masked` |
| M9 | `src/probos/ward_room/lookup.py` | `author_callsign=shown(thread.author_callsign),` | `author_callsign=thread.author_callsign,` | `test_credentials_in_a_listing_are_masked` |
| M10 | `src/probos/ward_room/lookup.py` | `channel_name=shown(listing.channel_name),` | `channel_name=listing.channel_name,` | `test_credentials_in_a_listing_are_masked` |
| M11 | `src/probos/ward_room/lookup.py` | `return tuple(f"thread {thread.thread_id}" for thread in result.listing.threads)` | `return ()` | `test_ids_a_listing_gave_are_grounded_for_its_reader` |
| M12 | `src/probos/cognitive/sub_tasks/compose.py` | `not in (LOOKUP_FOUND, LOOKUP_AMBIGUOUS, LOOKUP_LISTED):` | `not in (LOOKUP_FOUND, LOOKUP_AMBIGUOUS):` | `test_ids_a_listing_gave_are_grounded_for_its_reader`, `test_a_draft_may_cite_the_ids_a_look_listed_and_not_those_of_a_miss` |
| M13 | `src/probos/cognitive/sub_tasks/query.py` | `a_room = context.get("_ward_room_rooms_offered") is True and normalize_ref(ref) is None` | `a_room = normalize_ref(ref) is None` | `test_while_the_setting_is_off_a_room_name_is_answered_as_before` |
| M14 | `src/probos/cognitive/sub_tasks/query.py` | `a_room = context.get("_ward_room_rooms_offered") is True and normalize_ref(ref) is None` | `a_room = context.get("_ward_room_rooms_offered") is True` | `test_a_crew_member_outside_a_department_lists_its_threads_and_opens_one_by_its_id`, `test_a_look_costs_one_step_and_no_model_call_more` |
| M15 | `src/probos/cognitive/cognitive_agent.py` | `observation["_ward_room_rooms_offered"] = room_listing_enabled(_rt)` | `observation["_ward_room_rooms_offered"] = True` | `test_while_the_setting_is_off_a_room_name_is_answered_as_before` |
| M16 | `src/probos/cognitive/cognitive_agent.py` | `observation["_ward_room_rooms_offered"] = room_listing_enabled(_rt)` | `observation["_ward_room_rooms_offered"] = False` | `test_a_look_costs_one_step_and_no_model_call_more`, `test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count`, `test_a_draft_may_cite_the_ids_a_look_listed_and_not_those_of_a_miss` |
| M17 | `src/probos/config_models/crew.py` | `room_listing_enabled: bool = Field(<NL>        default=False,` | `room_listing_enabled: bool = Field(<NL>        default=True,` | `test_the_setting_is_off_by_default_and_takes_only_a_boolean` |
| M18 | `src/probos/config_models/crew.py` | `room_listing_enabled: bool = Field(<NL>        default=False,<NL>        strict=True,` | `room_listing_enabled: bool = Field(<NL>        default=False,` | `test_the_setting_is_off_by_default_and_takes_only_a_boolean` |
| M19 | `src/probos/cognitive/sub_tasks/analyze.py` | `f"   then provide ward_room_lookup_ref below. (AD-1347)\n"<NL>        f"{_format_room_look(context)}"` | `f"   then provide ward_room_lookup_ref below. (AD-1347)\n"` | `test_the_offer_adds_one_paragraph_to_each_analyze_prompt` (`thread`), `test_a_look_costs_one_step_and_no_model_call_more` |
| M20 | `src/probos/cognitive/sub_tasks/analyze.py` | `"   use it, then provide ward_room_lookup_ref below. (AD-1347)\n"<NL>        f"{_format_room_look(context)}"` | `"   use it, then provide ward_room_lookup_ref below. (AD-1347)\n"` | `test_the_offer_adds_one_paragraph_to_each_analyze_prompt` (`situation`) |
| M21 | `src/probos/ward_room/service.py` | `result = await self._record_lookup().list_room(requester_id, room)` | `result = await self._record_lookup().list_room(requester_id, room); await self._messages.subscribe(requester_id, (await self._channels.list_channels())[0].id)` | `test_looking_changes_nothing_and_tells_nobody` |
| M22 | `src/probos/ward_room/lookup.py` | `threads, total = await live_room_threads(self._db, channel.id)` | `threads, total = await live_room_threads(self._db, channel.id); await self._members.update_last_seen(asker, channel.id)` | `test_looking_changes_nothing_and_tells_nobody` |
| M23 | `src/probos/ward_room/service.py` | `result = await self._record_lookup().list_room(requester_id, room)` | `result = await self._record_lookup().list_room(requester_id, room); self._emit("ward_room_look", {})` | `test_looking_changes_nothing_and_tells_nobody` |
| M24 | `src/probos/cognitive/sub_tasks/compose.py` | `if _wr_lookup and context.get("_ward_room_lookup_outcome") == LOOKUP_LISTED:` | `if False:` | `test_a_look_costs_one_step_and_no_model_call_more`, `test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count` |
| M25 | `src/probos/ward_room/lookup.py` | `logger.info(<NL>            "AD-1440` | `logger.debug(<NL>            "AD-1440` | `test_each_look_leaves_one_line_in_the_log`, `test_an_offset_sent_with_a_room_is_not_read_and_no_log_repeats_the_asked_name` |
| M26 | `src/probos/ward_room/lookup.py` | `reply_count=int(row[6] or 0),` | `reply_count=0,` | `test_a_crew_member_outside_a_department_lists_its_threads_and_opens_one_by_its_id` |
| M27 | `src/probos/ward_room/lookup.py` | `.lstrip("#").strip().casefold()` | `.lstrip("#").strip()` | `test_a_crew_member_outside_a_department_lists_its_threads_and_opens_one_by_its_id` (`plain`, `spaced`) |
| M28 | `src/probos/ward_room/lookup.py` | `if not listing.threads:` | `if False:` | `test_an_empty_room_says_so_and_a_stopped_ward_room_lists_nothing` |
| M29 | `src/probos/cognitive/sub_tasks/query.py` | `offset = 0 if a_room else parse_offset(context.get("ward_room_lookup_offset"))` | `offset = parse_offset(context.get("ward_room_lookup_offset"))` | `test_an_offset_sent_with_a_room_is_not_read_and_no_log_repeats_the_asked_name` |
| M30 | `src/probos/ward_room/lookup.py` | `author = _clip(_who(thread.author_callsign, thread.author_id), MAX_ROOM_AUTHOR_CHARS)` | `author = _who(thread.author_callsign, thread.author_id)` | `test_a_full_list_of_long_names_keeps_its_bound_its_ids_and_its_count` |
| M31 | `src/probos/cognitive/sub_tasks/analyze.py` | `f"9. **ward_room_lookup_ref** (optional): If intended_actions contains\n"<NL>        f"   \"ward_room_lookup\", the thread or post id{_room_ref_words(context)}. Omit` | `f"9. **ward_room_lookup_ref** (optional): If intended_actions contains\n"<NL>        f"   \"ward_room_lookup\", the thread or post id. Omit` | `test_the_offer_adds_one_paragraph_to_each_analyze_prompt` (`thread`) |
| M32 | `src/probos/cognitive/sub_tasks/analyze.py` | `"8. **ward_room_lookup_ref** (optional): If intended_actions contains\n"<NL>        f"   \"ward_room_lookup\", the thread or post id{_room_ref_words(context)}. Omit` | `"8. **ward_room_lookup_ref** (optional): If intended_actions contains\n"<NL>        f"   \"ward_room_lookup\", the thread or post id. Omit` | `test_the_offer_adds_one_paragraph_to_each_analyze_prompt` (`situation`) |
| M33 | `src/probos/cognitive/sub_tasks/analyze.py` | `return ", or an open channel's name" if context.get("_ward_room_rooms_offered") is True else ""` | `return ", or an open channel's name"` | `test_the_offer_adds_one_paragraph_to_each_analyze_prompt` |
| M34 | `src/probos/cognitive/cognitive_agent.py` | `await self._maybe_dispatch_ward_room_lookup(triage_results, observation)` | `await self._maybe_dispatch_ward_room_lookup(triage_results, observation); observation["_ward_room_lookup_fired"] = False; await self._maybe_dispatch_ward_room_lookup(triage_results, observation)` | `test_a_look_costs_one_step_and_no_model_call_more` |
| control | `src/probos/cognitive/sub_tasks/query.py` | `# AD-1440 (#2338): not an id, so a room's name` | `# AD-1440 (#2338): a room's name` | `none` |

Thirty-four mutants and the control; none is slow. M29 to M34 came with review round 1; M13 and M14 have a new Old text, because the condition moved; M6, M7, M12, M14, M16, M24 and M25 redden a new case as well. M34 runs the lookup twice in one think, which a flag would not show and the recorded steps do. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**No mutant for T-5.** It changes no product code; it is a census row that follows S-2. Its red case has been seen: the first build, without T-5, failed `test_the_ward_rooms_write_methods_are_reached_only_through_their_checks` on this row alone.

**Campaign of record:** one run, with C1's tree id and the sha256 of the seven changed files of `src/` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the lookup and its readers | `test_ad1440_look_into_an_open_room`, `test_ad1437_crew_read_open_channels`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_bf1020_s2_whole_post_lookup`, `test_bf1020_s3_episode_sources`, `test_bf1020_s4_notification_replies`, `test_bf922_output_grounding`, `test_ad1337_s6_guidance_evidence_and_inner_prompts`, `test_bf934_s1_decision_routing`, `test_bf934_s3_intended_actions_ledger`, `test_bf1078_reused_observation_context`, `test_bf1016_one_decision_per_think`, `test_bf1016_s3_the_chain_compose_carries_the_decision`, `test_ad1421_s3_own_work_trace` |
| G2 the analysis prompts | `test_ad632c_analyze_handler`, `test_ad643a_intent_routing`, `test_ad645_composition_briefs`, `test_ad646_cognitive_baseline`, `test_ad646b_chain_parity`, `test_ad649_communication_context`, `test_ad650_analytical_depth`, `test_ad653_dynamic_register`, `test_ad644_phase1_duty_context`, `test_ad644_phase2_innate_faculties`, `test_ad644_phase3_situation_awareness`, `test_bf186_compose_standing_orders`, `test_bf189_chain_memory_context`, `test_bf213_proactive_action_vocabulary`, `test_trigger_learning`, `test_ad1374_s3_ward_room_probes_carry_the_notice` |
| G3 the setting | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2g_crew_models`, `test_ad1152_agentic_correlation`, `test_ad1185_config_profiles`, `test_bf926_config_readers` |
| G4 censuses | `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_census`, `test_ad1270_boot_camp_trust`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries` |
| G5 ledger (C2) | `test_ad1184_ad_ledger` |

**What names the changed files.** `docs/development/architecture-baseline.yaml:1012` lists `WardRoomService` for lines and methods already: unchanged. The settings snapshot of the UI's end-to-end tests (`ad1312s3-config-snapshot.json`) is not compared with the model by any Python test: left alone.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_config_reference.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`; `gen_ad_ledger.py --check` (C2). If another generated document is out of date, stop and report which.

**Reviewer's checklist (properties to verify).** (a) `_visible`, `_aboard` and `_requester` are byte for byte the base's, and the listing reaches threads only after `_visible` returned the room. (b) No input lists a direct message, for a member too. (c) The four reads write nothing, and nothing is emitted. (d) While the setting is off, both ANALYZE prompts are the base's byte for byte, and so are the lookup's answer, its log lines and the COMPOSE prompt of a think on a fresh observation; an observation that is used again keeps an earlier look's answer, as on the base (2.5, F5). (e) ANALYZE and QUERY read one value, set by the chain, never by a parameter. (f) A name that finds nothing gives the same words in every case, and grounds nothing. (g) Everything a person wrote in the list is masked before it is cut. (h) The AD-1440 line has the asker's id, the outcome, the room's id and two counts, and no asked text. The BF-1020 S2 line, which repeats the reference, is not written for a room's name while the setting is on, with any offset. (i) No text claims more than the tests hold: the look itself makes no model call; the requests of a whole think are counted for a draft that cites no id at two trust scores, and for one that cites two ids, listed and missed, at 0.9; the use is not measured. (j) T-5 changes the function name in one row and adds one comment line: `_HAND_OFFS` still has two rows and is compared as an exact set, and `_CALLEE_MODULES` and the check of the four write methods are the base's. (k) The author of a listed thread is masked, then cut to 24 characters, and the arithmetic of question 5 stays within 3,000 while no count has more than ten digits. (l) While the setting is on, both places of each ANALYZE prompt that ask for an id are widened: the rule by the exception that follows it at once, the definition of `ward_room_lookup_ref` by its own words.

## 8. Pull request paragraph

> **A crew member can look into an open Ward Room channel and see what is there. Off by default.** Any crew member may already open any record outside a direct message, but only by an id it has. With `ward_room.room_listing_enabled` on, the lookup that a think may already make also takes a channel's name, such as `#Engineering`. It answers with the 12 threads of the newest activity: id, author, times, reply count and title, with no post text, and the number of threads that are not listed. Any of them then opens by its id in a later think. The visibility rule is the lookup's own function, unedited: a direct message is never listed, also not to its members, and a visiting officer or an unknown identity is refused as before. Looking writes nothing: no membership, no read position, no notice. Names, titles and authors are masked as records are.
>
> The look itself makes no model call and takes the place of the one lookup a think may make. In the test, a whole think whose draft cites no id makes as many model requests with a look as without: 4 at trust 0.9, 2 in the low trust band. Cited ids can change that: at trust 0.9 a draft that cites two ids from the list makes 4, and the same draft after a look that found no room is stopped at 2. While on, the thread and situation analysis prompts gain about 420 characters, and the writing prompt of a think that looked at most 3,000 while no count in the list has more than ten digits: room, title and author are cut to fit. While off, both analysis prompts are byte for byte the ones from before. How often the crew would look is not known before it is on; each look that reaches the Ward Room leaves one log line, which does not repeat the name that was asked for. A look needs a think that also intends to post, reply, endorse or send a DM, as a lookup by id does.
>
> Four existing test files change in one place each: three name the new setting, and the census of the Ward Room's hand-offs names the helper that now builds the lookup for both reads. It still compares an exact set of two.
>
> AD-1440. Refs #2338.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **All five acceptance lines are met, and this issue ends here. The setting is off, so the crew is offered nothing new until the Captain turns it on.**
>
> - **A crew member outside a department lists its recent threads and opens one by its id.** By name, such as `#Engineering`; 12 threads at most, newest activity first, and the number that is not listed.
> - **A direct message never appears,** also not to its two members. The answer is the same as for a room that does not exist.
> - **A visiting officer and an unknown identity get what the lookup by id gives them today.** The same function decides.
> - **Looking changes nothing.** The test compares every row of every Ward Room table and every event before and after.
> - **Off by default, and the cost is measured first.**
>
> | Cost while it is on | Measured |
> |---|---|
> | Model calls of the look itself | 0 |
> | Model requests of a whole think, for a draft that cites no id | 4 with a look and 4 without at trust 0.9; 2 and 2 at trust 0.5, where the chain leaves its two checking calls out |
> | The same at trust 0.9, for a draft that cites two ids | 4 if the look listed them; 2 after a look that found no room, because the check on cited ids stops the draft before the two calls |
> | Steps | 1, in place of a lookup by id; a think makes one or the other |
> | Each thread or situation analysis prompt | [read from R2] characters more |
> | The writing prompt of a think that looked | [read from R2] characters for a full list with names and titles over their bounds; 3,000 at most while no count in the list has more than ten digits |
>
> The model was a stand-in with set answers, so what a real model writes after a look, and whether that draft passes the check on cited ids, is not in these numbers.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Not known before it is on:** how often the crew looks, and whether it posts more because of it (#1972).
>
> **Limits, as for the lookup by id:** a look needs a think that also intends to post, reply, endorse or send a DM; a think cannot look and open in one go, so the crew member has to write an id down to use it later.
>
> **For the Captain:** nothing has to be done. To try it, put `room_listing_enabled: true` under `ward_room:` in `config/system.yaml` and restart. After some operating hours, count the lines with `AD-1440: Ward Room look by` in the log: each names who looked and whether the room was listed. To end the trial, remove the line and restart. The looks leave nothing in the Ward Room; what the crew wrote after one stays, as any post does.

The orchestrator then ends #2338, ticks its line on #2310, and adds to #2310 the line on looking without a post (2.3).

## 10. Acceptance criteria

- [ ] **Issue line 1:** a crew member outside a department lists its threads and opens one by its id (T-1).
- [ ] **Issue line 2:** a direct message never appears in a listing (T-1).
- [ ] **Issue line 3:** a visiting officer and an unknown identity get what the lookup gives them today (T-1).
- [ ] **Issue line 4:** looking changes no membership and no read position and sends no notice (T-1).
- [ ] **Issue line 5:** off by default, and the cost per think is measured and stated before it is on (T-1, section 9).
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows sixteen paths: this contract, seven under `src/`, three under `docs/`, five under `tests/`.
- [ ] The two generated documents changed as section 3 says and in nothing else.
- [ ] The repository checks of section 7 and G5 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2338 is ended by the orchestrator after the merge, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 40 SEARCH/REPLACE blocks: 30 in `src/` (S-1 fifteen, S-2 one, S-3 three, S-4 one, S-5 five, S-6 four, S-7 one), 4 in `docs/` (D-1), 4 in `tests/` (T-2 one, T-3 one, T-4 one, T-5 one) and 2 trackers (Q-GK1, Q-GK2). One new file beside this contract (T-1). Paths: sixteen in C1, four in C2, twenty in all. Generated files in C1: two (`docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`). Date placeholders 2 in the tracker blocks. T-1 18 functions, 27 cases (23 red, 4 green on the base); mutants 34 (M1 to M34), control 1, slow 0.

**Batching:** it stands alone, one gate and one pull request. It shares no file with #2344 except the trackers and the ledger pair.

## 11. What this does not change

Who may read what; the lookup by id, its text and its archive scan; `browse_threads`, `list_threads` and the HXI's routes; read positions and unread counts; memberships and notices; the direct message chain, the single call and the agentic tools; the number of steps in a think; EVALUATE and REFLECT themselves; and, while the setting is off, anything a think on a fresh observation is given or answers.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `9a9603aaea7dfa3cb96e788f9cd0e3836b407612`, tree `6dafa0a5c315ff5d2011c7c70e6d109f74c6c9ae`)

| Claim | Evidence |
|---|---|
| The lookup takes an id of 8 to 36 characters and nothing else | `ward_room/lookup.py:91`, `:200-205`, `:773-774` |
| The visibility rule, and who is aboard | `lookup.py:813-839` |
| Who is refused | `lookup.py:785-798` |
| Masking comes before cutting | `lookup.py:462-502`; `cognitive/sub_tasks/query.py:451-457` |
| Grounding of a found record's ids | `lookup.py:643-655`, `:717-748`; `ward_room/service.py:491-499`, `:512-515` |
| The lookup runs once per think, and only with a communication action | `cognitive/cognitive_agent.py:6225`, `:6242`, `:6777`, `:6899-6912` |
| Its step is a QUERY step without a model call | `cognitive_agent.py:6245-6256`; `query.py:417-462` |
| ANALYZE offers it in two prompts | `cognitive/sub_tasks/analyze.py:192-196`, `:419-423` |
| COMPOSE's heading, and what grounds EVALUATE | `cognitive/sub_tasks/compose.py:511-519`, `:588-606` |
| All channels, or an agent's own; both read only | `ward_room/channels.py:147-181` |
| Archived channels are in `list_channels`, with their flag | `channels.py:168-180` |
| A channel's name is unique as written | `channels.py:191-197` |
| A post raises `last_activity` and `reply_count` | `ward_room/messages.py:256` |
| Where a read position moves | `messages.py:824-843` |
| `threads` has an index on its channel | `ward_room/service.py:133` |
| A thread in an open room is never flagged archived | `ward_room/threads.py:1008-1025` (direct messages only), `:856` |
| A new thread's body is scanned with the author's noted ids | `threads.py:650-670`; threshold 2, `config_models/crew.py:405` |
| `Field` is imported; the last field of `WardRoomConfig` | `config_models/crew.py:14`, `:331` |
| Counts and rows of the profiles document | `docs/development/config-profiles.yaml:15-25`, `:550-561` |
| Tests that count or list the settings | `tests/test_ad1270e1_config_facade.py:1619`; `tests/test_ad1152_agentic_correlation.py:296`; `tests/test_ad1270e2g_crew_models.py:243` |
| The census of hand-offs compares an exact set, by the name of the function that makes the call | `tests/test_ad1346_admission_store_writes.py:170-174`, `:367`; the call on the base: `ward_room/service.py:493-496` |
| The lookup's module refers to none of the four write methods, before or after S-1 | `lookup.py:668` names two of them, in a docstring, which that check does not count; no block of S-1 names one |
| The runtime stand-in of T-1 has `config`, `ward_room` and `trust_network` | `tests/test_bf922_output_grounding.py:314-327` |

Read for the amendment, on commit `bd997892df5f0cc21c2659dd952ceb0ff0b79aaf` or the reviewed candidate, by search string:

| Claim | Evidence |
|---|---|
| The BF-1020 S2 line writes the reference unmasked for any offset but 0 | `cognitive/sub_tasks/query.py`: `if offset != 0:`, with `requester, ref, offset` |
| The dispatch copies the model's offset next to the reference | `cognitive/cognitive_agent.py`: `observation["ward_room_lookup_offset"] = offset` |
| A caller of the HXI's route may store an author's name of any length | `api_models.py`, `class CreateThreadRequest`: `author_callsign: str = ""`; `routers/wardroom.py`: `author_callsign=req.author_callsign` |
| Production runs all five handlers with the real settings | `startup/finalize.py`: `register_handler(SubTaskType.EVALUATE`, `register_handler(SubTaskType.REFLECT`, `config=sub_task_config` |
| An optional step without a handler is skipped as a success | `cognitive/sub_task.py`: `Skipping optional step` |
| EVALUATE checks cited ids before any exemption, on what `composer_world_text` gives | `cognitive/sub_tasks/evaluate.py`: `deterministic_rejection(compose_output, _shown)`; two distinct ids: `cognitive/output_grounding.py`: `MIN_UNGROUNDED_IDS = 2` |
| A draft stopped there costs no model call in EVALUATE, and none in REFLECT | `evaluate.py`: `result=rejection.as_evaluate_result()`, returned above `# === LLM EVALUATION ===`; `reflect.py`: `if _should_suppress(prior_results):`, above its `# LLM call` |
| A reply count is an integer without a limit, shown as it is stored | `ward_room/models.py`: `reply_count INTEGER NOT NULL DEFAULT 0`; `ward_room/lookup.py` of the candidate: `reply_count=int(row[6] or 0)`, `MAX_RENDER_CHARS = 12000` |
| In the low trust band neither EVALUATE nor REFLECT asks the model. When the chain works out a band and has no trust network, it uses 0.5, below the default ceiling of 0.60 | `evaluate.py`, `reflect.py`: `_chain_trust_band") == "low"`; `cognitive_agent.py`: `_trust = 0.5`; `config_models/knowledge.py`: `low_trust_ceiling: float = 0.60` |
| Each prompt defines the field once, with the same words | `cognitive/sub_tasks/analyze.py`: `the thread or post id. Omit or set to null`, one f-string and one plain string |

## 14. Absence Verified (2026-12-31, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No crew path lists a room's threads | Grep `browse_threads`, `list_threads(` and `ward_room.list_channels` in `src/probos` | `browse_threads`: four internal readers and the HXI's routes. `list_threads` of the Ward Room: `captain_engagement.py`, `thread_priority/service.py`, `captains_log.py`, `plan_of_day.py`, `ship_state_snapshot.py`, `ward_room_router.py:1208` and the routes. None answers a request of a crew member | yes |
| One caller of `lookup_record` in the product | Grep `.lookup_record(` in `src/probos` | `query.py:447` | yes |
| `list_room`, `room_listing_enabled` and `_ward_room_rooms_offered` are new names | Grep of the three in `src` and `tests` | no hit | yes |
| No other kind of private channel | Grep `channel_type` in `ward_room` and `create_channel(` in `src/probos` | `models.py:19` names ship, department, custom and `dm`; every caller passes `custom` or `dm` | yes |
| No other test, script or baseline names the function that builds the lookup | Grep `WardRoomRecordLookup`, `lookup_record` and `_HAND_OFFS` in `tests`, `scripts`, `config` and `docs/development` | seven test files. Only `tests/test_ad1346_admission_store_writes.py` names it as a scope (`:172`); the others call or stand in for `lookup_record`, which S-2 keeps | yes |
| COMPOSE is the only renderer of the lookup's text | Grep `_ward_room_lookup_context` in `src` | written in `cognitive_agent.py`, read in `compose.py` | yes |
| One statement of the product writes a thread's `reply_count`, and it adds 1 (read on the reviewed candidate) | Grep `reply_count`, `UPDATE threads`, `INTO threads` and `UPDATE {` in `src/probos` and `scripts` | `ward_room/messages.py`: `SET reply_count = reply_count + 1`, and `UPDATE {table} SET net_score`. `ward_room/threads.py`: an INSERT without the column, `update_thread` with four allowed fields (not this one), and `SET archived = 1`. The rest are reads | yes |

**Not verified:** I ran nothing. The orchestrator's first build, without T-5, gave G1 to G3 green and one red case in G4, on the row of T-5; that case stopped at `:367`, so its last check (`:368-371`) has not run on C1 and is a reading. I read no live data. The build that round 1 reviewed was green for its 22 cases, so the routed chain runs with `_ChainRuntime` up to COMPOSE; that it runs through EVALUATE and REFLECT with a trust score is a reading, as is every result of the amendment. I did not search every test for a comparison of a whole observation that the new key would break; G1 and G2 would show it. The character counts, the red cases and the mutants are readings.

## 15. Prior Art and Blind Spots

One outside search. Servers that give an agent access to Slack keep the same two reads apart: a bounded history of a channel, and the replies of one thread by its id ([Slack's own server](https://docs.slack.dev/ai/slack-mcp-server/), [a community server](https://glama.ai/mcp/servers/znuv30wjso)). **Adopted:** a bounded list first, then one thread by its id. **Rejected:** a limit that the caller chooses; one bound is enough and is one thing less to get wrong. From inside: AD-1437 (the rule), AD-1347 S4 (the step), BF-1020 (ids stay grounded), BF-922 (what counts as given text), BF-923 (what `browse_threads` reads), BF-1018 (times). `docs/research/reference-projects.md`: judged at 2026-12-31, no listed project was examined, because none is about reading a chat's rooms; considered, deferred.

- **The look spends the think's one lookup.** A wrong name costs the chance to look an id up in that think.
- **The id has to be carried.** The list is in one prompt. If the crew member does not write an id down, its next think starts from nothing. The trial will show whether that makes the look useless; then the number of steps is the question to ask.
- **More cross-department posts.** Seeing more can mean writing more, and a look needs an intended post. That is the risk #1972 names, and the reason it is off.
- **Titles travel.** What was hard to find in an open room is easier to find. Open rooms were already open (AD-1437); a crew member that wants a private word has the direct message.
- **A room whose name is 8 or more hexadecimal characters** is read as an id. None of the ship's rooms is.
- **Two rooms that differ in letter case only:** the older one answers.
- **A title can hold an instruction.** It is shown in a frame, with its author, as a record's title is today. This adds up to twelve of them at once.
- **Pruned threads** are not in the list, and the list says "live". They open by id.
- **A think that uses its observation again** gets the setting's present value, because it is written each time. It also still holds an earlier look's or lookup's answer (2.5, F5).
- **An author's name over 24 characters** is shown cut, with three dots. The thread itself, opened by its id, shows it whole.
