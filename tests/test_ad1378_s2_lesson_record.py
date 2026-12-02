"""AD-1378 S2 L1: the lesson record (pure). Contract section 5 of prompts/ad-1378-s2-the-lesson-loop.md."""

from __future__ import annotations

import ast
import copy
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.skills.violin import lesson_record as lesson_record_module
from probos.skills.violin.lesson_record import (
    CAPTAIN_LABEL,
    FORMAT,
    REASON_MAX,
    RecordProblem,
    agent_label,
    parse_lesson,
    recording_ref,
    render_lesson,
)

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ad1378_s2_comparisons.json").read_text(encoding="utf-8"))
CASES = FIXTURE["cases"]
UTC_MINUS_7 = timezone(timedelta(hours=-7))
TIMELINE = "1a2b3c4d-0000-4000-8000-00000000000a"
REF_KEYS = ["recording_id", "kind", "seconds", "sha256", "status", "reason", "removed_by_captain_at", "removed_note"]
HEADING = "# Ezri, playing a synthesizer voice: lesson 2026-11-29, Twinkle, phrase 1"
TABLE_HEAD = "| Round | Attempt note errors | Retry note errors | Median onset error (ms) | Verdict |"


def _sidecar(**changes: Any) -> dict[str, Any]:
    meta = {
        "recording_id": "rec-20261129T200100Z-0a1b2c3d",
        "kind": "captain_instrument",
        "seconds": 4.25,
        "sha256": "ab" * 32,
        "bytes": 12345,
        "removed_by_captain_at": None,
        "pending_unlink": False,
        "path": r"D:\ProbOS\data\lesson-recordings\lesson-x\rec-20261129T200100Z-0a1b2c3d.wav",
    }
    meta.update(changes)
    return meta


def _measured(case: str, beat: str) -> dict[str, Any]:
    return {
        "against": {"lesson_id": "lesson-20261129T200000Z-abcd1234", "round": 1, "beat": beat, "listen_id": "listen-1"},
        "method": "probos.audio.hearing.compare v1",
        "comparison": CASES[case]["comparison"],
        "stats": CASES[case]["stats"],
        "note": "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation.",
    }


def _state(**changes: Any) -> dict[str, Any]:
    state: dict[str, Any] = {
        "lesson_id": "lesson-20261129T200000Z-abcd1234",
        "agent_id": "agent-ezri",
        "agent_type": "counselor",
        "callsign": "Ezri",
        "thread_id": "thread-1",
        "phrase_key": "twinkle-1",
        "phrase_label": "Twinkle, phrase 1",
        "started_at": "2026-11-30T03:00:00Z",
        "ended_at": None,
        "status": "open",
        "ended_by": None,
        "state": "awaiting_phrase",
        "timeline_id": TIMELINE,
        "pauses": [{"seen_at": "2026-11-30T03:05:00Z", "beat": "model", "seen_by": "begin_beat"}],
        "tts_signal": "seen",
        "start_check": {"stasis_before": False},
        "retention": {
            "status": "measured",
            "given": "Twinkle, phrase 1",
            "measured": _measured("all_right", "model"),
            "recording": recording_ref(_sidecar(kind="agent_synth")),
        },
        "rounds": [
            {
                "round": 1,
                "completed": True,
                "closed_by": "retry",
                "attempt": {
                    "take_id": "take-1",
                    "notes": CASES["one_wrong_note"]["attempt"],
                    "measured": _measured("one_wrong_note", "phrase"),
                    "recording": recording_ref(_sidecar(kind="agent_synth")),
                },
                "retry": {"take_id": "take-2", "measured": _measured("all_right", "model")},
                "verdict": {"take_id": "take-2", "status": "bound"},
                "events": [],
            },
            {
                "round": 2,
                "completed": False,
                "closed_by": None,
                "attempt": {"take_id": "take-3", "measured": _measured("off_time", "phrase")},
                "verdict": {"take_id": None, "status": "pending"},
                "events": [{"at": "2026-11-30T03:30:00Z", "beat": "model", "status": "timeout", "recording": None}],
            },
        ],
        "summary": {"rounds_completed": 1},
    }
    state.update(changes)
    return state


