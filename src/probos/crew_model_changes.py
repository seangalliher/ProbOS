"""AD-1450 (#1946): a crew member's model change is found at the ship's start, recorded, and told to her.

At each start the models that her calls ask for first are compared with her latest row in ``CrewModelRecords``. A
difference is a model change: a new row, a notice beside her start orientation, an entry for the Counselor and one Bridge
alert for each different change. It changes nothing else: no skill, trust, memory, setting or choice of model.

The start that finds a change already runs on the new model, so nobody can be told before it. No text here may say
that she was examined, or promise that she will be: each is still read after the test, which has texts of its own
(``crew_model_checks``, AD-1451).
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
        "This record comes from comparing the names of models. That comparison has not tested how you remember, "
        "reason or speak. If the ship tests you because of it, each prompt says that it is a test, and the result is "
        "a text of its own. "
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
        "They have a notice in their own context. The ship compared the names of models; that has not tested anything "
        "in them.",
        "If the ship tests a member because of it, each prompt says that it is a test, and the result comes in an "
        "entry of its own.",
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
            "ship altered nothing else: no skill, trust, memory or setting. It compared the names of models; that "
            "has not tested what the new model changes in them. If the ship tests a member because of it, each prompt "
            "says that it is a test, and an alert of its own brings the result. If nobody meant "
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
