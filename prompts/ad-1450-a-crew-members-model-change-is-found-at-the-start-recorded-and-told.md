# AD-1450: a crew member's model change is found at the start, recorded in her service record and told to her

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect`, 2027-01-01, after review rounds 1, 2 and 3
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1946 (filed as "AD-1380"). **This change does not end it:** it is slice 1 of two; slice 2 is the battery and the failed re-qualification (section 2.9).
**Dependencies:** AD-1449 (#1949), merged as `origin/main` `5c418448065ef7def9b777a4edc1c5d2883fb178`. **Read at:** commit `af50b29024d49e5007b23856e3215500adf786a3`, tree `745539d43fbded3f3161285f253d0f28975ec2bb`: the candidate of AD-1448 (#2327) over that merge. AD-1448 may also be absent from the base; what differs then is said in sections 3, 7 and 10. **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1450, given by the orchestrator (`scripts/ad_ceiling.py`, 08:53Z: `CEILING: AD-1449`, `NEXT: AD-1450`). Slice 2 needs a number of its own; none is taken here.
**Kind:** one slice. Two new source files, six changed ones, one new test file, two changed test files, one new table in an existing database, no new setting, no route, no event type. **Size:** 14 edit blocks in `src/`, 3 in `tests/`, 2 tracker blocks, 3 new files (the new test file has 28 functions, 47 cases).

Design: holds: the model on record comes from the router functions that the model client asks, and the order of the tiers after a refusal, which the client holds in its own code, is compared with the real client by a test. One choice did not hold and is gone: the notice was a part of the temporal section, so it shared that section's rank (round 1: cut) and then its price (round 2: nothing counted). It is now a section of its own with its own rank and its real size, and the assembler and its budget are as on the base.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The model that a crew member thinks with is a setting: three names for the ship's text tiers (`cognitive.llm_model_fast`, `llm_model_standard`, `llm_model_deep`), and for a single member a profile under `model_routing` (AD-1351). Someone edits the file, the ship restarts, and she thinks with another model. Nothing notes it:

- **No record.** ACM keeps her service record (`acm.db`): her commissioning, her state changes, her role templates. Her model is in none of its tables. `src/probos/cognitive/profile_currency.py` lists the model as "Not checked (declared only)".
- **No word to her.** Her orientation at a start speaks of stasis, time and memory, and never of the model.
- **No word to the Captain.** A wrong line in the file looks like a right one.

So nobody can say later with which model she did a piece of work, or why she reads differently since a date.

## 2. Decisions

### 2.1 What is compared

**A member's models are one name per text tier:** the name that a call of hers at that tier asks for first. `configured_models` takes it from `CrewModelProfiles.decide` and, where that names none, from `ModelRouter.preview`. `OpenAICompatibleClient` asks the same two in the same order (`_crew_route`, then the router's choice, whose pure form is `preview`). With routing off it is the tier's configured name, as in the client. So a profile that leaves a tier out, and a cost ceiling that excludes her model, give the ship's model here as they do for a call.

**A tier that the cost ceiling refuses is passed over, as in the client:** it catches `CostCeilingExclusion`, sends nothing and goes on to the other text tiers. `_first_choice` does the same. The client holds that order in one line inside `_complete_inner` and not in a function that could be shared, so the line is written a second time here. `test_the_model_compared_is_the_one_a_call_asks_for_first` holds both together: it sends a request through the real client, with a transport of its own, and compares the model of the first request with the row (`ship-tier-excluded` is the case of a refused tier).

**"First" means** a call at a text tier that sets no lowest tier (`min_tier`) and no exact one, and the first name that its request would carry. Such a limit is a property of one call and not of the member. A reply from the cache, a tier found unreachable, a cooldown and a provider's failure come after that and change what answers, not what she is set to.

**Two spellings of one model are no change.** Names are compared by `normalise_model_id` (without the vendor's path, without case) and with "." read as "-": the repository itself writes `claude-sonnet-4-6` in `config.py` and `claude-sonnet-4.6` in `config/system.yaml`. A dated name, or another version, is a change: no table in the ship says which of those are the same model. Held by `test_nothing_happens_when_her_models_did_not_change`.

**What this cannot see,** stated so that nobody relies on it:

- A provider that answers an unchanged name with other weights. AD-1351 logs the name in the reply, for members with a profile.
- The vision tiers, the verifier tier and an outside builder. They are the ship's tools, not what she thinks with.
- A change during a run. Her models are read at a start; a profile is read from the file at a start only.

**An outage is not a change.** Only the configuration is read, no provider is asked, so an unreachable model gives the same names as a reachable one.

### 2.2 The record

**A new table in `acm.db`, `crew_model_records`, one row for the first start that sees a member and one for each change.** ACM is her service record already, and its `lifecycle_transitions` is the precedent for a history that is only added to. A row holds her sovereign id, her agent id, a kind, the old and the new name for each text tier, the time it was found, and two times for the delivery (told, alerted). It holds no prompt and no memory (`test_a_record_holds_names_ids_and_times_only`).

The code is a class of its own, `CrewModelRecords`, in a module of its own, which ACM makes at its start with its connection and its write lock. `AgentCapitalService` has 15 methods of 15 and 486 lines of 500 (`test_agent_capital_service_is_within_the_srp_limits`), so nothing is added to it but an attribute and one call (488 lines). The store `acm.agent-capital` names the new module as a companion, as `workforce` does for its own.

**The key is her sovereign id.** A new callsign is no change. A successor in the same post, with another sovereign id, starts a record of her own (`test_a_successor_in_the_same_post_starts_her_own_record`). A member who is not aboard at a start is not compared and keeps her rows (`test_a_member_who_is_not_aboard_keeps_her_record`).

### 2.3 The event and its kinds

The event is called a **model change**. The kinds in the table:

| Kind | Meaning | Written by |
|---|---|---|
| `first` | The first start that saw her. Later starts compare with it. It is no event: nobody is told. | this slice |
| `unannounced` | A start found a change that nobody had told the ship about before. | this slice |
| `planned`, `forced` | Announced before it happens; brought on by a vendor's retirement. | nobody yet (2.9, 2.10) |

The issue asks for planned and forced. **A start that finds a change cannot tell the two apart:** the file holds the new name and no reason. Writing one of those words would be a guess in her record, so the row says what is known.

### 2.4 When it runs

In `ProbOSRuntime.start`, right after `report_crew_invariant`: the crew is onboarded and commissioned, each member has her orientation, the model router is wired, and the Ward Room router that posts alerts exists. Earlier, one of these is missing. The proactive loop was started a little before that, in `finalize_startup`, so **a turn that begins in that gap can run without the notice**; the notice is in the next one.

**A start writes nothing and says nothing when every member aboard already has a row, no model changed, and no delivery is unfinished.** Then the cost is one indexed read per member and two more queries, and there is no write and no log line above DEBUG (`test_nothing_happens_when_her_models_did_not_change`). A member who first comes aboard at a later start gets her `first` row then: that is a write, and no event (`test_a_successor_in_the_same_post_starts_her_own_record`). A start that still owes a notice or an alert tries again, writes the mark, and logs a WARNING when it fails again (`test_an_alert_that_was_not_posted_is_sent_at_the_next_start`).

**Errors.** When the table cannot be made or opened, ACM opens without it: one WARNING, no comparison in this run, and the next start tries again. The seam then says at DEBUG, once for the start, that nothing is compared. `open_model_records` is called by `AgentCapitalService.start`, which `startup/communication.py` awaits without a guard, so an error there would end the start. A cancelled start stays cancelled (all in `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run`). A member whose comparison raises is logged at WARNING with her id, no change is noted for her, and the others go on; the next start compares again. Any other error is logged at WARNING and the start goes on (`test_one_members_failure_leaves_the_start_and_the_others`, `test_a_store_that_fails_does_not_stop_the_start`).

### 2.5 What she is told, and what can be promised

**Before is not possible here.** The start that finds the change already runs on the new model. This slice promises a notice after the change, in the prompts named below, from that start until the ship stops, and the text says so itself: "The ship learned of it at that start, so it did not tell you before."

**The channel is a note beside her start orientation.** `add_orientation_note` keeps the ship's notes with the orientation and apart from its text. Direct messages, Ward Room turns and proactive turns show them as a section of their own after it; ANALYZE and COMPOSE of the chain get them with it, through `_sensorium_temporal_context` (`test_the_notice_is_in_each_kind_of_prompt_once`, `test_the_notice_reaches_each_model_step_of_the_chain`). `_build_temporal_context` is not changed and holds no note, so each prompt has the notes once. `temporal.enabled: false` hides the orientation and not the notes.

**What a finite budget does.** Direct messages and Ward Room turns are put together under a budget when `memory.attention.enabled` is on (it is off by default; the budget is 120,000 tokens by default and 1,000 at the least). The selector keeps pinned sections, then takes the others from the last one offered to the first while they fit. The notes are offered just before the words of the turn, unpinned and at their real size:

- **The words of the turn come first, the notes next, everything else after them.** The words are the Captain's message, or the conversation with the lines after it. A section that just fitted can be left out whole for the notes, the history of a conversation included (`test_a_finite_budget_cuts_other_sections_before_the_notice`).
- **The notes never put a prompt over the budget, and never push the words out.** When the words leave no room, that turn has no notice, and the next turn with room has it (`test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice`).

What ranks above the notes is what ranks above the Captain's words today: a camera scene that leads or is pinned in a live call, and events from outside her turn. With scored salience (AD-1030, off by default) a memory can too, in a prompt with few sections.

**Why the notes are not pinned.** The Captain's message is no pin: it is an ordinary section whose rank is that it is offered last. Pins are counted before everything else, so a pinned note of 150 tokens beside a message of 900 under a budget of 1,000 would drop the message, and she would answer a notice and no words.

**How long a notice is:** at most 400 tokens by the budget's own estimate, whatever the names, because `_shown` cuts each name at 120 characters and the rest of the text is the same each time (`test_a_notice_is_short_whatever_the_names`). The Counselor's entry has one line for each different change and no such limit; it is counted like everything else.

**EVALUATE and REFLECT read no orientation,** and both judge her draft by what they are shown: EVALUATE counts a statement that "cannot be verified from the provided context" against it, and REFLECT is told to take unverifiable particulars out. So a draft in which she speaks of her own model change could be held back or cut for lack of the notice. That she read it in ANALYZE and COMPOSE does not help there, so both get the ship's notes as a section of their own, and only when there are any (`test_the_notice_reaches_each_model_step_of_the_chain`). The key that carries it is set only then, and a chain that runs again on the same observation first removes it and the temporal text of the run before (`test_a_chain_observation_used_again_keeps_no_cleared_note`). `context_keys_passed` in the journal's chain traces is the same as before for a member without a note. For a member with one it is one higher, and two higher with `temporal.enabled: false`, because there the note alone makes `_temporal_context` (`test_a_chain_without_a_note_is_handed_no_key_more`). The other parts of the orientation stay out of these two steps (section 9a).

The request names the notice of #1929 / AD-1379. I looked at it and differ, for these reasons: AD-1374's notice (#1929) travels with each probe of a session, its trace line is shown in direct messages only and reads the qualification store, and AD-1379's `own_skills_section` is a list of skills that is off by default. None of them carries a one-off fact to every kind of turn. Working memory does not either: its rendering drops the lowest-priority sections over its budget, and a hard stop loses it.

**What the mark means.** `told_at` says that the notice was put where her prompts are made from. It does not say that a prompt carried it, and still less that she read it. The mark is set at that point and not when a prompt is made, because a prompt is made in the agent, which knows no store, and because from then on each prompt named above offers the notice. A step that fails before its mark is repeated at the next start (`test_a_notice_that_could_not_be_given_is_given_at_the_next_start`).

**Limits of that,** each accepted, and the row stays in each of them:

- A mark that fails after the notice: she has it again after the next start.
- A ship that stops before her next turn: she never reads it, although the row says told.
- An agent that is recycled during the run loses it with the rest of her orientation.
- A finite budget that the words of each of her turns fill keeps it out of each of them.
- Calls of hers that carry no orientation today: a chain that is handed to her from outside, the second look, an answer on the mesh, the tool loop of a task, her dreams. They are work on something given and no conversation with her, and her next turn of a named kind has the notice.

### 2.6 What the Counselor and the Captain see

**The Counselor** gets one entry among her own notes that lists the other members who were told at this start. It assigns no duty and says so, and it does not list herself (`test_the_counselor_has_one_entry_about_the_others`). It is not given again: an entry that fails is logged at WARNING, which says so, and the members and the Captain are told all the same (`test_a_counselor_entry_that_fails_is_said_and_not_repeated`).

**The Captain** gets a Bridge alert, severity ADVISORY: one thread in All Hands and one information notice. It names the members, the old and the new model, how many were given the notice, that nothing else was changed, that no test was made and none follows by itself, and where to look if nobody meant the change.

**One alert per start and change, naming everybody it concerns, and not one per member.** One line of the file changes a tier for the whole crew, and an alert for each of them would bury the one fact. Two different changes at one start are two alerts (`test_one_alert_names_everybody_the_change_concerns`). **What makes a change the same one** is the start that found it and, for each tier that changed, the old and the new name as 2.1 compares them, whole. The shown text does not decide it: two spellings of one old name share an alert, and two long names that are cut to the same text do not (`test_members_share_an_alert_when_their_change_is_the_same_one`). An alert for several members shows the spelling of the first. An alert that was not posted is sent at the next start, and so is one that was held because Bridge alerts were off (`test_an_alert_that_was_not_posted_is_sent_at_the_next_start`). If the process ends between the post and the mark, it is sent twice.

The crew reads All Hands, so the alert follows the same rule about claims as her notice.

### 2.7 The rules on telling the crew, and how this slice follows them

- **The Captain's rule on trials (2026-10-20, on #1123; AD-1374):** the crew is always told when it is a trial, truthfully and by the service itself, and is never penalised for knowing. This slice is no trial. It takes the first part over for a change of her own mind: the ship writes the text, not a model, and nothing is scored.
- **The Westworld principle (`config/standing_orders/federation.md`, "Authentic Identity"):** no crew member is kept from knowing what she is. That is why she is told and not only the Captain.
- **No claim that is not true.** No text may say or suggest that she was examined. Each text says that the ship has not tested it (`test_no_text_claims_a_test_that_was_not_made`).

### 2.8 What carries over

Everything, because this slice changes nothing but the record and the texts: no skill is lowered, no trust or memory is touched, no setting is turned, no model is chosen. Identity, memories and the culture of the crew are not bound to a model. Whether her skills are is the question of slice 2.

### 2.9 What slice 2 needs

**It works from the record:** a row of a kind other than `first` without a result is a change that waits for the battery. Results belong in a table of their own, keyed by the row's id, so that the row stays as it was written.

| Part | What exists and can be used | What is missing |
|---|---|---|
| Character | `PersonalityProbe`, `TemperamentProbe` (`cognitive/qualification_tests.py`) against the baselines that the AD-566 harness stores | AD-1339 (#1566) is open, so its richer baseline is not there; the stored results serve |
| Memory | `EpisodicRecallProbe`, `ConfabulationProbe` (same file); `SeededRecallProbe`, `MemoryAbstentionProbe` (`cognitive/memory_probes.py`) | a choice of which to use, with a limit for each |
| Identity | AD-1198 holds transfer certificates and keys. That shows which identity she has, and it does not depend on the model. | a short probe of what she says about her name, post and history |
| Skills | AD-1287's qualification of execution profiles (#1334, merged) | the model as a part of the profile: today it is declared and not compared |
| Telling her | AD-1374's session notice, merged | nothing: the battery is a trial and uses it as it is |

**Her state after the change:** waiting, passed or not passed, from the results. **AD-1379 is merged in its slices 1, 2 and 3a only** (#1945 is open): a skill is latent or exercised, and "proven" is not built. So "proven skills drop to exercised" has nothing to drop yet; slice 2 should say that and lower nothing.

**The failed case:** the Captain is told, and the choice is his: the old model for her while the vendor offers it (her own profile, in the file), or a period under supervision. Never a silent downgrade. Slice 2 tests it with stand-ins for the probes.

**A limit of the comparison that slice 2 should know:** a result of one run on the new model is not a difference. It needs her own spread on the old model (section 15).

### 2.10 Forced retirement (the issue's decision 6): recorded, not built

**Deferred: a calendar of vendor retirements with an early word to the Captain and to her.** It needs a source of dates and somebody who keeps it current; a calendar that nobody keeps says "no retirement" when it means "not known". **It is taken up when the first of these happens:** a vendor gives a date for a model that the ship's configuration names, or the configuration names models of a second vendor. Then a row of kind `planned` or `forced` is written before the change, and that is the place for telling her beforehand.

### 2.11 Rejected, each heavier than the issue needs

- **A row in `lifecycle_transitions`:** its columns are a state before and after, and a change of model is no change of state. The names would have to be read back out of a sentence.
- **A database of its own:** one more file to back up, for a few rows that belong to her service record.
- **An event type for the change:** nobody would listen to it yet.
- **A method on `BridgeAlertService`:** its value is holding back repeats of a signal; this happens once and is marked in the row.
- **Comparing the names in the replies:** it needs calls, and a reply's name is not a setting.
- **No delivery marks:** then a failed post is lost, or each start repeats the last one.
- **A setting:** a crew whose models stay the same sees no difference, so there is nothing to turn off.
- **The mark at the moment a prompt is made:** it needs a store in the agent or an event from her prompt builder, and a prompt that was made may still not be sent.
- **The notice as a pinned section, counted or not:** counted, it can push out the Captain's words; not counted, the budget no longer holds (2.5).
- **A second pin for the words of the turn, so that both are always kept:** it puts the prompt over the budget again, and it changes what the base does with a message that is longer than the budget (section 9a, R4).
- **The whole orientation in EVALUATE and REFLECT:** it changes the two judging prompts for every draft of every member, with or without a model change.
- **A shared function for the client's order of tiers:** it means an edit of `_complete_inner` for one line that a test holds.

### 2.12 Why it is one slice

The record without the notice would hide from her what the ship knows, and the notice without the record would repeat at each start. Both are small and share one seam.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-8, T-1 to T-3 and the generated report below, subject `AD-1450: a crew member's model change is found at the start, recorded and told (#1946)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #1946.`