def _render(state: dict[str, Any] | None = None) -> str:
    return render_lesson(state or _state(), tz=UTC_MINUS_7)


def _reason_of(text: Any) -> str:
    problem = parse_lesson(text)
    assert isinstance(problem, RecordProblem), problem
    assert problem.detail and problem.detail.endswith(".")
    return problem.reason


def test_render_parse_roundtrip() -> None:
    state = _state(phrase_label="Twinkle, première — phrase 1")
    text = _render(state)
    parsed = parse_lesson(text)

    assert not isinstance(parsed, RecordProblem)
    header = {
        "format": "probos.music.lesson",
        "v": 1,
        "label": "creative/music",
        "skill": "violin_by_ear",
        "framing": "Ezri, playing a synthesizer voice",
    }
    assert FORMAT == "probos.music.lesson"
    assert parsed == {**header, **state}
    assert list(parsed)[:5] == list(header)
    assert '"phrase_label": "Twinkle, première — phrase 1"' in text  # the JSON is readable, not escaped

    full = parse_lesson(_render(parsed))
    assert full == parsed  # a state that already carries the header fields round-trips as it is


def test_render_writes_the_header_fields_itself() -> None:
    parsed = parse_lesson(_render(_state(format="probos.music.take", v=7, framing="Ezri", label="x", skill="y")))
    assert (parsed["format"], parsed["v"], parsed["label"], parsed["skill"]) == (
        FORMAT, 1, "creative/music", "violin_by_ear",
    )
    assert parsed["framing"] == "Ezri, playing a synthesizer voice"


def test_heading_says_synthesizer_voice() -> None:
    text = _render()
    assert text.splitlines()[0] == HEADING
    assert parse_lesson(text)["framing"] == "Ezri, playing a synthesizer voice"
    assert agent_label("Ezri") == "Ezri, playing a synthesizer voice"
    assert CAPTAIN_LABEL == "The Captain's violin"

    other = _render(_state(callsign="Nova", phrase_label="Mary, phrase 2"))
    assert other.splitlines()[0] == "# Nova, playing a synthesizer voice: lesson 2026-11-29, Mary, phrase 2"
    assert parse_lesson(other)["framing"] == "Nova, playing a synthesizer voice"


def test_heading_date_is_the_local_date() -> None:
    state = _state(started_at="2026-11-30T03:00:00Z")
    assert render_lesson(state, tz=UTC_MINUS_7).splitlines()[0] == HEADING
    in_utc = render_lesson(state, tz=timezone.utc).splitlines()[0]
    assert in_utc == "# Ezri, playing a synthesizer voice: lesson 2026-11-30, Twinkle, phrase 1"


def test_framing_says_record_not_memory_with_timeline() -> None:
    lines = _render(_state(timeline_id=TIMELINE)).splitlines()
    assert lines[1] == ""
    assert lines[2] == "A lesson record of the crew of timeline 1a2b3c4d: a record, not a memory."

    expected = "A lesson record of the crew of timeline not attributed: a record, not a memory."
    assert _render(_state(timeline_id=None)).splitlines()[2] == expected
    assert _render(_state(timeline_id="")).splitlines()[2] == expected
    without = _state()
    del without["timeline_id"]
    assert _render(without).splitlines()[2] == expected


