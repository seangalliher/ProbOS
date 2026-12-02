"""AD-1378 S0 (#1935): ``play_synth_phrase`` -- an agent plays a phrase on the Captain's synthesizer voice (contract section 8).

The agent writes note events in beats and chooses an intent. The tool reads the request (the faculty's phrase first, then the
violin skill's intent and marks), has the skill's performer shape the curves, opens a take with the practice record service,
plays it through the music host client and closes the take as the outcome says. It never says a phrase played unless the host
said so and the render was not silent, and it never raises except ``CancelledError``.

``ToolResult.error`` is set for exactly four reasons, the faults (``host_unavailable``, ``host_failed``, ``timeout``, ``silent``), so
a fault observer sees a fault. Its text is ``"<reason>: <sentence>"``, with the sentence the result's ``output`` carries, because the
agentic loop shows the agent ``error`` alone when it is set (``swe_harness/tool_call.py``, ``_capture_conversion``): the agent is
told what happened only if the sentence is in it. Every other reason leaves ``error`` unset, and the agent reads ``output``.

AD-1378 S2 (L4c1): a call can be one beat of the Captain's lesson open for her in this conversation. ``runtime.lessons`` and
``runtime.audio_floor`` are looked up on the runtime as each step needs them. After the performer has shaped the phrase, the lesson
service, when one is wired, is asked for a ticket. The phrase sounds inside ``hold_floor``: the floor's ``play`` hold when a
floor is wired, where a taken floor is ``busy``. With a ticket, the music host client is given the ticket's reservation as the
destination to record to, and the service is asked to complete the ticket exactly once on every way out, before the take is
settled (closed or discarded), because a take that is closed is closed with what the completion gives (``lesson=``). That
completion and the settlement run as a task of their own: the caller waits for it, and a caller cancelled meanwhile waits at
most ``CANCEL_CLOSE_S``, then raises its cancellation while the task goes on without it. The result gains a ``lesson`` block
only when the service answers with one. With no service wired, the floor hold while the phrase sounds is the only change from
before lessons. A fault's ``error`` stays S0's text inside a lesson, because the agentic loop shows the agent that text alone
and the fault lane keys on it; a ``lesson`` block, when there is one, is in ``output`` for the record.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from probos.audio.expressive.host_client import HostDescription, HostRefusal, PlayOutcome
from probos.audio.expressive.phrase import COUNT_IN_MAX, MAX_NOTE_BEATS, MAX_NOTES, TEMPO_MAX, TEMPO_MIN, Phrase, PhraseProblem
from probos.audio.expressive.protocol import SILENT_DBFS
from probos.audio.floor import FloorBusy
from probos.skills.violin.intent import INTENT_CHOICES, INTENT_DEFAULTS, MAX_MARKS, NOTE_MARKS, Interpretation, read_take_request
from probos.skills.violin.performer import Performance, perform
from probos.tools.conversation_scope import in_conversation_thread
from probos.tools.lesson_hook import hold_floor, lesson_call
from probos.tools.lesson_port import LessonRefusal
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from pathlib import Path

    from probos.audio.floor import AudioFloor
    from probos.skills.violin.practice_record import PracticeRecordService, Take
    from probos.tools.lesson_port import BeatTicket, LessonFeedback, LessonPort

logger = logging.getLogger(__name__)

SYNTH_TOOL_ID = "play_synth_phrase"
# A child or crew run carries one of these context keys; the tool is never offered to one (contract section 8, D8).
SYNTH_WITHHELD_CONTEXT_KEYS = frozenset({"_delegation_depth", "_crew_session_id", "_crew_work_item_id", "_dispatched_work_item_id"})
CANCEL_CLOSE_S = 5.0  # how long a cancelled caller waits for its take to be closed as cancelled

DESCRIPTION = (
    "Play a phrase on your synthesizer voice: a software instrument the Captain chose, sounding through his audio "
    "interface. This is you playing a synthesizer voice from note events, not playing a physical instrument, so describe "
    "it that way. You do not hear the result; the Captain's spoken reply is your feedback. Give the key and tempo the "
    "Captain asked for and the notes in beats. Choose how to perform it with the intent (dynamics, shape, articulation, "
    "vibrato, bow) and optional marks on single notes; your performer rules turn that into the instrument's expression, "
    "bow and vibrato, and never change your notes or their timing. The whole phrase plays as written, one phrase at a "
    "time. Each take is recorded in Ship's Records with your note events, your intent and the version of your performer "
    "rules, and the Captain's next words become his verdict, word for word. If the result says nothing was played, tell "
    "the Captain that plainly."
)

_SMOKE = "The Captain can run scripts/musichost_smoke.py to check it."
_PERFORMER_FAILED = "The performer could not shape this phrase, so nothing was played."
_PLAYED_NOTE = "The phrase played through the Captain's interface. You did not hear it; ask the Captain how it sounded."
_NOT_RECORDED = "This take was not recorded."
_CANCELLED = "the caller was cancelled during the phrase"  # logged with a take closed as cancelled, never shown to the agent
_LISTENING = "A listen is running, so nothing was played. Try again when it has finished."
_FLOOR_HELD_FOR_CAPTURE = "the audio floor is held for a listen"  # PlayOutcome.detail when the floor's hold is a capture

MESSAGES: Mapping[str, str] = MappingProxyType(
    {
        "not_enabled": "The synthesizer voice is not enabled for you, so nothing was played.",
        "not_in_conversation": "The synthesizer voice plays only in a conversation with the Captain, so nothing was played.",
        "host_unavailable": f"The music host is not running, so nothing was played. {_SMOKE}",
        "no_instrument": f"The music host has no instrument loaded, so nothing was played. {_SMOKE}",
        "busy": "The synthesizer voice is still playing another phrase, so nothing was played. Try again when it has finished.",
        "cancelled": "The phrase was stopped before it finished, so it did not play as written.",
        "host_failed": "The music host failed while playing the phrase, so it did not play as written.",
        "timeout": "The music host did not finish the phrase in time and was stopped, so it did not play as written.",
        "silent": (
            "The instrument rendered silence, so nothing audible was played. "
            "The Captain can run scripts/musichost_smoke.py --controls to check its controller map."
        ),
    }
)
_FAULTS = frozenset({"host_unavailable", "host_failed", "timeout", "silent"})  # the reasons that also set ToolResult.error
_RECORDED = frozenset({"cancelled", "host_failed", "timeout"})  # an unplayed status that reached the host and is recorded
_DISCARDED = frozenset({"busy", "host_unavailable", "no_instrument"})  # an unplayed status that sounded nothing: no record
_DESCRIBE_REASONS = frozenset({"host_unavailable", "no_instrument"})

_INTENT_HELP: Mapping[str, str] = MappingProxyType(
    {
        "dynamics": "How loud the phrase is.",
        "shape": "How the loudness moves across the phrase.",
        "shape_amount": "How strongly the shape moves.",
        "articulation": "How the notes are joined or separated.",
        "vibrato": "Which notes carry vibrato.",
        "vibrato_width": "How wide the vibrato is.",
        "vibrato_speed": "How fast the vibrato is.",
        "bow": "How firmly the bow is pressed.",
    }
)

_Answer = tuple[dict[str, Any], str | None]  # ``ToolResult.output`` and ``ToolResult.error``


def allowlisted_agent_type(runtime: Any, agent_id: str) -> str | None:
    """The ``agent_type`` of ``agent_id`` when it is registered and on ``music.crew_allowlist``; ``None`` for anyone else."""
    allowlist = getattr(getattr(getattr(runtime, "config", None), "music", None), "crew_allowlist", None)
    registry = getattr(runtime, "registry", None)
    if type(agent_id) is not str or not agent_id or registry is None or not isinstance(allowlist, (list, tuple)):
        return None
    agent_type = getattr(registry.get(agent_id), "agent_type", None)
    return agent_type if type(agent_type) is str and agent_type in allowlist else None


def _not_played(reason: str, message: str | None = None) -> _Answer:
    sentence = MESSAGES[reason] if message is None else message
    output = {"status": "not_played", "reason": reason, "message": sentence}
    return output, f"{reason}: {sentence}" if reason in _FAULTS else None


@dataclass(frozen=True)
class _Call:
    """What one invoke knows of the phrase it plays: who asked and where, and the phrase with its interpretation, its performance and the
    host it is played on."""

    agent_id: str
    agent_type: str
    thread_id: str
    phrase: Phrase
    interpretation: Interpretation
    performance: Performance
    hello: HostDescription


def _input_schema() -> dict[str, Any]:
    intent = {
        key: {"type": "string", "enum": list(choices), "default": INTENT_DEFAULTS[key], "description": _INTENT_HELP[key]}
        for key, choices in INTENT_CHOICES.items()
    }
    note = {
        "type": "object",
        "properties": {
            "pitch": {
                "type": ["integer", "string"],
                "description": "A MIDI note number from 0 to 127, or a note name such as F#4 (C4 is middle C).",
            },
            "beat": {"type": "number", "minimum": 0, "description": "Where the note starts, in beats from the start of the phrase."},
            "beats": {
                "type": "number",
                "minimum": 0,
                "maximum": MAX_NOTE_BEATS,
                "description": "How long the note lasts, in beats (more than 0).",
            },
            "velocity": {"type": "integer", "minimum": 1, "maximum": 127, "default": 80, "description": "How hard the note starts."},
            "marks": {
                "type": "array",
                "maxItems": MAX_MARKS,
                "uniqueItems": True,
                "items": {"type": "string", "enum": list(NOTE_MARKS)},
                "description": "Optional marks on this note. vibrato and no_vibrato exclude each other.",
            },
        },
        "required": ["pitch", "beat", "beats"],
    }
    return {
        "type": "object",
        "properties": {
            "tempo_bpm": {"type": "number", "minimum": TEMPO_MIN, "maximum": TEMPO_MAX, "description": "The tempo the Captain asked for."},
            "key": {"type": "string", "description": "The key the Captain asked for, for example D major."},
            "time_signature": {"type": "string", "default": "4/4", "description": "The meter, for example 3/4."},
            "count_in_beats": {
                "type": "integer",
                "minimum": 0,
                "maximum": COUNT_IN_MAX,
                "default": 4,
                "description": "Click beats before the first note.",
            },
            "click": {"type": "boolean", "default": True, "description": "Whether the count-in is clicked."},
            "title": {"type": "string", "description": "An optional name for the phrase."},
            "notes": {"type": "array", "minItems": 1, "maxItems": MAX_NOTES, "items": note, "description": "The notes, in beats."},
            "intent": {
                "type": "object",
                "properties": intent,
                "description": "How to perform the phrase. Every key is optional and takes its default.",
            },
        },
        "required": ["tempo_bpm", "key", "notes"],
    }


class SynthPhraseTool:
    """The AD-423a ``Tool`` protocol (duck-typed); ``invoke`` never raises except ``CancelledError``.

    The host client, the practice record service, the thread store, the lesson service and the audio floor are looked up on the
    runtime by each call as it needs them, so a take reaches whatever startup wired.
    """

    def __init__(self, *, runtime: Any) -> None:
        self._runtime = runtime
        self._closing: set[asyncio.Task[Any]] = set()  # takes of cancelled callers, and the finishes of lesson plays, still running

    @property
    def tool_id(self) -> str:
        return SYNTH_TOOL_ID

    @property
    def name(self) -> str:
        return "Play synthesizer phrase"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.UTILITY_AGENT

    @property
    def description(self) -> str:
        return DESCRIPTION

    @property
    def input_schema(self) -> dict[str, Any]:
        return _input_schema()

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        started = time.monotonic()
        try:
            refusal = refuse_undeclared_params(self, params)
            if refusal is not None:
                return refusal
            output, error = await self._play(params, context if isinstance(context, dict) else {})
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("AD-1378: play_synth_phrase failed unexpectedly; the agent is told nothing was played")
            output, error = _not_played("host_failed")
        return ToolResult(output=output, error=error, duration_ms=(time.monotonic() - started) * 1000.0)

    async def _play(self, params: dict[str, Any], context: dict[str, Any]) -> _Answer:
        runtime = self._runtime
        music = getattr(getattr(runtime, "config", None), "music", None)
        agent_id = str(context.get("agent_id") or "")
        # BF-965: the registry resolves every registered tool, so the allowlist is checked again here.
        agent_type = allowlisted_agent_type(runtime, agent_id) if getattr(music, "enabled", False) is True else None
        client = getattr(runtime, "music_host", None)
        records = getattr(runtime, "practice_records", None)
        if agent_type is None or client is None or records is None:
            return _not_played("not_enabled")
        from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
        from probos.execution.turn_provenance import CAPTAIN_CONVERSATION_AGENT

        # A grant can register this tool for a crew child or a work item; provenance is checked here as well as in the offer.
        if SYNTH_WITHHELD_CONTEXT_KEYS.intersection(context) or DISPATCHED_WORK_ITEM_RUN.get() is True:
            return _not_played("not_in_conversation")
        if not agent_id or CAPTAIN_CONVERSATION_AGENT.get() != agent_id:
            return _not_played("not_in_conversation")
        thread_id = context.get("thread_id")
        if not await in_conversation_thread(runtime, agent_id, thread_id):
            return _not_played("not_in_conversation")
        hello = await client.describe()
        if isinstance(hello, HostRefusal):
            return _described_refusal(hello)
        request = read_take_request(params, pitch_range=hello.pitch_range, max_seconds=music.max_phrase_seconds)
        if isinstance(request, PhraseProblem):
            return _not_played("invalid_phrase", request.message)
        phrase, interpretation = request
        try:
            performance = perform(phrase, interpretation, controls=hello.controls)
        except Exception:
            logger.exception("AD-1378: the performer failed on a phrase that validated; nothing is played")
            return _not_played("invalid_phrase", _PERFORMER_FAILED)
        lessons: LessonPort | None = getattr(runtime, "lessons", None)
        floor: AudioFloor | None = getattr(runtime, "audio_floor", None)
        ticket = None if lessons is None else await lessons.begin_beat(agent_id, thread_id, "play")
        if isinstance(ticket, LessonRefusal):
            return _not_played(ticket.code, ticket.message)
        call = _Call(agent_id, agent_type, thread_id, phrase, interpretation, performance, hello)
        if lessons is not None and ticket is not None:
            return await self._lesson_play(lessons, ticket, records, client, floor, call)  # no await from the ticket to the ``try``
        take = await _opened(records, call)
        try:
            outcome = await _sounded(client, floor, call)
        except asyncio.CancelledError:
            await self._close_cancelled(records, take)
            raise
        return await _settle(records, take, phrase, performance, hello, outcome)

    async def _lesson_play(
        self,
        lessons: LessonPort,
        ticket: BeatTicket,
        records: PracticeRecordService,
        client: Any,
        floor: AudioFloor | None,
        call: _Call,
    ) -> _Answer:
        """The phrase as one beat of the lesson: the take, then the sound inside ``hold_floor`` (the floor's ``play`` hold when a floor
        is wired) with the ticket's reservation given to the client as the destination to record to, then ``_finish``. A play the
        caller's cancellation cuts short is finished as ``cancelled``, which ``_finish`` then raises. Nothing awaits between the
        ticket's issue and the ``try``."""
        outcome = PlayOutcome("cancelled", detail=_CANCELLED)
        take: Take | None = None
        cancelled = False
        try:
            take = await _opened(records, call)
            outcome = await _sounded(client, floor, call, record_to=ticket.reservation.path)
        except asyncio.CancelledError:
            cancelled = True
        return await self._finish(lessons, ticket, records, take, call, outcome, cancelled)

    async def _finish(
        self,
        lessons: LessonPort,
        ticket: BeatTicket,
        records: PracticeRecordService,
        take: Take | None,
        call: _Call,
        outcome: PlayOutcome,
        cancelled: bool,
    ) -> _Answer:
        """Complete the ticket and settle the take (``_tail``), as a task of its own that the caller's cancellation cannot reach: the
        service raises a cancellation that reaches its completion and gives no fields back, and the take record would then lose what the
        lesson says of it. The caller waits for it. A caller already cancelled, or cancelled during the wait, waits at most
        ``CANCEL_CLOSE_S`` (a second cancellation cuts that short), is told by a WARNING when the task is still running, and then raises
        its cancellation: the task goes on without it."""
        tail = asyncio.create_task(_tail(lessons, ticket, records, take, call, outcome))
        self._closing.add(tail)
        tail.add_done_callback(self._closing.discard)
        try:
            if not cancelled:
                await asyncio.wait({tail})
        except asyncio.CancelledError:
            cancelled = True
        if cancelled:
            try:
                await asyncio.wait({tail}, timeout=CANCEL_CLOSE_S)
            except asyncio.CancelledError:
                pass  # a second cancellation: the caller is released at once
            if not tail.done():
                logger.warning(
                    "AD-1378: the caller of a cancelled lesson play was released while its finish was still running; the finish goes on"
                )
            raise asyncio.CancelledError
        if tail.cancelled():
            logger.warning("AD-1378: the finish of a lesson play was cancelled before it ended; the take may not be recorded")
            return _not_played("cancelled")
        (output, error), feedback = tail.result()
        if feedback is not None:
            output["lesson"] = feedback.as_result()
        return output, error

    async def _close_cancelled(self, records: PracticeRecordService, take: Take | None) -> None:
        """Close a take whose caller was cancelled as ``cancelled``, shielded from a second cancellation and bounded."""
        if take is None:
            return
        closing = asyncio.create_task(_close(records, take, "cancelled", error=_CANCELLED))
        self._closing.add(closing)
        closing.add_done_callback(self._closing.discard)
        try:
            await asyncio.wait_for(asyncio.shield(closing), timeout=CANCEL_CLOSE_S)
        except TimeoutError:
            logger.warning(
                "AD-1378: closing the cancelled take took more than %g s; the caller is released and the close goes on",
                CANCEL_CLOSE_S,
            )