**Generated document of C1.** With AD-1448 in the base (the file `scripts/check_store_traces.py` exists; this candidate): `docs/development/store-trace-report.md`, the thirteenth path of C1. **Order:** apply the blocks, stage the new files, then `PY scripts/check_store_traces.py --write`, then stage the report. The registry behind it reads only files that git tracks, so a run before the staging writes a report without the new module. Its diff may hold the row of `crew_model_records` and the totals that the new module and its table move. Anything else in it is a stop. If that script asks for a declaration of the new table, stop and bring its message. Without AD-1448 in the base there is no generated document, and C1 has twelve paths.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than T-2's, that needs a change to pass; an import cycle; any run that would touch the vessel's live data.

**A trap for whoever edits S-2:** `test_ad1351_crew_model_profile.py::test_only_these_files_name_the_setting` lists the source files that may hold the name of the profile setting. The new modules must not spell it, in a text or a comment either.

### S-1: new file `src/probos/crew_model_records.py`

```python
"""AD-1450 (#1946): which models each crew member was found with at the ship's starts.

One row for the first start that saw a member, and one for each change after it. A row holds ids, model names and
times, and no text of a prompt or a memory. The table is part of ``acm.db``, the crew's service record:
``AgentCapitalService`` makes this object at its start and gives it its connection and its write lock (BF-906 A3).
Rows are added and never taken out; of a stored row only the two delivery times are set later.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any, Final

from probos.protocols import DatabaseConnection

logger = logging.getLogger(__name__)

#: The first start that saw the member. Later starts compare with it; it is no event.
FIRST: Final = "first"
#: A start found a change that nobody had told the ship about before.
UNANNOUNCED: Final = "unannounced"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS crew_model_records (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sovereign_id TEXT NOT NULL,
    agent_id     TEXT NOT NULL,
    kind         TEXT NOT NULL,
    old_models   TEXT NOT NULL,
    new_models   TEXT NOT NULL,
    found_at     REAL NOT NULL,
    told_at      REAL,
    alerted_at   REAL
);
CREATE INDEX IF NOT EXISTS idx_crew_model_records_member ON crew_model_records(sovereign_id, id);
"""


@dataclass(frozen=True)
class CrewModelRecord:
    """One row: the models of a member by text tier, before and after, and what was done about it."""

    id: int
    sovereign_id: str
    agent_id: str
    kind: str
    old_models: dict[str, str]
    new_models: dict[str, str]
    found_at: float
    told_at: float | None
    alerted_at: float | None


class CrewModelRecords:
    """The table ``crew_model_records`` over ACM's connection. A call after ACM has stopped raises."""

    def __init__(self, db: DatabaseConnection, lock: asyncio.Lock) -> None:
        self._db = db
        self._lock = lock

    async def create(self) -> None:
        """Makes the table when it is not there."""
        await self._db.executescript(_SCHEMA)

    async def newest(self, sovereign_id: str) -> CrewModelRecord | None:
        """The member's latest row, or None when no start has seen her."""
        async with self._db.execute(
            "SELECT id, sovereign_id, agent_id, kind, old_models, new_models, found_at, told_at, alerted_at "
            "FROM crew_model_records WHERE sovereign_id = ? ORDER BY id DESC LIMIT 1",
            (sovereign_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return None if row is None else _record(row)

    async def unfinished(self) -> list[CrewModelRecord]:
        """The changes that the member or the Captain has not been told of, oldest first."""
        async with self._db.execute(
            "SELECT id, sovereign_id, agent_id, kind, old_models, new_models, found_at, told_at, alerted_at "
            "FROM crew_model_records WHERE kind != 'first' AND (told_at IS NULL OR alerted_at IS NULL) ORDER BY id"
        ) as cursor:
            rows = await cursor.fetchall()
        return [_record(row) for row in rows]

    async def add(
        self, *, sovereign_id: str, agent_id: str, kind: str, old_models: dict[str, str],
        new_models: dict[str, str], found_at: float,
    ) -> None:
        """Adds one row."""
        await self._write(
            "INSERT INTO crew_model_records (sovereign_id, agent_id, kind, old_models, new_models, found_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (sovereign_id, agent_id, kind, json.dumps(old_models), json.dumps(new_models), found_at),
        )

    async def mark_told(self, record_id: int, at: float) -> None:
        """The member has been given the notice of this change."""
        await self._write("UPDATE crew_model_records SET told_at = ? WHERE id = ?", (at, record_id))

    async def mark_alerted(self, record_id: int, at: float) -> None:
        """The Captain's alert about this change has been posted."""
        await self._write("UPDATE crew_model_records SET alerted_at = ? WHERE id = ?", (at, record_id))

    async def _write(self, sql: str, values: tuple[Any, ...]) -> None:
        """One statement and its commit under ACM's lock; on a failure nothing stays pending on the connection."""
        async with self._lock:
            try:
                await self._db.execute(sql, values)
                await self._db.commit()
            except BaseException:
                await self._db.rollback()
                raise


async def open_model_records(db: DatabaseConnection, lock: asyncio.Lock) -> CrewModelRecords | None:
    """The table, made when it is not there; None when that fails, so that ACM and the start go on without it."""
    records = CrewModelRecords(db, lock)
    try:
        await records.create()
    except Exception:  # the check is off for this run
        logger.warning(
            "AD-1450: the table crew_model_records could not be made or opened; the crew's models are not compared in "
            "this run, ACM and the start go on, and the next start tries again", exc_info=True,
        )
        return None
    return records


def _record(row: Any) -> CrewModelRecord:
    return CrewModelRecord(
        id=row[0], sovereign_id=row[1], agent_id=row[2], kind=row[3], old_models=json.loads(row[4]),
        new_models=json.loads(row[5]), found_at=row[6], told_at=row[7], alerted_at=row[8],
    )
```

### S-2: new file `src/probos/crew_model_changes.py`

```python
"""AD-1450 (#1946): a crew member's model change is found at the ship's start, recorded, and told to her.

At each start the models that her calls ask for first are compared with her latest row in ``CrewModelRecords``. A
difference is a model change: a new row, a notice beside her start orientation, an entry for the Counselor and one Bridge
alert for each different change. It changes nothing else: no skill, trust, memory, setting or choice of model.

The start that finds a change already runs on the new model, so nobody can be told before it. No text here may say
that she was examined: nothing is tested in this slice.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping
from typing import TYPE_CHECKING, Any, Final

from probos.bridge_alerts import AlertSeverity, BridgeAlert
from probos.cognitive.episodic import resolve_sovereign_id
from probos.cognitive.llm_client import TEXT_TIERS
from probos.cognitive.model_registry import normalise_model_id
from probos.cognitive.model_router import ModelRouter
from probos.crew_model_records import FIRST, UNANNOUNCED, CrewModelRecord, CrewModelRecords
from probos.crew_utils import is_crew_agent

if TYPE_CHECKING:
    from probos.config import CognitiveConfig

logger = logging.getLogger(__name__)

_COUNSELOR_TYPE: Final = "counselor"
#: The most characters of a model's name that a notice or an alert shows. The record holds the whole name.
_NAME_CHARS: Final = 120


def configured_models(agent_id: str, *, router: ModelRouter | None, cognitive: CognitiveConfig) -> dict[str, str]:
    """The model that a call of this member asks for first, for each text tier; "" when there is none.

    It asks what the model client asks: her own profile, then the ship's choice for the tier. Without a router the
    client sends the tier's configured model. No provider is asked, so an outage gives the same answer.
    """
    models: dict[str, str] = {}
    for tier in TEXT_TIERS:
        if router is None:
            models[tier] = cognitive.tier_config(tier)["model"] or ""
            continue
        own = router.profiles.decide(agent_id=agent_id, tier=tier)
        named = own.chosen_model if own is not None else ""
        models[tier] = named or _first_choice(tier, router)
    return models


def _first_choice(tier: str, router: ModelRouter) -> str:
    """The ship's model that a call at ``tier`` asks for first; "" when the ceiling leaves no text tier a model.

    As in the model client, a tier that the cost ceiling refuses is passed over and the other text tiers follow.
    """
    for attempt in (tier, *(other for other in TEXT_TIERS if other != tier)):
        choice = router.preview(tier=attempt)
        if not choice.excluded_by_cost_ceiling:
            return choice.chosen_model
    return ""


def _same_model_key(name: str) -> str:
    """Two spellings of one model give one key: vendor path, case, and "4.6" for "4-6"."""
    return normalise_model_id(name).replace(".", "-")


def changed_tiers(old: Mapping[str, str], new: Mapping[str, str]) -> list[str]:
    """The text tiers whose model differs between two rows."""
    return [tier for tier in TEXT_TIERS if _same_model_key(old.get(tier, "")) != _same_model_key(new.get(tier, ""))]


def _change_key(record: CrewModelRecord) -> tuple[tuple[str, str, str], ...]:
    """What makes two members' changes the same one: each changed tier with both names, whole and as compared."""
    return tuple(
        (tier, _same_model_key(record.old_models.get(tier, "")), _same_model_key(record.new_models.get(tier, "")))
        for tier in changed_tiers(record.old_models, record.new_models)
    )


def change_text(record: CrewModelRecord) -> str:
    """The change in one line, for reading only: ``deep: old-name -> new-name``, for each tier that changed."""
    return "; ".join(
        f"{tier}: {_shown(record.old_models.get(tier, ''))} -> {_shown(record.new_models.get(tier, ''))}"
        for tier in changed_tiers(record.old_models, record.new_models)
    )


def member_notice(record: CrewModelRecord) -> str:
    """What the member reads about her own change."""
    return "\n".join((
        "MODEL CHANGE RECORD (from the ship, not from your memory):",
        f"At its start on {_when(record.found_at)} the ship found a different model set for you than the one on "
        f"record: {change_text(record)}. Your thinking runs on the models that are set for you.",
        "The ship learned of it at that start, so it did not tell you before.",
        "For this change the ship altered nothing else about you: not your identity, memories, skills, trust or "
        "orders.",
        "The ship has not tested what the new model changes in how you remember, reason or speak. "
        "If you notice a difference, you may tell the Captain or the Counselor.",
    ))


def counselor_entry(records: Iterable[CrewModelRecord], aboard: Mapping[str, Any]) -> str:
    """What the Counselor reads about the other members who were told at this start."""
    lines = [
        f"{_names(group, aboard)}: {change_text(group[0])} (found {_when(group[0].found_at)})"
        for group in _by_change(records)
    ]
    return "\n".join((
        "MODEL CHANGE RECORD FOR THE COUNSELOR (from the ship):",
        *lines,
        "They have a notice in their own context. The ship has not tested what the new model changes in them.",
        "This is for your information. It assigns you no duty.",
    ))


def model_change_alert(group: list[CrewModelRecord], aboard: Mapping[str, Any]) -> BridgeAlert:
    """The Captain's alert about one change that concerns the members of ``group``. The crew can read it too."""
    names = _names(group, aboard)
    told = sum(record.told_at is not None for record in group)
    return BridgeAlert(
        id=str(uuid.uuid4()),
        severity=AlertSeverity.ADVISORY,
        source="crew_model_changes",
        alert_type="crew_model_change",
        title=f"Model change: {names if len(group) == 1 else f'{len(group)} crew members'}",
        detail=(
            f"At its start on {_when(group[0].found_at)} the ship found a different model set than the one on record "
            f"for {names}: {change_text(group[0])}. The ship had no word of it before that start, so nobody was told "
            f"beforehand. {told} of {len(group)} were given a notice of it in their own context. For this change the "
            "ship altered nothing else: no skill, trust, memory or setting. The ship has not tested what the new "
            "model changes in them, and no test follows by itself: that part is not built (#1946). If nobody meant "
            "this change, look at the model settings in the configuration file: cognitive.llm_model_fast, "
            "llm_model_standard and llm_model_deep, and a member's own models under model_routing."
        ),
        department=None,
        dedup_key=f"crew_model_change:{group[0].id}",
        related_agent_id=group[0].agent_id if len(group) == 1 else None,
    )


async def check_crew_models(
    members: Iterable[Any],
    *,
    records: CrewModelRecords,
    models_of: Callable[[str], dict[str, str]],
    deliver: Callable[[BridgeAlert], Awaitable[bool]] | None,
) -> None:
    """Compares each member with her record, and tells her, the Counselor and the Captain of what changed.

    What an earlier start could not deliver is delivered now. Without ``deliver`` the alerts wait in the record.
    """
    found_at = time.time()
    aboard = {resolve_sovereign_id(member): member for member in members}
    for sovereign_id, member in aboard.items():
        try:
            await _compare(
                sovereign_id, member.id, records=records, models=models_of(member.id), found_at=found_at,
            )
        except Exception:  # one member's failure is hers alone
            logger.warning(
                "AD-1450: the models of crew member %s could not be compared with her record; no change is noted for "
                "her, and the next start compares again", member.id, exc_info=True,
            )
    told = await _tell_members(aboard, records)
    _tell_counselor(aboard, told)
    if deliver is not None:
        await _alert_captain(aboard, records, deliver)


async def report_crew_model_changes(*, runtime: Any) -> None:
    """The seam in ``ProbOSRuntime.start``. It never fails the start: an error is logged at WARNING."""
    try:
        records = runtime.acm.model_records if runtime.acm is not None else None
        if records is None:
            logger.debug("AD-1450: this run has no table of the crew's models, so nothing is compared")
            return
        ward_room_router = runtime.ward_room_router
        can_alert = runtime.bridge_alerts is not None and ward_room_router is not None
        await check_crew_models(
            [agent for agent in runtime.registry.all() if is_crew_agent(agent, runtime.ontology)],
            records=records,
            models_of=lambda agent_id: configured_models(
                agent_id, router=runtime.model_router, cognitive=runtime.config.cognitive,
            ),
            deliver=ward_room_router.deliver_bridge_alert if can_alert else None,
        )
    except Exception:  # the start goes on
        logger.warning(
            "AD-1450: the check of the crew's models ended early; the start goes on, and the next one delivers what "
            "is recorded and not yet told", exc_info=True,
        )


async def _compare(
    sovereign_id: str, agent_id: str, *, records: CrewModelRecords, models: dict[str, str], found_at: float,
) -> None:
    newest = await records.newest(sovereign_id)
    if newest is None:
        await records.add(
            sovereign_id=sovereign_id, agent_id=agent_id, kind=FIRST, old_models={}, new_models=models,
            found_at=found_at,
        )
        logger.debug("AD-1450: first record of the models of crew member %s", agent_id)
        return
    if not changed_tiers(newest.new_models, models):
        return
    await records.add(
        sovereign_id=sovereign_id, agent_id=agent_id, kind=UNANNOUNCED, old_models=newest.new_models,
        new_models=models, found_at=found_at,
    )
    logger.info("AD-1450: crew member %s has a different model than the one on record; recorded", agent_id)


async def _tell_members(aboard: Mapping[str, Any], records: CrewModelRecords) -> list[CrewModelRecord]:
    """Gives each member aboard the notices she has not had; returns the changes she was told of now."""
    told: list[CrewModelRecord] = []
    for record in await records.unfinished():
        member = aboard.get(record.sovereign_id)
        if record.told_at is not None or member is None:
            continue
        try:
            member.add_orientation_note(member_notice(record))
            await records.mark_told(record.id, time.time())
        except Exception:
            logger.warning(
                "AD-1450: crew member %s could not be given the notice of her model change, or it could not be "
                "marked as given; the next start gives it again", record.agent_id, exc_info=True,
            )
            continue
        told.append(record)
    return told


def _tell_counselor(aboard: Mapping[str, Any], told: list[CrewModelRecord]) -> None:
    """One entry for the Counselor about the others. It is no duty, and it is not repeated at the next start."""
    for sovereign_id, member in aboard.items():
        others = [record for record in told if record.sovereign_id != sovereign_id]
        if member.agent_type != _COUNSELOR_TYPE or not others:
            continue
        try:
            member.add_orientation_note(counselor_entry(others, aboard))
        except Exception:  # the entry is not given again
            logger.warning(
                "AD-1450: the Counselor (%s) was not given the entry about %d model changes; the start goes on, and "
                "the entry is not given again", member.id, len(others), exc_info=True,
            )


async def _alert_captain(
    aboard: Mapping[str, Any], records: CrewModelRecords, deliver: Callable[[BridgeAlert], Awaitable[bool]],
) -> None:
    """One alert for each different change that has had none."""
    for group in _by_change([record for record in await records.unfinished() if record.alerted_at is None]):
        try:
            posted = await deliver(model_change_alert(group, aboard))
            if posted:
                for record in group:
                    await records.mark_alerted(record.id, time.time())
        except Exception:
            logger.warning(
                "AD-1450: the alert about the model change of %s failed or could not be marked as posted; the next "
                "start sends it again", ", ".join(record.agent_id for record in group), exc_info=True,
            )
            continue
        if not posted:
            logger.warning(
                "AD-1450: the alert about the model change of %s was not posted; the next start sends it again",
                ", ".join(record.agent_id for record in group),
            )


def _by_change(records: Iterable[CrewModelRecord]) -> list[list[CrewModelRecord]]:
    """The records in groups: found at one start, with one and the same change."""
    groups: dict[Any, list[CrewModelRecord]] = {}
    for record in records:
        groups.setdefault((record.found_at, _change_key(record)), []).append(record)
    return list(groups.values())


def _names(group: Iterable[CrewModelRecord], aboard: Mapping[str, Any]) -> str:
    """Callsigns; the agent id of a member who is not aboard or has no callsign."""
    return ", ".join(
        getattr(aboard.get(record.sovereign_id), "callsign", "") or record.agent_id for record in group
    )


def _shown(name: str) -> str:
    return " ".join(name.split())[:_NAME_CHARS] or "none"


def _when(at: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(at))
```