def test_record_never_holds_a_path() -> None:
    meta = _sidecar(audio_path="/var/lib/probos/lesson-recordings/lesson-x/rec-1.wav")
    ref = recording_ref(meta)
    assert list(ref) == REF_KEYS
    assert (ref["kind"], ref["seconds"], ref["sha256"]) == ("captain_instrument", 4.25, "ab" * 32)
    assert ref["status"] == "kept" and ref["recording_id"] == meta["recording_id"]
    assert recording_ref(SimpleNamespace(**meta)) == ref
    for value in ref.values():
        assert "ProbOS" not in str(value) and "/var/lib" not in str(value) and ".wav" not in str(value)

    state = _state()
    state["rounds"][0]["attempt"]["recording"] = ref
    text = _render(state)
    for needle in ("D:\\", "/var/lib", ".wav", "lesson-recordings", "ProbOS"):
        assert needle not in text, needle

    # a worker's write error names the file it failed on; the reason keeps the sentence and loses the path
    errors = {
        "[Errno 13] Permission denied: 'C:\\Users\\Sean G\\AppData\\Local\\ProbOS\\rec-1.wav.part'": (
            "write_failed: [Errno 13] Permission denied: '<path>'"
        ),
        "could not write C:\\data\\lesson-recordings\\rec-1.wav (disk full)": (
            "write_failed: could not write <path> (disk full)"
        ),
        "could not write \\\\vault\\share\\rec-1.wav now": "write_failed: could not write <path> now",
        "could not write /var/lib/probos/rec-1.wav now": "write_failed: could not write <path> now",
        # the fourth rule: a path the first three leave in part, or that they do not know
        "could not write C:\\Users\\Sean G\\AppData\\Local\\ProbOS\\rec-1.wav (disk full)": (
            "write_failed: could not write <path> <path> (disk full)"
        ),
        "could not write recordings/rec-1.wav now": "write_failed: could not write <path> now",
        "could not write ./rec-1.wav now": "write_failed: could not write <path> now",
        "could not write /home/some user/rec-1.wav now": "write_failed: could not write <path> <path> now",
        "could not write \\\\server\\share\\a b\\rec-1.wav now": "write_failed: could not write <path> <path> now",
        "could not write the file (disk full)": "write_failed: could not write the file (disk full)",
        "could not write <path> now": "write_failed: could not write <path> now",
    }
    for detail, reason in errors.items():
        failed = recording_ref(None, error={"error": "write_failed", "detail": detail})
        assert failed["reason"] == reason, detail
        assert failed["status"] == "not_kept"
    spaced = recording_ref(
        None, error={"error": "write_failed", "detail": "C:\\Users\\Sean G\\AppData\\Local\\ProbOS\\rec-1.wav"}
    )["reason"]
    for needle in ("\\", "/", "Sean", "AppData", "ProbOS", ".wav"):
        assert needle not in spaced, needle
    # the scrub comes before the cap: a long path shrinks to <path> first, so the text after it is kept
    long_path = "C:\\" + "d" * 100 + " " + "x" * 200 + " END"
    capped = recording_ref(None, error={"error": "write_failed", "detail": long_path})["reason"]
    assert capped == "write_failed: <path> " + "x" * 200 + " END"


def test_not_kept_ref_carries_the_error_and_nothing_else() -> None:
    empty = recording_ref(None)
    assert list(empty) == REF_KEYS
    assert empty == {
        "recording_id": None, "kind": None, "seconds": None, "sha256": None, "status": "not_kept",
        "reason": None, "removed_by_captain_at": None, "removed_note": None,
    }
    assert recording_ref(None, error="the host stopped")["reason"] == "the host stopped"
    assert recording_ref(None, error={"error": "write_failed"})["reason"] == "write_failed"
    assert recording_ref(None, error={})["reason"] is None
    assert recording_ref(None, error="line one\n  line   two")["reason"] == "line one line two"
    assert REASON_MAX == 300
    assert len(recording_ref(None, error={"error": "write_failed", "detail": "x" * 1000})["reason"]) == 300
    # a kept recording has no write error
    assert recording_ref(_sidecar(), error="boom")["reason"] is None