def _described_refusal(refusal: HostRefusal) -> _Answer:
    if refusal.code in _DESCRIBE_REASONS:
        return _not_played(refusal.code)
    logger.warning(
        "AD-1378: the music host refused the hello with %s (%s); answered host_unavailable", refusal.code, refusal.detail[:200]
    )
    return _not_played("host_unavailable")


async def _opened(records: PracticeRecordService, call: _Call) -> Take | None:
    """The take for the phrase, or ``None`` when one could not be opened: the phrase is then played and not recorded. Raises only
    ``CancelledError``."""
    try:
        return await records.open_take(
            call.agent_id, call.agent_type, call.thread_id, call.phrase, call.interpretation, call.performance, call.hello
        )
    except Exception:
        logger.exception(
            "AD-1378: a take could not be opened for agent %s; the phrase is played and not recorded", call.agent_id[:12]
        )
        return None


async def _sounded(client: Any, floor: AudioFloor | None, call: _Call, **extra: Path) -> PlayOutcome:
    """The host's outcome for the phrase, played inside ``hold_floor`` (the floor's ``play`` hold when a floor is wired): a floor that
    is held is ``busy`` and a client that raises is ``host_failed``. Raises only ``CancelledError``. ``extra`` is ``record_to``, which
    only a lesson's play passes."""
    try:
        async with hold_floor(floor, "play", call.agent_id):
            return await client.play(call.phrase, call.performance, **extra)
    except FloorBusy as busy:
        return PlayOutcome("busy", detail=_FLOOR_HELD_FOR_CAPTURE if busy.held_kind == "capture" else str(busy))
    except Exception as exc:
        logger.exception("AD-1378: the music host client raised instead of answering; recorded as host_failed")
        return PlayOutcome("host_failed", detail=f"the music host client raised {type(exc).__name__}")