### S-3: `src/probos/acm.py` (3 blocks)

S-3.1, the import (base `:24`).

SEARCH:
```python
from probos.config import format_trust
```
REPLACE:
```python
from probos.config import format_trust
from probos.crew_model_records import CrewModelRecords, open_model_records
```

S-3.2, the attribute (base `:195`).

SEARCH:
```python
        self._identity_registry: Any = None  # AD-441
```
REPLACE:
```python
        self._identity_registry: Any = None  # AD-441
        self.model_records: CrewModelRecords | None = None  # AD-1450 (#1946): set by start(); None without the table
```

S-3.3, the table (base `:216`).

SEARCH:
```python
        await _add_template_fingerprint_column(self._db)
```
REPLACE:
```python
        await _add_template_fingerprint_column(self._db)
        self.model_records = await open_model_records(self._db, self._write_lock)
```

### S-4: `src/probos/cognitive/cognitive_agent.py` (6 blocks)

`getattr(self, "_orientation_notes", "")` is how each of these blocks reads the notes, as the file reads `_orientation_rendered`: `test_self_monitoring.py` builds a member without `__init__`, and `test_ad630_leadership_feedback.py` uses a `MagicMock(spec=CognitiveAgent)`, for which an attribute of the class would be true.

S-4.1, the notes (base `:1909-1910`, the body of `set_orientation`).

SEARCH:
```python
        self._orientation_rendered = rendered
        self._orientation_context = context
```
REPLACE:
```python
        self._orientation_rendered = rendered
        self._orientation_context = context
        self._orientation_notes = ""  # AD-1450: a new orientation drops the notes of the one before

    def add_orientation_note(self, note: str) -> None:
        """AD-1450 (#1946): adds a text of the ship that her prompts offer until it stops or she is oriented again.

        The notes are kept beside the orientation and not in it, so that they have a rank and a size of their own where
        an attention budget decides. The chain has no such budget: ANALYZE and COMPOSE get them with the orientation,
        and EVALUATE and REFLECT, which read no orientation, by themselves.
        """
        notes = getattr(self, "_orientation_notes", "")
        self._orientation_notes = f"{notes}\n\n{note}" if notes else note
```

S-4.2, the routed chain hands the notes to the two judging steps (base `:6792`).

SEARCH:
```python
        observation.update(_cognitive_state)
```
REPLACE:
```python
        # AD-1450 (#1946): a reused observation carries no older note forward (the BF-934 rule above).
        observation.pop("_temporal_context", None)
        observation.pop("_ship_note_section", None)
        observation.update(_cognitive_state)
        notes = getattr(self, "_orientation_notes", "")
        if notes:  # AD-1450 (#1946): EVALUATE and REFLECT read no orientation; they get the ship's notes alone
            observation["_ship_note_section"] = f"\n\n## Note from the ship to the author of this draft\n\n{notes}"
```

S-4.3, ANALYZE and COMPOSE get the notes with the orientation (base `:9799-9801`).

SEARCH:
```python
        """AD-723 dispatch wrapper for ``_build_temporal_context``."""
        del observation
        return self._build_temporal_context()
```
REPLACE:
```python
        """AD-723 dispatch wrapper for ``_build_temporal_context``, with the ship's notes after it (AD-1450)."""
        del observation
        notes = getattr(self, "_orientation_notes", "")
        return "\n\n".join(text for text in (self._build_temporal_context(), notes) if text)
```

S-4.4, the direct message: the last section before the Captain's words (base `:11522-11523`).

SEARCH:
```python
                if head_to_head_ctx:
                    _emit("head_to_head", [head_to_head_ctx, ""])
```
REPLACE:
```python
                if head_to_head_ctx:
                    _emit("head_to_head", [head_to_head_ctx, ""])

            # AD-1450 (#1946): the ship's notes, at their real size. They are offered last before the Captain's words,
            # so a finite budget takes his words first, then the notes, then the sections above.
            _ship_notes = getattr(self, "_orientation_notes", "")
            if _ship_notes:
                _emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""])
```

S-4.5, the Ward Room turn: the last section before the conversation (base `:11834-11835`).

SEARCH:
```python
            if context:
                _emit("thread_context", [f"\nConversation so far:\n{context}"])
```
REPLACE:
```python
            # AD-1450 (#1946): the ship's notes, ranked as in a direct message: after the words of this turn, which
            # start here, and before the rest. "Posted the above" below still means the last post.
            _ship_notes = getattr(self, "_orientation_notes", "")
            if _ship_notes:
                _emit("ship_note", ["", "--- Note from the ship ---", _ship_notes, "---"])

            if context:
                _emit("thread_context", [f"\nConversation so far:\n{context}"])
```

S-4.6, the proactive turn, which has no attention budget (base `:11908-11910`).

SEARCH:
```python
                pt_parts.append(temporal_ctx)
                pt_parts.append("---")
                pt_parts.append("")
```
REPLACE:
```python
                pt_parts.append(temporal_ctx)
                pt_parts.append("---")
                pt_parts.append("")

            _ship_notes = getattr(self, "_orientation_notes", "")
            if _ship_notes:  # AD-1450 (#1946)
                pt_parts += ["--- Note from the ship ---", _ship_notes, "---", ""]
```

### S-5: `src/probos/runtime.py` (1 block)

Base `:3984`.

SEARCH:
```python
        await report_crew_invariant(runtime=self)
```
REPLACE:
```python
        await report_crew_invariant(runtime=self)

        # AD-1450 (#1946): is each crew member's model still the one on her record? Here, because she has her
        # orientation, and the model router and the Ward Room router are wired. It never fails the start.
        from probos.crew_model_changes import report_crew_model_changes

        await report_crew_model_changes(runtime=self)
```

### S-6: `src/probos/storage_declarations.py` (2 blocks)

S-6.1, the retention (base `:223`).

SEARCH:
```python
            "kept as the agent's record. Growth is bounded by crew size, HR actions and role-template changes. "
```
REPLACE:
```python
            "kept as the agent's record. Growth is bounded by crew size, HR actions and role-template changes. "
            "crew_model_records (AD-1450) gets one row for the first start that saw a member and one for each change "
            "of her models, and loses none. "
```

S-6.2, the note and the companion (base `:232-233`).

SEARCH:
```python
            "ignores it). The probos doctor crew_enrollment check reads it with the adapter's read_only open."
        ),
```
REPLACE:
```python
            "ignores it). The probos doctor crew_enrollment check reads it with the adapter's read_only open. "
            "crew_model_records (AD-1450, additive) is made by probos.crew_model_records over the same connection "
            "and write lock."
        ),
        companion_schema_modules=("probos.crew_model_records",),
```

### S-7: `src/probos/cognitive/sub_tasks/evaluate.py` (1 block)

Base `:579-581`.

SEARCH:
```python
        system_prompt, user_prompt = builder(
            context, prior_results, callsign, department,
        )
```
REPLACE:
```python
        system_prompt, user_prompt = builder(
            context, prior_results, callsign, department,
        )
        user_prompt += context.get("_ship_note_section", "")  # AD-1450 (#1946): her draft may speak of it
```

### S-8: `src/probos/cognitive/sub_tasks/reflect.py` (1 block)

Base `:506-508`.

SEARCH:
```python
        system_prompt, user_prompt = builder(
            context, prior_results, callsign, department,
        )
```
REPLACE:
```python
        system_prompt, user_prompt = builder(
            context, prior_results, callsign, department,
        )
        user_prompt += context.get("_ship_note_section", "")  # AD-1450 (#1946): her draft may speak of it
```

### T-1: new file `tests/test_ad1450_crew_model_changes.py`

