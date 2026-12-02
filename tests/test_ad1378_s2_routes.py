"""AD-1378 S2 L5a (#1935): the Captain's lesson routes (``/api/lessons``) and the speech signal's route (``/api/audio/tts-playback``).

The routers run over a runtime wired by the shipped ``_wire_creative_expression``, ``_wire_music``, ``_wire_hearing``,
``_wire_audio_floor`` and ``_wire_lessons``: a real ``LessonService`` and recording store, the real practice record service, Ship's
Records writer and records store, a real ``HearingControl`` over a real crew profile store, a real ``AudioFloor`` and a real thread
store; requests go through ``httpx.ASGITransport`` on the test's own loop (never ``TestClient``). Only the agent registry, the
identities, the callsigns and the ontology are stand-ins, as in S1's route tests. The music host and the listener the wiring builds
are closed unstarted, so nothing here opens a device or starts a process. One test, ``test_the_real_app_mounts_the_lessons_and_audio_routes``,
goes through ``api.py`` instead: the real ``create_app`` over a ``ProbOSRuntime`` that is never started.

Contract section 10 and decisions (1) to (14) of the L5a brief. The HXI is the consumer: its fixtures
(``ui/src/__tests__/fixtures/ad1378/lessons-*.json``) are read from this repository, a missing one fails a test, and the validators of
``lessonsApi.ts`` are ported below, each shown to accept the fixture it mirrors and to refuse a broken one. A probe that finds nothing
proves nothing, so each test that asserts an absence first shows its probe seeing the same thing in a case built to have it.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import gc
import hashlib
import json
import logging
import math
import re
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute

from probos.api import create_app
from probos.audio.floor import AudioFloor
from probos.audio.hearing.control import HearingControl
from probos.audio.recordings import RECORDING_FORMAT, RECORDING_FORMAT_VERSION, FilesystemRecordingStore, RecordingMeta
from probos.cognitive.llm_client import MockLLMClient
from probos.config import AuthConfig, RecordsConfig, SystemConfig
from probos.crew_profile import ProfileStore
from probos.events import EventType
from probos.identity import generate_did, parse_did
from probos.knowledge.records_store import RecordsStore
from probos.routers import audio as audio_routes
from probos.routers import lessons as lessons_routes
from probos.runtime import ProbOSRuntime
from probos.skills.violin import lesson as lesson_module
from probos.skills.violin.lesson_record import CAPTAIN_LABEL
from probos.skills.violin.practice_record import CAPTAIN_ROLE
from probos.startup import finalize as finalize_module
from probos.threads import ChatThreadStore
from probos.tools.lesson_port import BeatTicket
from tests.test_ad1378_s0_practice_record import HOST, _performed
from tests.test_ad1378_s1_control import _agent, _Identities, _Registry
from tests.test_ad1378_s2_lesson_service import _completed, _heard, _hosted, _request_of, _write_wav
from tests.test_ad1378_s2_recordings import _lock

TOKEN = "lessons-test-token"
_AUTH = {"Authorization": f"Bearer {TOKEN}"}
AGENT = "counselor-0"
SECOND = "counselor-1"  # no crew profile, so her hearing reads muted
CERTIFICATE = "7f0c2f4e-3d0a-4d3e-9f57-0c5f1d6b2a11"
LABEL = "Twinkle, phrase 1"
TIMELINE = "1a2b3c4d-0000-4000-8000-00000000000a"
DID = generate_did(TIMELINE, CERTIFICATE)  # her agent DID on this vessel (four parts); a three-part ``did:probos:`` DID is the ship's
EARLIER_TIMELINE = "5e6f7a8b-0000-4000-8000-00000000000b"
LESSON_OLD = "lesson-20261127T180000Z-0123abcd"
LESSON_MID = "lesson-20261128T180000Z-89abcdef"
LESSON_NEW = "lesson-20261129T180000Z-aaaaaaaa"
HXI = Path(__file__).resolve().parents[1] / "ui" / "src" / "__tests__" / "fixtures" / "ad1378"
OUTCOMES = {"removed", "already_removed", "pending_unlink", "not_found"}
# Who is on which allowlist: ``counselor`` and ``ensign`` are on all three, ``medic`` lacks lessons, ``pilot`` lacks music, ``gunner``
# lacks hearing, ``guest`` is on all three but is no crew member of the ontology, and ``visitor`` is on none.
ALLOWLISTS = {
    "lessons": ["counselor", "ensign", "pilot", "gunner", "guest"],
    "music": ["counselor", "ensign", "medic", "gunner", "guest"],
    "hearing": ["counselor", "ensign", "medic", "pilot", "guest"],
}
CREW_TYPES = {"counselor", "ensign", "medic", "pilot", "gunner"}
CALLSIGNS = {"counselor": "Ezri", "medic": "Julian", "pilot": "Tom", "gunner": "Worf", "guest": "Q", "visitor": "Guest"}
AGENTS = (
    (AGENT, "counselor"), (SECOND, "counselor"), ("ensign-0", "ensign"), ("medic-0", "medic"), ("pilot-0", "pilot"),
    ("gunner-0", "gunner"), ("guest-0", "guest"), ("visitor-0", "visitor"),
)
UNPROFILED = (SECOND, "visitor-0")


# --------------------------------------------------------------------------- #
# The rig: the routers over a runtime the shipped wiring built
# --------------------------------------------------------------------------- #
class _Events:
    """``runtime.emit_event``: every event, in order, whoever emitted it."""

    def __init__(self) -> None:
        self.rows: list[tuple[EventType, Any]] = []

    def __call__(self, event: EventType, data: Any = None, **_kwargs: Any) -> None:
        self.rows.append((event, data))

    def of(self, event: EventType) -> list[Any]:
        return [data for kind, data in self.rows if kind is event]


class _Ontology:
    def __init__(self, instance_id: Any) -> None:
        self.instance_id = instance_id

    def get_crew_agent_types(self) -> set[str]:
        return set(CREW_TYPES)

    def get_vessel_identity(self) -> SimpleNamespace:
        if isinstance(self.instance_id, BaseException):
            raise self.instance_id
        return SimpleNamespace(instance_id=self.instance_id)


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return CALLSIGNS.get(agent_type, "")


@dataclass
class Rig:
    client: httpx.AsyncClient
    runtime: SimpleNamespace
    events: _Events
    control: HearingControl
    ontology: _Ontology
    store: FilesystemRecordingStore | None
    root: Path
    thread_id: str  # a conversation the counselor is in
    other_thread_id: str  # one she is not in

    @property
    def floor(self) -> AudioFloor:
        return self.runtime.audio_floor


@contextlib.asynccontextmanager
async def _routes(
    tmp_path: Path, *, token: str = TOKEN, lessons: bool = True, floor_clock: Callable[[], float] | None = None
) -> AsyncIterator[Rig]:
    """Both routers on a minimal app over a runtime wired by the shipped functions. With ``lessons`` false the lesson service is
    not built (it is switched off, as the wiring reads it); ``floor_clock`` gives the audio floor its own clock."""
    profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
    for agent_id, agent_type in AGENTS:
        if agent_id not in UNPROFILED:
            profiles.get_or_create(agent_id, agent_type=agent_type, callsign=CALLSIGNS.get(agent_type, ""))
    threads = ChatThreadStore(tmp_path / "threads.db")
    events, ontology = _Events(), _Ontology(TIMELINE)
    config = SystemConfig(auth=AuthConfig(crew_scope_token=token))
    for name, roles in ALLOWLISTS.items():
        section = getattr(config, name)
        section.enabled, section.crew_allowlist = (lessons or name != "lessons"), list(roles)
    runtime = SimpleNamespace(
        config=config,
        registry=_Registry(*(_agent(agent_id, agent_type, CALLSIGNS.get(agent_type, "")) for agent_id, agent_type in AGENTS)),
        ontology=ontology,
        identity_registry=_Identities({CERTIFICATE: AGENT, DID: AGENT}),
        callsign_registry=_Callsigns(),
        chat_thread_store=threads,
        records_store=RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False)),
        profile_store=profiles,
        emit_event=events,
        data_dir=tmp_path / "data",
    )
    assert finalize_module._wire_creative_expression(runtime=runtime, config=config) is True
    assert finalize_module._wire_music(runtime=runtime, config=config) is True
    runtime.music_host.close()  # the unstarted client the wiring built
    assert finalize_module._wire_hearing(runtime=runtime, config=config) is True
    runtime.hearing_listener.close()  # and the unstarted listener
    assert finalize_module._wire_audio_floor(runtime=runtime, config=config) is True
    if floor_clock is not None:
        runtime.audio_floor = AudioFloor(tts_wait_s=config.lessons.tts_wait_seconds, clock=floor_clock)
    assert await finalize_module._wire_lessons(runtime=runtime, config=config) is lessons
    store = runtime.lesson_recordings
    app = FastAPI()
    app.include_router(lessons_routes.router)
    app.include_router(audio_routes.router)
    app.state.runtime = runtime
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            yield Rig(
                client=client,
                runtime=runtime,
                events=events,
                control=runtime.hearing_control,
                ontology=ontology,
                store=store,
                root=tmp_path / "data" / config.lessons.recordings_dir,
                thread_id=threads.create_thread(title="Ezri", participants=[AGENT, "captain"]).id,
                other_thread_id=threads.create_thread(title="Worf", participants=["gunner-0", "captain"]).id,
            )
    finally:
        if store is not None:
            store.close()
        profiles.close()
        gc.collect()  # ChatThreadStore has no close(): its connections close when collected, and Windows keeps threads.db locked until then


def _tree(root: Path) -> dict[str, tuple[int, int, str]]:
    """Every file under ``root``: its size, its ``mtime_ns`` and its sha256, by relative path."""
    found: dict[str, tuple[int, int, str]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            found[path.relative_to(root).as_posix()] = (path.stat().st_size, path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())
    return found


def _fixture(name: str) -> Any:
    return json.loads((HXI / f"{name}.json").read_text(encoding="utf-8"))  # a missing fixture raises: the test fails, never skips


async def _begin(rig: Rig, *, agent: str = AGENT, label: str = LABEL, retention: bool = False) -> dict[str, Any]:
    """The Captain's start through the route, which must be accepted: the snapshot with ``start_check``."""
    answer = await rig.client.post(
        f"/api/lessons/{agent}/start", json={"thread_id": rig.thread_id, "phrase_label": label, "retention_check": retention}, headers=_AUTH
    )
    assert answer.status_code == 200, answer.text  # premise
    return answer.json()


async def _measure(rig: Rig, *, pause_s: float = 0.0) -> None:
    """The open lesson's phrase is heard (A4 then B4: S1's ``slurred`` track) and her attempt is played with its second note
    wrong, by the service's own beats: the lesson then holds a measured attempt and two kept recordings. The store stamps a
    recording to the second, so two beats in one second tie and are ordered by their random ids: ``pause_s`` lets the clock pass
    between the two when a test needs the beats in their order."""
    service = rig.runtime.lessons
    listen = await service.begin_beat(AGENT, rig.thread_id, "listen")
    assert isinstance(listen, BeatTicket), listen  # premise: the beat begins
    await _completed(service, listen, _heard(listen, "slurred"))
    if pause_s:
        await asyncio.sleep(pause_s)
    play = await service.begin_beat(AGENT, rig.thread_id, "play")
    assert isinstance(play, BeatTicket), play
    phrase, interpretation, performance = _performed(_request_of("A4", "C5"))
    take = await rig.runtime.practice_records.open_take(AGENT, "counselor", rig.thread_id, phrase, interpretation, performance, HOST)
    fields, _ = await service.complete_play(play, take=take, phrase=phrase, outcome=_hosted(play))
    await rig.runtime.practice_records.close_take(take, "played", played_s=2.0, peak_dbfs=-14.2, lesson=fields)  # as the tool settles it


async def _measured_attempt(rig: Rig, *, label: str = LABEL) -> str:
    """A lesson started through the route and measured (``_measure``). The lesson id."""
    lesson_id = (await _begin(rig, label=label))["lesson_id"]
    await _measure(rig)
    return str(lesson_id)


async def _end(rig: Rig, lesson_id: str) -> dict[str, Any]:
    """The Captain's end of the open lesson through the route, which must be accepted: the snapshot of the closed lesson."""
    ended = await rig.client.post(f"/api/lessons/{lesson_id}/end", headers=_AUTH)
    assert ended.status_code == 200 and ended.json()["status"] == "closed", ended.text  # premise: no lesson is open now
    return ended.json()


async def _get(rig: Rig, path: str, **query: Any) -> Any:
    answer = await rig.client.get(path, params=query, headers=_AUTH)
    assert answer.status_code == 200, (path, answer.text)
    return answer.json()


async def _progress(rig: Rig, *, agent: str = AGENT, timeline: str = "current") -> Any:
    return await _get(rig, "/api/lessons/progress", agent_id=agent, phrase_key="twinkle-phrase-1", timeline=timeline)


async def _recordings(rig: Rig, **query: str) -> list[dict[str, Any]]:
    answer = await rig.client.get("/api/lessons/recordings", params=query, headers=_AUTH)
    assert answer.status_code == 200, answer.text
    return answer.json()["lessons"]


async def _kept(rig: Rig) -> list[str]:
    """The id of every recording the route lists as kept, in the order it lists them."""
    return [
        entry["recording_id"] for group in await _recordings(rig) for entry in group["recordings"] if entry["status"] == "kept"
    ]


async def _delete(rig: Rig, ids: list[str], **over: Any) -> httpx.Response:
    return await rig.client.post("/api/lessons/recordings/delete", json={"recording_ids": ids, "confirmed": True, **over}, headers=_AUTH)


async def _state(rig: Rig) -> tuple[Any, ...]:
    """What a refused request must leave as it was: the files under the recordings root, the events, the floor and the status."""
    return (_tree(rig.root), len(rig.events.rows), rig.floor.snapshot(), (await rig.client.get("/api/lessons/status", headers=_AUTH)).json())


def _record(lesson_id: str, *, timeline_id: str | None = TIMELINE, agent_id: str = AGENT, **over: Any) -> dict[str, Any]:
    """A closed lesson record of the least a reader accepts, started on the date its id names."""
    stamp = lesson_id[len("lesson-") : len("lesson-") + 15]
    started = f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z"
    return {
        "format": "probos.music.lesson", "v": 1, "label": "creative/music", "skill": "violin_by_ear",
        "framing": "Ezri, playing a synthesizer voice", "lesson_id": lesson_id, "agent_id": agent_id, "agent_type": "counselor",
        "callsign": "Ezri", "thread_id": "thread-x", "phrase_key": "twinkle-phrase-1", "phrase_label": LABEL, "started_at": started,
        "ended_at": started, "status": "closed", "ended_by": "captain", "state": "closed", "timeline_id": timeline_id, "pauses": [],
        "rounds": [], **over,
    }


def _sidecar(root: Path, lesson_id: str, recording_id: str, created_at: str, **over: Any) -> Path:
    """A recording's sidecar written as the store writes one, with no audio file beside it."""
    meta = RecordingMeta(
        recording_id=recording_id, lesson_id=lesson_id, round=1, beat="phrase", kind="captain_instrument", agent_id=AGENT,
        callsign="Ezri", timeline_id=TIMELINE, label=CAPTAIN_LABEL, created_at=created_at, sample_rate=48_000, channels=1, frames=480,
        seconds=0.01, sample_format="pcm_s24le", bytes=1_446, sha256="ab" * 32, source={}, note=None, removed_by_captain_at=None,
        pending_unlink=False,
    )
    path = root / lesson_id / f"{recording_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"format": RECORDING_FORMAT, "v": RECORDING_FORMAT_VERSION, **{**meta.as_dict(), **over}}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _put(root: Path, lesson_id: str, record: dict[str, Any] | str) -> None:
    """A ``lesson.json`` under the store's root, written as the store would find it (text is written as it is)."""
    (root / lesson_id).mkdir(parents=True, exist_ok=True)
    (root / lesson_id / "lesson.json").write_text(record if isinstance(record, str) else json.dumps(record), encoding="utf-8")


