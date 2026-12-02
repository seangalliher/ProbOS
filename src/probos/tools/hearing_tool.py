"""AD-1378 S1 (#1935): ``listen_to_sound`` -- an agent hears one phrase of the Captain's instrument as measured numbers (contract
section 8).

The tool reads the instrument input for one phrase through the hearing listener and gives the agent what the faculty measured:
each note's pitch, when it starts, how long it lasts and its level, never sound. The Captain's mute is read through
``HearingControl`` only. A listen is a ticket from ``begin_listen`` to ``finish_listen`` (R11): a mute at any point before the
result is built discards what the listen measured, and the result is built with no await after the ticket says so. The tool
writes nothing: no thread message, no record, no file. It never raises except ``CancelledError``.

``ToolResult.error`` is set for the faults only (section 8's table), to ``"<reason>: <message>"``: the loop shows the agent
``error`` alone when it is set, so the reason and the pinned sentence travel together. Every other status is an
``output`` the agent reads, and every ``output`` states ``hearing`` and ``input_read``.

AD-1378 S2 (L4c1): a call can be one beat of the Captain's lesson open for her in this conversation. ``runtime.lessons`` and
``runtime.audio_floor`` are looked up on the runtime as each step needs them. A call that passes S1's own checks asks the lesson
service, when one is wired, for a ticket. The listen runs inside ``hold_floor``: the floor's ``capture`` hold when a floor is
wired, where a taken floor answers ``busy``. With a ticket, the listener is given the ticket's reservation as the destination
to record to, and the service is asked to complete the ticket exactly once on every way out, after any hold has ended. The
result gains a ``lesson`` block only when the service answers with one; a muted call is S1's muted answer, with the block when
the service gives one. With no service wired, the floor hold is the only change from before lessons. A fault's ``error`` stays
S1's text inside a lesson, because the agentic loop shows the agent that text alone and the fault lane keys on it; a
``lesson`` block, when there is one, is in ``output`` for the record.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from probos.audio.floor import FloorBusy
from probos.audio.hearing.control import ListenTicket
from probos.audio.hearing.features import A4_HZ, HearingResult, HeardNote, HeardPhrase, segment
from probos.audio.hearing.listener import ListenOutcome
from probos.audio.hearing.protocol import LISTEN_MAX_S, LISTEN_MIN_S, UNTIL_CHOICES
from probos.tools.conversation_scope import in_conversation_thread
from probos.tools.lesson_hook import hold_floor, lesson_call
from probos.tools.lesson_port import LessonRefusal
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.audio.floor import FloorGrant
    from probos.audio.hearing.control import HearingControl
    from probos.audio.hearing.listener import HearingListener
    from probos.audio.hearing.protocol import CapturedEvent, ListenReply, ListeningEvent
    from probos.tools.lesson_port import BeatTicket, LessonPort

logger = logging.getLogger(__name__)

HEARING_TOOL_ID = "listen_to_sound"
# A child or crew run carries one of these context keys; the tool is never offered to one (contract section 8, D-H5-2).
HEARING_WITHHELD_CONTEXT_KEYS = frozenset({"_delegation_depth", "_crew_session_id", "_crew_work_item_id", "_dispatched_work_item_id"})
DEFAULT_MAX_SECONDS = 15.0
MAX_PHRASES = 8
MAX_NOTES = 256

DESCRIPTION = (
    "Listen to the instrument input the Captain set up, for one phrase. You do not receive sound. You receive numbers "
    "measured from it: each note's pitch (the nearest note name and how many cents sharp or flat, against A4 = 440 Hz), "
    "when it starts and how long it lasts, and its level at the input. You do not receive tone, bow noise, vibrato detail, "
    "chords, or anything from his speech microphone, so say that you measured the pitch and timing, not that you heard the "
    "tone. The input is read only while this tool runs. The Captain can mute hearing; while it is muted this tool reads "
    "nothing and says so. Every result states whether hearing is on or muted. Listening ends when the phrase ends, or after "
    "max_seconds. If the result says nothing was heard, that hearing is muted, or that you could not listen, tell the "
    "Captain plainly."
)
# D17, table 5b: the sentence appended to the offered definition on one run, by the state of her hearing on that run.
HEARING_ON_NOTE = (
    " Hearing is on: the Captain has not muted it. When you call this tool, his instrument input is read for one phrase; "
    "it is read at no other time."
)
# Section 8, step 1: appended to the shared helper's refusal of an undeclared parameter, by the state of her hearing.
BAD_PARAMETERS_ON_NOTE = " Hearing is on. Nothing was listened to."
BAD_PARAMETERS_MUTED_NOTE = " Hearing is muted. Nothing was listened to."
HEARING_MUTED_NOTE = (
    " Hearing is muted: the Captain muted it, and it stays muted until he unmutes it. While it is muted, calling this tool "
    "reads nothing and tells you so."
)
BANDWIDTH = (
    "Measured numbers only: pitch to about 2 cents on a steady note, onsets to about 25 ms on a struck or re-bowed note and "
    "up to about 60 ms on a bowed one, level at the input in dBFS. No tone, bow noise, vibrato detail, chords or speech."
)

# Section 8 pins every sentence but the first two, which steps 2 and 3 name without one.
MESSAGES: Mapping[str, str] = MappingProxyType(
    {
        "not_enabled": "Hearing is not enabled for you, so nothing was listened to.",
        "not_in_conversation": "Hearing works only in a conversation with the Captain, so nothing was listened to.",
        "muted": "The Captain has muted hearing for you, so the instrument input was not read. It stays muted until he unmutes it in the HXI.",
        "muted_while_listening": "The Captain muted hearing while you were listening. What was captured was discarded, and nothing was measured.",
        "busy": "Your instrument is playing or another listen is running, so nothing was listened to.",
        "host_unavailable": (
            "The hearing worker is not installed or did not start, so nothing was listened to. "
            "The Captain can run scripts/hearing_smoke.py --devices to check it."
        ),
        "device_unavailable": "Hearing is on, but the instrument input was not found, so nothing was measured.",
        "device_busy": "Hearing is on, but another program is holding the instrument input, so nothing was measured.",
        "device_lost": (
            "Hearing is on, but the instrument input stopped during the listen. What was captured was discarded, "
            "and nothing was measured."
        ),
        "shutdown": "The vessel is shutting down, so the listen was stopped and nothing was measured.",
        "analysis_failed": "Hearing is on, but the hearing worker failed during the listen, so nothing was measured.",
        "timeout": "Hearing is on, but the listen took longer than its limit and was stopped, so nothing was measured.",
        "no_sound": "Nothing sounded on the input above its gate during the window.",
    }
)
_FAULTS = frozenset({"shutdown", "timeout", "host_unavailable", "device_unavailable", "device_busy", "device_lost", "analysis_failed"})
_REASONS: Mapping[str, str] = MappingProxyType(  # ListenOutcome.status -> the reason of a not_listened result
    {
        "busy": "busy",
        "muted": "muted_while_listening",
        "shutdown": "shutdown",
        "timeout": "timeout",
        "host_unavailable": "host_unavailable",
        "device_unavailable": "device_unavailable",
        "device_busy": "device_busy",
        "device_lost": "device_lost",
        "analysis_failed": "analysis_failed",
        "failed": "analysis_failed",
    }
)

_Answer = tuple[dict[str, Any], str | None]  # ``ToolResult.output`` and ``ToolResult.error``
_UNEXPECTED = "AD-1378 S1: listen_to_sound failed unexpectedly; the agent is told nothing was measured"


def _allowlisted(runtime: Any, agent_id: str) -> bool:
    """Hearing is enabled, ``agent_id`` is registered and its ``agent_type`` is on ``hearing.crew_allowlist``."""
    hearing = getattr(getattr(runtime, "config", None), "hearing", None)
    allowlist = getattr(hearing, "crew_allowlist", None)
    registry = getattr(runtime, "registry", None)
    if getattr(hearing, "enabled", False) is not True or type(agent_id) is not str or not agent_id:
        return False
    if registry is None or not isinstance(allowlist, (list, tuple)):
        return False
    agent_type = getattr(registry.get(agent_id), "agent_type", None)
    return type(agent_type) is str and agent_type in allowlist


async def _in_scope(runtime: Any, agent_id: str, context: dict[str, Any]) -> bool:
    """S0's provenance and thread checks, as ``SynthPhraseTool._play`` makes them: a grant or a child run can still reach a
    registered tool, so this is checked here as well as at the offer."""
    from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
    from probos.execution.turn_provenance import CAPTAIN_CONVERSATION_AGENT

    if HEARING_WITHHELD_CONTEXT_KEYS.intersection(context) or DISPATCHED_WORK_ITEM_RUN.get() is True:
        return False
    if not agent_id or CAPTAIN_CONVERSATION_AGENT.get() != agent_id:
        return False
    return await in_conversation_thread(runtime, agent_id, context.get("thread_id"))


def _ceiling(runtime: Any) -> float:
    """The longest listen the Captain's config allows (``hearing.max_listen_seconds``), within the wire's bounds."""
    value = getattr(getattr(getattr(runtime, "config", None), "hearing", None), "max_listen_seconds", None)
    if type(value) not in (int, float) or not math.isfinite(value):
        return DEFAULT_MAX_SECONDS
    return min(max(float(value), LISTEN_MIN_S), LISTEN_MAX_S)


def _seconds(value: object, ceiling: float) -> float:
    """What she asked for, from ``LISTEN_MIN_S`` to ``ceiling``; anything that is not a finite number reads as the default."""
    asked = float(value) if type(value) in (int, float) and math.isfinite(value) else min(DEFAULT_MAX_SECONDS, ceiling)  # type: ignore[arg-type]
    return min(max(asked, LISTEN_MIN_S), ceiling)


def _until(value: object) -> str:
    return value if isinstance(value, str) and value in UNTIL_CHOICES else UNTIL_CHOICES[0]


def _capped(phrases: Sequence[HeardPhrase]) -> tuple[tuple[HeardPhrase, ...], bool]:
    """The first ``MAX_PHRASES`` phrases and ``MAX_NOTES`` notes in all, and whether anything was left out. A phrase cut
    short ends where its last kept note does."""
    kept: list[HeardPhrase] = []
    room = MAX_NOTES
    for phrase in phrases[:MAX_PHRASES]:
        notes = phrase.notes[:room]
        if not notes:
            break
        room -= len(notes)
        end_s = phrase.end_s if len(notes) == len(phrase.notes) else notes[-1].start_s + notes[-1].dur_s
        kept.append(HeardPhrase(phrase.start_s, end_s, notes))
    whole = len(kept) == len(phrases) and all(len(a.notes) == len(b.notes) for a, b in zip(kept, phrases, strict=True))
    return tuple(kept), not whole


def _window(reply: ListenReply) -> dict[str, float | int | str | bool]:
    window = reply.window
    return {
        "captured_s": round(window.captured_s, 2),
        "ended_by": window.ended_by,
        "waited_s": round(window.waited_s, 2),
        "noise_floor_dbfs": round(window.noise_floor_dbfs, 1),
        "peak_dbfs": round(window.peak_dbfs, 1),
        "clipped": window.clipped,
        "overflows": window.overflows,
        "gate_dbfs": round(window.gate_dbfs, 1),
        "sample_rate": reply.analysis.sample_rate,
    }


def _measured_with(reply: ListenReply) -> dict[str, float | int | str]:
    return {
        "engine": reply.engine,
        "engine_version": reply.engine_version,
        "method": reply.analysis.method,
        "a4_hz": A4_HZ,
        "hop_s": round(reply.frames.hop_s, 4),
    }


def _note(note: HeardNote) -> dict[str, Any]:
    return {
        "note": note.note,
        "midi": note.midi,
        "cents": round(note.cents),
        "pitch_hz": round(note.pitch_hz, 2),
        "pitch_spread_cents": round(note.pitch_spread_cents),
        "start_s": round(note.start_s, 2),
        "dur_s": round(note.dur_s, 2),
        "level_dbfs": round(note.level_dbfs, 1),
        "onset": note.onset,
        "timed_by": note.timed_by,  # R37: what the start was timed by, beside what started the note
    }


def hearing_state_note(muted: bool) -> str:
    """The sentence the offered definition carries on one run (D17): anything but exactly ``False`` reads as muted."""
    return HEARING_ON_NOTE if muted is False else HEARING_MUTED_NOTE


@dataclass
class _Call:
    """What one invoke knows: who asked, whether hearing is on for her, how far her listen got and, for a lesson, what it ended
    as (``outcome``) and the phrases her result reports (``phrases``)."""

    agent_id: str
    control: HearingControl | None = None
    enabled: bool = False
    listen_id: str = ""
    input_label: str = ""
    input_read: bool = False
    outcome: ListenOutcome | None = None
    phrases: tuple[HeardPhrase, ...] = ()

    def hearing(self) -> str:
        """``"on"`` only when hearing is enabled for her and the Captain's mute, read through the control, is not set."""
        if not self.enabled or self.control is None:
            return "muted"
        try:
            return "muted" if self.control.muted(self.agent_id) else "on"
        except Exception:  # tier 2: a state that cannot be read is told as the privacy-safe one
            logger.exception("AD-1378 S1: the mute of %s could not be read for a result; it is reported as muted", self.agent_id)
            return "muted"

    def on_listening(self, event: ListeningEvent) -> None:
        self.input_read = True
        self.input_label = event.input_label
        if self.control is not None:
            self.control.mark_listening(
                self.listen_id, input_label=event.input_label, channel=event.channel, started_at=event.started_ns / 1e9
            )

    def on_captured(self, event: CapturedEvent) -> None:
        if self.control is not None:
            self.control.end_listen(self.listen_id, event.ended_by)

    def not_listened(self, reason: str) -> _Answer:
        return self._plain("not_listened", reason)

    def lesson_refused(self, refusal: LessonRefusal) -> _Answer:
        """A beat the lesson service refused (A53): its code and sentence in S1's own shape, with nothing read and no fault."""
        output = {"status": "not_listened", "reason": refusal.code, "message": refusal.message, "hearing": self.hearing(), "input_read": False}
        return output, None

    def bad_parameters(self, refusal: ToolResult) -> _Answer:
        """Step 1: the helper's refusal text, kept, with the state of her hearing and that nothing was listened to appended."""
        hearing = self.hearing()
        text = f"{refusal.error}{BAD_PARAMETERS_ON_NOTE if hearing == 'on' else BAD_PARAMETERS_MUTED_NOTE}"
        output = {"status": "not_listened", "reason": "bad_parameters", "message": text, "hearing": hearing, "input_read": False}
        return output, f"bad_parameters: {text}"

    def settle(self, outcome: ListenOutcome, muted_during: bool) -> _Answer:
        """Step 7: the result of a listen that has returned and whose ticket is finished. It is synchronous, so no mute can
        land between the ticket's latch and the return."""
        if outcome.status == "cancelled":
            raise asyncio.CancelledError
        if muted_during:
            return self.not_listened("muted_while_listening")
        reply = outcome.reply
        if outcome.status != "ok" or reply is None:
            return self.not_listened(_REASONS.get(outcome.status, "analysis_failed"))
        phrases = segment(reply.frames, reply.onsets_s, gate_dbfs=reply.window.gate_dbfs)  # R12: the gate the worker applied
        if not phrases:
            return self._plain("nothing_heard", "no_sound")
        return self._heard(reply, phrases), None

    def _plain(self, status: str, reason: str) -> _Answer:
        output = {"status": status, "reason": reason, "message": MESSAGES[reason], "hearing": self.hearing(), "input_read": self.input_read}
        return output, f"{reason}: {MESSAGES[reason]}" if reason in _FAULTS else None

    def _heard(self, reply: ListenReply, phrases: Sequence[HeardPhrase]) -> dict[str, Any]:
        kept, truncated = _capped(phrases)
        self.phrases = kept  # what her result reports is what a lesson measures
        result = HearingResult(
            window=MappingProxyType(_window(reply)),
            phrases=kept,
            measured_with=MappingProxyType(_measured_with(reply)),
            truncated=truncated,
        )
        return {
            "status": "heard",
            "hearing": self.hearing(),
            "input_read": self.input_read,
            "listen_id": self.listen_id,
            "input": self.input_label,
            "window": dict(result.window),
            "phrases": [
                {"start_s": round(p.start_s, 2), "end_s": round(p.end_s, 2), "notes": [_note(n) for n in p.notes]}
                for p in result.phrases
            ],
            "measured_with": dict(result.measured_with),
            "bandwidth": BANDWIDTH,
            "truncated": result.truncated,
        }