def test_record_rewrite_is_idempotent() -> None:
    state = _state()
    before = copy.deepcopy(state)
    first, second = _render(state), _render(state)
    assert first == second
    assert state == before
    assert first.endswith("```\n")

    parsed = parse_lesson(first)
    assert _render(parsed) == first

    state["rounds"].append({"round": 3, "completed": False, "attempt": None, "verdict": {"status": "none"}})
    longer = _render(state)
    assert longer != first
    assert longer.splitlines()[:3] == first.splitlines()[:3]
    assert _render(parse_lesson(longer)) == longer


def test_removed_ref_keeps_figures_and_note() -> None:
    kept = recording_ref(_sidecar())
    removed = recording_ref(_sidecar(removed_by_captain_at="2026-11-30T03:00:00Z"), tz=UTC_MINUS_7)

    assert removed["status"] == "removed"
    assert removed["removed_by_captain_at"] == "2026-11-30T03:00:00Z"
    assert removed["removed_note"] == "removed by the Captain on 2026-11-29"
    assert {key: removed[key] for key in ("recording_id", "kind", "seconds", "sha256")} == {
        key: kept[key] for key in ("recording_id", "kind", "seconds", "sha256")
    }
    assert removed["seconds"] == 4.25 and removed["sha256"] == "ab" * 32
    assert (kept["kind"], removed["kind"]) == ("captain_instrument", "captain_instrument")
    assert (kept["status"], kept["removed_by_captain_at"], kept["removed_note"]) == ("kept", None, None)

    pending = recording_ref(_sidecar(removed_by_captain_at="2026-11-30T03:00:00Z", pending_unlink=True), tz=UTC_MINUS_7)
    assert pending["status"] == "pending_unlink"
    assert pending["removed_note"] == "removed by the Captain on 2026-11-29"

    moment = datetime(2026, 11, 30, 3, 0, tzinfo=timezone.utc)
    for stamp in (moment, moment.timestamp(), moment.astimezone(UTC_MINUS_7)):
        ref = recording_ref(SimpleNamespace(**_sidecar(removed_by_captain_at=stamp)), tz=UTC_MINUS_7)
        assert ref["removed_by_captain_at"] == "2026-11-30T03:00:00Z", stamp
        assert ref["removed_note"] == "removed by the Captain on 2026-11-29", stamp
    # a moment with no zone is read as UTC; a string is kept as the store wrote it
    naive = recording_ref(_sidecar(removed_by_captain_at=datetime(2026, 11, 30, 3, 0)), tz=UTC_MINUS_7)
    assert naive["removed_by_captain_at"] == "2026-11-30T03:00:00Z"
    assert naive["removed_note"] == "removed by the Captain on 2026-11-29"
    zoneless = recording_ref(_sidecar(removed_by_captain_at="2026-11-30T03:00:00"), tz=UTC_MINUS_7)
    assert zoneless["removed_by_captain_at"] == "2026-11-30T03:00:00"
    assert zoneless["removed_note"] == "removed by the Captain on 2026-11-29"
    assert recording_ref(_sidecar(removed_by_captain_at=""))["status"] == "kept"

    # the lesson record keeps every figure beside the removed ref
    state = _state()
    state["rounds"][0]["attempt"]["recording"] = removed
    parsed = parse_lesson(_render(state))
    attempt = parsed["rounds"][0]["attempt"]
    assert attempt["recording"] == removed
    assert attempt["measured"]["stats"] == CASES["one_wrong_note"]["stats"]
    assert attempt["measured"]["comparison"] == CASES["one_wrong_note"]["comparison"]


def test_table_of_rounds() -> None:
    table = [line for line in _render().splitlines() if line.startswith("|")]
    assert table == [
        TABLE_HEAD,
        "|---|---|---|---|---|",
        "| 1 | 1 | 0 | 10 | bound |",
        "| 2 | 0 | - | 120 | pending |",
    ]
    assert [line for line in _render(_state(rounds=[])).splitlines() if line.startswith("|")] == table[:2]

    odd = _state(rounds=[{"round": 1, "verdict": {"status": "a|b\nc"}}])
    assert [line for line in _render(odd).splitlines() if line.startswith("|")][2] == "| 1 | - | - | - | a/b c |"