# --------------------------------------------------------------------------- #
# The HXI's validators (``lessonsApi.ts``), ported: what the consumer accepts of each answer
# --------------------------------------------------------------------------- #
_MISSING = object()


def _problems(value: Any, rules: dict[str, Callable[[Any], bool]]) -> list[str]:
    """The keys of ``value`` the rules refuse. A key the value lacks fails, unless its rule allows it to be absent."""
    if not isinstance(value, dict):
        return ["not an object"]
    return [key for key, rule in rules.items() if not rule(value.get(key, _MISSING))]


def _text(item: Any) -> bool:
    return isinstance(item, str)


def _number(item: Any) -> bool:
    return isinstance(item, (int, float)) and not isinstance(item, bool) and math.isfinite(item)


def _bool(item: Any) -> bool:
    return isinstance(item, bool)


def _non_empty(item: Any) -> bool:
    return isinstance(item, str) and item != ""


def _or_null(rule: Callable[[Any], bool]) -> Callable[[Any], bool]:
    return lambda item: item is None or rule(item)


def _absent_or(rule: Callable[[Any], bool]) -> Callable[[Any], bool]:
    return lambda item: item is _MISSING or rule(item)


def _each(rule: Callable[[Any], bool]) -> Callable[[Any], bool]:
    return lambda item: isinstance(item, list) and all(rule(one) for one in item)


def _accepted(rules: dict[str, Callable[[Any], bool]]) -> Callable[[Any], bool]:
    return lambda item: not _problems(item, rules)


def _one_of(*choices: str) -> Callable[[Any], bool]:
    return lambda item: item in choices


def _strings(item: Any) -> bool:
    return isinstance(item, dict) and all(isinstance(one, str) for one in item.values())


STATS = {"note_errors": _absent_or(_or_null(_number)), "median_abs_onset_ms": _absent_or(_or_null(_number))}
MEASURED = {"round": _number, "beat": _text, "stats": _accepted(STATS)}
CHANGED = {
    "lesson_id": _non_empty, "agent_id": _non_empty, "thread_id": _or_null(_text), "timeline_id": _or_null(_text), "phrase_key": _text,
    "status": _text, "state": _text, "round": _number, "paused": _or_null(_text), "records_audio": _bool, "ended_by": _or_null(_text),
}
SNAPSHOT = {**CHANGED, "phrase_label": _text, "started_at": _text, "last_measured": _or_null(_accepted(MEASURED))}
HXI_AGENT = {"agent_id": _non_empty, "callsign": _text, "slot_id": _text, "hearing": _one_of("on", "muted")}
STATUS = {"enabled": _bool, "agents": _each(_accepted(HXI_AGENT)), "timeline_id": _or_null(_text), "lesson": _or_null(_accepted(SNAPSHOT))}
START_CHECK = {"ok": _bool, "findings": _each(_text)}
SUMMARY = {
    "lesson_id": _non_empty, "agent_id": _text, "phrase_key": _text, "phrase_label": _text, "started_at": _text, "ended_at": _or_null(_text),
    "status": _text, "timeline_id": _or_null(_text), "crew": _one_of("current", "earlier", "not_attributed"), "rounds_completed": _number,
}
LESSON_LIST = {"lessons": _each(_accepted(SUMMARY))}
ENTRY = {
    "recording_id": _non_empty, "label": _text, "kind": _text, "round": _absent_or(_or_null(_number)), "beat": _absent_or(_or_null(_text)),
    "seconds": _absent_or(_or_null(_number)), "bytes": _absent_or(_or_null(_number)), "status": _one_of("kept", "removed", "pending_unlink"),
    "removed_by_captain_at": _absent_or(_or_null(_text)), "removed_note": _absent_or(_or_null(_text)),
}
GROUP = {
    "lesson_id": _non_empty, "phrase_label": _text, "started_at": _text, "timeline_id": _or_null(_text),
    "crew": _one_of("current", "earlier", "not_attributed"), "callsign": _text, "recordings": _each(_accepted(ENTRY)),
}
RECORDING_LIST = {"lessons": _each(_accepted(GROUP))}
PROGRESS_ROW = {
    "lesson_id": _text, "date": _text, "first_attempt": _or_null(_accepted(STATS)), "retention": _or_null(_accepted(STATS)),
    "rounds_completed": _absent_or(_or_null(_number)), "clean_retries": _absent_or(_or_null(_number)), "stasis_before": _bool,
}
SERIES = {
    "timeline_id": _or_null(_text), "crew": _one_of("current", "earlier", "not_attributed"), "phrase_key": _text,
    "rows": _each(_accepted(PROGRESS_ROW)), "direction": _strings, "caveat": _text,
}
PROGRESS_ALL = {"phrase_key": _text, "series": _each(_accepted(SERIES))}
DELETE_ANSWER = {"results": _strings}


def _error_code(body: Any) -> str | None:
    """``errorCode`` of ``crewScopeFetch.ts``: the detail when it is text, else its ``code``."""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, str):
        return detail
    code = detail.get("code") if isinstance(detail, dict) else None
    return code if isinstance(code, str) else None


def _error_message(body: Any) -> str | None:
    """``errorMessage`` of ``crewScopeFetch.ts``: the ``message`` of a detail that is an object."""
    detail = body.get("detail") if isinstance(body, dict) else None
    message = detail.get("message") if isinstance(detail, dict) else None
    return message if isinstance(message, str) else None


def test_the_ported_validators_accept_the_fixtures_they_mirror_and_refuse_a_broken_one() -> None:
    open_status = _fixture("lessons-status-open")
    for name, rules in (
        ("lessons-status", STATUS), ("lessons-status-open", STATUS), ("lessons-start-200", SNAPSHOT), ("lessons-start-200-amber", SNAPSHOT),
        ("lessons-list", LESSON_LIST), ("lessons-recordings", RECORDING_LIST), ("lessons-progress-current", SERIES),
        ("lessons-progress-all", PROGRESS_ALL), ("lessons-delete-200", DELETE_ANSWER),
    ):
        assert _problems(_fixture(name), rules) == [], name
    assert _problems(_fixture("lessons-start-200")["start_check"], START_CHECK) == []
    assert _problems(open_status["lesson"], SNAPSHOT) == [] and _problems(open_status["lesson"]["last_measured"], MEASURED) == []
    # The probe sees what it refuses: a field of the wrong type, a missing one, and a key that may be null but is absent.
    assert _problems({**open_status, "enabled": "yes"}, STATUS) == ["enabled"]
    assert _problems({k: v for k, v in open_status.items() if k != "agents"}, STATUS) == ["agents"]
    assert _problems({k: v for k, v in _fixture("lessons-list")["lessons"][0].items() if k != "ended_at"}, SUMMARY) == ["ended_at"]
    assert _problems({**_fixture("lessons-list")["lessons"][0], "crew": "someone"}, SUMMARY) == ["crew"]
    assert _problems({**_fixture("lessons-list")["lessons"][0], "rounds_completed": True}, SUMMARY) == ["rounds_completed"]
    assert _problems({"detail": {"code": "x", "message": "y"}}, {"detail": _text}) == ["detail"]
    assert (_error_code({"detail": "a"}), _error_code({"detail": {"code": "b"}}), _error_code({"detail": 3})) == ("a", "b", None)
    assert (_error_message({"detail": {"message": "m"}}), _error_message({"detail": "a"})) == ("m", None)


# --------------------------------------------------------------------------- #
# The gate: every route is under the crew-scope token, and the removal is a Captain order
# --------------------------------------------------------------------------- #
AUDIO = "/api/audio/tts-playback"
DELETE = "/api/lessons/recordings/delete"
RECORDING_X = "rec-20261201T030000Z-0a0a0a0a"
PATHS = {"agent_id": AGENT, "lesson_id": LESSON_OLD, "recording_id": RECORDING_X}
TTS_START = {"agent_id": AGENT, "utterance_id": "reply-1", "state": "start", "expected_s": 3.5}
NOT_UTF8 = b'{"thread_id": "\xff\xfe"}'  # JSON text holding bytes that no UTF-8 text holds: ``json.loads`` of these bytes raises UnicodeDecodeError
# Every route of both routers (method, the router's own path template, what a request sends): the first test holds this table to the
# routers' own routes, so a route that is added without a row here fails it.
ROUTES: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("GET", "/api/lessons/status", {}),
    ("POST", "/api/lessons/{agent_id}/start", {"json": {"thread_id": "thread-x", "phrase_label": LABEL}}),
    ("POST", "/api/lessons/{lesson_id}/next-round", {}),
    ("POST", "/api/lessons/{lesson_id}/skip-retention", {}),
    ("POST", "/api/lessons/{lesson_id}/end", {}),
    ("GET", "/api/lessons", {}),
    ("GET", "/api/lessons/progress", {"params": {"agent_id": AGENT, "phrase_key": "twinkle-phrase-1"}}),
    ("GET", "/api/lessons/recordings", {}),
    ("GET", "/api/lessons/recordings/{recording_id}/audio", {}),
    ("POST", DELETE, {"json": {"recording_ids": [RECORDING_X], "confirmed": True}}),
    ("POST", AUDIO, {"json": TTS_START}),
)


class _Clock:
    """A clock the test moves: the audio floor reads it for its leases."""

    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


async def _call(rig: Rig, method: str, template: str, kwargs: dict[str, Any], headers: dict[str, str]) -> httpx.Response:
    return await rig.client.request(method, template.format(**PATHS), headers=headers, **kwargs)


async def test_routes_require_crew_scope(tmp_path: Path) -> None:
    served = {(next(iter(route.methods)), route.path) for route in (*lessons_routes.router.routes, *audio_routes.router.routes)}
    assert {(method, template) for method, template, _ in ROUTES} == served and len(served) == 11  # premise: the table is every route
    async with _routes(tmp_path) as rig:
        before = (_tree(rig.root), len(rig.events.rows), rig.floor.snapshot())
        for method, template, kwargs in ROUTES:
            missing = await _call(rig, method, template, kwargs, {})
            wrong = await _call(rig, method, template, kwargs, {"Authorization": "Bearer wrong"})
            assert (missing.status_code, missing.json()) == (401, {"detail": "missing_or_malformed_authorization"}), (method, template)
            assert (wrong.status_code, wrong.json()) == (401, {"detail": "invalid_token"}), (method, template)
        assert (_tree(rig.root), len(rig.events.rows), rig.floor.snapshot()) == before  # a refused request changed nothing
        for method, template, kwargs in ROUTES:  # premise: with the token the same requests pass the gate
            assert (await _call(rig, method, template, kwargs, _AUTH)).status_code != 401, (method, template)


async def test_the_real_app_mounts_the_lessons_and_audio_routes(tmp_path: Path) -> None:
    # The one test that goes through ``api.py``: every other test mounts the two routers on an app of its own, so a router that
    # ``create_app`` left out would keep them all green while the vessel answered the HXI 404. The runtime is the real one, built
    # as ``test_architect_api.py`` builds it and never started: no lifespan runs and no service or floor is wired.
    wanted = {(method, template) for method, template, _ in ROUTES}

    def table_problems(app: FastAPI) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
        """The ``wanted`` routes the app does not serve, and the ones it serves twice."""
        served = [(method, route.path) for route in app.routes if isinstance(route, APIRoute) for method in sorted(route.methods)]
        return [pair for pair in sorted(wanted) if served.count(pair) == 0], [pair for pair in sorted(wanted) if served.count(pair) > 1]

    one_router, audio_twice = FastAPI(), FastAPI()  # premise: the probe sees a route that is missing, and one that is mounted twice
    one_router.include_router(lessons_routes.router)
    for router in (lessons_routes.router, audio_routes.router, audio_routes.router):
        audio_twice.include_router(router)
    assert len(wanted) == 11  # premise: the ten lessons routes and the audio one (``test_routes_require_crew_scope`` holds the table to the routers' own routes)
    assert table_problems(one_router) == ([("POST", AUDIO)], []) and table_problems(audio_twice) == ([], [("POST", AUDIO)])

    runtime = ProbOSRuntime(data_dir=tmp_path / "data", llm_client=MockLLMClient())
    try:
        app = create_app(runtime)
        missing, twice = table_problems(app)
        assert not missing and not twice, f"not mounted: {missing}; mounted twice: {twice}"
        assert all(getattr(runtime, name, None) is None for name in ("lessons", "lesson_recordings", "audio_floor"))  # premise: nothing wired them
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            runtime.config.auth.crew_scope_token = ""  # (the repo's config holds none; said here so the premise is this test's own)
            locked = await client.get("/api/lessons/status", headers=_AUTH)
            assert (locked.status_code, locked.json()) == (403, {"detail": "crew_scope_token_unavailable"})  # premise: no token, the real gate fails closed
            runtime.config.auth.crew_scope_token = TOKEN  # as tests/test_hxi_chat_integration.py and tests/test_distribution.py set it on a real runtime
            for headers in (_AUTH, {}):  # the control: a path no router serves answers 404 whoever asks, so a 401 or a 503 below is a mounted route's answer
                assert (await client.get("/api/lessons/not-a-route", headers=headers)).status_code == 404, headers
            requests = (("GET", "/api/lessons/status", {}), ("GET", "/api/lessons", {}), ("POST", AUDIO, {"json": TTS_START}))
            for method, path, kwargs in requests:  # the gate stands in front of each
                refused = await client.request(method, path, **kwargs)
                assert (refused.status_code, refused.json()) == (401, {"detail": "missing_or_malformed_authorization"}), path
            answers = [await client.request(method, path, headers=_AUTH, **kwargs) for method, path, kwargs in requests]
            assert [answer.status_code for answer in answers] == [200, 503, 503]
            status = answers[0].json()
            assert (status["enabled"], status["agents"], status["lesson"], status["recordings_bytes"]) == (False, [], None, 0)
            assert [answer.json() for answer in answers[1:]] == [{"detail": "lessons_unavailable"}, {"detail": "audio_floor_unavailable"}]
    finally:
        runtime.profile_store.close()  # the one handle its constructor opened: ``stop()`` closes nothing of a runtime that never started


async def test_delete_requires_configured_token(tmp_path: Path) -> None:
    async with _routes(tmp_path, token="") as rig:
        assert (await rig.client.get("/api/lessons/status")).status_code == 200  # premise: no token is set, so the gate lets every caller by
        await _measured_attempt(rig)
        ids = await _kept(rig)
        assert len(ids) == 2
        before = (_tree(rig.root), len(rig.events.rows))
        for body in ({"recording_ids": ids}, {"recording_ids": ids, "confirmed": True}):  # one lacking `confirmed`, and a complete one
            for headers in ({}, _AUTH):
                answer = await rig.client.post(DELETE, json=body, headers=headers)
                assert (answer.status_code, answer.json()) == (403, _fixture("lessons-delete-403")), (body, headers)
        assert (_tree(rig.root), len(rig.events.rows)) == before  # no file was changed and nothing was announced
        assert [entry["status"] for group in await _recordings(rig) for entry in group["recordings"]] == ["kept", "kept"]
        assert not rig.events.of(EventType.LESSON_RECORDINGS_REMOVED)
    (tmp_path / "with-token").mkdir()
    async with _routes(tmp_path / "with-token") as rig:  # premise: the same complete request is accepted once a token is set
        await _measured_attempt(rig)
        assert (await _delete(rig, await _kept(rig))).status_code == 200