```python
"""AD-1450 (#1946): a crew member's model change is found at the start, recorded once, and told once.

Real: ACM and its database, the crew's agents, their prompts and their chain, the model router, the model client up to
its transport, and in the last test the ship. Stand-ins: the rest of the runtime, the delivery of alerts, and the
answers of a model. The new modules are imported inside the tests, so that a tree without them fails test by test.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest

from probos.acm import AgentCapitalService
from probos.bridge_alerts import AlertSeverity
from probos.cognitive.attention import estimate_tokens
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.crew_client import crew_client
from probos.cognitive.llm_client import MockLLMClient, OpenAICompatibleClient
from probos.cognitive.model_router import CrewModelProfiles, build_model_routing
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.analyze import AnalyzeHandler
from probos.cognitive.sub_tasks.compose import ComposeHandler
from probos.cognitive.sub_tasks.evaluate import EvaluateHandler
from probos.cognitive.sub_tasks.reflect import ReflectHandler
from probos.config import CognitiveConfig, ModelRoutingConfig, NatsConfig, SystemConfig
from probos.crew_utils import is_crew_agent
from probos.runtime import ProbOSRuntime
from probos.substrate.identity import generate_agent_id
from probos.types import LLMRequest, LLMResponse
from tests.fixtures.ad1028_golden._capture_golden import _empty_sensorium, dm_observation, wr_observation

LOGGER = "probos.crew_model_changes"
A, B, C = "model-a", "model-b", "model-c"
LONG = "m" * 130  # longer than the part of a name that an alert shows
SONNET, OPUS = "claude-sonnet-4-6", "claude-opus-4-6"
MODELS = {"fast": "model-f", "standard": "model-s", "deep": A}
INSTRUCTIONS = "INSTRUCTIONS-OF-THE-MEMBER"
ORIENTATION = "ORIENTATION-OF-THIS-START"
MEMBER_HEADER = "MODEL CHANGE RECORD (from the ship"
COUNSELOR_HEADER = "MODEL CHANGE RECORD FOR THE COUNSELOR"
CLAIMS = re.compile(r"re-?qualif|passed|verified|continuity|checked", re.IGNORECASE)


def _changes() -> Any:
    return importlib.import_module("probos.crew_model_changes")


def _records() -> Any:
    return importlib.import_module("probos.crew_model_records")


def _id(agent_type: str) -> str:
    return generate_agent_id(agent_type, agent_type, 0)


def _member(agent_type: str, *, callsign: str = "", sovereign_id: str = "") -> CognitiveAgent:
    """A crew member as a start makes her: a new object with her orientation and no notice."""
    agent = CognitiveAgent(agent_id=_id(agent_type), instructions=INSTRUCTIONS)
    agent.agent_type = agent_type
    agent.callsign = callsign or agent_type.title()
    agent.sovereign_id = sovereign_id or f"did-{agent_type}"
    agent._runtime = None
    agent._working_memory = None
    agent._dispatch_sensorium_async = _empty_sensorium  # type: ignore[method-assign]
    agent.set_orientation(ORIENTATION)
    return agent


def _crew(*agent_types: str) -> list[CognitiveAgent]:
    return [_member(agent_type) for agent_type in agent_types or ("architect", "scout")]


def _config(
    deep: str = A, *, fast: str = "model-f", standard: str = "model-s", routing: bool = True,
    ceiling: float | None = None, profiles: dict[str, dict[str, str]] | None = None,
) -> SystemConfig:
    return SystemConfig(
        cognitive=CognitiveConfig(llm_model_fast=fast, llm_model_standard=standard, llm_model_deep=deep),
        model_routing=ModelRoutingConfig(
            enabled=routing, cost_ceiling_per_million_output_tokens=ceiling, crew_model_profiles=profiles or {},
        ),
    )


async def _rows(data_dir: Path) -> list[dict[str, Any]]:
    async with aiosqlite.connect(data_dir / "acm.db") as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM crew_model_records ORDER BY id") as cursor:
            return [dict(row) for row in await cursor.fetchall()]


class Ship:
    """One data directory. Each ``start`` is a start of the ship over it, as far as this change is concerned."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.alerts: list[Any] = []
        self.answer: bool | Exception = True

    async def _deliver(self, alert: Any) -> bool:
        if isinstance(self.answer, Exception):
            raise self.answer
        if self.answer:
            self.alerts.append(alert)
        return self.answer

    async def start(self, config: SystemConfig, members: list[CognitiveAgent], *, bridge: bool = True) -> None:
        acm = AgentCapitalService(self.data_dir)
        try:
            await acm.start()
            await _changes().report_crew_model_changes(runtime=SimpleNamespace(
                acm=acm,
                registry=SimpleNamespace(all=lambda: members),
                ontology=None,
                config=config,
                model_router=build_model_routing(config),
                bridge_alerts=object() if bridge else None,
                ward_room_router=SimpleNamespace(deliver_bridge_alert=self._deliver),
            ))
        finally:
            await acm.stop()

    async def rows(self, agent_type: str = "") -> list[dict[str, Any]]:
        rows = await _rows(self.data_dir)
        return [row for row in rows if not agent_type or row["agent_id"] == _id(agent_type)]

    async def deep_changes(self, agent_type: str) -> list[tuple[str, str]]:
        """The events of a member: her model of the deep tier before and after each."""
        return [
            (json.loads(row["old_models"])["deep"], json.loads(row["new_models"])["deep"])
            for row in await self.rows(agent_type) if row["kind"] == "unannounced"
        ]


def _context(member: CognitiveAgent) -> str:
    """What her chain reads about this start: her orientation and the ship's notes after it."""
    return member._sensorium_temporal_context({})


def _given(members: list[CognitiveAgent]) -> list[int]:
    """How many notices of a change of her own each member has in her context."""
    return [_context(member).count(MEMBER_HEADER) for member in members]


def _loud(caplog: pytest.LogCaptureFixture, level: int = logging.INFO) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == LOGGER and record.levelno >= level]


async def test_a_first_start_records_the_models_and_is_no_event(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, crew = Ship(tmp_path), _crew()
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.start(_config(), crew)
    assert [
        (row["sovereign_id"], row["agent_id"], row["kind"], json.loads(row["old_models"]), json.loads(row["new_models"]))
        for row in await ship.rows()
    ] == [(f"did-{name}", _id(name), "first", {}, MODELS) for name in ("architect", "scout")]
    assert _given(crew) == [0, 0] and ship.alerts == [] and _loud(caplog) == []


@pytest.mark.parametrize(("name", "callsign"), [
    ("model-4-6", ""), ("vendor/Model-4-6", ""), ("model-4.6", ""), ("model-4-6", "Another"),
], ids=["same", "vendor-path-and-case", "dot-for-dash", "another-callsign"])
async def test_nothing_happens_when_her_models_did_not_change(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, callsign: str,
) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config("model-4-6"), [_member("scout")])
    before = await ship.rows()
    crew = [_member("scout", callsign=callsign)]
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.start(_config(name), crew)
    assert await ship.rows() == before and len(before) == 1
    assert _given(crew) == [0] and ship.alerts == [] and _loud(caplog) == []


@pytest.mark.parametrize(("after", "affected"), [
    ({"deep": B}, ["architect", "scout"]),
    ({"profiles": {"scout": {"deep": B}}}, ["scout"]),
], ids=["ship-tier", "own-profile"])
async def test_a_change_is_one_event_with_both_names(
    tmp_path: Path, after: dict[str, Any], affected: list[str],
) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), _crew())
    crew = _crew()
    await ship.start(_config(**after), crew)
    events = [row for row in await ship.rows() if row["kind"] != "first"]
    assert [
        (row["agent_id"], row["kind"], json.loads(row["old_models"]), json.loads(row["new_models"])) for row in events
    ] == [(_id(name), "unannounced", MODELS, MODELS | {"deep": B}) for name in affected]
    assert _given(crew) == [int(member.agent_type in affected) for member in crew]
    assert "than the one on record: deep: model-a -> model-b. " in _context(crew[1])
    assert len(ship.alerts) == 1


async def test_the_next_start_after_a_change_is_silent(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), _crew())
    await ship.start(_config(B), _crew())
    before, crew = await ship.rows(), _crew()
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.start(_config(B), crew)
    assert await ship.rows() == before and len(before) == 4
    assert _given(crew) == [0, 0] and len(ship.alerts) == 1 and _loud(caplog) == []


async def test_a_change_back_is_an_event_of_its_own(tmp_path: Path) -> None:
    ship = Ship(tmp_path)
    for deep in (A, B, A):
        await ship.start(_config(deep), _crew())
    assert await ship.deep_changes("scout") == [(A, B), (B, A)] and len(ship.alerts) == 2


@pytest.mark.parametrize(("config", "deep"), [
    ({"profiles": {"scout": {"deep": "own"}}}, "own"),
    ({"profiles": {"scout": {"fast": "own"}}}, A),
    ({"deep": SONNET, "fast": SONNET, "standard": SONNET, "ceiling": 20.0, "profiles": {"scout": {"deep": OPUS}}}, SONNET),
    ({"deep": OPUS, "fast": SONNET, "standard": SONNET, "ceiling": 20.0}, SONNET),
    ({"routing": False}, A),
], ids=["profile", "tier-left-out", "ceiling-excludes-it", "ship-tier-excluded", "routing-off"])
async def test_the_model_compared_is_the_one_a_call_asks_for_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: dict[str, Any], deep: str,
) -> None:
    """The record is compared with the request that the real client sends; only its transport is replaced."""
    ship, settings = Ship(tmp_path), _config(**config)
    await ship.start(settings, [_member("scout")])
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content)["model"])
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "pong"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", lambda client, tier: httpx.AsyncClient(
        base_url="https://offline.invalid/v1/", transport=httpx.MockTransport(answer),
    ))
    client = OpenAICompatibleClient(config=settings.cognitive, model_router=build_model_routing(settings))
    await crew_client(client, _id("scout")).complete(LLMRequest(prompt="ping", tier="deep"))
    assert asked == [deep]
    assert [json.loads(row["new_models"])["deep"] for row in await ship.rows()] == asked


async def test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())
    error: list[BaseException] = [OSError("the disk is full")]

    async def create(self: Any) -> None:
        raise error[0]

    with monkeypatch.context() as patch, caplog.at_level(logging.DEBUG, logger=LOGGER):
        patch.setattr(_records().CrewModelRecords, "create", create)
        acm = AgentCapitalService(tmp_path)
        try:
            await acm.start()
            assert acm._db is not None and acm.model_records is None
        finally:
            await acm.stop()

        caplog.clear()
        await ship.start(_config(B), crew)
        assert _given(crew) == [0, 0] and ship.alerts == [] and len(await ship.rows()) == 2
        [said] = [entry for entry in caplog.records if entry.name == "probos.crew_model_records"]
        assert said.levelno == logging.WARNING and "the next start tries again" in said.getMessage()
        assert _loud(caplog) == [] and len(_loud(caplog, logging.DEBUG)) == 1

        error[0] = asyncio.CancelledError()
        acm = AgentCapitalService(tmp_path)
        try:
            with pytest.raises(asyncio.CancelledError):
                await acm.start()
        finally:
            await acm.stop()

    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 1] and len(ship.alerts) == 1


async def test_one_members_failure_leaves_the_start_and_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, real = Ship(tmp_path), CrewModelProfiles.decide
    await ship.start(_config(), _crew())

    def decide(self: CrewModelProfiles, *, agent_id: str, tier: str) -> Any:
        if agent_id == _id("architect"):
            raise RuntimeError("no answer")
        return real(self, agent_id=agent_id, tier=tier)

    crew = _crew()
    with monkeypatch.context() as patch, caplog.at_level(logging.DEBUG, logger=LOGGER):
        patch.setattr(CrewModelProfiles, "decide", decide)
        await ship.start(_config(B), crew)
    assert _given(crew) == [0, 1] and await ship.deep_changes("architect") == []
    [said] = _loud(caplog, logging.WARNING)
    assert _id("architect") in said and "the next start compares again" in said

    crew = _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 0] and len(ship.alerts) == 2
    assert await ship.deep_changes("architect") == await ship.deep_changes("scout") == [(A, B)]


@pytest.mark.parametrize("method", ["newest", "unfinished"])
async def test_a_store_that_fails_does_not_stop_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, method: str,
) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), _crew())

    async def broken(*args: Any, **kwargs: Any) -> Any:
        raise OSError("the disk is gone")

    crew = _crew()
    with monkeypatch.context() as patch:
        patch.setattr(_records().CrewModelRecords, method, broken)
        await ship.start(_config(B), crew)
    assert _given(crew) == [0, 0] and ship.alerts == [] and _loud(caplog, logging.WARNING)

    crew = _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 1] and len(ship.alerts) == 1


@pytest.mark.parametrize("observation", [
    dm_observation(), wr_observation(), {"intent": "proactive_think", "params": {}},
], ids=["direct_message", "ward_room_notification", "proactive_think"])
async def test_the_notice_is_in_each_kind_of_prompt_once(tmp_path: Path, observation: dict[str, Any]) -> None:
    ship, member = Ship(tmp_path), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    prompt = await member._build_user_message(observation)
    assert prompt.count(MEMBER_HEADER) == 1 and prompt.count(ORIENTATION) == 1
    assert prompt.index(ORIENTATION) < prompt.index(MEMBER_HEADER)
    assert "so it did not tell you before" in prompt


async def _under_budget(member: CognitiveAgent, observation: dict[str, Any], budget: int) -> tuple[str, int]:
    """Her prompt under an attention budget, and the size of its sections as the budget counts them."""
    config = SystemConfig()
    config.memory.attention.enabled = True
    config.memory.attention.token_budget = budget
    member._runtime = SimpleNamespace(config=config)
    member._compose_organs()
    prompt = await member._build_user_message(dict(observation))
    faculty = member._active_attention_faculty()
    assert faculty is not None and faculty.last_audit is not None, "premise: a budget is in force"
    return prompt, faculty.last_audit["used_tokens"]


@pytest.mark.parametrize("observation", [
    dm_observation() | {"params": {"text": "word " * 600}}, wr_observation() | {"context": "word " * 600},
], ids=["direct_message", "ward_room_notification"])
async def test_a_finite_budget_cuts_other_sections_before_the_notice(
    tmp_path: Path, observation: dict[str, Any],
) -> None:
    """With room everything stays; with too little the orientation goes, and the words and the notice stay."""
    ship, member = Ship(tmp_path), _member("scout")
    member.set_orientation(ORIENTATION + " detail" * 100)
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    _, size = await _under_budget(member, observation, 100_000)
    assert size - 60 >= 1000, "premise: both budgets below are ones that the configuration allows"

    for budget, orientations in ((size + 60, 1), (size - 60, 0)):
        prompt, used = await _under_budget(member, observation, budget)
        assert used <= budget
        assert prompt.count(MEMBER_HEADER) == 1 and prompt.count(ORIENTATION) == orientations
        assert "word word" in prompt and "=== CROSS-TIER KNOWLEDGE" in prompt


@pytest.mark.parametrize(("full", "quiet"), [
    (dm_observation() | {"params": {"text": "word " * 790}}, dm_observation()),
    (wr_observation() | {"context": "word " * 740}, wr_observation()),
], ids=["direct_message", "ward_room_notification"])
async def test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice(
    tmp_path: Path, full: dict[str, Any], quiet: dict[str, Any],
) -> None:
    ship, member = Ship(tmp_path), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    prompt, used = await _under_budget(member, full, 1000)
    assert "word word" in prompt and MEMBER_HEADER not in prompt and used <= 1000
    prompt, used = await _under_budget(member, quiet, 1000)
    assert prompt.count(MEMBER_HEADER) == 1 and used <= 1000


async def test_a_notice_is_short_whatever_the_names(tmp_path: Path) -> None:
    ship, member = Ship(tmp_path), _member("scout")
    first, second = (_config(name * 1000, fast=name * 1000, standard=name * 1000) for name in "ab")
    await ship.start(first, [_member("scout")])
    await ship.start(second, [member])
    notice = member._orientation_notes
    assert notice.count(" -> ") == 3 and estimate_tokens(notice) <= 400


class _Mind:
    """Answers each model step of the chain in its own form, and keeps what it was sent."""

    ANSWERS = (
        '{"intended_actions": ["ward_room_post"], "contribution_assessment": "RESPOND", '
        '"composition_brief": {"situation": "quiet"}}',
        "Nothing to add.",
        '{"pass": true, "score": 0.9, "criteria": {}, "recommendation": "approve"}',
        '{"output": "Nothing to add.", "revised": false}',
    )

    def __init__(self) -> None:
        self.sent: list[str] = []

    async def complete(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.sent.append(f"{request.system_prompt}\n{request.prompt}")
        return LLMResponse(
            content=self.ANSWERS[len(self.sent) - 1], model="test-model", tokens_used=10, prompt_tokens=5,
            completion_tokens=5,
        )


async def _run_chain(member: CognitiveAgent, observation: dict[str, Any]) -> tuple[list[str], set[str]]:
    """What each model step of her chain was sent, and the names of what the chain hands to its steps."""
    mind, handed = _Mind(), set[str]()

    async def query(spec: SubTaskSpec, context: dict[str, Any], prior_results: list[SubTaskResult]) -> SubTaskResult:
        handed.update(context)
        return SubTaskResult(sub_task_type=SubTaskType.QUERY, name=spec.name)

    executor = SubTaskExecutor()
    executor.register_handler(SubTaskType.QUERY, query)
    for step, handler in (
        (SubTaskType.ANALYZE, AnalyzeHandler), (SubTaskType.COMPOSE, ComposeHandler),
        (SubTaskType.EVALUATE, EvaluateHandler), (SubTaskType.REFLECT, ReflectHandler),
    ):
        executor.register_handler(step, handler(llm_client=mind, runtime=None))
    member.set_sub_task_executor(executor)
    observation["intent_id"] = "intent-1"
    decision = await member._execute_chain_with_intent_routing(observation)
    assert decision is not None, "premise: the chain ran to its end"
    return mind.sent, handed


@pytest.mark.parametrize("observation", [
    wr_observation(), {"intent": "proactive_think", "context": "", "params": {"context_parts": {}}},
], ids=["ward_room_notification", "proactive_think"])
async def test_the_notice_reaches_each_model_step_of_the_chain(tmp_path: Path, observation: dict[str, Any]) -> None:
    """ANALYZE, COMPOSE, EVALUATE and REFLECT, in this order, each once."""
    ship, member = Ship(tmp_path), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    sent, _ = await _run_chain(member, dict(observation))
    assert [text.count(MEMBER_HEADER) for text in sent] == [1, 1, 1, 1]


def _temporal_off(*members: CognitiveAgent) -> None:
    """What ``_build_temporal_context`` returns with ``temporal.enabled: false``."""
    for member in members:
        member._build_temporal_context = lambda: ""  # type: ignore[method-assign]


@pytest.mark.parametrize(("temporal", "added"), [
    (True, {"_ship_note_section"}), (False, {"_ship_note_section", "_temporal_context"}),
], ids=["temporal-on", "temporal-off"])
async def test_a_chain_without_a_note_is_handed_no_key_more(
    tmp_path: Path, temporal: bool, added: set[str],
) -> None:
    """The journal keeps how many keys a step was handed, so a member without a note must have as many as before."""
    ship, member, other = Ship(tmp_path), _member("scout"), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    if not temporal:
        _temporal_off(member, other)
    _, noted = await _run_chain(member, wr_observation())
    _, plain = await _run_chain(other, wr_observation())
    assert ("_temporal_context" in plain) is temporal, "premise: the setting decides whether there is temporal text"
    assert plain <= noted and noted - plain == added


@pytest.mark.parametrize("temporal", [True, False], ids=["temporal-on", "temporal-off"])
async def test_a_chain_observation_used_again_keeps_no_cleared_note(tmp_path: Path, temporal: bool) -> None:
    """A new orientation drops the notes, also for a chain that runs again on the same observation."""
    ship, member, observation = Ship(tmp_path), _member("scout"), wr_observation()
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    if not temporal:
        _temporal_off(member)
    sent, _ = await _run_chain(member, observation)
    assert [text.count(MEMBER_HEADER) for text in sent] == [1, 1, 1, 1]
    member.set_orientation(ORIENTATION)
    sent, handed = await _run_chain(member, observation)
    assert [text.count(MEMBER_HEADER) for text in sent] == [0, 0, 0, 0] and "_ship_note_section" not in handed


async def test_one_alert_names_everybody_the_change_concerns(tmp_path: Path) -> None:
    ship, types = Ship(tmp_path), ("architect", "scout", "engineering_officer")
    await ship.start(_config(), _crew(*types))
    await ship.start(_config(B), _crew(*types))
    [alert] = ship.alerts
    assert (alert.severity, alert.title) == (AlertSeverity.ADVISORY, "Model change: 3 crew members")
    assert "for Architect, Scout, Engineering_Officer: deep: model-a -> model-b." in alert.detail
    assert "3 of 3 were given a notice" in alert.detail

    ship.alerts.clear()
    await ship.start(_config(C, profiles={"scout": {"deep": "own"}}), _crew(*types))
    details = {alert.title: alert.detail for alert in ship.alerts}
    assert set(details) == {"Model change: 2 crew members", "Model change: Scout"} and len(ship.alerts) == 2
    assert "for Architect, Engineering_Officer: deep: model-b -> model-c." in details["Model change: 2 crew members"]
    assert "deep: model-b -> own." in details["Model change: Scout"]


@pytest.mark.parametrize(("starts", "titles"), [
    ([
        (_config("model-4.6"), ("architect",)), (_config("model-4-6"), ("architect", "scout")),
        (_config(B), ("architect", "scout")),
    ], ["Model change: 2 crew members"]),
    ([
        (_config(), ("architect", "scout")),
        (_config(LONG + "-one", profiles={"scout": {"deep": LONG + "-two"}}), ("architect", "scout")),
    ], ["Model change: Architect", "Model change: Scout"]),
], ids=["another-spelling-on-record", "names-with-one-start"])
async def test_members_share_an_alert_when_their_change_is_the_same_one(
    tmp_path: Path, starts: list[tuple[SystemConfig, tuple[str, ...]]], titles: list[str],
) -> None:
    ship = Ship(tmp_path)
    for config, types in starts:
        await ship.start(config, _crew(*types))
    assert sorted(alert.title for alert in ship.alerts) == titles


@pytest.mark.parametrize(("answer", "bridge"), [
    (False, True), (RuntimeError("no Ward Room"), True), (True, False),
], ids=["refused", "raised", "no-bridge-alerts"])
async def test_an_alert_that_was_not_posted_is_sent_at_the_next_start(
    tmp_path: Path, answer: bool | Exception, bridge: bool,
) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())
    ship.answer = answer
    await ship.start(_config(B), crew, bridge=bridge)
    assert ship.alerts == [] and _given(crew) == [1, 1]

    ship.answer, crew = True, _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [0, 0]
    [alert] = ship.alerts
    assert "2 of 2 were given a notice" in alert.detail

    await ship.start(_config(B), _crew())
    assert len(ship.alerts) == 1 and len(await ship.rows()) == 4


async def test_a_member_who_is_not_aboard_keeps_her_record(tmp_path: Path) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())
    await ship.start(_config(B), _crew("architect"))
    assert [row["kind"] for row in await ship.rows("scout")] == ["first"]
    await ship.start(_config(B), crew)
    assert _given(crew) == [0, 1] and await ship.deep_changes("scout") == [(A, B)]
    assert len(ship.alerts) == 2 and len(await ship.rows()) == 4


async def test_a_successor_in_the_same_post_starts_her_own_record(tmp_path: Path) -> None:
    ship, successor = Ship(tmp_path), _member("scout", sovereign_id="did-successor")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [successor])
    assert [(row["sovereign_id"], row["kind"]) for row in await ship.rows()] == [
        ("did-scout", "first"), ("did-successor", "first"),
    ]
    assert _given([successor]) == [0] and ship.alerts == []


async def test_a_notice_that_could_not_be_given_is_given_at_the_next_start(tmp_path: Path) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())

    def broken(note: str) -> None:
        raise RuntimeError("no orientation")

    crew[1].add_orientation_note = broken  # type: ignore[method-assign]
    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 0]
    [alert] = ship.alerts
    assert "1 of 2 were given a notice" in alert.detail

    crew = _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [0, 1] and len(ship.alerts) == 1


async def test_the_counselor_has_one_entry_about_the_others(tmp_path: Path) -> None:
    def crew() -> list[CognitiveAgent]:
        return [_member("counselor", callsign="Troi"), _member("scout")]

    ship, second, third = Ship(tmp_path), crew(), crew()
    await ship.start(_config(), crew())
    await ship.start(_config(B), second)
    counselor, scout = (_context(member) for member in second)
    assert counselor.count(COUNSELOR_HEADER) == 1 and COUNSELOR_HEADER not in scout
    entry = counselor.partition(COUNSELOR_HEADER)[2]
    assert "Scout: deep: model-a -> model-b (found " in entry and "Troi" not in entry
    assert "It assigns you no duty." in entry and _given(second) == [1, 1]

    await ship.start(_config(B, profiles={"counselor": {"deep": "own"}}), third)
    assert _given(third) == [1, 0] and COUNSELOR_HEADER not in _context(third[0])


async def test_a_counselor_entry_that_fails_is_said_and_not_repeated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, second, third = Ship(tmp_path), _crew("counselor", "scout"), _crew("counselor", "scout")
    await ship.start(_config(), _crew("counselor", "scout"))
    add = second[0].add_orientation_note

    def broken(note: str) -> None:
        if COUNSELOR_HEADER in note:
            raise RuntimeError("no orientation")
        add(note)

    second[0].add_orientation_note = broken  # type: ignore[method-assign]
    await ship.start(_config(B), second)
    assert _given(second) == [1, 1] and len(ship.alerts) == 1
    [said] = _loud(caplog, logging.WARNING)
    assert _id("counselor") in said and "the start goes on" in said and "is not given again" in said

    await ship.start(_config(B), third)
    assert _given(third) == [0, 0] and COUNSELOR_HEADER not in _context(third[0])
    assert len(ship.alerts) == 1


async def test_no_text_claims_a_test_that_was_not_made(tmp_path: Path) -> None:
    ship, crew = Ship(tmp_path), _crew("counselor", "scout")
    await ship.start(_config(), _crew("counselor", "scout"))
    await ship.start(_config(B), crew)
    texts = [_context(member).partition(ORIENTATION)[2] for member in crew]
    texts += [f"{alert.title}\n{alert.detail}" for alert in ship.alerts]
    assert len(texts) >= 3
    for text in texts:
        assert CLAIMS.search(text) is None and "has not tested" in text, text


async def test_a_record_holds_names_ids_and_times_only(tmp_path: Path) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [_member("scout")])
    rows = await ship.rows()
    assert list(rows[0]) == [
        "id", "sovereign_id", "agent_id", "kind", "old_models", "new_models", "found_at", "told_at", "alerted_at",
    ]
    assert [(row["told_at"] is None, row["alerted_at"] is None) for row in rows] == [(True, True), (False, False)]
    assert {row["sovereign_id"] for row in rows} == {"did-scout"}
    assert [set(json.loads(row["new_models"])) for row in rows] == [set(MODELS)] * 2
    stored = json.dumps(rows)
    assert not [text for text in (INSTRUCTIONS, ORIENTATION, MEMBER_HEADER) if text in stored]


class _FailingCommit:
    """ACM's own connection, whose commit fails."""

    def __init__(self, db: Any) -> None:
        self._db = db

    def __getattr__(self, name: str) -> Any:
        return getattr(self._db, name)

    async def commit(self) -> None:
        raise OSError("the disk is full")


async def test_a_write_that_fails_leaves_nothing_for_a_later_commit(tmp_path: Path) -> None:
    acm = AgentCapitalService(tmp_path)
    await acm.start()
    try:
        assert acm.model_records is not None
        records = _records().CrewModelRecords(_FailingCommit(acm._db), asyncio.Lock())
        with pytest.raises(OSError, match="the disk is full"):
            await records.add(
                sovereign_id="did-scout", agent_id=_id("scout"), kind="first", old_models={}, new_models=MODELS,
                found_at=1.0,
            )
        await acm._db.commit()  # the next writer of the shared connection
    finally:
        await acm.stop()
    assert await _rows(tmp_path) == []


async def test_a_started_ship_finds_the_change_and_tells_it_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole path over one data directory: the configuration, the start, the prompt, the Ward Room, the record."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PROBOS_DATA_DIR", str(data_dir))  # for what does not take the runtime's data_dir
    aboard: list[list[str]] = []  # from the registry, not from the record
    told: list[list[int]] = []
    alerts: list[int] = []
    kinds: list[dict[str, list[str]]] = []
    for deep in (SONNET, OPUS, OPUS):
        config = SystemConfig()
        config.cognitive.llm_model_deep = deep
        config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
        config.onboarding.naming_ceremony = False
        config.proactive_cognitive.enabled = False
        config.qa.enabled = False
        config.archive.enabled = False  # an empty archive path is not under data_dir
        config.ward_room.enabled = True
        config.bridge_alerts.enabled = True
        assert config.nats.enabled is False, "premise: this start contacts no broker"
        runtime = ProbOSRuntime(config=config, data_dir=data_dir, llm_client=MockLLMClient())
        try:
            await runtime.start()
            crew = [agent for agent in runtime.registry.all() if is_crew_agent(agent, runtime.ontology)]
            aboard.append(sorted(agent.id for agent in crew))
            told.append(_given(crew))
            channel = await runtime.ward_room.get_channel_by_type("ship")
            threads = await runtime.ward_room.list_threads(channel.id)
            alerts.append(sum("Model change:" in thread.title for thread in threads))
        finally:
            await runtime.stop()
        rows = await _rows(data_dir)
        kinds.append({
            kind: sorted(row["agent_id"] for row in rows if row["kind"] == kind) for kind in ("first", "unannounced")
        })
    everybody = aboard[0]
    assert len(everybody) > 1 and aboard == [everybody] * 3, "premise: one crew of several members at each start"
    assert kinds == [
        {"first": everybody, "unannounced": []}, {"first": everybody, "unannounced": everybody},
        {"first": everybody, "unannounced": everybody},
    ]
    assert told == [[0] * len(everybody), [1] * len(everybody), [0] * len(everybody)] and alerts == [0, 1, 1]
```