def test_parse_problems_are_named() -> None:
    good = _render()
    block = good[good.index("```json"):]
    assert _reason_of("") == "no_json_block"
    assert _reason_of("# a heading only\n\nnothing else\n") == "no_json_block"
    assert _reason_of(good + "\n" + block) == "several_json_blocks"
    assert _reason_of(good.replace('"v": 1', '"v": 2')) == "unsupported_version"
    assert _reason_of(good.replace('"v": 1', '"v": "1"')) == "unsupported_version"
    assert _reason_of(good.replace('"v": 1', '"v": true')) == "unsupported_version"
    assert _reason_of(good.replace(FORMAT, "probos.music.take")) == "wrong_format"
    assert _reason_of(good.replace('"v": 1,', '"v": 1,,')) == "invalid_json"
    assert _reason_of("```json\n[1, 2]\n```\n") == "not_an_object"
    assert _reason_of(None) == "not_text"
    assert _reason_of(good.encode()) == "not_text"
    for key in ("lesson_id", "agent_id", "phrase_key", "started_at", "status", "rounds"):
        assert _reason_of(good.replace(f'"{key}"', f'"{key}_x"', 1)) == "missing_field", key
    assert _reason_of(good.replace('"status": "open"', '"status": "paused"')) == "missing_field"
    no_id = good.replace('"lesson_id": "lesson-20261129T200000Z-abcd1234"', '"lesson_id": ""')
    assert _reason_of(no_id) == "missing_field"
    assert _reason_of(_render(_state(rounds="nope"))) == "missing_field"


def test_parse_reads_the_block_among_other_text_and_line_endings() -> None:
    state = _state()
    good = _render(state)
    expected = parse_lesson(good)
    assert parse_lesson("A note before it.\n\n" + good + "\nAnd one after.\n") == expected
    assert parse_lesson(good.replace("\n", "\r\n")) == expected
    assert parse_lesson(good.rstrip("\n")) == expected


def test_labels_cannot_break_the_record_apart() -> None:
    label = "Twinkle\n```json\n{}\n```\n| x | y |"
    state = _state(phrase_label=label, callsign="Ezri\nNova", timeline_id="1a2b\n3c4d-rest")
    text = _render(state)

    assert text.splitlines()[0].startswith("# Ezri Nova, playing a synthesizer voice: lesson 2026-11-29, Twinkle")
    assert text.splitlines()[2] == "A lesson record of the crew of timeline 1a2b 3c4: a record, not a memory."
    parsed = parse_lesson(text)
    assert not isinstance(parsed, RecordProblem)
    assert parsed["phrase_label"] == label


def test_render_needs_a_complete_state_and_plain_json() -> None:
    for key in ("callsign", "phrase_label", "started_at"):
        for bad in (None, ""):
            with pytest.raises(ValueError):
                render_lesson(_state(**{key: bad}), tz=UTC_MINUS_7)
        missing = _state()
        del missing[key]
        with pytest.raises(ValueError):
            render_lesson(missing, tz=UTC_MINUS_7)
    with pytest.raises(ValueError):
        render_lesson(_state(summary={"first_attempt": float("nan")}), tz=UTC_MINUS_7)
    with pytest.raises(TypeError):
        render_lesson(_state(pauses={"a set"}), tz=UTC_MINUS_7)


def test_module_imports_stdlib_only() -> None:
    tree = ast.parse(Path(lesson_record_module.__file__).read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            names.add((node.module or "").split(".")[0])
        elif isinstance(node, ast.Call):
            assert getattr(node.func, "id", getattr(node.func, "attr", "")) not in {"__import__", "import_module"}
    assert names <= set(sys.stdlib_module_names)