async def _close(records: PracticeRecordService, take: Take | None, outcome: str, **facts: Any) -> str | None:
    """The take's record path, or ``None`` when there is no take or its write failed. Raises only ``CancelledError``."""
    if take is None:
        return None
    try:
        return await records.close_take(take, outcome, **facts)
    except Exception:
        logger.exception("AD-1378: the take could not be closed as %s; it is not recorded", outcome)
        return None


async def _settle(
    records: PracticeRecordService,
    take: Take | None,
    phrase: Phrase,
    performance: Performance,
    hello: HostDescription,
    outcome: PlayOutcome,
    extra: Mapping[str, Any] = MappingProxyType({}),
) -> _Answer:
    """Step 9: the tool's answer for the host's outcome, and the take closed or discarded to match. ``extra`` is given to every close
    (``lesson=``, for a lesson's take): without it ``close_take`` is called as it was before lessons."""
    status = outcome.status
    if status == "played":
        silent = outcome.peak_dbfs is not None and outcome.peak_dbfs < SILENT_DBFS
        path = await _close(
            records,
            take,
            "silent" if silent else "played",
            played_s=outcome.played_s,
            peak_dbfs=outcome.peak_dbfs,
            peak_scaled=outcome.peak_scaled,
            control_events=outcome.control_events,
            **extra,
        )
        if silent:
            return _not_played("silent")
        note = _PLAYED_NOTE if path is not None else f"{_PLAYED_NOTE} {_NOT_RECORDED}"
        played = {
            "status": "played",
            "take_id": None if take is None else take.take_id,
            "record": path,
            "seconds": outcome.played_s,
            "notes": len(phrase.notes),
            "instrument": hello.instrument,
            "heard": False,
            "rules": performance.rules_id,
            "dropped_controls": list(performance.dropped_controls),
            "note": note,
        }
        return played, None
    if status in _DISCARDED:
        if take is not None:
            records.discard_take(take)
        return _not_played(status, _LISTENING if status == "busy" and outcome.detail == _FLOOR_HELD_FOR_CAPTURE else None)
    if status not in _RECORDED:
        logger.error("AD-1378: the music host client answered a status it does not define (%.40r); answered host_failed", status)
        status = "host_failed"
    await _close(records, take, status, error=outcome.detail, **extra)
    return _not_played(status)


async def _tail(
    lessons: LessonPort, ticket: BeatTicket, records: PracticeRecordService, take: Take | None, call: _Call, outcome: PlayOutcome
) -> tuple[_Answer, LessonFeedback | None]:
    """What a lesson's play does once the sound is over: the lesson's completion first, because the take record holds the fields it
    gives (``lesson=``, ``None`` when the service raised: the take is then settled as a take outside a lesson is), then S0's
    settlement with them. It runs as a task of its own (``SynthPhraseTool._finish``). The answer is S0's and the service's block."""
    got = await lesson_call(lessons.complete_play(ticket, take=take, phrase=call.phrase, outcome=outcome))
    fields, feedback = got or (None, None)
    answer = await _settle(records, take, call.phrase, call.performance, call.hello, outcome, extra={"lesson": fields})
    return answer, feedback