### T-2: `tests/test_ad1346_admission_store_census.py` (2 blocks)

The new module is one more file that writes SQL, and it is the ship's.

T-2.1 (base `:113`, the first part of the line).

SEARCH:
```python
    assert kinds == {"System": 71, "OutsideRuntime": 1}, kinds
```
REPLACE:
```python
    # AD-1450 (#1946): crew_model_records.py is one more file, the ship's (System 71 -> 72, files 84 -> 85).
    assert kinds == {"System": 72, "OutsideRuntime": 1}, kinds
```

T-2.2 (base `:114`, the first part of the line).

SEARCH:
```python
    assert len(found) == 84 and len(scoped) == 12
```
REPLACE:
```python
    assert len(found) == 85 and len(scoped) == 12
```

### T-3: `tests/fixtures/ad1346_store_census.py` (1 block)

Base `:138`.

SEARCH:
```python
    "src/probos/acm.py": System(SHIP, "lifecycle and commissioning records"),
```
REPLACE:
```python
    "src/probos/acm.py": System(SHIP, "lifecycle and commissioning records"),
    "src/probos/crew_model_records.py": System(SHIP, "the models each crew member was found with at a start (AD-1450)"),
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

**AD-1450 (YYYY-MM-DD), #1946 -- a crew member's model change is found at the start, recorded and told.** Slice 1 of two; #1946 stays open for the battery.
- **Why.** A line in the configuration file gave a crew member another model, and neither she, her service record nor the Captain was told.
- **Change.** Each start compares the models that her calls ask for first with her latest row in `crew_model_records` (`acm.db`). A difference is a new row with both names, a notice in her own context, an entry for the Counselor, and one Bridge alert for each different change that names everybody it concerns.
- **First start after this change.** It writes one row per crew member and tells nobody.
- **Limits.** She is told after the change, not before: the start that finds it already runs on the new model. Other weights behind an unchanged name are not seen. Nothing is tested, and each text says so.
- **Where she reads it.** Direct messages, Ward Room turns, proactive turns and the four model steps of her chain. A finite attention budget takes the words of the turn first and the notice next, at its real size: a turn whose words fill the budget goes without it, and the next one with room has it.
- **Unchanged.** Skills, trust, memory, routing and the choice of a model. A start writes nothing and says nothing when every member aboard already has a row, no model changed, and no delivery is unfinished. No setting.
- **Shown by.** `tests/test_ad1450_crew_model_changes.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1450 -- a model change is an event of her service record, and she is told of it (YYYY-MM-DD, #1946)

**Decision.** A crew member's models are the names that her calls ask for first, one per text tier, by the same router functions that the model client asks; a tier that the cost ceiling refuses is passed over as the client does. A start that finds other names than her record holds writes a row in `acm.db`, puts a notice beside her start orientation, gives the Counselor an entry without a duty, and posts one Bridge alert for each different change. Two spellings of one name are no change.

**The kind is `unannounced`.** A start cannot tell a planned change from a forced one, so the record does not guess. `planned` and `forced` are kept for changes that the ship is told of beforehand.

**The notice has a rank and a price of its own.** It is a section apart from her orientation, offered right before the words of the turn and counted at its real size. A finite attention budget takes the words first, then the notice, then the rest. It is not pinned: the Captain's message is not either, and a pin is counted before it. EVALUATE and REFLECT, which read no orientation, get the note as a section. `told_at` says that the notice was put there, not that she read it.

**No claim without a test.** Nothing is examined in this slice, and each text says so. Nothing about her is changed: no skill, trust, memory or setting. The battery, her state after it and the failed case are slice 2.

**Deferred: a calendar of vendor retirements.** It needs a source of dates and somebody who keeps it. It is taken up when a vendor gives a date for a model that the configuration names, or when the configuration names models of a second vendor. Telling her beforehand belongs there.

**Rejected.** A row in `lifecycle_transitions`; a database of its own; working memory as the channel; an alert for each member; an event type; comparing the names in the providers' replies.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1450_crew_model_changes.py -n 0 -q -rf` | 47 failed, 0 passed (section 5) |
| R2 | C1 | the same | 47 passed |
| R3 | C1 | `tests/test_ad1346_admission_store_census.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What each red case of R1 fails on first** (a reading, to be compared with the run; 45 + 1 + 1 = 47):

- **`ModuleNotFoundError: No module named 'probos.crew_model_changes'`, 45 cases:** every case but the two below.
- **`AttributeError`, `AgentCapitalService` has no `model_records`, 1 case:** `test_a_write_that_fails_leaves_nothing_for_a_later_commit`.
- **`OperationalError: no such table: crew_model_records`, 1 case:** `test_a_started_ship_finds_the_change_and_tells_it_once`, after its first start.

These show that the function is missing. That its rules are kept is shown by the mutants of section 6, not by the number of red cases.

**What the cases added after review round 1 fail on in candidate r1b** (a reading): `ship-tier-excluded` at the last comparison (the row holds an empty name); the table case with `OSError` out of `acm.start()`; both chain cases at the counts (`[1, 1, 0, 0]`); both shared-alert cases at the titles; the Counselor case at the text of the WARNING. The last test passes there: its change is in what it compares.

**What the cases of review rounds 2 and 3 fail on in candidate r2** (a reading; an optional run of T-1's file over `refs/tmp/ad1450-review-r2`: 8 failed, 39 passed): both cases of `test_a_finite_budget_cuts_other_sections_before_the_notice` at the counted size under the smaller budget (60 tokens over it), both cases of `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` at the first assertion (the notice is there), both cases of `test_a_chain_without_a_note_is_handed_no_key_more` at the last one (no difference: r2 hands the key, empty, to every member), the `temporal-on` case of `test_a_chain_observation_used_again_keeps_no_cleared_note` at its last assertion (the empty key is handed again) and its `temporal-off` case at the first counts (with the helper there is no text to carry the notice in r2). `test_a_notice_is_short_whatever_the_names` passes there: it holds a limit that r2 had and no test named.

**What the cases of review round 3 fail on in candidate r3** (a reading: 2 failed, 45 passed): both cases of `test_a_chain_observation_used_again_keeps_no_cleared_note` at the second counts, `[0, 0, 1, 1]` with temporal awareness on and `[1, 1, 1, 1]` with it off. The `temporal-off` key case passes there: it corrects a claim.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_first_start_records_the_models_and_is_no_event` | 1 | red | A row per member with the three names; no notice, no alert, nothing above DEBUG |
| `test_nothing_happens_when_her_models_did_not_change` | 4 | red | The same model, two other spellings and a new callsign: the rows are the same, nobody is told, nothing above DEBUG |
| `test_a_change_is_one_event_with_both_names` | 2 | red | The ship's tier concerns both members, a profile one; old and new names in the row and the notice; one alert |
| `test_the_next_start_after_a_change_is_silent` | 1 | red | No second event, notice or alert |
| `test_a_change_back_is_an_event_of_its_own` | 1 | red | The comparison is with the latest row |
| `test_the_model_compared_is_the_one_a_call_asks_for_first` | 5 | red | A profile, a profile that leaves the tier out, a ceiling that excludes it, a ceiling that excludes the ship's own tier, routing off; the row equals the model of the first request of the real client |
| `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run` | 1 | red | ACM opens, the start goes on, one WARNING that says what follows; a cancelled start stays cancelled; the next start finds the change |
| `test_one_members_failure_leaves_the_start_and_the_others` | 1 | red | A WARNING with her id, no row for her, the others go on, the next start finds it |
| `test_a_store_that_fails_does_not_stop_the_start` | 2 | red | The start goes on, and the next one delivers |
| `test_the_notice_is_in_each_kind_of_prompt_once` | 3 | red | Direct message, Ward Room turn, proactive turn; after the orientation, which stays |
| `test_a_finite_budget_cuts_other_sections_before_the_notice` | 2 | red | Direct message and Ward Room turn with attention on. With room each section stays; with 60 tokens too few the orientation goes, and the words, the notice and the ship's knowledge stay; the counted size is never over the budget |
| `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` | 2 | red | The same two turns under 1,000 tokens: words that fill it stay and the notice waits; a quiet turn after it has the notice; the counted size is never over the budget |
| `test_a_notice_is_short_whatever_the_names` | 1 | red | Three changed tiers with names of 1,000 characters: at most 400 tokens |
| `test_the_notice_reaches_each_model_step_of_the_chain` | 2 | red | The four real handlers, for a Ward Room turn and a proactive turn: the notice once in each request |
| `test_a_chain_without_a_note_is_handed_no_key_more` | 2 | red | The keys that a note adds to what the chain hands to its steps, one with temporal text and two without it, and none without a note |
| `test_a_chain_observation_used_again_keeps_no_cleared_note` | 2 | red | After a new orientation a second run on the same observation holds no note in any step |
| `test_one_alert_names_everybody_the_change_concerns` | 1 | red | Three members and one alert; then two changes and two alerts |
| `test_members_share_an_alert_when_their_change_is_the_same_one` | 2 | red | Two spellings of one old name: one alert; two names that are cut to one text: two |
| `test_an_alert_that_was_not_posted_is_sent_at_the_next_start` | 3 | red | Refused, raised, Bridge alerts off; sent once later; her notice is not repeated |
| `test_a_member_who_is_not_aboard_keeps_her_record` | 1 | red | No row while she is away; the change is found when she is back |
| `test_a_successor_in_the_same_post_starts_her_own_record` | 1 | red | The key is the sovereign id |
| `test_a_notice_that_could_not_be_given_is_given_at_the_next_start` | 1 | red | The alert counts who was told; the notice comes later, the alert does not |
| `test_the_counselor_has_one_entry_about_the_others` | 1 | red | Not about herself, no duty; none when only she changed |
| `test_a_counselor_entry_that_fails_is_said_and_not_repeated` | 1 | red | A WARNING with her id and what follows; the members and the Captain are told; the next start says nothing |
| `test_no_text_claims_a_test_that_was_not_made` | 1 | red | The notice, the Counselor's entry and the alert |
| `test_a_record_holds_names_ids_and_times_only` | 1 | red | The exact columns; no instruction, orientation or notice in a row |
| `test_a_write_that_fails_leaves_nothing_for_a_later_commit` | 1 | red | The shared connection holds no pending row |
| `test_a_started_ship_finds_the_change_and_tells_it_once` | 1 | red | Three starts of the real ship: the crew on record is the crew of the registry, member by member; none, all, none told; one alert in the Ward Room |

28 functions, 47 cases, 47 red and 0 green on the base.

**Existing tests that change:** T-2 (two counts) and its table T-3 (one row). Those that name the profile setting or the model registry, `test_ad1351_crew_model_profile` and its three siblings of slice 2, `test_bf886_model_routing_config`, `test_ad1327_verifier_tier`, need no change: no function they call is edited.

**What the tests replace:** the delivery of an alert and the runtime around ACM, except in the last test; the transport of the model client; the answers of a model and the QUERY step in the chain test. No test sleeps, and none contacts a provider.

**Where the last test writes:** its data directory is under `tmp_path`, and so is `PROBOS_DATA_DIR`, by which relative workspace roots and other paths outside the runtime's `data_dir` are found. The archive is off, because an empty archive path leads elsewhere. I know of no cheap check that nothing is written outside: the tests of one worker share a session directory that others write to.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/crew_model_changes.py` | `return normalise_model_id(name).replace(".", "-")` | `return normalise_model_id(name)` | `test_nothing_happens_when_her_models_did_not_change` (`dot-for-dash`), `test_members_share_an_alert_when_their_change_is_the_same_one` (`another-spelling-on-record`) |
| M2 | `src/probos/crew_model_changes.py` | `return normalise_model_id(name).replace(".", "-")` | `return name.replace(".", "-")` | `test_nothing_happens_when_her_models_did_not_change` (`vendor-path-and-case`) |
| M3 | `src/probos/crew_model_changes.py` | `if not changed_tiers(newest.new_models, models):` | `if False:` | `test_members_share_an_alert_when_their_change_is_the_same_one` (`another-spelling-on-record`), `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_nothing_happens_when_her_models_did_not_change`, `test_a_change_is_one_event_with_both_names` (`own-profile`), `test_the_next_start_after_a_change_is_silent`, `test_one_members_failure_leaves_the_start_and_the_others`, `test_a_store_that_fails_does_not_stop_the_start` (`unfinished`), `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_member_who_is_not_aboard_keeps_her_record`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_the_counselor_has_one_entry_about_the_others`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M4 | `src/probos/crew_model_records.py` | `ORDER BY id DESC LIMIT 1` | `ORDER BY id LIMIT 1` | `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_the_next_start_after_a_change_is_silent`, `test_a_change_back_is_an_event_of_its_own`, `test_one_members_failure_leaves_the_start_and_the_others`, `test_a_store_that_fails_does_not_stop_the_start` (`unfinished`), `test_one_alert_names_everybody_the_change_concerns`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_member_who_is_not_aboard_keeps_her_record`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_the_counselor_has_one_entry_about_the_others`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M5 | `src/probos/crew_model_changes.py` | `named = own.chosen_model if own is not None else ""` | `named = ""` | `test_members_share_an_alert_when_their_change_is_the_same_one` (`names-with-one-start`), `test_a_change_is_one_event_with_both_names` (`own-profile`), `test_the_model_compared_is_the_one_a_call_asks_for_first` (`profile`), `test_one_alert_names_everybody_the_change_concerns`, `test_the_counselor_has_one_entry_about_the_others` |
| M6 | `src/probos/crew_model_changes.py` | `models[tier] = named or _first_choice(tier, router)` | `models[tier] = named if own is not None else _first_choice(tier, router)` | `test_a_change_is_one_event_with_both_names` (`own-profile`), `test_the_model_compared_is_the_one_a_call_asks_for_first` (`tier-left-out`, `ceiling-excludes-it`) |
| M7 | `src/probos/crew_model_changes.py` | `if router is None:` | `if False:` | `test_the_model_compared_is_the_one_a_call_asks_for_first` (`routing-off`) |
| M8 | `src/probos/crew_model_records.py` | `WHERE kind != 'first' AND (told_at IS NULL OR alerted_at IS NULL)` | `WHERE (told_at IS NULL OR alerted_at IS NULL)` | `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run`, `test_members_share_an_alert_when_their_change_is_the_same_one`, `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_a_first_start_records_the_models_and_is_no_event`, `test_nothing_happens_when_her_models_did_not_change`, `test_a_change_is_one_event_with_both_names`, `test_the_next_start_after_a_change_is_silent`, `test_a_change_back_is_an_event_of_its_own`, `test_one_members_failure_leaves_the_start_and_the_others`, `test_a_store_that_fails_does_not_stop_the_start`, `test_one_alert_names_everybody_the_change_concerns`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_member_who_is_not_aboard_keeps_her_record`, `test_a_successor_in_the_same_post_starts_her_own_record`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_a_record_holds_names_ids_and_times_only`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M9 | `src/probos/crew_model_changes.py` | `await records.mark_told(record.id, time.time())` | `pass` | `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_the_next_start_after_a_change_is_silent`, `test_one_members_failure_leaves_the_start_and_the_others`, `test_one_alert_names_everybody_the_change_concerns`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_member_who_is_not_aboard_keeps_her_record`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_the_counselor_has_one_entry_about_the_others`, `test_a_record_holds_names_ids_and_times_only`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M10 | `src/probos/crew_model_changes.py` | `await records.mark_alerted(record.id, time.time())` | `pass` | `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_the_next_start_after_a_change_is_silent`, `test_a_change_back_is_an_event_of_its_own`, `test_one_members_failure_leaves_the_start_and_the_others`, `test_one_alert_names_everybody_the_change_concerns`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_member_who_is_not_aboard_keeps_her_record`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_a_record_holds_names_ids_and_times_only`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M11 | `src/probos/crew_model_changes.py` | `groups.setdefault((record.found_at, _change_key(record)), []).append(record)` | `groups.setdefault(record.id, []).append(record)` | `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run`, `test_members_share_an_alert_when_their_change_is_the_same_one` (`another-spelling-on-record`), `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_a_change_is_one_event_with_both_names` (`ship-tier`), `test_the_next_start_after_a_change_is_silent`, `test_a_change_back_is_an_event_of_its_own`, `test_a_store_that_fails_does_not_stop_the_start`, `test_one_alert_names_everybody_the_change_concerns`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M12 | `src/probos/crew_model_changes.py` | `groups.setdefault((record.found_at, _change_key(record)), []).append(record)` | `groups.setdefault(record.found_at, []).append(record)` | `test_members_share_an_alert_when_their_change_is_the_same_one` (`names-with-one-start`), `test_one_alert_names_everybody_the_change_concerns` |
| M13 | `src/probos/crew_model_changes.py` | `except Exception:  # one member's failure is hers alone` | `except ZeroDivisionError:  # one member's failure is hers alone` | `test_one_members_failure_leaves_the_start_and_the_others` |
| M14 | `src/probos/crew_model_changes.py` | `except Exception:  # the start goes on` | `except ZeroDivisionError:  # the start goes on` | `test_a_store_that_fails_does_not_stop_the_start` (`unfinished`) |
| M15 | `src/probos/crew_model_changes.py` | `if posted:` | `if True:` | `test_an_alert_that_was_not_posted_is_sent_at_the_next_start` (`refused`) |
| M16 | `src/probos/crew_model_changes.py` | `if record.told_at is not None or member is None:` | `if member is None:` | `test_an_alert_that_was_not_posted_is_sent_at_the_next_start` |
| M17 | `src/probos/crew_model_changes.py` | `others = [record for record in told if record.sovereign_id != sovereign_id]` | `others = list(told)` | `test_the_counselor_has_one_entry_about_the_others` |
| M18 | `src/probos/cognitive/cognitive_agent.py` | `self._orientation_notes = f"{notes}\n\n{note}" if notes else note` | `self._orientation_notes = note` | `test_the_counselor_has_one_entry_about_the_others`, `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M19 | `src/probos/crew_model_records.py` | `await self._db.rollback()` | `pass` | `test_a_write_that_fails_leaves_nothing_for_a_later_commit` |
| M20 | `src/probos/runtime.py` | `await report_crew_model_changes(runtime=self)` | `pass` | `test_a_started_ship_finds_the_change_and_tells_it_once` |
| M21 | `src/probos/crew_model_changes.py` | `can_alert = runtime.bridge_alerts is not None and ward_room_router is not None` | `can_alert = ward_room_router is not None` | `test_an_alert_that_was_not_posted_is_sent_at_the_next_start` (`no-bridge-alerts`) |
| M22 | `src/probos/crew_model_changes.py` | `aboard = {resolve_sovereign_id(member): member for member in members}` | `aboard = {member.id: member for member in members}` | `test_a_first_start_records_the_models_and_is_no_event`, `test_a_successor_in_the_same_post_starts_her_own_record`, `test_a_record_holds_names_ids_and_times_only` |
| M23 | `src/probos/crew_model_changes.py` | `"The ship has not tested what the new model changes in how you remember, reason or speak. "` | `"The ship has checked what the new model changes in how you remember, reason or speak. "` | `test_no_text_claims_a_test_that_was_not_made` |
| M24 | `src/probos/crew_model_changes.py` | `if not choice.excluded_by_cost_ceiling:` | `if True:` | `test_the_model_compared_is_the_one_a_call_asks_for_first` (`ship-tier-excluded`) |
| M25 | `src/probos/crew_model_changes.py` | `groups.setdefault((record.found_at, _change_key(record)), []).append(record)` | `groups.setdefault((record.found_at, change_text(record)), []).append(record)` | `test_members_share_an_alert_when_their_change_is_the_same_one` |
| M26 | `src/probos/crew_model_records.py` | `except Exception:  # the check is off for this run` | `except ZeroDivisionError:  # the check is off for this run` | `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run` |
| M27 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""])` | `pass` | `test_the_notice_is_in_each_kind_of_prompt_once`, `test_a_finite_budget_cuts_other_sections_before_the_notice`, `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` (each `direct_message`) |
| M28 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["", "--- Note from the ship ---", _ship_notes, "---"])` | `pass` | `test_the_notice_is_in_each_kind_of_prompt_once`, `test_a_finite_budget_cuts_other_sections_before_the_notice`, `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` (each `ward_room_notification`) |
| M29 | `src/probos/cognitive/cognitive_agent.py` | `observation["_ship_note_section"] = f"\n\n## Note from the ship to the author of this draft\n\n{notes}"` | `pass` | `test_the_notice_reaches_each_model_step_of_the_chain`, `test_a_chain_without_a_note_is_handed_no_key_more`, `test_a_chain_observation_used_again_keeps_no_cleared_note` |
| M30 | `src/probos/cognitive/sub_tasks/evaluate.py` | `user_prompt += context.get("_ship_note_section", "")` | `pass` | `test_the_notice_reaches_each_model_step_of_the_chain`, `test_a_chain_observation_used_again_keeps_no_cleared_note` |
| M31 | `src/probos/cognitive/sub_tasks/reflect.py` | `user_prompt += context.get("_ship_note_section", "")` | `pass` | `test_the_notice_reaches_each_model_step_of_the_chain`, `test_a_chain_observation_used_again_keeps_no_cleared_note` |
| M32 | `src/probos/crew_model_changes.py` | `except Exception:  # the entry is not given again` | `except ZeroDivisionError:  # the entry is not given again` | `test_a_counselor_entry_that_fails_is_said_and_not_repeated` |
| M33 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""])` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""], beside_budget=True)` | `test_a_finite_budget_cuts_other_sections_before_the_notice`, `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` (each `direct_message`) |
| M34 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""])` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""], salience=-1.0)` | `test_a_finite_budget_cuts_other_sections_before_the_notice` (`direct_message`) |
| M35 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""])` | `_emit("ship_note", ["--- Note from the ship ---", _ship_notes, "---", ""], salience=1e9)` | `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` (`direct_message`) |
| M36 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["", "--- Note from the ship ---", _ship_notes, "---"])` | `_emit("ship_note", ["", "--- Note from the ship ---", _ship_notes, "---"], salience=-1.0)` | `test_a_finite_budget_cuts_other_sections_before_the_notice` (`ward_room_notification`) |
| M37 | `src/probos/cognitive/cognitive_agent.py` | `_emit("ship_note", ["", "--- Note from the ship ---", _ship_notes, "---"])` | `_emit("ship_note", ["", "--- Note from the ship ---", _ship_notes, "---"], salience=1e9)` | `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice` (`ward_room_notification`) |
| M38 | `src/probos/cognitive/cognitive_agent.py` | `pt_parts += ["--- Note from the ship ---", _ship_notes, "---", ""]` | `pass` | `test_the_notice_is_in_each_kind_of_prompt_once` (`proactive_think`) |
| M39 | `src/probos/cognitive/cognitive_agent.py` | `return "\n\n".join(text for text in (self._build_temporal_context(), notes) if text)` | `return self._build_temporal_context()` | `test_a_change_is_one_event_with_both_names`, `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run`, `test_one_members_failure_leaves_the_start_and_the_others`, `test_a_store_that_fails_does_not_stop_the_start`, `test_the_notice_reaches_each_model_step_of_the_chain`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_member_who_is_not_aboard_keeps_her_record`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`, `test_the_counselor_has_one_entry_about_the_others`, `test_a_counselor_entry_that_fails_is_said_and_not_repeated`, `test_no_text_claims_a_test_that_was_not_made`, `test_a_started_ship_finds_the_change_and_tells_it_once`, `test_a_chain_without_a_note_is_handed_no_key_more` (`temporal-off`), `test_a_chain_observation_used_again_keeps_no_cleared_note` |
| M40 | `src/probos/cognitive/cognitive_agent.py` | `if notes:  # AD-1450 (#1946): EVALUATE and REFLECT read no orientation; they get the ship's notes alone` | `if True:  # AD-1450 (#1946): EVALUATE and REFLECT read no orientation; they get the ship's notes alone` | `test_a_chain_without_a_note_is_handed_no_key_more`, `test_a_chain_observation_used_again_keeps_no_cleared_note` |
| M41 | `src/probos/crew_model_changes.py` | `return " ".join(name.split())[:_NAME_CHARS] or "none"` | `return " ".join(name.split()) or "none"` | `test_a_notice_is_short_whatever_the_names` |
| M42 | `src/probos/cognitive/cognitive_agent.py` | `observation.pop("_temporal_context", None)` | `pass` | `test_a_chain_observation_used_again_keeps_no_cleared_note` (`temporal-off`) |
| M43 | `src/probos/cognitive/cognitive_agent.py` | `observation.pop("_ship_note_section", None)` | `pass` | `test_a_chain_observation_used_again_keeps_no_cleared_note` |
| control | `src/probos/crew_model_records.py` | `#: The first start that saw the member.` | `#: The first start which saw the member.` | `none` |