async def test_delete_requires_confirmation(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        await _measured_attempt(rig)
        ids = await _kept(rig)
        before = (_tree(rig.root), len(rig.events.rows))
        for confirmed in (_MISSING, False, "true", 1, None, 1.0, "yes", [True]):
            body = {"recording_ids": ids} if confirmed is _MISSING else {"recording_ids": ids, "confirmed": confirmed}
            answer = await rig.client.post(DELETE, json=body, headers=_AUTH)
            assert answer.status_code == 422 and isinstance(answer.json()["detail"], list), confirmed
        assert (_tree(rig.root), len(rig.events.rows)) == before  # nothing was removed or announced
        assert [entry["status"] for group in await _recordings(rig) for entry in group["recordings"]] == ["kept", "kept"]
        answer = await _delete(rig, ids)  # premise: the same request with `confirmed` true is accepted, and the recordings were still there
        assert (answer.status_code, answer.json()) == (200, {"results": dict.fromkeys(ids, "removed")})


async def test_delete_caps_fifty(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        ids = [f"rec-20261201T0300{n:02d}Z-{n:08x}" for n in range(51)]
        before = (_tree(rig.root), len(rig.events.rows))
        for too_many_or_none in (ids, []):
            answer = await _delete(rig, too_many_or_none)
            assert answer.status_code == 422 and isinstance(answer.json()["detail"], list), len(too_many_or_none)
        assert (_tree(rig.root), len(rig.events.rows)) == before
        answer = await _delete(rig, ids[:50])
        assert answer.status_code == 200
        assert answer.json() == {"results": dict.fromkeys(ids[:50], "not_found")} and len(answer.json()["results"]) == 50


# --------------------------------------------------------------------------- #
# The audio route and the removal's consequences
# --------------------------------------------------------------------------- #
async def test_removed_recording_answers_410(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _routes(tmp_path) as rig:
        await _measured_attempt(rig)
        first, second = await _kept(rig)
        assert (await rig.client.get(f"/api/lessons/recordings/{first}/audio", headers=_AUTH)).status_code == 200  # premise: it is served while kept
        assert (await _delete(rig, [first])).json() == {"results": {first: "removed"}}
        answer = await rig.client.get(f"/api/lessons/recordings/{first}/audio", headers=_AUTH)
        assert (answer.status_code, answer.json()) == (410, {"detail": "recording_removed"})
        # A removal whose file could not be unlinked (a lock) leaves the audio on disk, and it is not served either.
        [wav] = list(rig.root.glob(f"*/{second}.wav"))
        release = _lock(wav, monkeypatch)
        try:
            assert (await _delete(rig, [second])).json() == {"results": {second: "pending_unlink"}}
            assert wav.exists()  # premise: the tombstoned recording's file is still there
            answer = await rig.client.get(f"/api/lessons/recordings/{second}/audio", headers=_AUTH)
            assert (answer.status_code, answer.json()) == (410, {"detail": "recording_removed"})
        finally:
            release()


async def test_audio_route_no_store(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        await _measured_attempt(rig)
        entries = [(group["lesson_id"], entry) for group in await _recordings(rig) for entry in group["recordings"]]
        assert len(entries) == 2
        for lesson_id, entry in entries:
            wav = rig.root / lesson_id / f"{entry['recording_id']}.wav"
            answer = await rig.client.get(f"/api/lessons/recordings/{entry['recording_id']}/audio", headers=_AUTH)
            assert answer.status_code == 200
            assert answer.headers["content-type"] == "audio/wav"
            assert answer.headers["cache-control"] == "no-store"
            assert answer.content == wav.read_bytes() and len(answer.content) == entry["bytes"] > 0


async def test_progress_writes_nothing(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        lesson_id = await _measured_attempt(rig)
        await _end(rig, lesson_id)
        before, emitted = _tree(rig.root), len(rig.events.rows)
        assert len(before) >= 5  # premise: lesson.json, two sidecars and two recordings are under the root
        for query in (
            {"agent_id": AGENT, "phrase_key": "twinkle-phrase-1"},
            {"agent_id": AGENT, "phrase_key": "twinkle-phrase-1", "timeline": "all"},
            {"agent_id": CERTIFICATE, "phrase_key": "twinkle-phrase-1"},
            {"agent_id": "nobody", "phrase_key": "no-such-phrase", "timeline": "all"},
        ):
            answer = await rig.client.get("/api/lessons/progress", params=query, headers=_AUTH)
            assert answer.status_code == 200, query
        assert (_tree(rig.root), len(rig.events.rows)) == (before, emitted)  # byte for byte, and mtime_ns too: nothing was written
        # With a lesson open (not overdue, her hearing on) a progress read still writes nothing.
        await _begin(rig)
        opened = _tree(rig.root)
        assert opened != before  # premise: the probe sees a write when there is one
        await rig.client.get("/api/lessons/progress", params={"agent_id": AGENT, "phrase_key": "twinkle-phrase-1"}, headers=_AUTH)
        assert _tree(rig.root) == opened


async def test_tts_signal_route_204_503(tmp_path: Path) -> None:
    clock = _Clock(1_000.0)  # the floor's clock, so a lease's figure is exact whatever the speed of the host
    async with _routes(tmp_path, floor_clock=clock) as rig:
        assert (rig.floor.snapshot()["signal_seen"], rig.floor.snapshot()["leases"]) == (False, [])
        started = await rig.client.post(AUDIO, json=TTS_START, headers=_AUTH)
        assert (started.status_code, started.content) == (204, b"")
        snapshot = rig.floor.snapshot()
        assert snapshot["signal_seen"] is True and [(lease["utterance_id"], lease["agent_id"]) for lease in snapshot["leases"]] == [("reply-1", AGENT)]
        assert snapshot["leases"][0]["remaining_s"] == 5.5  # the announced 3.5 s and the floor's 2 s pad
        clock.now += 1.5
        assert rig.floor.snapshot()["leases"][0]["remaining_s"] == 4.0  # premise: the floor reads this clock
        ended = await rig.client.post(AUDIO, json={**TTS_START, "state": "end", "expected_s": None}, headers=_AUTH)
        assert (ended.status_code, ended.content) == (204, b"") and rig.floor.snapshot()["leases"] == []
        ignored = await rig.client.post(AUDIO, json={**TTS_START, "utterance_id": "never-started", "state": "end"}, headers=_AUTH)
        assert (ignored.status_code, ignored.content) == (204, b"") and rig.floor.snapshot()["leases"] == []
        nobody = await rig.client.post(AUDIO, json={"agent_id": None, "utterance_id": "reply-2", "state": "start", "expected_s": None}, headers=_AUTH)
        assert nobody.status_code == 204
        [lease] = rig.floor.snapshot()["leases"]
        assert (lease["utterance_id"], lease["agent_id"], lease["remaining_s"]) == ("reply-2", None, 30.0)  # the floor's default
        rig.runtime.audio_floor = None  # no floor is wired
        for body in (TTS_START, {**TTS_START, "state": "end"}, {"state": "sideways"}):  # the 503 comes before the body's schema is checked
            answer = await rig.client.post(AUDIO, json=body, headers=_AUTH)
            assert (answer.status_code, answer.json()) == (503, {"detail": "audio_floor_unavailable"}), body
        unparsed = await rig.client.post(AUDIO, content=b'{"agent_id": ', headers={**_AUTH, "content-type": "application/json"})
        assert unparsed.status_code == 422 and [item["type"] for item in unparsed.json()["detail"]] == ["json_invalid"]  # text that is not JSON is refused before the 503: FastAPI reads the body before it solves a dependency
        undecodable = await rig.client.post(AUDIO, content=NOT_UTF8, headers={**_AUTH, "content-type": "application/json"})
        assert undecodable.status_code == 400  # and bytes it cannot decode are refused before the 503 too, with FastAPI's own 400


async def test_a_repeated_start_renews_the_lease(tmp_path: Path) -> None:
    clock = _Clock(1_000.0)
    async with _routes(tmp_path, floor_clock=clock) as rig:
        async def start(expected_s: float) -> None:
            answer = await rig.client.post(AUDIO, json={**TTS_START, "expected_s": expected_s}, headers=_AUTH)
            assert answer.status_code == 204

        await start(1)
        [first] = rig.floor.snapshot()["leases"]
        assert first["remaining_s"] == 3.0  # the announced second and the 2 s pad
        clock.now += 2
        await start(10)  # the same utterance id, another sentence of the pipelined reply
        [renewed] = rig.floor.snapshot()["leases"]
        assert renewed["utterance_id"] == "reply-1" and renewed["remaining_s"] > 11  # 12 s from now; the first lease would have 1 s left
        clock.now += 11
        assert [lease["utterance_id"] for lease in rig.floor.snapshot()["leases"]] == ["reply-1"]  # still sounding after the first one's end


# --------------------------------------------------------------------------- #
# What the routes emit, and the shape of every answer
# --------------------------------------------------------------------------- #
async def test_hearing_muted_answers_a_detail_object(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        rig.control.set_muted(AGENT, True)
        before = (_tree(rig.root), len(rig.events.rows))
        body = {"thread_id": rig.thread_id, "phrase_label": LABEL}
        answer = await rig.client.post(f"/api/lessons/{AGENT}/start", json=body, headers=_AUTH)
        assert (answer.status_code, answer.json()) == (409, _fixture("lessons-start-409-muted"))  # the HXI's own fixture, sentence and all
        detail = answer.json()["detail"]
        assert isinstance(detail, dict) and set(detail) == {"code", "message"}  # an object, never the bare string
        assert (_error_code(answer.json()), _error_message(answer.json())) == ("hearing_muted", detail["message"])  # what the HXI reads
        refusal = await rig.runtime.lessons.start(agent_id=AGENT, agent_type="counselor", thread_id=rig.thread_id, phrase_label=LABEL)
        assert detail["message"] == refusal.message  # the service's sentence, as it is
        assert (_tree(rig.root), len(rig.events.rows)) == before  # nothing started, and the service has not unmuted her
        assert rig.control.muted(AGENT) is True
        assert (await rig.client.get("/api/lessons/status", headers=_AUTH)).json()["lesson"] is None
        rig.control.set_muted(AGENT, False)  # premise: with her hearing on, the same request starts
        assert (await rig.client.post(f"/api/lessons/{AGENT}/start", json=body, headers=_AUTH)).status_code == 200
        other = await rig.client.post(f"/api/lessons/{AGENT}/start", json=body, headers=_AUTH)
        assert (other.status_code, other.json()) == (409, {"detail": "lesson_in_progress"})  # every other refusal is a bare code


async def _operate(rig: Rig, op: str, *, via_route: bool, lesson_id: str = "", ids: list[str] | None = None) -> None:
    """One service-backed call the Captain's HXI makes: the route, or the facade call that route makes."""
    service = rig.runtime.lessons
    if op == "start":
        if via_route:
            await _begin(rig, retention=True)
        else:
            started = await service.start(agent_id=AGENT, agent_type="counselor", thread_id=rig.thread_id, phrase_label=LABEL, retention_check=True)
            assert isinstance(started, dict), started
    elif op in ("next-round", "skip-retention", "end"):
        if via_route:
            await rig.client.post(f"/api/lessons/{lesson_id}/{op}", headers=_AUTH)
        else:
            await getattr(service, op.replace("-", "_"))(lesson_id)
    else:
        assert op == "delete" and ids is not None
        if via_route:
            await _delete(rig, ids)
        else:
            await service.remove_recordings(ids)


async def _scenario(rig: Rig, *, via_route: bool) -> list[int]:
    """A lesson from its start to the Captain's removal of its recordings: the events each call added."""
    added: list[int] = []

    async def step(op: str, **arguments: Any) -> None:
        before = len(rig.events.rows)
        await _operate(rig, op, via_route=via_route, **arguments)
        added.append(len(rig.events.rows) - before)

    await step("start")
    lesson_id = (await rig.runtime.lessons.snapshot())["lesson_id"]
    await step("skip-retention", lesson_id=lesson_id)  # refused: the first lesson on a phrase has no retention check to skip
    await step("next-round", lesson_id=lesson_id)
    await _measure(rig)  # her beats are the service's own, the same in both
    await step("end", lesson_id=lesson_id)
    ids = [meta.recording_id for meta in await rig.store.list_recordings()]
    assert len(ids) == 2
    await step("delete", ids=ids)
    await step("delete", ids=ids)  # again: nothing is removed a second time
    return added


def _shape(rows: list[tuple[EventType, Any]]) -> list[tuple[str, tuple[str, ...], Any, Any]]:
    return [(event.value, tuple(sorted(data or {})), (data or {}).get("state"), (data or {}).get("status")) for event, data in rows]


async def test_routes_emit_nothing(tmp_path: Path) -> None:
    (tmp_path / "route").mkdir()
    (tmp_path / "facade").mkdir()
    async with _routes(tmp_path / "route") as routed, _routes(tmp_path / "facade") as direct:
        by_route = await _scenario(routed, via_route=True)
        by_facade = await _scenario(direct, via_route=False)
        assert by_route == by_facade  # each route call added the events the service gave the facade call, and no more
        start, _skipped, next_round, end, removed, _removed_again = by_route
        assert min(start, next_round, end, removed) > 0  # premise: the service emits for these calls, so the comparison is not empty
        assert _shape(routed.events.rows) == _shape(direct.events.rows)
        removed = routed.events.of(EventType.LESSON_RECORDINGS_REMOVED)
        assert len(removed) == 1 and len(removed[0]["recording_ids"]) == 2  # the one removal event is the service's
        # The reads and the speech signal emit nothing either: a lesson open (not overdue), then every read route and both signals.
        await _begin(routed)
        await _measure(routed)
        [recording_id, *_] = await _kept(routed)
        before = len(routed.events.rows)
        for path in (
            "/api/lessons/status", "/api/lessons", "/api/lessons?agent_id=" + AGENT, "/api/lessons/recordings",
            "/api/lessons/progress?agent_id=" + AGENT + "&phrase_key=twinkle-phrase-1",
            "/api/lessons/progress?agent_id=" + AGENT + "&phrase_key=twinkle-phrase-1&timeline=all",
            f"/api/lessons/recordings/{recording_id}/audio",
        ):
            assert (await routed.client.get(path, headers=_AUTH)).status_code == 200, path
        for state in ("start", "end"):
            assert (await routed.client.post(AUDIO, json={**TTS_START, "state": state}, headers=_AUTH)).status_code == 204
        assert len(routed.events.rows) == before


async def test_route_shapes_match_the_hxi_fixtures(tmp_path: Path) -> None:
    fixtures = {
        name: _fixture(f"lessons-{name}")
        for name in ("status", "status-open", "start-200", "start-200-amber", "list", "recordings", "progress-current", "progress-all", "delete-200")
    }
    fixed = fixtures["status-open"]["lesson"]
    async with _routes(tmp_path) as rig:
        idle = (await rig.client.get("/api/lessons/status", headers=_AUTH)).json()
        assert idle["lesson"] is None and set(idle) == set(fixtures["status"]) and _problems(idle, STATUS) == []
        started = await _begin(rig)
        await _measure(rig, pause_s=1.1)  # the lesson now holds a measured attempt, as the figures below need; the beats are a second apart, so their recordings are in different seconds
        assert set(started) == set(fixtures["start-200"]) == set(fixtures["start-200-amber"])  # the snapshot and `start_check`
        for name in ("start-200", "start-200-amber"):
            assert set(fixtures[name]["start_check"]) <= set(started["start_check"]), name  # `ok` and `findings`; its other fields are free
        assert _problems(started, SNAPSHOT) == [] and _problems(started["start_check"], START_CHECK) == []

        status = (await rig.client.get("/api/lessons/status", headers=_AUTH)).json()
        assert set(status) == set(fixtures["status-open"]) and _problems(status, STATUS) == []
        assert all(set(agent) == set(fixtures["status-open"]["agents"][0]) for agent in status["agents"]) and status["agents"]
        assert set(status["lesson"]) == set(fixed) and set(status["lesson"]["last_measured"]) == set(fixed["last_measured"])
        assert status["lesson"]["last_measured"]["stats"]["note_errors"] is not None  # premise: the attempt was measured
        assert set(fixed["last_measured"]["stats"]) <= set(status["lesson"]["last_measured"]["stats"])
        assert set(status["floor"]) == set(fixtures["status-open"]["floor"])

        listing = (await rig.client.get("/api/lessons", params={"agent_id": AGENT, "limit": 100}, headers=_AUTH)).json()
        assert set(listing) - set(fixtures["list"]) == {"unreadable"} and set(fixtures["list"]) <= set(listing)  # additive: `unreadable`
        assert len(listing["lessons"]) == 1 and _problems(listing, LESSON_LIST) == []
        assert set(listing["lessons"][0]) == set(fixtures["list"]["lessons"][0])

        recordings = (await rig.client.get("/api/lessons/recordings", params={"agent_id": AGENT}, headers=_AUTH)).json()
        assert set(recordings) - set(fixtures["recordings"]) == {"unreadable"} and set(fixtures["recordings"]) <= set(recordings)
        [group] = recordings["lessons"]
        assert _problems(recordings, RECORDING_LIST) == [] and len(group["recordings"]) == 2
        assert [entry["beat"] for entry in group["recordings"]] == ["phrase", "attempt"]  # the Captain's phrase, then her attempt: the fixture's order
        assert group["recordings"][0]["created_at"] < group["recordings"][1]["created_at"]  # premise: created_at decides it, and the two differ
        assert set(group) == set(fixtures["recordings"]["lessons"][0])
        assert all(set(entry) == set(fixtures["recordings"]["lessons"][0]["recordings"][0]) for entry in group["recordings"])

        phrase = {"agent_id": AGENT, "phrase_key": "twinkle-phrase-1"}
        current = (await rig.client.get("/api/lessons/progress", params=phrase, headers=_AUTH)).json()
        fixed_current = fixtures["progress-current"]
        assert set(current) == set(fixed_current) and set(current["direction"]) == set(fixed_current["direction"])
        assert len(current["rows"]) == 1 and set(current["rows"][0]) == set(fixed_current["rows"][0]) and _problems(current, SERIES) == []
        assert set(fixed_current["rows"][1]["first_attempt"]) <= set(current["rows"][0]["first_attempt"])  # each `stats`
        every = (await rig.client.get("/api/lessons/progress", params={**phrase, "timeline": "all"}, headers=_AUTH)).json()
        fixed_all = fixtures["progress-all"]
        assert set(every) == set(fixed_all) and _problems(every, PROGRESS_ALL) == []
        [series] = every["series"]
        assert set(series) == set(fixed_all["series"][0]) and set(series["direction"]) == set(fixed_all["series"][0]["direction"])
        assert series["rows"][0] == current["rows"][0]

        for action in ("next-round", "end"):  # each answers the snapshot (skip-retention has no retention check to skip in this lesson)
            answer = await rig.client.post(f"/api/lessons/{started['lesson_id']}/{action}", headers=_AUTH)
            assert answer.status_code == 200 and set(answer.json()) == set(fixed) and _problems(answer.json(), SNAPSHOT) == [], action
        ids = await _kept(rig)
        deleted = await _delete(rig, [*ids, RECORDING_X])
        assert set(deleted.json()) == set(fixtures["delete-200"]) and _problems(deleted.json(), DELETE_ANSWER) == []
        assert set(deleted.json()["results"].values()) <= OUTCOMES == set(fixtures["delete-200"]["results"].values())
        assert deleted.json()["results"][RECORDING_X] == "not_found"


# --------------------------------------------------------------------------- #
# Lessons switched off, and what each refusal answers
# --------------------------------------------------------------------------- #
async def test_status_disabled_answers_enabled_false(tmp_path: Path) -> None:
    fixture = _fixture("lessons-status")
    async with _routes(tmp_path, lessons=False) as rig:
        assert (rig.runtime.lessons, rig.runtime.lesson_recordings) == (None, None)  # premise: lessons are switched off
        answer = await rig.client.get("/api/lessons/status", headers=_AUTH)
        status = answer.json()
        assert answer.status_code == 200 and set(status) == set(fixture) and _problems(status, STATUS) == []
        assert (status["enabled"], status["agents"], status["lesson"], status["recordings_bytes"]) == (False, [], None, 0)
        assert status["timeline_id"] == TIMELINE and status["floor"] == {"held": None, "signal_seen": False}  # read as they are with lessons on
        rig.runtime.audio_floor = None  # with no floor wired
        assert (await _get(rig, "/api/lessons/status"))["floor"] is None
    (tmp_path / "on").mkdir()
    async with _routes(tmp_path / "on") as rig:  # premise: the same crew with lessons on is listed, under the same keys
        status = await _get(rig, "/api/lessons/status")
        assert status["enabled"] is True and status["agents"] and set(status) == set(fixture)


@pytest.mark.parametrize("missing", ["both", "service", "store"])
async def test_every_lessons_route_but_status_answers_503_while_unavailable(tmp_path: Path, missing: str) -> None:
    (tmp_path / "wired").mkdir()
    async with _routes(tmp_path / "wired") as rig:  # premise: with both set, none of these requests answers 503
        for method, template, kwargs in ROUTES:
            assert (await _call(rig, method, template, kwargs, _AUTH)).status_code != 503, (method, template)
    async with _routes(tmp_path, lessons=missing != "both") as rig:
        if missing == "service":
            rig.runtime.lessons = None
        if missing == "store":
            rig.runtime.lesson_recordings = None
        before = (_tree(rig.root), len(rig.events.rows))
        for method, template, kwargs in ROUTES:
            if template in ("/api/lessons/status", AUDIO):
                continue
            answer = await _call(rig, method, template, kwargs, _AUTH)
            assert (answer.status_code, answer.json()) == (503, {"detail": "lessons_unavailable"}), (method, template)
        answer = await rig.client.post(f"/api/lessons/{AGENT}/start", json={"nonsense": 1}, headers=_AUTH)  # a body that fails its schema is answered 503 too
        assert (answer.status_code, answer.json()) == (503, {"detail": "lessons_unavailable"})
        unparsed = await rig.client.post(f"/api/lessons/{AGENT}/start", content=b'{"thread_id": ', headers={**_AUTH, "content-type": "application/json"})
        assert unparsed.status_code == 422 and [item["type"] for item in unparsed.json()["detail"]] == ["json_invalid"]  # text that is not JSON is not: FastAPI reads the body before it solves a dependency
        undecodable = await rig.client.post(f"/api/lessons/{AGENT}/start", content=NOT_UTF8, headers={**_AUTH, "content-type": "application/json"})
        assert undecodable.status_code == 400  # nor are bytes it cannot decode: FastAPI's own 400
        status = await _get(rig, "/api/lessons/status")  # the one route that answers: with lessons off, and nothing in them
        assert (status["enabled"], status["agents"], status["lesson"], status["recordings_bytes"]) == (False, [], None, 0)
        assert (await rig.client.post(AUDIO, json=TTS_START, headers=_AUTH)).status_code == 204  # the speech signal is not a lessons route
        assert (_tree(rig.root), len(rig.events.rows)) == before
    (tmp_path / "open").mkdir()
    async with _routes(tmp_path / "open", token="", lessons=False) as rig:  # the 503 comes before the 403 of a removal
        answer = await _delete(rig, [RECORDING_X])
        assert (answer.status_code, answer.json()) == (503, {"detail": "lessons_unavailable"})
        unparsed = await rig.client.post(DELETE, content=b'{"recording_ids": ', headers={**_AUTH, "content-type": "application/json"})
        assert unparsed.status_code == 422 and [item["type"] for item in unparsed.json()["detail"]] == ["json_invalid"]  # refused first, as above: before the 503 and the 403
        undecodable = await rig.client.post(DELETE, content=NOT_UTF8, headers={**_AUTH, "content-type": "application/json"})
        assert undecodable.status_code == 400  # and so are bytes it cannot decode


async def test_start_maps_each_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing_from = {"medic": "lessons", "pilot": "music", "gunner": "hearing"}
    for agent_type, section in missing_from.items():  # premise: each is on two of the three lists and off the third
        assert agent_type not in ALLOWLISTS[section] and all(agent_type in roles for name, roles in ALLOWLISTS.items() if name != section)
    assert all("visitor" not in roles for roles in ALLOWLISTS.values())  # and a visitor is on none

    async def disk_full(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("the disk is full")

    async with _routes(tmp_path) as rig:
        async def start(agent: str = AGENT, **body: Any) -> httpx.Response:
            return await rig.client.post(
                f"/api/lessons/{agent}/start", json={"thread_id": rig.thread_id, "phrase_label": LABEL, **body}, headers=_AUTH
            )

        before = await _state(rig)
        cases: list[tuple[str, dict[str, Any], int, str]] = [
            ("nobody-0", {}, 404, "agent_not_found"),
            ("medic-0", {}, 422, "not_enabled_for_agent"),
            ("pilot-0", {}, 422, "not_enabled_for_agent"),
            ("gunner-0", {}, 422, "not_enabled_for_agent"),
            ("visitor-0", {}, 422, "not_enabled_for_agent"),
            (AGENT, {"thread_id": rig.other_thread_id}, 422, "thread_not_with_agent"),
            (AGENT, {"thread_id": "no-such-thread"}, 422, "thread_not_with_agent"),
            (AGENT, {"phrase_label": "x" * 61}, 422, "bad_label"),
            (AGENT, {"phrase_label": "   "}, 422, "bad_label"),
            (AGENT, {"phrase_label": "?!"}, 422, "bad_label"),
        ]
        for agent, over, status, code in cases:
            answer = await start(agent, **over)
            assert (answer.status_code, answer.json()) == (status, {"detail": code}), (agent, over)
            assert await _state(rig) == before, (agent, over)  # a refusal opened nothing, wrote nothing and announced nothing
        rig.control.set_muted(AGENT, True)
        held = await _state(rig)  # the control announces the mute; the start under it announces nothing more
        muted = await start()
        assert (muted.status_code, muted.json()) == (409, _fixture("lessons-start-409-muted"))  # the one refusal that carries a sentence
        assert await _state(rig) == held  # and the service has not unmuted her
        rig.control.set_muted(AGENT, False)
        before = await _state(rig)
        with monkeypatch.context() as patch:
            patch.setattr(rig.store, "write_lesson", disk_full)
            unsaved = await start()
        assert (unsaved.status_code, unsaved.json()) == (503, {"detail": "lesson_not_saved"})
        assert await _state(rig) == before
        started = await _begin(rig)  # premise: with the write working, the same request is accepted
        again = await start()
        assert (again.status_code, again.json()) == (409, {"detail": "lesson_in_progress"})
        assert (await _get(rig, "/api/lessons/status"))["lesson"]["lesson_id"] == started["lesson_id"]  # the first lesson stands


async def test_start_checks_the_agent_before_the_body_schema(tmp_path: Path) -> None:
    bodies = {"an empty object": {}, "an array": [], "text": "x", "thread_id a number": {"thread_id": 1}}  # none of them is a start body
    async with _routes(tmp_path) as rig:
        before = await _state(rig)
        for agent, status, code in (("nobody-0", 404, "agent_not_found"), ("medic-0", 422, "not_enabled_for_agent")):
            for label, body in bodies.items():
                answer = await rig.client.post(f"/api/lessons/{agent}/start", json=body, headers=_AUTH)
                assert (answer.status_code, answer.json()) == (status, {"detail": code}), (agent, label)
        for label, body in bodies.items():  # premise: for an agent she can start for, the same bodies are the schema's 422
            answer = await rig.client.post(f"/api/lessons/{AGENT}/start", json=body, headers=_AUTH)
            assert answer.status_code == 422 and isinstance(answer.json()["detail"], list), label
        assert await _state(rig) == before
        unparsed = await rig.client.post("/api/lessons/nobody-0/start", content=b'{"thread_id": ', headers={**_AUTH, "content-type": "application/json"})
        assert unparsed.status_code == 422 and [item["type"] for item in unparsed.json()["detail"]] == ["json_invalid"]  # text that is not JSON is refused 422 before the agent is looked up
        undecodable = await rig.client.post("/api/lessons/nobody-0/start", content=NOT_UTF8, headers={**_AUTH, "content-type": "application/json"})
        assert undecodable.status_code == 400  # and bytes it cannot decode are refused 400 before it
    (tmp_path / "off").mkdir()
    async with _routes(tmp_path / "off", lessons=False) as rig:  # with lessons unavailable every one of those requests is a 503
        for agent in ("nobody-0", "medic-0", AGENT):
            for label, body in bodies.items():
                answer = await rig.client.post(f"/api/lessons/{agent}/start", json=body, headers=_AUTH)
                assert (answer.status_code, answer.json()) == (503, {"detail": "lessons_unavailable"}), (agent, label)


async def test_actions_map_each_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def disk_full(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("the disk is full")

    async with _routes(tmp_path) as rig:
        async def act(lesson_id: str, action: str) -> httpx.Response:
            return await rig.client.post(f"/api/lessons/{lesson_id}/{action}", headers=_AUTH)

        _put(rig.root, LESSON_OLD, _record(LESSON_OLD, timeline_id=EARLIER_TIMELINE))  # a lesson of an earlier crew, on disk and not open
        closed = (await _begin(rig))["lesson_id"]
        await _end(rig, closed)
        opened = (await _begin(rig))["lesson_id"]
        before = await _state(rig)
        for lesson_id in (closed, LESSON_OLD, LESSON_NEW, "nonsense", "lesson-", "x" * 4_096):
            for action in ("next-round", "skip-retention", "end"):
                answer = await act(lesson_id, action)
                assert (answer.status_code, answer.json()) == (404, {"detail": "lesson_not_found"}), (lesson_id[:24], action)
        assert await _state(rig) == before  # the open lesson and everything else are as they were
        answer = await act(opened, "skip-retention")  # her first lesson on this phrase has no retention check to skip
        assert (answer.status_code, answer.json()) == (409, {"detail": "not_allowed_now"})
        service = rig.runtime.lessons
        listen = await service.begin_beat(AGENT, rig.thread_id, "listen")
        assert isinstance(listen, BeatTicket), listen  # premise: a beat is in progress
        held = await _state(rig)
        for action in ("next-round", "skip-retention"):
            answer = await act(opened, action)
            assert (answer.status_code, answer.json()) == (409, {"detail": "beat_in_progress"}), action
        assert await _state(rig) == held
        await _completed(service, listen, _heard(listen, "slurred"))  # the beat ends
        held = await _state(rig)
        with monkeypatch.context() as patch:
            patch.setattr(rig.store, "write_lesson", disk_full)
            for action in ("next-round", "end"):
                answer = await act(opened, action)
                assert (answer.status_code, answer.json()) == (503, {"detail": "lesson_not_saved"}), action
        assert await _state(rig) == held  # nothing was written, announced or changed
        advanced = await act(opened, "next-round")  # premise: with the write working, the same call moves the lesson on
        assert advanced.status_code == 200 and advanced.json()["round"] == held[3]["lesson"]["round"] + 1
        await _end(rig, opened)
        for action in ("next-round", "skip-retention", "end"):  # and once it is closed its id is no lesson's
            answer = await act(opened, action)
            assert (answer.status_code, answer.json()) == (404, {"detail": "lesson_not_found"}), action


async def test_skip_retention_moves_a_retention_check_on_and_a_second_skip_is_refused(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        await _end(rig, await _measured_attempt(rig))  # an earlier lesson on the phrase that kept a model she heard
        started = await _begin(rig, retention=True)
        lesson_id = started["lesson_id"]
        assert started["state"] == "retention_check"  # premise: a retention check stands before her first round
        assert _read(rig, lesson_id)["retention"]["status"] == "pending"
        events = len(rig.events.rows)
        answer = await rig.client.post(f"/api/lessons/{lesson_id}/skip-retention", headers=_AUTH)
        assert answer.status_code == 200, answer.text
        snapshot = answer.json()
        assert _problems(snapshot, SNAPSHOT) == []  # what the HXI's ``isLessonSnapshot`` accepts
        assert (snapshot["lesson_id"], snapshot["status"], snapshot["state"], snapshot["round"]) == (lesson_id, "open", "awaiting_phrase", 1)
        record = _read(rig, lesson_id)  # and what the service wrote
        assert (record["retention"]["status"], record["state"]) == ("skipped", "awaiting_phrase")
        assert len(rig.events.rows) > events  # the service announced it
        held = await _state(rig)
        again = await rig.client.post(f"/api/lessons/{lesson_id}/skip-retention", headers=_AUTH)
        assert (again.status_code, again.json()) == (409, {"detail": "not_allowed_now"})  # no check is left to skip
        assert await _state(rig) == held


@pytest.mark.parametrize(
    ("body", "expected"), [({}, "pending"), ({"retention_check": True}, "pending"), ({"retention_check": False}, None)], ids=["omitted", "true", "false"]
)
async def test_start_retention_check_defaults_to_on(tmp_path: Path, body: dict[str, Any], expected: str | None) -> None:
    async with _routes(tmp_path) as rig:
        await _end(rig, await _measured_attempt(rig))  # a lesson with a phrase she heard: the next lesson on it can check her retention
        answer = await rig.client.post(
            f"/api/lessons/{AGENT}/start", json={"thread_id": rig.thread_id, "phrase_label": LABEL, **body}, headers=_AUTH
        )
        assert answer.status_code == 200, answer.text
        started = answer.json()
        retention = _read(rig, started["lesson_id"])["retention"]
        assert (None if retention is None else retention["status"]) == expected
        assert (started["state"] == "retention_check") == (expected == "pending")


REFUSAL_TABLE = {  # decision (3) of the L5a brief, and the routes' own codes
    "agent_not_found": 404, "not_enabled_for_agent": 422, "thread_not_with_agent": 422, "bad_label": 422, "lesson_in_progress": 409,
    "hearing_muted": 409, "lesson_not_found": 404, "not_allowed_now": 409, "beat_in_progress": 409, "lesson_elsewhere": 409, "busy": 409,
    "lesson_not_saved": 503, "lessons_unavailable": 503, "recording_removed": 410, "recording_not_found": 404,
    "recordings_remove_failed": 503, "lesson_delete_requires_crew_scope_token": 403,
}


def _refusal_codes(source: str) -> list[tuple[str, str]]:
    """``(code, how it is written)`` for every ``LessonRefusal(...)`` in ``source``: the code is a string literal or a module
    constant that holds one. Any other first argument raises, so a code this cannot read is a decision and not a gap."""
    tree = ast.parse(source)
    constants = {
        target.id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    found: list[tuple[str, str]] = []
    for call in ast.walk(tree):
        if not (isinstance(call, ast.Call) and (getattr(call.func, "id", None) or getattr(call.func, "attr", None)) == "LessonRefusal"):
            continue
        first = call.args[0] if call.args else next((item.value for item in call.keywords if item.arg == "code"), None)
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            found.append((first.value, "literal"))
        elif isinstance(first, ast.Name) and first.id in constants:
            found.append((constants[first.id], first.id))
        else:
            raise AssertionError(f"line {call.lineno}: the code of this LessonRefusal is neither a string literal nor a module constant")
    return found


def test_every_refusal_code_has_a_status() -> None:
    sample = 'PAUSED = "hearing_muted"\nfirst = LessonRefusal(PAUSED, "m")\nsecond = port.LessonRefusal("busy", "m")\n'
    assert _refusal_codes(sample) == [("hearing_muted", "PAUSED"), ("busy", "literal")]  # the probe reads a constant and a literal
    with pytest.raises(AssertionError):  # and refuses a code it cannot read
        _refusal_codes('first = LessonRefusal(code_of(x), "m")')
    found = _refusal_codes(Path(lesson_module.__file__).read_text(encoding="utf-8"))
    assert ("hearing_muted", "PAUSED") in found  # premise: it reads the real file, and `hearing_muted` through `PAUSED`
    codes = {code for code, _ in found}
    assert {"lesson_not_saved", "lesson_not_found", "not_allowed_now", "beat_in_progress", "bad_label", "busy"} <= codes
    assert codes <= set(lessons_routes.REFUSAL_STATUS), sorted(codes - set(lessons_routes.REFUSAL_STATUS))
    assert {code: lessons_routes.REFUSAL_STATUS[code] for code in REFUSAL_TABLE} == REFUSAL_TABLE


async def test_start_resolves_a_certificate_uuid_to_the_runtime_id(tmp_path: Path) -> None:
    unmapped = "0b1d2c3e-4f50-4a61-8b72-93a4b5c6d7e8"
    parsed = parse_did(DID)
    assert parsed is not None and (parsed["type"], parsed["agent_uuid"]) == ("agent", CERTIFICATE)  # premise: the real parser reads it as an agent's DID, not a ship's
    async with _routes(tmp_path) as rig:
        refused = await rig.client.post(
            f"/api/lessons/{unmapped}/start", json={"thread_id": rig.thread_id, "phrase_label": LABEL}, headers=_AUTH
        )
        assert (refused.status_code, refused.json()) == (404, {"detail": "agent_not_found"})  # premise: only a mapped id names her
        started: list[str] = []
        for name in (CERTIFICATE, DID, AGENT):
            snapshot = await _begin(rig, agent=name)
            started.append(snapshot["lesson_id"])
            assert snapshot["agent_id"] == AGENT  # the runtime id, never the certificate or the DID
            record = json.loads((rig.root / snapshot["lesson_id"] / "lesson.json").read_text(encoding="utf-8"))
            assert (record["agent_id"], record["agent_type"], record["callsign"]) == (AGENT, "counselor", "Ezri")
            if name == CERTIFICATE:
                await _measure(rig)  # the first of the three keeps recordings
            await _end(rig, snapshot["lesson_id"])
        assert len(set(started)) == 3
        for name in (CERTIFICATE, DID, AGENT):  # every read resolves the name the same way
            listing = await _get(rig, "/api/lessons", agent_id=name)
            assert sorted(row["lesson_id"] for row in listing["lessons"]) == sorted(started), name
            assert {row["agent_id"] for row in listing["lessons"]} == {AGENT}
            assert [group["lesson_id"] for group in await _recordings(rig, agent_id=name)] == [started[0]], name
            assert await _progress(rig, agent=name) == await _progress(rig)
            assert await _progress(rig, agent=name, timeline="all") == await _progress(rig, timeline="all")
        assert (await _progress(rig))["rows"]  # premise: her progress is not empty
        _put(rig.root, LESSON_OLD, _record(LESSON_OLD, agent_id="gone-0"))  # a lesson of an agent the registry no longer has
        for name, rows in ((unmapped, 0), ("nobody-0", 0), ("", 0), ("gone-0", 1)):  # an id no runtime agent has filters as given: never a 404
            listing = await _get(rig, "/api/lessons", agent_id=name)
            assert (len(listing["lessons"]), listing["unreadable"]) == (rows, []), name
            assert len(await _recordings(rig, agent_id=name)) == 0, name
            assert len((await _progress(rig, agent=name))["rows"]) == rows, name  # her lesson is found by the id the files name


async def test_status_timeline_matches_the_lessons_crew(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    def faults() -> list[logging.LogRecord]:
        return [item for item in caplog.records if item.name == lessons_routes.logger.name and item.levelno == logging.WARNING]

    async with _routes(tmp_path) as rig:
        async def reading() -> Any:
            return (await _get(rig, "/api/lessons/status"))["timeline_id"]

        async def crew() -> dict[str, str]:
            return {row["lesson_id"]: row["crew"] for row in (await _get(rig, "/api/lessons"))["lessons"]}

        ontology = rig.runtime.ontology
        started = await _begin(rig)  # under TIMELINE
        lesson_id = started["lesson_id"]
        assert started["timeline_id"] == TIMELINE
        await _end(rig, lesson_id)
        with caplog.at_level(logging.WARNING, logger=lessons_routes.logger.name):
            assert await reading() == TIMELINE and faults() == []
            # What the ontology answers as the instance id, and the timeline the status and the lessons read from it.
            for raw, expected in (
                (f"  {TIMELINE}  ", TIMELINE), (EARLIER_TIMELINE, EARLIER_TIMELINE), ("unknown", None), ("UNKNOWN", None), ("", None),
                ("   ", None), (None, None), (7, None),
            ):
                rig.ontology.instance_id = raw
                assert await reading() == expected, raw
                assert (await crew())[lesson_id] == ("current" if expected == TIMELINE else "earlier"), raw  # the status and the lesson agree
            assert faults() == []  # a missing or unknown instance id is a reading, not a fault
            rig.ontology.instance_id = RuntimeError("no identity")
            caplog.clear()
            assert await reading() is None and len(faults()) == 1  # a fault is read as no crew, and said once
            rig.ontology.instance_id = TIMELINE
            rig.runtime.ontology = None
            caplog.clear()
            assert await reading() is None and len(faults()) == 1  # and so is no ontology
            rig.runtime.ontology = ontology
            rig.ontology.instance_id = "unknown"
            unattributed = await _begin(rig)  # a lesson started with no instance id belongs to no crew
            assert unattributed["timeline_id"] is None
            await _end(rig, unattributed["lesson_id"])
            assert (await crew())[unattributed["lesson_id"]] == "not_attributed"
            assert await reading() is None


# --------------------------------------------------------------------------- #
# The lists, and the recordings under them
# --------------------------------------------------------------------------- #
async def test_list_passes_unreadable_through_and_moves_rows_the_hxi_rejects(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        _put(rig.root, LESSON_NEW, _record(LESSON_NEW))
        _put(rig.root, LESSON_MID, {key: value for key, value in _record(LESSON_MID).items() if key != "phrase_label"})  # the service reads it
        _put(rig.root, LESSON_OLD, "{ this is not json")  # the service cannot
        raw = await rig.runtime.lessons.list_lessons(agent_id=None, limit=100)
        assert [(row["lesson_id"], row["phrase_label"]) for row in raw["lessons"]] == [(LESSON_NEW, LABEL), (LESSON_MID, None)]
        assert _problems(raw, LESSON_LIST) != []  # premise: the service lists the label-less record as a row, and the HXI refuses the list for it
        [unreadable] = raw["unreadable"]
        assert unreadable["lesson_id"] == LESSON_OLD
        assert lessons_routes._UNREADABLE == unreadable["problem"]  # the sentence for a row the router moves is the service's own
        listing = await _get(rig, "/api/lessons")
        assert [row["lesson_id"] for row in listing["lessons"]] == [LESSON_NEW] and _problems(listing, LESSON_LIST) == []
        assert listing["unreadable"] == [unreadable, {"lesson_id": LESSON_MID, "problem": unreadable["problem"]}]  # the service's, then the moved
        assert await _get(rig, "/api/lessons", agent_id=AGENT) == listing
        # A file that names no agent is in every agent's list; the moved row is hers alone.
        assert await _get(rig, "/api/lessons", agent_id=SECOND) == {"lessons": [], "unreadable": [unreadable]}
        _sidecar(rig.root, LESSON_NEW, "rec-20261201T030000Z-0a0a0a0a", "2026-12-01T03:00:00Z")
        _sidecar(rig.root, LESSON_MID, "rec-20261201T030001Z-0b0b0b0b", "2026-12-01T03:00:01Z")
        assert {meta.lesson_id for meta in await rig.store.list_recordings()} == {LESSON_NEW, LESSON_MID}  # premise: both keep a recording
        recorded = await _get(rig, "/api/lessons/recordings")
        assert [group["lesson_id"] for group in recorded["lessons"]] == [LESSON_NEW]  # the moved lesson has no group
        assert recorded["unreadable"] == listing["unreadable"] and _problems(recorded, RECORDING_LIST) == []


def test_row_shown_holds_the_rules_the_hxi_applies_to_a_list_row() -> None:
    good = _fixture("lessons-list")["lessons"][0]
    assert lessons_routes._row_shown(good) and _problems(good, SUMMARY) == []  # premise: the fixture's row passes both

    def without(key: str) -> dict[str, Any]:
        return {key_: value for key_, value in good.items() if key_ != key}

    for crew in ("current", "earlier", "not_attributed"):
        for ended_at, timeline_id in ((None, None), ("2026-12-01T00:00:00Z", "tl-1")):
            row = {**good, "crew": crew, "ended_at": ended_at, "timeline_id": timeline_id, "rounds_completed": 0}
            assert lessons_routes._row_shown(row) and _problems(row, SUMMARY) == [], row
    defects = {
        "lesson_id missing": without("lesson_id"), "lesson_id empty": {**good, "lesson_id": ""}, "lesson_id a number": {**good, "lesson_id": 7},
        "agent_id null": {**good, "agent_id": None}, "phrase_key missing": without("phrase_key"),
        "phrase_label null": {**good, "phrase_label": None}, "phrase_label missing": without("phrase_label"),
        "started_at null": {**good, "started_at": None}, "status a number": {**good, "status": 3},
        "ended_at missing": without("ended_at"), "ended_at a number": {**good, "ended_at": 3},
        "timeline_id missing": without("timeline_id"), "timeline_id a number": {**good, "timeline_id": 3},
        "crew unknown": {**good, "crew": "someone"}, "crew null": {**good, "crew": None}, "crew missing": without("crew"),
        "rounds_completed missing": without("rounds_completed"), "rounds_completed null": {**good, "rounds_completed": None},
        "rounds_completed text": {**good, "rounds_completed": "1"}, "rounds_completed a boolean": {**good, "rounds_completed": True},
    }
    for name, row in defects.items():
        assert not lessons_routes._row_shown(row), name
        assert _problems(row, SUMMARY) != [], name  # the HXI's own rule refuses the same row
    for name, row in {"a fraction": {**good, "rounds_completed": 1.5}, "a float": {**good, "rounds_completed": 1.0}}.items():
        assert not lessons_routes._row_shown(row), name  # the route holds the count to a whole number; the HXI's rule would let these by
        assert _problems(row, SUMMARY) == [], name
    assert not any(lessons_routes._row_shown(item) for item in (None, [], "row", 7))


async def test_recordings_include_adopted_captures(tmp_path: Path) -> None:
    orphan = "rec-20261201T030000Z-aaaaaaaa"
    async with _routes(tmp_path) as rig:
        _put(rig.root, LESSON_OLD, _record(LESSON_OLD))
        _write_wav(rig.root / LESSON_OLD / f"{orphan}.wav")  # a capture its lesson never committed
        assert (await rig.store.reconcile()).adopted == (orphan,)
        [adopted] = await rig.store.list_recordings()
        assert (adopted.agent_id, adopted.kind, adopted.label, adopted.beat) == (None, None, None, None)  # premise: it names no one
        assert await rig.store.list_recordings(agent_id=AGENT) == []  # so a listing filtered by her would not hold it
        [group] = await _recordings(rig, agent_id=AGENT)
        [entry] = group["recordings"]
        assert (group["lesson_id"], group["callsign"]) == (LESSON_OLD, "")
        assert (entry["recording_id"], entry["label"], entry["kind"], entry["status"]) == (
            orphan, lessons_routes.UNLABELLED_RECORDING, "unknown", "kept"
        )
        assert (entry["round"], entry["beat"], entry["bytes"]) == (None, None, adopted.bytes) and _problems(entry, ENTRY) == []
        assert (await rig.client.get(f"/api/lessons/recordings/{orphan}/audio", headers=_AUTH)).status_code == 200
        deleted = await _delete(rig, [orphan])
        assert (deleted.status_code, deleted.json()) == (200, {"results": {orphan: "removed"}})
        assert not (rig.root / LESSON_OLD / f"{orphan}.wav").exists()
        [entry] = (await _recordings(rig, agent_id=AGENT))[0]["recordings"]
        assert entry["status"] == "removed" and isinstance(entry["removed_by_captain_at"], str) and entry["label"] == lessons_routes.UNLABELLED_RECORDING
        gone = await rig.client.get(f"/api/lessons/recordings/{orphan}/audio", headers=_AUTH)
        assert (gone.status_code, gone.json()) == (410, {"detail": "recording_removed"})


def _texts(value: Any) -> Iterator[str]:
    """Every key and every text of a JSON value."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _texts(item)
    elif isinstance(value, str):
        yield value


def _leaks(answer: Any, *roots: Path) -> list[str]:
    """What of a JSON answer is a path: a text that is an absolute path, or holds a root in a form a path takes (as text, with
    forward slashes, or escaped the way ``json.dumps`` writes a backslash)."""
    forms = {form for root in roots for text in (str(root), root.as_posix()) for form in (text, json.dumps(text)[1:-1])}
    dumped = json.dumps(answer)
    absolute = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/])")
    return sorted({text for text in _texts(answer) if absolute.match(text) or any(form in text for form in forms)} | {f for f in forms if f in dumped})


async def test_recordings_never_carry_a_path(tmp_path: Path) -> None:
    hostile = "rec-20261201T030000Z-0a0a0a0a"
    async with _routes(tmp_path) as rig:
        roots = (rig.root, tmp_path)
        for sample in (  # premise: the probe sees a path in each form an answer could carry one
            str(rig.root), rig.root.as_posix(), {"a": [{"b": f"{rig.root}\\x.wav"}]}, {"a": json.dumps(str(rig.root / "x.wav"))},
            {"k": "/etc/passwd"}, {"k": "C:\\Users\\x"}, {str(rig.root): 1},
        ):
            assert _leaks(sample, *roots), sample
        assert _leaks({"a": [{"b": "rec-20261201T030000Z-0a0a0a0a"}], "c": "A4/B4", "d": None, "e": 3}, *roots) == []
        lesson_id = await _measured_attempt(rig)
        await _end(rig, lesson_id)
        # A sidecar whose `note` and `source` hold the root's path: the store keeps them, and no answer carries them.
        _sidecar(rig.root, lesson_id, hostile, "2026-12-01T03:00:00Z", note=str(rig.root), source={"path": str(rig.root / "x.wav")})
        [meta] = [item for item in await rig.store.list_recordings() if item.recording_id == hostile]
        assert str(rig.root) in (meta.note or "") and meta.source["path"].startswith(str(rig.root))  # premise: the store holds the path
        answers: dict[str, Any] = {
            "status": await _get(rig, "/api/lessons/status"), "list": await _get(rig, "/api/lessons"),
            "recordings": await _get(rig, "/api/lessons/recordings"), "progress": await _progress(rig),
            "progress all": await _progress(rig, timeline="all"),
        }
        assert hostile in json.dumps(answers["recordings"])  # premise: the hostile recording is listed
        assert (await _entries(rig))[hostile]["removed_note"] is None  # and its `note` is not given as the note of a removal
        started = await _begin(rig)
        answers["start"] = started
        answers["next-round"] = (await rig.client.post(f"/api/lessons/{started['lesson_id']}/next-round", headers=_AUTH)).json()
        answers["end"] = await _end(rig, started["lesson_id"])
        removed, served = [  # the lesson's two real recordings, whichever end of the group the hostile one is listed at
            entry["recording_id"] for entry in (await _recordings(rig, lesson_id=lesson_id))[0]["recordings"] if entry["recording_id"] != hostile]
        answers["delete"] = (await _delete(rig, [removed, RECORDING_X])).json()
        answers["removed audio"] = (await rig.client.get(f"/api/lessons/recordings/{removed}/audio", headers=_AUTH)).json()
        answers["unknown audio"] = (await rig.client.get(f"/api/lessons/recordings/{RECORDING_X}/audio", headers=_AUTH)).json()
        answers["recordings after"] = await _get(rig, "/api/lessons/recordings")
        for name, answer in answers.items():
            assert _leaks(answer, *roots) == [], name
        audio = await rig.client.get(f"/api/lessons/recordings/{served}/audio", headers=_AUTH)
        assert audio.status_code == 200 and _leaks(dict(audio.headers), *roots) == []


async def test_delete_answers_the_four_outcomes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _routes(tmp_path) as rig:
        first = await _measured_attempt(rig)
        await _end(rig, first)
        second = await _measured_attempt(rig)
        await _end(rig, second)
        by_lesson = {group["lesson_id"]: [entry["recording_id"] for entry in group["recordings"]] for group in await _recordings(rig)}
        [one, two] = by_lesson[first]
        [three, four] = by_lesson[second]
        assert (await _delete(rig, [two])).json() == {"results": {two: "removed"}}
        [wav] = list(rig.root.glob(f"*/{three}.wav"))
        release = _lock(wav, monkeypatch)  # the store's lock path: its file cannot be unlinked
        try:
            answer = await _delete(rig, [one, two, three, RECORDING_X])
            expected = {one: "removed", two: "already_removed", three: "pending_unlink", RECORDING_X: "not_found"}
            assert (answer.status_code, answer.json()) == (200, {"results": expected})
            assert set(expected.values()) == OUTCOMES  # premise: all four outcomes are in this one answer
            entries = await _entries(rig)  # the Captain's decision stands while the file is locked
            assert (entries[three]["status"], entries[four]["status"]) == ("pending_unlink", "kept") and wav.exists()
        finally:
            release()
        entries = await _entries(rig)  # released: the next listing completes the unlink
        assert (entries[three]["status"], entries[four]["status"], wav.exists()) == ("removed", "kept", False)
        assert [entries[item]["status"] for item in (one, two)] == ["removed", "removed"]
        repeat = await _delete(rig, [one, three, RECORDING_X])
        assert (repeat.status_code, repeat.json()) == (200, {"results": {one: "already_removed", three: "already_removed", RECORDING_X: "not_found"}})


async def _entries(rig: Rig) -> dict[str, dict[str, Any]]:
    """Every entry the recordings route lists, by recording id."""
    return {entry["recording_id"]: entry for group in await _recordings(rig) for entry in group["recordings"]}


def _nodes(value: Any) -> Iterator[Any]:
    """Every dict and list anywhere in a JSON value, the value itself first."""
    yield value
    if isinstance(value, dict):
        for item in value.values():
            yield from _nodes(item)
    elif isinstance(value, list):
        for item in value:
            yield from _nodes(item)


def _refs_in(record: Any) -> dict[str, dict[str, Any]]:
    """The recording refs of a lesson record, by recording id: each dict that names a ``recording_id`` and a ``status``."""
    return {
        node["recording_id"]: node
        for node in _nodes(record)
        if isinstance(node, dict) and isinstance(node.get("recording_id"), str) and "status" in node
    }


def _measured_in(record: Any) -> str:
    """Every ``measured`` block of a lesson record, as one comparable text."""
    return json.dumps([node["measured"] for node in _nodes(record) if isinstance(node, dict) and "measured" in node], sort_keys=True)


def _read(rig: Rig, lesson_id: str) -> dict[str, Any]:
    return json.loads((rig.root / lesson_id / "lesson.json").read_text(encoding="utf-8"))


async def _take_marked(rig: Rig, lesson_id: str) -> bool:
    """Whether the take record of the lesson's attempt shows its recording as removed (read from Ship's Records)."""
    [attempt] = [node for node in _nodes(_read(rig, lesson_id)) if isinstance(node, dict) and isinstance(node.get("take_id"), str)]
    entry = await rig.runtime.records_store.read_entry(attempt["record"], CAPTAIN_ROLE)
    return '"status": "removed"' in entry["content"]


async def _attempt_and_phrase(rig: Rig) -> tuple[str, str, str]:
    """A measured, ended lesson: its id, then the id of its attempt's recording (her synthesizer) and of its phrase's (the Captain's)."""
    lesson_id = await _measured_attempt(rig)
    await _end(rig, lesson_id)
    ids = {entry["kind"]: entry["recording_id"] for entry in (await _recordings(rig, lesson_id=lesson_id))[0]["recordings"]}
    return lesson_id, ids["agent_synth"], ids["captain_instrument"]


async def _landed(rig: Rig, lesson_id: str, *, removed: str, kept: str) -> None:
    """What a removal that stopped after its first recording left: that recording is removed everywhere, the other untouched."""
    entries = await _entries(rig)
    assert (entries[removed]["status"], entries[kept]["status"]) == ("removed", "kept")
    assert [data["recording_ids"] for data in rig.events.of(EventType.LESSON_RECORDINGS_REMOVED)] == [[removed]]
    refs = _refs_in(_read(rig, lesson_id))
    assert (refs[removed]["status"], refs[kept]["status"]) == ("removed", "kept")
    assert await _take_marked(rig, lesson_id)
    assert (await rig.client.get(f"/api/lessons/recordings/{removed}/audio", headers=_AUTH)).status_code == 410
    assert (await rig.client.get(f"/api/lessons/recordings/{kept}/audio", headers=_AUTH)).status_code == 200


async def test_delete_crosses_the_seam(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        rig.ontology.instance_id = EARLIER_TIMELINE
        earlier, earlier_attempt, _ = await _attempt_and_phrase(rig)  # a lesson of an earlier crew ...
        rig.ontology.instance_id = TIMELINE
        current, attempt, phrase = await _attempt_and_phrase(rig)  # ... and one of this crew
        assert {group["lesson_id"]: group["crew"] for group in await _recordings(rig)} == {earlier: "earlier", current: "current"}
        sidecar = rig.root / current / f"{attempt}.json"
        before = {
            "sidecar": json.loads(sidecar.read_text(encoding="utf-8")), "record": _read(rig, current),
            "progress": (await _progress(rig), await _progress(rig, timeline="all")), "earlier": _tree(rig.root / earlier),
            "events": len(rig.events.rows),
        }
        assert _refs_in(before["record"])[attempt]["status"] == "kept" and before["progress"][0]["rows"][0]["first_attempt"] is not None  # premise
        assert (await rig.client.get(f"/api/lessons/recordings/{attempt}/audio", headers=_AUTH)).status_code == 200
        assert not await _take_marked(rig, current)
        answer = await _delete(rig, [attempt])
        assert (answer.status_code, answer.json()) == (200, {"results": {attempt: "removed"}})
        # The store: the tombstone is written and the figures stand; the audio is gone.
        tombstone = json.loads(sidecar.read_text(encoding="utf-8"))
        assert isinstance(tombstone["removed_by_captain_at"], str) and tombstone["pending_unlink"] is False
        assert all(tombstone[key] == before["sidecar"][key] for key in ("sha256", "bytes", "seconds", "kind", "label"))
        assert not (rig.root / current / f"{attempt}.wav").exists()
        # The lesson record: still there and still parses, keeping every measured block; the ref says removed, with its figures.
        record = _read(rig, current)
        assert _measured_in(record) == _measured_in(before["record"]) != "[]"
        ref, was = _refs_in(record)[attempt], _refs_in(before["record"])[attempt]
        assert (ref["status"], ref["removed_by_captain_at"]) == ("removed", tombstone["removed_by_captain_at"])
        assert re.fullmatch(r"removed by the Captain on \d{4}-\d{2}-\d{2}", ref["removed_note"])
        assert all(ref[key] == was[key] for key in ("kind", "seconds", "sha256"))
        assert _refs_in(record)[phrase]["status"] == "kept"
        assert await _take_marked(rig, current)
        # The event, the listing and the audio route.
        [event] = rig.events.of(EventType.LESSON_RECORDINGS_REMOVED)
        assert (event["recording_ids"], event["lesson_ids"], event["removed_at"]) == ([attempt], [current], tombstone["removed_by_captain_at"])
        assert len(rig.events.rows) > before["events"]
        entry = (await _entries(rig))[attempt]
        assert (entry["status"], entry["removed_by_captain_at"]) == ("removed", tombstone["removed_by_captain_at"])
        assert (entry["seconds"], entry["bytes"]) == (before["sidecar"]["seconds"], before["sidecar"]["bytes"])
        gone = await rig.client.get(f"/api/lessons/recordings/{attempt}/audio", headers=_AUTH)
        assert (gone.status_code, gone.json()) == (410, {"detail": "recording_removed"})
        assert (await _progress(rig), await _progress(rig, timeline="all")) == before["progress"]  # her progress is what it was
        assert _tree(rig.root / earlier) == before["earlier"]  # and the earlier crew's lesson was not touched
        # An earlier crew's recording: it changes neither this crew's progress nor any other lesson's file.
        standing = {"tree": _tree(rig.root / current), "progress": (await _progress(rig), await _progress(rig, timeline="all"))}
        answer = await _delete(rig, [earlier_attempt])
        assert (answer.status_code, answer.json()) == (200, {"results": {earlier_attempt: "removed"}})
        assert _refs_in(_read(rig, earlier))[earlier_attempt]["status"] == "removed"  # its own lesson is marked ...
        assert _tree(rig.root / current) == standing["tree"]  # ... and no other lesson's file moved
        assert (await _progress(rig), await _progress(rig, timeline="all")) == standing["progress"]


async def test_delete_store_failure_answers_503_and_announces_what_was_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def router_errors() -> list[logging.LogRecord]:
        return [item for item in caplog.records if item.name == lessons_routes.logger.name and item.levelno == logging.ERROR]

    async with _routes(tmp_path) as rig:
        lesson_id, attempt, phrase = await _attempt_and_phrase(rig)
        real = rig.store.remove_by_captain
        calls: list[str] = []

        async def fails_second(recording_id: str, *, at: float) -> Any:
            calls.append(recording_id)
            if len(calls) == 2:
                raise RuntimeError("the disk failed")
            return await real(recording_id, at=at)

        with monkeypatch.context() as patch, caplog.at_level(logging.ERROR, logger=lessons_routes.logger.name):
            patch.setattr(rig.store, "remove_by_captain", fails_second)
            answer = await _delete(rig, [attempt, phrase])
        assert (answer.status_code, answer.json()) == (503, {"detail": "recordings_remove_failed"})
        assert calls == [attempt, phrase] and len(router_errors()) == 1  # the second removal was tried, and the failure is logged once
        await _landed(rig, lesson_id, removed=attempt, kept=phrase)  # what was removed before the failure is announced and marked
        again = await _delete(rig, [attempt, phrase])  # a repeat finishes it
        assert (again.status_code, again.json()) == (200, {"results": {attempt: "already_removed", phrase: "removed"}})
        assert [data["recording_ids"] for data in rig.events.of(EventType.LESSON_RECORDINGS_REMOVED)] == [[attempt], [phrase]]
        # A ValueError of the service is a request it refuses, not a fault: 422, and the route logs nothing.
        caplog.clear()

        async def refuses(recording_ids: Any) -> Any:
            raise ValueError("not recording ids")

        with monkeypatch.context() as patch, caplog.at_level(logging.ERROR, logger=lessons_routes.logger.name):
            patch.setattr(rig.runtime.lessons, "remove_recordings", refuses)
            answer = await _delete(rig, [attempt])
        assert (answer.status_code, answer.json()) == (422, {"detail": "bad_recording_ids"}) and router_errors() == []


async def test_a_cancelled_delete_is_not_answered_and_still_settles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _routes(tmp_path) as rig:
        lesson_id, attempt, phrase = await _attempt_and_phrase(rig)
        real = rig.store.remove_by_captain
        parked, calls = asyncio.Event(), []

        async def parks_second(recording_id: str, *, at: float) -> Any:
            calls.append(recording_id)
            if len(calls) == 2:
                parked.set()
                await asyncio.Event().wait()  # never set: this call is still running when the request is cancelled
            return await real(recording_id, at=at)

        with monkeypatch.context() as patch:
            patch.setattr(rig.store, "remove_by_captain", parks_second)
            request = asyncio.create_task(_delete(rig, [attempt, phrase]))
            try:
                await asyncio.wait_for(parked.wait(), timeout=30)
                assert calls == [attempt, phrase]  # the first removal is done and the second is running
                request.cancel()
                with pytest.raises(asyncio.CancelledError):  # the request is not answered: no 503 stands in for the cancellation
                    await request
            finally:
                request.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await request  # the task is drained even when a premise above failed: nothing is left running
        assert request.cancelled()
        await _landed(rig, lesson_id, removed=attempt, kept=phrase)  # the event and the marks of the first removal landed anyway


# --------------------------------------------------------------------------- #
# What each read answers, and the speech signal's edges
# --------------------------------------------------------------------------- #
LESSON_SECOND = "lesson-20261130T180000Z-bbbbbbbb"


async def test_list_orders_newest_first_and_honours_limit_and_agent(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        for lesson_id, agent_id, timeline_id in (
            (LESSON_OLD, AGENT, TIMELINE), (LESSON_MID, AGENT, EARLIER_TIMELINE), (LESSON_NEW, AGENT, None), (LESSON_SECOND, SECOND, TIMELINE)
        ):
            _put(rig.root, lesson_id, _record(lesson_id, agent_id=agent_id, timeline_id=timeline_id))

        async def listed(**query: Any) -> list[str]:
            return [row["lesson_id"] for row in (await _get(rig, "/api/lessons", **query))["lessons"]]

        everyone = await listed()
        assert everyone == [LESSON_SECOND, LESSON_NEW, LESSON_MID, LESSON_OLD]  # newest first
        assert await listed(limit=100) == everyone and await listed(limit=1) == [LESSON_SECOND] and await listed(limit=2) == everyone[:2]
        assert await listed(agent_id=AGENT) == [LESSON_NEW, LESSON_MID, LESSON_OLD] and await listed(agent_id=AGENT, limit=2) == [LESSON_NEW, LESSON_MID]
        assert await listed(agent_id=SECOND) == [LESSON_SECOND]
        rows = {row["lesson_id"]: row for row in (await _get(rig, "/api/lessons"))["lessons"]}
        assert {lesson_id: row["crew"] for lesson_id, row in rows.items()} == {
            LESSON_OLD: "current", LESSON_MID: "earlier", LESSON_NEW: "not_attributed", LESSON_SECOND: "current"
        }
        assert all(row["rounds_completed"] == 0 and row["status"] == "closed" for row in rows.values())


async def test_recordings_are_grouped_newest_lesson_first_with_oldest_recording_first_and_name_the_newest_callsign(tmp_path: Path) -> None:
    unlisted, orphan = "lesson-20261126T180000Z-dddddddd", "lesson-20261201T000000Z-cccccccc"
    async with _routes(tmp_path) as rig:
        for lesson_id, agent_id in ((unlisted, AGENT), (LESSON_OLD, AGENT), (LESSON_MID, AGENT), (LESSON_NEW, AGENT), (LESSON_SECOND, SECOND)):
            _put(rig.root, lesson_id, _record(lesson_id, agent_id=agent_id))
        for lesson_id, recording_id, created_at, callsign in (
            # LESSON_OLD's pair: reserved in the same second (the ids tie on the stamp) and committed four seconds apart, and the random
            # suffix puts the later one first: the order is the commit second's, then the id's
            (LESSON_OLD, "rec-20261127T180001Z-0000000b", "2026-11-27T18:00:01Z", "Old"),
            (LESSON_OLD, "rec-20261127T180001Z-0000000a", "2026-11-27T18:00:05Z", None),  # the newest, and it names no one
            (LESSON_MID, "rec-20261128T180001Z-00000003", "2026-11-28T18:00:01Z", None),
            (LESSON_NEW, "rec-20261129T180001Z-00000004", "2026-11-29T18:00:01Z", "NewA"),
            (LESSON_NEW, "rec-20261129T180009Z-00000005", "2026-11-29T18:00:09Z", "NewB"),
            (LESSON_NEW, "rec-20261129T180009Z-00000006", "2026-11-29T18:00:09Z", "NewC"),  # the same second: the recording id decides
            (LESSON_SECOND, "rec-20261130T180001Z-00000007", "2026-11-30T18:00:01Z", "Second"),
            (orphan, "rec-20261201T000001Z-00000008", "2026-12-01T00:00:01Z", "Nobody"),  # a lesson with no lesson record
        ):
            _sidecar(rig.root, lesson_id, recording_id, created_at, callsign=callsign)

        async def grouped(**query: str) -> list[dict[str, Any]]:
            return await _recordings(rig, **query)

        everything = await grouped()
        assert [group["lesson_id"] for group in everything] == [LESSON_SECOND, LESSON_NEW, LESSON_MID, LESSON_OLD]  # newest lesson first
        # (a lesson with no recording and a recording with no lesson record have no group)
        assert [group["callsign"] for group in everything] == ["Second", "NewC", "", "Old"]  # the newest callsign any recording names
        for group in everything:
            metas = await rig.store.list_recordings(lesson_id=group["lesson_id"])  # premise: the store lists newest first, so the route's order is the store's reversed
            ids = [e["recording_id"] for e in group["recordings"]]
            assert ids == [meta.recording_id for meta in reversed(metas)]
            assert ids == [meta.recording_id for meta in sorted(metas, key=lambda meta: (meta.created_at, meta.recording_id))]  # oldest first
        assert [e["recording_id"] for e in everything[3]["recordings"]] == ["rec-20261127T180001Z-0000000b", "rec-20261127T180001Z-0000000a"]  # LESSON_OLD: by commit second; by id alone it would be the other way round
        assert [e["recording_id"] for e in everything[1]["recordings"]] == [  # LESSON_NEW: the same-second pair is ordered by the recording id
            "rec-20261129T180001Z-00000004", "rec-20261129T180009Z-00000005", "rec-20261129T180009Z-00000006"]
        assert _problems({"lessons": everything}, RECORDING_LIST) == []
        assert [g["lesson_id"] for g in await grouped(agent_id=AGENT)] == [LESSON_NEW, LESSON_MID, LESSON_OLD]
        assert [g["lesson_id"] for g in await grouped(agent_id=SECOND)] == [LESSON_SECOND]
        assert [g["lesson_id"] for g in await grouped(lesson_id=LESSON_MID)] == [LESSON_MID]
        assert [g["lesson_id"] for g in await grouped(agent_id=AGENT, lesson_id=LESSON_MID)] == [LESSON_MID]
        for query in ({"agent_id": AGENT, "lesson_id": LESSON_SECOND}, {"lesson_id": orphan}, {"lesson_id": unlisted}, {"lesson_id": "no-such-lesson"}):
            assert await grouped(**query) == [], query


async def test_progress_passes_the_service_answer_as_it_is(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        await _end(rig, await _measured_attempt(rig))
        assert (await _progress(rig))["rows"][0]["first_attempt"]["note_errors"] == 1  # premise: the answer holds a measured attempt
        for timeline in ("current", "all"):
            direct = await rig.runtime.lessons.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1", timeline=timeline)
            assert await _progress(rig, timeline=timeline) == json.loads(json.dumps(direct)), timeline


async def test_status_agents_floor_and_bytes(tmp_path: Path) -> None:
    async with _routes(tmp_path) as rig:
        rig.runtime.registry = _Registry(*(_agent(agent_id, agent_type, CALLSIGNS.get(agent_type, "")) for agent_id, agent_type in reversed(AGENTS)))
        ids = [agent.id for agent in rig.runtime.registry.all()]
        assert ids != sorted(ids)  # premise: the registry does not list them sorted
        status = await _get(rig, "/api/lessons/status")
        assert status["agents"] == [
            {"agent_id": "counselor-0", "callsign": "Ezri", "slot_id": "counselor-0", "hearing": "on"},
            {"agent_id": "counselor-1", "callsign": "Ezri", "slot_id": "counselor-1", "hearing": "muted"},  # no crew profile: muted
            {"agent_id": "ensign-0", "callsign": "ensign", "slot_id": "ensign-0", "hearing": "on"},  # no callsign: the type
        ]
        left_out = {"medic-0", "pilot-0", "gunner-0", "guest-0", "visitor-0"}  # each is off one allowlist, or is no crew of the ontology
        assert left_out <= set(ids) and not left_out & {agent["agent_id"] for agent in status["agents"]}
        rig.control.set_muted(AGENT, True)
        assert (await _get(rig, "/api/lessons/status"))["agents"][0]["hearing"] == "muted"
        rig.control.set_muted(AGENT, False)
        assert (await _get(rig, "/api/lessons/status"))["agents"][0]["hearing"] == "on"
        assert (status["recordings_bytes"], status["lesson"]) == (0, None)
        lesson_id = await _measured_attempt(rig)
        status = await _get(rig, "/api/lessons/status")
        assert status["recordings_bytes"] == await rig.store.total_bytes() == sum(e["bytes"] for e in (await _entries(rig)).values()) > 0
        assert status["lesson"]["lesson_id"] == lesson_id and status["lesson"] == json.loads(json.dumps(await rig.runtime.lessons.snapshot()))
        await _delete(rig, (await _kept(rig))[:1])
        smaller = (await _get(rig, "/api/lessons/status"))["recordings_bytes"]
        assert smaller == await rig.store.total_bytes() and 0 < smaller < status["recordings_bytes"]  # the removed WAV no longer counts
        assert status["floor"] == {"held": None, "signal_seen": False}
        async with rig.floor.hold("play", agent_id=AGENT):
            assert (await _get(rig, "/api/lessons/status"))["floor"] == {"held": "play", "signal_seen": False}
        assert (await rig.client.post(AUDIO, json=TTS_START, headers=_AUTH)).status_code == 204
        assert (await _get(rig, "/api/lessons/status"))["floor"] == {"held": None, "signal_seen": True}


async def test_tts_signal_accepts_its_boundaries(tmp_path: Path) -> None:
    async with _routes(tmp_path, floor_clock=_Clock(1_000.0)) as rig:  # the floor's clock stands still, so each lease's figure is exact
        for agent_id, utterance_id, expected_s in (
            ("a" * 256, "u" * 128, 600), (None, "zero", 0), (AGENT, "float", 2.5), (AGENT, "none", None), (AGENT, "whole", 3)
        ):
            body = {"agent_id": agent_id, "utterance_id": utterance_id, "state": "start", "expected_s": expected_s}
            answer = await rig.client.post(AUDIO, json=body, headers=_AUTH)
            assert (answer.status_code, answer.content) == (204, b""), body
        leases = {lease["utterance_id"]: lease for lease in rig.floor.snapshot()["leases"]}
        assert set(leases) == {"u" * 128, "zero", "float", "none", "whole"}
        # What each announced length gives: the length and the floor's 2 s pad, its own cap of 90 s, and its 30 s when none is announced.
        for utterance_id, seconds in (("u" * 128, 90.0), ("zero", 2.0), ("float", 4.5), ("none", 30.0), ("whole", 5.0)):
            assert leases[utterance_id]["remaining_s"] == seconds, utterance_id
        assert leases["u" * 128]["agent_id"] == "a" * 256
        for utterance_id in leases:
            ended = await rig.client.post(AUDIO, json={"agent_id": None, "utterance_id": utterance_id, "state": "end", "expected_s": None}, headers=_AUTH)
            assert ended.status_code == 204
        assert rig.floor.snapshot()["leases"] == []


# --------------------------------------------------------------------------- #
# A route is total over its input
# --------------------------------------------------------------------------- #
ACTIONS = ("next-round", "skip-retention", "end")
NO_BODY = [{"type": "body_not_allowed", "loc": ["body"], "msg": "This route takes no body."}]
BODIES: dict[str, dict[str, Any]] = {  # what a client could send a route that takes none, as the request's keyword arguments
    "an array": {"json": [1]}, "an object": {"json": {"x": 1}}, "text": {"json": "x"},
    "null": {"content": b"null", "headers": {"content-type": "application/json"}},
    "malformed JSON": {"content": b'{"a": ', "headers": {"content-type": "application/json"}},
}
HXI_REQUEST: dict[str, Any] = {}  # what ``lessonAction`` sends, ``crewScopeFetch(url, {method: 'POST'})``: no body and no content type
JSON_TYPE_NO_BODY: dict[str, Any] = {"headers": {"content-type": "application/json"}}  # a client that names the JSON type and sends no body


async def _post_as(rig: Rig, url: str, request: dict[str, Any]) -> httpx.Response:
    """A POST with the Captain's token and the ``json``, ``content`` and ``headers`` of ``request``."""
    extra = {key: value for key, value in request.items() if key != "headers"}
    return await rig.client.post(url, headers={**_AUTH, **request.get("headers", {})}, **extra)


async def test_the_action_routes_refuse_a_body_and_change_nothing(tmp_path: Path) -> None:
    plain = FastAPI()  # premise: a route that declares no body takes each of these bodies without a word

    @plain.post("/end")
    async def takes_none() -> dict[str, bool]:
        return {"ok": True}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=plain), base_url="http://test") as client:
        for label, request in BODIES.items():
            assert (await client.post("/end", **request)).status_code == 200, label

    async def refused(rig: Rig, lesson_id: str, action: str) -> None:
        before = await _state(rig)
        for label, request in BODIES.items():
            answer = await _post_as(rig, f"/api/lessons/{lesson_id}/{action}", request)
            assert (answer.status_code, answer.json()) == (422, {"detail": NO_BODY}), (action, label)
            assert await _state(rig) == before, (action, label)  # the files, the events, the floor and the open lesson are as they were

    async with _routes(tmp_path) as rig:
        await _end(rig, await _measured_attempt(rig))  # an earlier lesson on the phrase that kept a model she heard
        lesson_id = (await _begin(rig, retention=True))["lesson_id"]
        url = f"/api/lessons/{lesson_id}"
        assert (await _get(rig, "/api/lessons/status"))["lesson"]["state"] == "retention_check"  # premise: the check is there to skip
        await refused(rig, lesson_id, "skip-retention")
        skipped = await _post_as(rig, f"{url}/skip-retention", HXI_REQUEST)  # premise: the HXI's own request acts
        assert skipped.status_code == 200 and skipped.json()["state"] == "awaiting_phrase", skipped.text
        assert not skipped.request.content and "content-type" not in skipped.request.headers  # and it is the request it claims to be
        await refused(rig, lesson_id, "next-round")  # her first round is open now, so the route can act on it
        advanced = await _post_as(rig, f"{url}/next-round", JSON_TYPE_NO_BODY)  # a client that names the JSON type and sends no body acts too
        assert advanced.status_code == 200 and advanced.json()["round"] == 2, advanced.text
        assert not advanced.request.content and advanced.request.headers["content-type"] == "application/json"
        for unknown in ("nonsense", "x" * 5000):  # an unknown lesson id with a body is the body's 422: the service is not asked
            for action in ACTIONS:
                await refused(rig, unknown, action)
                for request in (HXI_REQUEST, JSON_TYPE_NO_BODY):  # premise: with no body, in either form, it is the service's 404
                    answer = await _post_as(rig, f"/api/lessons/{unknown}/{action}", request)
                    assert (answer.status_code, answer.json()) == (404, {"detail": "lesson_not_found"}), (unknown[:9], action)
        await refused(rig, lesson_id, "end")
        pulled: list[int] = []

        async def chunks() -> AsyncIterator[bytes]:  # a body of 100 chunks of 64 KiB, which the transport hands over as the app asks
            for number in range(100):
                pulled.append(number)
                yield b"x" * 65_536

        held = await _state(rig)
        large = await rig.client.post(f"{url}/end", headers=_AUTH, content=chunks())
        assert (large.status_code, large.json()) == (422, {"detail": NO_BODY}) and len(pulled) < 100  # refused without reading the body whole
        assert await _state(rig) == held
        ended = await _post_as(rig, f"{url}/end", HXI_REQUEST)
        assert ended.status_code == 200 and ended.json()["status"] == "closed", ended.text
        for action in ACTIONS:  # the gate comes before the body
            answer = await rig.client.post(f"{url}/{action}", json=[1])
            assert (answer.status_code, answer.json()) == (401, {"detail": "missing_or_malformed_authorization"}), action
    (tmp_path / "off").mkdir()
    async with _routes(tmp_path / "off", lessons=False) as rig:  # with lessons unavailable the 503 comes before the body's refusal
        for action in ACTIONS:
            for label, request in BODIES.items():
                answer = await _post_as(rig, f"/api/lessons/{LESSON_OLD}/{action}", request)
                assert (answer.status_code, answer.json()) == (503, {"detail": "lessons_unavailable"}), (action, label)


async def test_malformed_input_is_refused_and_changes_nothing(tmp_path: Path) -> None:
    def raw(data: str | bytes, **headers: str) -> dict[str, Any]:  # a body sent as JSON: the JSON content type, and ``headers`` over the test's token
        return {"content": data.encode() if isinstance(data, str) else data, "headers": {"content-type": "application/json", **headers}}

    async with _routes(tmp_path) as rig:
        opened = (await _begin(rig))["lesson_id"]  # a lesson is open throughout
        start, ok = f"/api/lessons/{AGENT}/start", {"thread_id": rig.thread_id, "phrase_label": LABEL}
        delete_ok, ids = {"recording_ids": [RECORDING_X], "confirmed": True}, [f"rec-20261201T0300{n:02d}Z-{n:08x}" for n in range(51)]
        rows: list[tuple[str, str, str, dict[str, Any], int, str | None]] = []  # (label, method, url, request, status, bare code or None: the 422 list, or a 400's text left unpinned)

        def refused(label: str, method: str, url: str, **request: Any) -> None:  # the schema's 422: a list detail, each item with no input
            rows.append((label, method, url, request, 422, None))

        def answered(label: str, method: str, url: str, status: int, code: str, **request: Any) -> None:  # the route's own refusal
            rows.append((label, method, url, request, status, code))

        def unreadable(label: str, method: str, url: str, **request: Any) -> None:  # FastAPI's own 400 for a body it cannot decode: its status is pinned, its text is not
            rows.append((label, method, url, request, 400, None))

        for label, body in {
            "an extra key": {**ok, "extra": 1}, "thread_id a number": {**ok, "thread_id": 5}, "thread_id a list": {**ok, "thread_id": ["a"]},
            "thread_id null": {**ok, "thread_id": None}, "thread_id empty": {**ok, "thread_id": ""}, "thread_id oversize": {**ok, "thread_id": "t" * 257},
            "phrase_label a number": {**ok, "phrase_label": 5}, "phrase_label an object": {**ok, "phrase_label": {"a": 1}},
            "phrase_label null": {**ok, "phrase_label": None}, "phrase_label empty": {**ok, "phrase_label": ""},
            "phrase_label oversize": {**ok, "phrase_label": "p" * 257}, "retention_check text": {**ok, "retention_check": "true"},
            "retention_check a number": {**ok, "retention_check": 1}, "retention_check null": {**ok, "retention_check": None},
            "no keys": {}, "no phrase_label": {"thread_id": rig.thread_id}, "no thread_id": {"phrase_label": LABEL},
            "a list": [], "text": "x", "a number": 5,
        }.items():
            refused(f"start: {label}", "POST", start, json=body)
        for label, text in {
            "null": "null", "invalid JSON": '{"thread_id": ', "empty": "", "NaN": '{"thread_id": "t", "phrase_label": "p", "retention_check": NaN}'
        }.items():
            refused(f"start: {label}", "POST", start, **raw(text))
        answered("start: an agent id of 5000 characters", "POST", f"/api/lessons/{'a' * 5000}/start", 404, "agent_not_found", json=ok)
        for action in ("next-round", "skip-retention", "end"):
            for lesson_id in ("nonsense", "x" * 5000):
                answered(f"{action}: id {lesson_id[:9]}", "POST", f"/api/lessons/{lesson_id}/{action}", 404, "lesson_not_found")
        for action in ACTIONS:  # a body is refused 422 before the service: on the open lesson's id and on an unknown one
            for lesson_id in (opened, "nonsense"):
                for label, request in BODIES.items():
                    refused(f"{action}: id {lesson_id[:9]}, body {label}", "POST", f"/api/lessons/{lesson_id}/{action}", **request)
        for label, query in {
            "limit 0": {"limit": "0"}, "limit 101": {"limit": "101"}, "limit -1": {"limit": "-1"}, "limit text": {"limit": "abc"},
            "limit a fraction": {"limit": "1.5"}, "limit empty": {"limit": ""}, "limit NaN": {"limit": "NaN"}, "limit true": {"limit": "true"},
            "agent_id oversize": {"agent_id": "a" * 257},
        }.items():
            refused(f"list: {label}", "GET", "/api/lessons", params=query)
        base = {"agent_id": AGENT, "phrase_key": "twinkle-phrase-1"}
        for label, query in {
            "no query": {}, "no phrase_key": {"agent_id": AGENT}, "no agent_id": {"phrase_key": "twinkle-phrase-1"},
            "phrase_key empty": {**base, "phrase_key": ""}, "phrase_key oversize": {**base, "phrase_key": "k" * 257},
            "agent_id oversize": {**base, "agent_id": "a" * 257}, "timeline unknown": {**base, "timeline": "sideways"},
            "timeline in capitals": {**base, "timeline": "ALL"}, "timeline empty": {**base, "timeline": ""},
            "timeline twice": {**base, "timeline": "current,all"},
        }.items():
            refused(f"progress: {label}", "GET", "/api/lessons/progress", params=query)
        refused("recordings: agent_id oversize", "GET", "/api/lessons/recordings", params={"agent_id": "a" * 257})
        refused("recordings: lesson_id oversize", "GET", "/api/lessons/recordings", params={"lesson_id": "l" * 257})
        for recording_id in ("nonsense", "x" * 5000, "REC-20261201T030000Z-0A0A0A0A", f"{RECORDING_X}.wav", RECORDING_X):
            answered(f"audio: {recording_id[:12]}", "GET", f"/api/lessons/recordings/{recording_id}/audio", 404, "recording_not_found")
        for label, body in {
            "an extra key": {**delete_ok, "extra": 1}, "recording_ids a string": {**delete_ok, "recording_ids": RECORDING_X},
            "recording_ids an object": {**delete_ok, "recording_ids": {"a": RECORDING_X}}, "recording_ids null": {**delete_ok, "recording_ids": None},
            "recording_ids empty": {**delete_ok, "recording_ids": []}, "recording_ids 51": {**delete_ok, "recording_ids": ids},
            "an id a number": {**delete_ok, "recording_ids": [1]}, "an id null": {**delete_ok, "recording_ids": [None]},
            "an id a list": {**delete_ok, "recording_ids": [[RECORDING_X]]}, "an id empty": {**delete_ok, "recording_ids": [""]},
            "an id oversize": {**delete_ok, "recording_ids": ["r" * 65]}, "a good id and a bad one": {**delete_ok, "recording_ids": [RECORDING_X, 1]},
            "no recording_ids": {"confirmed": True}, "no confirmed": {"recording_ids": [RECORDING_X]}, "confirmed text": {**delete_ok, "confirmed": "true"},
            "confirmed 1": {**delete_ok, "confirmed": 1}, "confirmed null": {**delete_ok, "confirmed": None}, "confirmed false": {**delete_ok, "confirmed": False},
            "confirmed a list": {**delete_ok, "confirmed": [True]}, "a list": [], "text": "x",
        }.items():
            refused(f"delete: {label}", "POST", DELETE, json=body)
        for label, text in {
            "null": "null", "invalid JSON": '{"recording_ids": ', "empty": "", "NaN": '{"recording_ids": [NaN], "confirmed": true}'
        }.items():
            refused(f"delete: {label}", "POST", DELETE, **raw(text))
        for label, body in {
            "an extra key": {**TTS_START, "extra": 1}, "state unknown": {**TTS_START, "state": "pause"}, "state null": {**TTS_START, "state": None},
            "state a number": {**TTS_START, "state": 1}, "utterance_id empty": {**TTS_START, "utterance_id": ""},
            "utterance_id null": {**TTS_START, "utterance_id": None}, "utterance_id oversize": {**TTS_START, "utterance_id": "u" * 129},
            "utterance_id a number": {**TTS_START, "utterance_id": 5}, "utterance_id a boolean": {**TTS_START, "utterance_id": True},
            "agent_id a number": {**TTS_START, "agent_id": 5}, "agent_id oversize": {**TTS_START, "agent_id": "a" * 257},
            "agent_id a list": {**TTS_START, "agent_id": ["a"]}, "no agent_id": {k: v for k, v in TTS_START.items() if k != "agent_id"},
            "no utterance_id": {k: v for k, v in TTS_START.items() if k != "utterance_id"}, "no state": {k: v for k, v in TTS_START.items() if k != "state"},
            "no expected_s": {k: v for k, v in TTS_START.items() if k != "expected_s"}, "expected_s text": {**TTS_START, "expected_s": "3"},
            "expected_s true": {**TTS_START, "expected_s": True}, "expected_s false": {**TTS_START, "expected_s": False},
            "expected_s negative": {**TTS_START, "expected_s": -1}, "expected_s just below zero": {**TTS_START, "expected_s": -0.001},
            "expected_s over 600": {**TTS_START, "expected_s": 601}, "expected_s a list": {**TTS_START, "expected_s": []},
            "expected_s an object": {**TTS_START, "expected_s": {}}, "an end with expected_s over 600": {**TTS_START, "state": "end", "expected_s": 601},
            "a list": [], "text": "x",
        }.items():
            refused(f"tts: {label}", "POST", AUDIO, json=body)
        for label, number in {"NaN": "NaN", "Infinity": "Infinity", "-Infinity": "-Infinity", "1e999": "1e999"}.items():
            refused(f"tts: expected_s {label}", "POST", AUDIO, **raw('{"agent_id": null, "utterance_id": "u", "state": "start", "expected_s": ' + number + "}"))
        for label, text in {"null": "null", "invalid JSON": '{"agent_id": ', "empty": ""}.items():
            refused(f"tts: {label}", "POST", AUDIO, **raw(text))
        with pytest.raises(UnicodeDecodeError):  # premise: Starlette's ``json.loads`` of these bytes fails to decode them (not a JSONDecodeError, which is the 422)
            json.loads(NOT_UTF8)
        for name, url in (("start", start), ("delete", DELETE), ("tts", AUDIO)):  # a body FastAPI cannot read is refused first, before the gate as well
            unreadable(f"{name}: bytes it cannot decode", "POST", url, **raw(NOT_UTF8))
            unreadable(f"{name}: bytes it cannot decode, a wrong token", "POST", url, **raw(NOT_UTF8, Authorization="Bearer wrong"))
            refused(f"{name}: text that is not JSON, a wrong token", "POST", url, **raw("{", Authorization="Bearer wrong"))
        assert len(rows) >= 100  # premise: the table is not empty
        # Premise: each good base is accepted, so a row is refused for its defect and for nothing else; a good request does change things.
        before = await _state(rig)
        assert (await rig.client.post(start, json=ok, headers=_AUTH)).status_code == 409  # past the schema, refused by the open lesson
        assert (await _delete(rig, [RECORDING_X])).json() == {"results": {RECORDING_X: "not_found"}}
        assert (await rig.client.post(AUDIO, json=TTS_START, headers={"Authorization": "Bearer wrong"})).status_code == 401  # a wrong token is refused for itself
        assert await _state(rig) == before
        for label, method, url, request, status, code in rows:
            kwargs = {key: value for key, value in request.items() if key != "headers"}
            answer = await rig.client.request(method, url, headers={**_AUTH, **request.get("headers", {})}, **kwargs)
            assert answer.status_code == status, (label, answer.status_code, answer.text[:200])
            if status != 400:  # a 400 is FastAPI's own refusal of a body it cannot decode: its status is pinned here, its text is not
                body = answer.json()
                if code is None:
                    assert isinstance(body["detail"], list) and body["detail"], label
                    assert all(set(item) == {"type", "loc", "msg"} for item in body["detail"]), label  # the refused input is not echoed back
                else:
                    assert body == {"detail": code}, label
            assert await _state(rig) == before, label  # no file under the root, no event, no lease and no lesson changed
        assert (await rig.client.post(AUDIO, json=TTS_START, headers=_AUTH)).status_code == 204  # premise: a good request moves the floor
        assert rig.floor.snapshot() != before[2]
        advanced = await rig.client.post(f"/api/lessons/{opened}/next-round", headers=_AUTH)  # and a good next-round writes and emits
        after = await _state(rig)
        assert advanced.status_code == 200 and after[0] != before[0] and after[1] > before[1]