class ListenToSoundTool:
    """The AD-423a ``Tool`` protocol (duck-typed); ``invoke`` never raises except ``CancelledError``.

    The control, the listener and the music host are read from the runtime on each call, so a call reaches whatever startup
    wired. The music host is absent when music is off, and then nothing is playing.
    """

    def __init__(self, *, runtime: Any) -> None:
        self._runtime = runtime

    @property
    def tool_id(self) -> str:
        return HEARING_TOOL_ID

    @property
    def name(self) -> str:
        return "Listen to sound"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.UTILITY_AGENT

    @property
    def description(self) -> str:
        return DESCRIPTION

    @property
    def input_schema(self) -> dict[str, Any]:
        ceiling = _ceiling(self._runtime)
        return {
            "type": "object",
            "properties": {
                "max_seconds": {
                    "type": "number",
                    "minimum": 1,
                    "maximum": ceiling,
                    "default": min(DEFAULT_MAX_SECONDS, ceiling),
                    "description": "The longest to listen, in seconds.",
                },
                "until": {
                    "type": "string",
                    "enum": list(UNTIL_CHOICES),
                    "default": UNTIL_CHOICES[0],
                    "description": "phrase_end stops listening when the phrase ends; window_end listens for all of max_seconds.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        started = time.monotonic()
        ctx = context if isinstance(context, dict) else {}
        call = _Call(agent_id=str(ctx.get("agent_id") or ""))
        try:
            runtime = self._runtime
            control, listener = getattr(runtime, "hearing_control", None), getattr(runtime, "hearing_listener", None)
            # BF-965: the registry resolves every registered tool, so the allowlist is checked again here (read, not yet acted on:
            # a refused parameter list still tells her the state of her hearing).
            call.control = control
            call.enabled = control is not None and listener is not None and _allowlisted(runtime, call.agent_id)
            refusal = refuse_undeclared_params(self, params)
            if refusal is None:
                output, error = await self._hear(params, ctx, call, control, listener)
            else:
                output, error = call.bad_parameters(refusal)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(_UNEXPECTED)
            output, error = call.not_listened("analysis_failed")
        return ToolResult(output=output, error=error, duration_ms=(time.monotonic() - started) * 1000.0)

    async def _hear(
        self, params: dict[str, Any], context: dict[str, Any], call: _Call, control: HearingControl | None, listener: HearingListener | None
    ) -> _Answer:
        runtime = self._runtime
        if control is None or listener is None or not call.enabled:
            return call.not_listened("not_enabled")
        if not await _in_scope(runtime, call.agent_id, context):
            return call.not_listened("not_in_conversation")
        lessons: LessonPort | None = getattr(runtime, "lessons", None)
        thread_id = context.get("thread_id")  # ``_in_scope`` has checked it
        if control.muted(call.agent_id):
            return await self._muted(call, lessons, thread_id)
        music_host = getattr(runtime, "music_host", None)
        if listener.listening or (music_host is not None and music_host.playing):
            return call.not_listened("busy")
        ticket = None if lessons is None else await lessons.begin_beat(call.agent_id, thread_id, "listen")
        if isinstance(ticket, LessonRefusal):
            return call.lesson_refused(ticket)
        return await self._held(params, call, control, listener, lessons, ticket)  # no await from the ticket to the ``try`` there

    async def _muted(self, call: _Call, lessons: LessonPort | None, thread_id: str) -> _Answer:
        """Step 4: S1's muted answer, built first, and the lesson's block when the service gives one. The listener is not called."""
        output, error = call.not_listened("muted")
        feedback = None if lessons is None else await lesson_call(lessons.observe_muted(call.agent_id, thread_id))
        if feedback is not None:
            output["lesson"] = feedback.as_result()
        return output, error

    async def _held(
        self,
        params: dict[str, Any],
        call: _Call,
        control: HearingControl,
        listener: HearingListener,
        lessons: LessonPort | None,
        ticket: BeatTicket | None,
    ) -> _Answer:
        """The listen inside ``hold_floor`` (the audio floor's ``capture`` hold when a floor is wired) and, with a ticket, one beat of
        the lesson: the listener is given the ticket's reservation as the destination to record to, and the service is asked to complete
        the ticket exactly once on every way out, after any hold has ended, with the hold's grant (``None`` when the floor was busy or
        none is wired). ``lesson_call`` lets the caller's cancellation through. Nothing awaits between the ticket's issue and the
        ``try``. Without a ticket an ``Exception`` goes to ``invoke``, as it did before lessons."""
        answer: _Answer | None = None
        grant: FloorGrant | None = None
        feedback = None
        try:
            floor = getattr(self._runtime, "audio_floor", None)
            extra = {} if ticket is None else {"record_to": str(ticket.reservation.path)}
            async with hold_floor(floor, "capture", call.agent_id) as grant:
                answer = await self._listen(params, call, control, listener, **extra)
        except FloorBusy:
            call.outcome = ListenOutcome("busy")
            answer = call.not_listened("busy")
        except Exception:
            if ticket is None:
                raise
            logger.exception(_UNEXPECTED)
            answer = call.not_listened("analysis_failed")
        finally:
            if lessons is not None and ticket is not None:
                result = None if answer is None else answer[0]
                feedback = await lesson_call(
                    lessons.complete_listen(ticket, outcome=call.outcome, phrases=call.phrases, result=result, floor=grant)
                )
        assert answer is not None  # a way out of the ``try`` that raises never gets here
        output, error = answer
        if feedback is not None:
            output["lesson"] = feedback.as_result()
        return output, error

    async def _listen(
        self, params: dict[str, Any], call: _Call, control: HearingControl, listener: HearingListener, **extra: str
    ) -> _Answer:
        max_s, until = _seconds(params.get("max_seconds"), _ceiling(self._runtime)), _until(params.get("until"))
        ticket = control.begin_listen(call.agent_id, killer=listener.kill)  # no await from here to the listener's first step
        if not isinstance(ticket, ListenTicket):
            return call.not_listened(ticket)  # "muted" or "busy": reasons of the same names
        call.listen_id = ticket.listen_id
        try:
            outcome = await listener.listen(
                max_s=max_s, until=until, on_listening=call.on_listening, on_captured=call.on_captured, **extra
            )
            call.outcome = outcome
            control.end_listen(ticket.listen_id, outcome.ended_by or "failed")
            return call.settle(outcome, control.finish_listen(ticket.listen_id))
        finally:
            control.end_listen(ticket.listen_id, "failed")  # idempotent: only a listen that never reached `captured` is ended here
            control.finish_listen(ticket.listen_id)  # idempotent: a second call answers False