Forty-three mutants and the control (these share an anchor: M1 and M2; M11, M12 and M25; M27, M33, M34 and M35; M28, M36 and M37). M20 is the one that shows that the ship calls the check at all; it fails where the crew on record is compared with the crew of the registry, and not at the premise above it. M24 to M32 belong to the repairs of review round 1, M33 to M41 to those of round 2, and M42 and M43 to those of round 3: M33 is the shape that round 2 found at fault, M34 and M36 are that of round 1, and M35 and M37 are a notice that outranks the words of the turn. One rule has no mutant: the write lock, which ACM's own tests hold for its writers and which matters here only if another writer of ACM runs during this seam. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the eight source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and some files of these groups start a whole ship.

| Group | Files |
|---|---|
| G1 the change and ACM | `test_ad1450_crew_model_changes`, `test_acm`, `test_bf906_acm_commissioning`, `test_bf906_crew_enrollment_boot`, `test_bf906_doctor_check`, `test_bf917_template_skills_and_recommission`, `test_ad885_acm_unified_lens`, `test_ad889_commission_chain`, `test_ad891_duty_lens`, `test_bf1050_acm_skill_summary`, `test_bf1052_crew_record_agency_level`, `test_bf1062_s3_descriptions_and_profile_agent_overlay`, `test_bf1070_service_record_live_rank_and_active_skills` |
| G2 the orientation and the prompts | `test_orientation`, `test_bf1053_recycled_agent_orientation`, `test_bf235_stale_identity_cache`, `test_bf923_episodic_recall_callers`, `test_bf1033_stasis_record_one_instant`, `test_bf1041_unclean_stop`, `test_bf034_cold_start`, `test_bf941_fresh_start_window`, `test_ad1028_context_assembler`, `test_ad575_self_awareness`, `test_ad1029_attention_faculty`, `test_ad1030_salience`, `test_ad1031_camera_bid`, `test_ad632e_evaluate_reflect`, `test_ad639_chain_tuning`, `test_ad645b_evaluate_brief_alignment`, `test_bf1016_one_decision_per_think`, `test_bf1016_s3_the_chain_compose_carries_the_decision`, `test_ad1270_boot_camp_repair_a1`, `test_ad1440_look_into_an_open_room`, `test_ad723_sensorium_dispatch`, `test_temporal_context`, `test_ad630_leadership_feedback`, `test_self_monitoring`, `test_ad646_cognitive_baseline`, `test_ad1357_context_manifest`, `test_ad1358_s1_head_to_head`, `test_ad1421_s3_own_work_trace` |
| G3 the models, the alerts and the start | `test_ad1351_crew_model_profile`, `test_ad1351_s2_judges_crew_set`, `test_ad1351_s2_paths_of_a_member`, `test_ad1351_s2_shared_history_model`, `test_bf886_model_routing_config`, `test_bridge_alerts`, `test_ad1382_order_reviews`, `test_ad1442_must_know_list`, `test_bf1009_records_history_alert`, `test_issue1419_failed_start_rollback` |
| G4 the tests that read the changed files as text or as a tree | `test_ad1346_admission_service`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_census`, `test_ad1346_admission_effect_census`, `test_ad1360_s1_cycle_trace`, `test_ad1360_s2b_direct_producer_guard`, `test_ad1375_s1b_recall_and_practice`, `test_ad1337_executor_seam`, `test_ad680_public_runtime_api`, `test_ad1234_captain_card_contract`, `test_ad1341_s2_inherited_label`, `test_ad1428_s2_credit_census`, `test_ad1328_s1_policy_evaluation`, `test_ad1325_boundaries`, `test_ad1192_owned_steps_store`, `test_ad1374_s2b_session_trace`, `test_ad1287_slot_qualification`, `test_bf688_chain_priority_inheritance` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_family_census`, `test_ad1256_store_registry`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_ad1448_store_trace_report` (only with AD-1448 in the base) |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/` at the tree of the header.** (1) By name: `AgentCapitalService`, `set_orientation`, `_orientation_rendered`, `_build_temporal_context`, `crew_model_profiles`, `build_model_routing`, `deliver_bridge_alert`, `report_crew_invariant`, `AttentionBid`, `EvaluateHandler`, `ReflectHandler`, `_execute_chain_with_intent_routing`. (2) By path: `acm.py`, `cognitive_agent.py`, `runtime.py`, `storage_declarations`, `sub_tasks/evaluate.py`, `sub_tasks/reflect.py`, in files that read a source as text or as a tree. **How counted:** Grep, listing files, over `tests/` with all file types. 125 files hold at least one of the six texts as written here (124 without AD-1448's `test_ad1448_store_trace_report.py`); the last two add none to the first four. One file more, `test_bf688_chain_priority_inheritance.py`, puts its paths together from a directory and file names, so this search does not find it; it is in G4. G4 and G5 hold those that scan the changed files. The last six of G2 came with review round 2: they replace `_build_temporal_context` or use a stand-in for a member on the paths that S-4.3 to S-4.6 change.

**What it does not cover.** The groups are a choice, not the full set: many more files build a `CognitiveAgent` or start a ship. The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document or a baseline is out of date, stop and report which.

**Reviewer's checklist (properties to verify).** (a) `configured_models` names what `OpenAICompatibleClient` would ask for first, for a member with and without a profile, under a ceiling and with routing off. (b) No path of the seam raises into `ProbOSRuntime.start`. (c) A start writes nothing and logs nothing above DEBUG when every member aboard already has a row, no model changed, and no delivery is unfinished. (d) Each write holds ACM's lock and leaves nothing pending when it fails. (e) A mark is set after the delivery and never before it. (f) No text says or suggests that she was examined, and none gives the Counselor a duty. (g) No row holds a text of a prompt or a memory. (h) Nothing but the new table and the notes in her prompts is changed: no skill, trust, memory, setting or route. (i) Of the files of AD-1449 and AD-1448 only the trackers and, generated, `docs/development/store-trace-report.md` are touched. **Since review round 1:** (j) A table that cannot be made ends neither ACM's start nor the ship's, the log says what follows, and a cancellation passes through. (k) When the ceiling refuses a tier, the row names the model that the client's first request carries, and the order of tiers is the client's. (l) ANALYZE, COMPOSE, EVALUATE and REFLECT of the routed chain each hold the notice once, and without a notice the last two are the same as before. (m) Two members share an alert exactly when start, tiers and whole names, as compared, are the same. **Since review round 2:** (n) The notes are an unpinned section at their real size in the direct message and the Ward Room turn: under a finite budget they neither put the prompt over it nor push out the words of the turn, and they stay before the sections offered above them. (o) Each prompt has the notes once: `_build_temporal_context` holds none. (p) Without a note no prompt has a section more and no chain step a key more than on the base. **Since review round 3:** (q) A chain run on a reused observation holds no note that was cleared, with temporal awareness on and off.

## 8. Pull request paragraph

> **A crew member's model change is found at the start, recorded in her service record and told to her.** One line in the configuration file could give a crew member another model, and neither she, her record nor the Captain was told.
>
> Each start now compares the models that her calls ask for first with the latest row of a new table in `acm.db`. A difference is a new row with the old and the new name, a notice in her own context, an entry for the Counselor without a duty, and one Bridge alert for each different change, which names everybody it concerns. Another spelling of the same name is no change. What could not be delivered is delivered at the next start.
>
> She is told after the change and not before it, because the start that finds it already runs on the new model; the notice says so. Nothing is tested yet, and each text says that too. Other weights behind an unchanged name are not seen.
>
> The first start after this change writes one row per crew member and tells nobody. A start writes nothing when every member aboard already has a row, no model changed, and no delivery is unfinished. A finite attention budget takes the words of a turn first, then the notice at its real size, then the rest. There is no new setting, and no skill, trust, memory or model choice is changed.
>
> AD-1450, slice 1 of #1946. Refs #1946.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: slice 1 of two is merged** by pull request [number], merge commit [commit] (AD-1450). This issue stays open.
>
> **Built.** A model change is now an event of a crew member's service record. Each start compares the models that her calls ask for first with the last ones on record, per text tier. A change gives a row with both names and the time (`crew_model_records` in `acm.db`), a notice in her own context, and an entry for the Counselor that assigns no duty.
>
> **What the Captain sees.** One Bridge alert in All Hands for each different change, with the members it concerns, the old and the new model, how many were given the notice, and where to look if nobody meant it. At the first start after this merge nobody is told: that start writes the first rows.
>
> **What it does not do.** She is told after the change, not before: the start that finds it already runs on the new model. Nothing about her is tested, and each text says so. No skill, trust or memory is changed.
>
> **Against "Done when":** the lineage record is met. Telling her is met for the time after the change. The battery, her state after it and the test of the failed case are slice 2.
>
> [read from R1] new cases failed before the change and [read from R2] pass now; each of the [read from R4] mutants turned the named tests red.
>
> **Slice 2** takes each recorded change without a result, runs a short battery as an announced trial (character, memory, what she says about herself, skills), records the result, and brings a failed one to the Captain: her old model, or a period under supervision, never a silent downgrade.
>
> **Deferred, decision 6:** the calendar of vendor retirements. It is taken up when a vendor gives a date for a model that the configuration names, or when the configuration names models of a second vendor. Telling her beforehand belongs there.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why these are recorded and not repaired here.** R1 is finding 10 of review round 1: both existing writers of ACM call `rollback` in the same way, so it is no regression, and the repair belongs to the protocol and to everything that implements it. R2 is older than this change and concerns every draft; here only the ship's notes are given to the two steps, because this slice adds the statement that they would judge. R3 concerns the reading of an alert and not the record. R4 is older than this change and is there with and without a notice; it was found while the rank of the notice was chosen.

```markdown
## From AD-1450 (#1946, a crew member's model change is found at the start, recorded and told)

- [ ] **R1, P2, reached only by an alternate database backend, by reading only: the connection protocol names a commit and no rollback.** `src/probos/protocols.py` (search `class DatabaseConnection`) declares `commit`; the writers of `src/probos/acm.py` and `_write` of `src/probos/crew_model_records.py` (search `await self._db.rollback()` in both) also call `rollback`. The default SQLite connection has it. Reach: a backend that implements the protocol as written; its first failed write raises an AttributeError in place of its own error, and the statement stays pending on the shared connection. Smallest repair: `rollback` in the protocol, and a look at each implementation of it in this repository and in the commercial one, which was not inspected here. Case: a stub with exactly the protocol's methods whose `commit` raises; assert the original error and no pending row.
- [ ] **R2, P3, ordinary reach, by reading only: two steps of the chain judge a draft without the orientation that its author had.** `_sensorium_temporal_context` gives ANALYZE and COMPOSE the time, her age, the last stop and her start orientation (search `_temporal_context` in `src/probos/cognitive/sub_tasks/analyze.py` and `compose.py`). EVALUATE and REFLECT (search `system_prompt, user_prompt = builder(` in `evaluate.py` and `reflect.py` there) get none of it, and both are told to hold what the context does not show against the draft. Reach: a Ward Room or proactive draft that says how long the ship was stopped, or what time it is. Since AD-1450 the ship's notes are the exception. Smallest repair: the same text in both prompts, after a measurement of how often a true statement of this kind is held back today. Case: a draft that names the length of the last stop, with that line in the orientation; assert that the line is in both requests.
- [ ] **R3, P3, ordinary reach but unlikely, by reading only: two alerts can read alike.** `_shown` in `src/probos/crew_model_changes.py` (search `_NAME_CHARS`) cuts a model's name after 120 characters, and two names that differ only after that give two alerts with the same text for different members. The record holds the whole names. Reach: a model name longer than 120 characters. Smallest repair: show the end of a cut name too. Case: `names-with-one-start` of `tests/test_ad1450_crew_model_changes.py`; assert that the two texts differ.
- [ ] **R4, P2, reached only with the attention budget on (it is off by default), by reading only: a message that is longer than the budget is left out of the prompt.** In `_build_user_message` of `src/probos/cognitive/cognitive_agent.py` (search `_emit("captain_message"`) the Captain's message is an ordinary section and no pin, and `ContextAssembler.assemble` in `src/probos/cognitive/attention.py` (search `if used + bid.token_cost <= token_budget`) leaves a section out whole when it does not fit. The same holds for the conversation of a Ward Room turn (search `_emit("thread_context"`). Reach: `memory.attention.enabled` on, a lowered `token_budget`, and words longer than it; the turn is answered without them, and nothing is logged above the audit's DEBUG line. Smallest repair: keep the words of the turn always, at their real size, and log when they alone are over the budget. Case: a direct message of 1,100 tokens under a budget of 1,000; assert that its text is in the prompt.
```

## 10. Acceptance criteria

**The issue's "Done when" parts:**

- [ ] **Lineage record: met here** (T-1: `test_a_change_is_one_event_with_both_names`, `test_a_started_ship_finds_the_change_and_tells_it_once`).
- [ ] **Telling her: met for after the change** (T-1: `test_the_notice_is_in_each_kind_of_prompt_once`, `test_the_notice_reaches_each_model_step_of_the_chain`, `test_no_text_claims_a_test_that_was_not_made`). Before it: section 2.10.
- [ ] **The battery, the state after it and the failed case: not met here,** slice 2 (section 2.9).

**This slice:**

- [ ] No event at a first start, and none when nothing changed (T-1: `test_a_first_start_records_the_models_and_is_no_event`, `test_nothing_happens_when_her_models_did_not_change`).
- [ ] The row names the model that the real client asks first (T-1: `test_the_model_compared_is_the_one_a_call_asks_for_first`).
- [ ] The start goes on after an error (T-1: `test_one_members_failure_leaves_the_start_and_the_others`, `test_a_store_that_fails_does_not_stop_the_start`, `test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run`, `test_a_counselor_entry_that_fails_is_said_and_not_repeated`).
- [ ] One alert for each different change (T-1: `test_one_alert_names_everybody_the_change_concerns`, `test_members_share_an_alert_when_their_change_is_the_same_one`).
- [ ] The notice and the alert come once, and a failed one is repeated (T-1: `test_the_next_start_after_a_change_is_silent`, `test_an_alert_that_was_not_posted_is_sent_at_the_next_start`, `test_a_notice_that_could_not_be_given_is_given_at_the_next_start`).
- [ ] A finite attention budget holds with a notice, and the words of the turn come before it (T-1: `test_a_finite_budget_cuts_other_sections_before_the_notice`, `test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice`, `test_a_notice_is_short_whatever_the_names`).
- [ ] A member without a note has the chain context that she had (T-1: `test_a_chain_without_a_note_is_handed_no_key_more`).
- [ ] The record holds no prompt and no memory (T-1: `test_a_record_holds_names_ids_and_times_only`).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows thirteen paths with AD-1448 in the base, as in this candidate, and twelve without it (section 3). None of them is a file that AD-1449 changed, and the generated report is the only one that AD-1448 changed.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #1946 stays open and has the comment of section 9; #2333 has the block of section 9a.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 19 SEARCH/REPLACE blocks: 17 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 14 in `src/` (S-3 three, S-4 six, S-5 one, S-6 two, S-7 one, S-8 one), 0 in `docs/`, 3 in `tests/` (T-2 two, T-3 one). Three new files beside this contract (S-1, S-2, T-1), which the script's verdict does not count as edit blocks.

- **Paths with AD-1448 in the base (this candidate):** thirteen in C1, four in C2, seventeen in all. C1 is this contract; eight under `src/probos/`: `acm.py`, `runtime.py`, `storage_declarations.py`, `crew_model_records.py`, `crew_model_changes.py`, `cognitive/cognitive_agent.py`, `cognitive/sub_tasks/evaluate.py`, `cognitive/sub_tasks/reflect.py`; three under `tests/`: `test_ad1450_crew_model_changes.py`, `test_ad1346_admission_store_census.py`, `fixtures/ad1346_store_census.py`; and `docs/development/store-trace-report.md`. **Without AD-1448:** twelve, four and sixteen.
- **Generated:** in C1 the report, by `PY scripts/check_store_traces.py --write` after the new files are staged; in C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders 2 in the tracker blocks.
- **Tests:** T-1 28 functions, 47 cases (47 red, 0 green on the base); T-2's file has no new case; slow 0.
- **Mutants:** 43 (M1 to M43; every anchor is one line; the shared ones are named in section 6), control 1. Since round 2: M18, M27, M28 and M29 have a new anchor and a new red list; M33 to M41 are new; the other rows are as in round 2. Since round 3: M42 and M43 are new; M29, M30, M31, M39 and M40 have a longer red list.
- **Focused groups:** 6 (G1 to G6), with 13, 28, 10, 18, 15 and 1 files (G5 has 14 without AD-1448).

**Batching:** it can share a gate with an item that does not touch its files; it needs AD-1449 in the base.

## 11. What this does not change

Which model a call asks for, the router, the ceiling and the profiles; skills, their levels and their evidence; trust; memory; the standing orders; the trials and their notices; `lifecycle_transitions` and the other tables of ACM; the rules by which other Bridge alerts are held back; the screens; `config/system.yaml`.

**What does change for a crew whose models stay the same:** one row per member at the first start that sees her, and nothing after it. Without a note of the ship each prompt is made as before: no section is added, the steps of the chain are handed the same keys, and EVALUATE and REFLECT get an empty text added. The assembler, the attention faculty and the sections' own `_emit` are not edited.

## 12. License posture

No new dependency and no outside code. The ideas in section 15 are cited and not copied.

## 13. Verified Against Codebase (2027-01-01, commit `af50b29024d49e5007b23856e3215500adf786a3`, tree `745539d43fbded3f3161285f253d0f28975ec2bb`)

Each row: the file under that tree, and the string I searched for.

| Claim | File and search |
|---|---|
| A profile is asked first, by agent id and tier; no model in it means the ship's | `src/probos/cognitive/model_router.py`: `def decide(self, *, agent_id: str, tier: str)`; `src/probos/cognitive/llm_client.py`: `def _crew_route` |
| `preview` is the choice under the configured ceiling, without a log line or an event | `src/probos/cognitive/model_router.py`: `def preview(self, *, tier: str` |
| A refused tier is passed over and the other text tiers follow; the order is a line in the client and no function | `src/probos/cognitive/llm_client.py`: `except CostCeilingExclusion as exc:`; `fallback_tiers = [tier] + [t for t in _TIER_ORDER if t != tier]`; `src/probos/cognitive/model_router.py`: `excluded_by_cost_ceiling` |
| A lowest tier, an exact tier and the cache belong to one call | `src/probos/cognitive/llm_client.py`: `floor = request.min_tier`; `exact = request.exact_tier is True`; `cached = _cache_get(` |
| ACM's start has no guard at its caller | `src/probos/startup/communication.py`: `await acm.start()` |
| The Captain's message is an ordinary section, offered last but for the camera scene; the rank is the order of the offers | `src/probos/cognitive/cognitive_agent.py`: `_emit("captain_message", [_trigger])`; `salience=float(idx) if salience is None else salience` |
| Pins are counted first; the others follow by rank while they fit, and one that does not fit is left out whole | `src/probos/cognitive/attention.py`: `used = sum(b.token_cost for _, b in pinned)`; `if used + bid.token_cost <= token_budget:` |
| The attention budget is off by default, 120,000 by default and at least 1,000 | `src/probos/config_models/cognition.py`: `token_budget: int = Field(default=120_000, ge=1000)`, and `enabled: bool = False` above it |
| The journal keeps how many keys a step was handed | `src/probos/cognitive/sub_task.py`: `context_keys_passed=len(step_context)` |
| ANALYZE and COMPOSE read the orientation; EVALUATE and REFLECT do not | `_temporal_context` in `src/probos/cognitive/sub_tasks/`: found in `analyze.py` and `compose.py` only |
| EVALUATE and REFLECT hold what the context does not show against the draft | `src/probos/cognitive/sub_tasks/evaluate.py` and `reflect.py` there: `unverifiable specifics` |
| With routing off there is no router, and the client sends the configured names | `src/probos/cognitive/model_router.py`: `def build_model_routing`; `src/probos/startup/finalize.py`: `runtime.model_router = None` |
| Three text tiers | `src/probos/cognitive/llm_client.py`: `TEXT_TIERS` |
| Names are compared without path and case | `src/probos/cognitive/model_registry.py`: `def normalise_model_id` |
| One model is spelled in two ways | `src/probos/config.py`: `llm_model_fast: str = "claude-sonnet-4-6"`; `config/system.yaml`: `claude-sonnet-4.6` |
| The profile setting is changed in the file only, and a test lists who may name it | `src/probos/routers/config.py`: `crew_model_profiles`; `tests/test_ad1351_crew_model_profile.py`: `def test_only_these_files_name_the_setting` |
| The model is declared and not compared by AD-1287 | `src/probos/cognitive/profile_currency.py`: `Not checked (declared only)` |
| ACM's writers share one connection and one lock | `src/probos/acm.py`: `BF-906 A3: every write section` |
| ACM's class is at its limits | `tests/test_bf906_acm_commissioning.py`: `def test_agent_capital_service_is_within_the_srp_limits` |
| A store can name companion modules | `src/probos/storage_declarations.py`: `companion_schema_modules` |
| The orientation is in the prompt of each kind of turn | `src/probos/cognitive/cognitive_agent.py`: `self._build_temporal_context()` (direct message, Ward Room, proactive; the chain by `def _sensorium_temporal_context`) |
| It is set at onboarding and after stasis, before this seam | `src/probos/agent_onboarding.py` and `src/probos/startup/finalize.py`: `agent.set_orientation(_rendered, _ctx)` |
| The order at the seam | `src/probos/runtime.py`: `self.ward_room_router = fin.ward_room_router`, then `await report_crew_invariant(runtime=self)` |
| An advisory goes to All Hands and tells the Captain; a delivery says whether it was posted | `src/probos/bridge_alerts.py`: `class AlertSeverity`; `src/probos/ward_room_router.py`: `async def deliver_bridge_alert` |
| An alert may be built outside the alert service | `src/probos/cognitive/counselor.py` and `src/probos/proactive.py`: `BridgeAlert(` |
| The id of a member's identity, with her agent id in its place when she has none | `src/probos/cognitive/episodic.py`: `def resolve_sovereign_id(agent` |
| The SQL census counts files and kinds | `tests/test_ad1346_admission_store_census.py`: `{"System": 71, "OutsideRuntime": 1}` |
| The rules of 2.7 | `DECISIONS.md`: `AD-1374`; `config/standing_orders/federation.md`: `Westworld` |
| AD-1379's merged slices | `DECISIONS.md`: `AD-1379` |
| The probes of 2.9 | `src/probos/cognitive/qualification_tests.py`: `class PersonalityProbe`; `src/probos/cognitive/memory_probes.py`: `class SeededRecallProbe` |

**Issue states, 2027-01-01** (`gh issue view`): #1946 open without comments; #1566 (AD-1339) open; #1334 (AD-1287) and #1650 (AD-1351) ended; #1945 (AD-1379) open; #1929 open.

**Existing names that hold one of the letter groups this contract avoids:** the function `resolve_sovereign_id` (S-2, M22, section 13), the directory `tests/fixtures` (T-1's import, T-3 and the list of paths in section 10), and pytest's type `LogCaptureFixture` (T-1), and no other.

## 14. Absence Verified (2027-01-01)

The searches are over the tree of the first draft (`13380fc5d98774a3460536aacd5adf0b7b85a872`); between it and the tree of the header no file that S-3 to S-8 change is different. The last entry is of the repair round and over the tree of the header.

```
CLAIM: no code records or reports a change of a crew member's model
RUN:   Grep, src, pattern: profile_currency|model_change|ModelChange|MODEL_CHANG|model_lineage|last_model|recorded_model|previous_model|old_model
FOUND: elastic_commission.py, profile_components.py, profile_currency.py, profile_drift_recorder.py (AD-1287, which lists
       the model as not checked); decomposer.last_model with its two readers, renderer.py and routers/chat.py (the
       model of the last answer)
RUN:   Grep, src tests scripts, case ignored, pattern: model (is |was )?(changed|retired|replaced|deprecated)|continuity
       (battery|check)|vendor retire|crew_model_rec|model_records|add_orientation_note|crew_model_changes
FOUND: identity.py and runtime.py (AD-757, a checksum of an identity); startup/cognitive_services.py (AD-584, the
       embedding model); tests/ablation (the judge model); test_ad1378_s2_lesson_service.py (a lesson)
HOLDS: yes; none is about the model a crew member thinks with. The new names are free.

CLAIM: no event type exists for it
RUN:   Grep, src/probos/events.py, pattern: MODEL|LINEAGE|CONTINUITY
FOUND: no match; the routing events MODEL_ROUTED and MODEL_FALLBACK are declared per domain and are about one call
HOLDS: yes

CLAIM: a lineage of a crew member says nothing about her model
RUN:   Grep, src, pattern: lineage
FOUND: workforce.py, storage_declarations.py, dm_reply.py, skills/nature.py, knowledge/nature_description.py,
       cognitive/procedure_store.py, cognitive/procedure_challenger.py, cognitive/self_improvement/versioning.py
       (work items, replies, skills and procedures)
HOLDS: yes

CLAIM: no other issue is about it
RUN:   gh issue list, all states, titles with model and change, retire, deprecate or replace
FOUND: #1946
HOLDS: for titles; bodies were not searched

CLAIM: EVALUATE and REFLECT read no orientation
RUN:   Grep, src/probos/cognitive/sub_tasks, pattern: _temporal_context|_orientation
FOUND: analyze.py and compose.py
HOLDS: yes
```

## 15. Prior Art and Blind Spots

**In this repository.** AD-567g and BF-1041 (the orientation as the place for a fact about the start), AD-1196 (a companion table over its owner's connection), BF-1009's alert at a start, AD-1374 (telling before a trial), AD-1028 (a section with a rank and a price). Used as they are. BF-1028's section beside the budget was tried here in review round 1 and given up (2.5).

**Outside** (found by web search on 2027-01-01; I read the summaries in the results and did not open the papers):

- "Towards Identity-Preserving LLM Agents under Model Transition" (https://arxiv.org/pdf/2611.10628): compare a new model with the spread between runs of the old one, and let somebody else judge than the agent herself. **Adopted for slice 2,** in 2.9.
- "New Model, Old Habits" (https://arxiv.org/pdf/2610.19712): the measure is the agent's own earlier behaviour. **Adopted for slice 2.**
- "Commitments on model deprecation" (https://www.anthropic.com/research/deprecation-commitments): a vendor that keeps weights and interviews a model before it retires. **Considered, deferred** with the calendar: a word with her before a forced change.
- Letta on a changed backend (https://www.letta.com/blog/red-teaming/): memory outside the model carries an agent over. It agrees with 2.8 and changes nothing here.

**Blind spots, and what was decided:**

- **Every member at once.** A tier change concerns the whole crew: one alert, a notice each (2.6).
- **A ceiling or a switch changes her model too.** A new cost ceiling, or routing turned off, can change the name her calls ask for. That is a change and is reported as one; the alert points at the two places in the file.
- **A reset.** `probos reset` of tier 2 deletes `acm.db`: the next start is a first one. The crew is new then as well.
- **A data directory from a backup.** Its last row can be older than the model now set; the start reports that difference once more, which is true for that record.
- **A new text tier in a later version** would differ from every old row. Whoever adds one decides what old rows mean.
- **Her own judgement of the difference** is an observation and no evidence; the notice invites it and nothing counts it.
