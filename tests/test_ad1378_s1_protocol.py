"""AD-1378 S1, H1 — the hearing wire: the listen request and the hostile-wire decoder (no hardware, no worker)."""

from __future__ import annotations

import copy
import dataclasses
import json
import re
from typing import Any

import pytest

from probos.audio.hearing.features import FrameTrack
from probos.audio.hearing.protocol import (
    ERROR_CODES,
    LISTEN_MAX_S,
    LISTEN_MIN_S,
    MAX_FRAMES,
    MAX_LINE_BYTES,
    PROTOCOL_VERSION,
    UNTIL_CHOICES,
    CapturedEvent,
    ListenReply,
    ListenRefusal,
    ListeningEvent,
    RecordingWritten,
    ReplyAnalysis,
    ReplyWindow,
    decode_line,
    encode_listen,
)

_ID = "a" * 32
_HEX32 = re.compile(r"[0-9a-f]{32}")


def _line(body: dict[str, Any], *, terminator: bytes = b"\n") -> bytes:
    return json.dumps(body, separators=(",", ":")).encode("ascii") + terminator


def _listening(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "v": 1, "id": _ID, "event": "listening", "input_label": "the Captain's electric violin", "channel": 1,
        "channels_open": 2, "sample_rate": 44100, "exclusive": False, "source": "device", "started_ns": 123456789,
    }
    return {**body, **changes}


def _captured(**changes: Any) -> dict[str, Any]:
    return {**{"v": 1, "id": _ID, "event": "captured", "captured_s": 1.5, "ended_by": "phrase_end"}, **changes}


def _reply(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "v": 1, "id": _ID, "ok": True, "engine": "librosa", "engine_version": "1.0.1",
        "analysis": {
            "method": "pyin+yin", "frame_length": 4096, "hop_length": 512, "sample_rate": 44100,
            "fmin_hz": 175.0, "fmax_hz": 1760.0, "refined_fraction": 0.75,
        },
        "window": {
            "captured_s": 1.5, "ended_by": "phrase_end", "waited_s": 0.2, "noise_floor_dbfs": -80.5,
            "peak_dbfs": -12.3, "clipped": False, "overflows": 0, "gate_dbfs": -45.0,
        },
        "frames": {
            "hop_s": 0.0116, "f0_hz": [None, 440.0, 440.76, 441], "voiced_p": [0.1, 0.9, 0.95, 1],
            "rms_dbfs": [-80.0, -20.0, -19.5, -21],
        },
        "onsets_s": [0.0116, 0.5],
    }
    return {**body, **changes}


def _set(body: dict[str, Any], path: str, value: Any) -> dict[str, Any]:
    """A copy of ``body`` with the value at ``path`` (dotted, a number indexes a list) replaced."""
    copied = copy.deepcopy(body)
    *parents, last = path.split(".")
    target: Any = copied
    for step in parents:
        target = target[int(step)] if isinstance(target, list) else target[step]
    if isinstance(target, list):
        target[int(last)] = value
    else:
        target[last] = value
    return copied


def _drop(body: dict[str, Any], path: str) -> dict[str, Any]:
    copied = copy.deepcopy(body)
    *parents, last = path.split(".")
    target: Any = copied
    for step in parents:
        target = target[step]
    del target[last]
    return copied


def _refused(body: dict[str, Any] | bytes | str, match: str | None = None) -> None:
    raw = _line(body) if isinstance(body, dict) else body
    with pytest.raises(ValueError, match=match):
        decode_line(raw, _ID)


# --------------------------------------------------------------------------- #
# the request
# --------------------------------------------------------------------------- #


def test_encode_listen_bounds_and_nulls() -> None:
    request_id, line = encode_listen(max_s=10, until="phrase_end")
    assert _HEX32.fullmatch(request_id) and type(line) is bytes
    assert line.endswith(b"\n") and line.count(b"\n") == 1 and line.isascii()
    assert json.loads(line) == {
        "v": 1, "id": request_id, "op": "listen", "max_s": 10.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None,
    }
    assert encode_listen(max_s=10, until="phrase_end")[0] != request_id

    _, ranged = encode_listen(max_s=60.0, until="window_end", fmin_hz=175, fmax_hz=1760.5)
    assert json.loads(ranged) | {"id": ""} == {
        "v": 1, "id": "", "op": "listen", "max_s": 60.0, "until": "window_end", "fmin_hz": 175.0, "fmax_hz": 1760.5,
    }
    _, low = encode_listen(max_s=1.0, until="phrase_end", fmax_hz=880.0)
    assert json.loads(low)["fmin_hz"] is None and json.loads(low)["fmax_hz"] == 880.0

    for bad in (0.99, 60.01, 0, -5, float("nan"), float("inf"), True, "10", None, 10**400):
        with pytest.raises(ValueError, match="max_s"):
            encode_listen(max_s=bad, until="phrase_end")  # type: ignore[arg-type]
    for bad in ("forever", "", None, 1, "Phrase_End"):
        with pytest.raises(ValueError, match="until"):
            encode_listen(max_s=5.0, until=bad)  # type: ignore[arg-type]
    for name in ("fmin_hz", "fmax_hz"):
        for bad in (0, -1.0, True, "175", float("nan"), float("inf"), 10**400):
            with pytest.raises(ValueError, match=name):
                encode_listen(max_s=5.0, until="phrase_end", **{name: bad})  # type: ignore[arg-type]


def test_encode_listen_constants_agree_with_the_wire() -> None:
    assert (LISTEN_MIN_S, LISTEN_MAX_S) == (1.0, 60.0) and UNTIL_CHOICES == ("phrase_end", "window_end")
    assert PROTOCOL_VERSION == 1 and MAX_LINE_BYTES == 1024 * 1024 and MAX_FRAMES == 8000
    assert set(ERROR_CODES) == {
        "bad_request", "device_unavailable", "device_busy", "device_lost", "analysis_failed", "unsupported",
    }


# --------------------------------------------------------------------------- #
# the happy path
# --------------------------------------------------------------------------- #


def test_decode_events_then_reply_in_order() -> None:
    listening = decode_line(_line(_listening()), _ID)
    assert listening == ListeningEvent(
        input_label="the Captain's electric violin", channel=1, channels_open=2, sample_rate=44100,
        exclusive=False, source="device", started_ns=123456789,
    )
    captured = decode_line(_line(_captured()), _ID)
    assert captured == CapturedEvent(captured_s=1.5, ended_by="phrase_end") and type(captured.captured_s) is float
    reply = decode_line(_line(_reply()), _ID)
    assert type(reply) is ListenReply
    assert reply.engine == "librosa" and reply.engine_version == "1.0.1"
    assert reply.analysis == ReplyAnalysis("pyin+yin", 4096, 512, 44100, 175.0, 1760.0, 0.75)
    assert reply.window == ReplyWindow(1.5, "phrase_end", 0.2, -80.5, -12.3, False, 0, -45.0)
    assert reply.frames == FrameTrack(
        hop_s=512 / 44100, f0_hz=(None, 440.0, 440.76, 441.0), voiced_p=(0.1, 0.9, 0.95, 1.0),
        rms_dbfs=(-80.0, -20.0, -19.5, -21.0),
    )
    assert reply.onsets_s == (0.0116, 0.5)
    assert all(type(x) is float for x in (*reply.frames.voiced_p, *reply.frames.rms_dbfs, *reply.onsets_s))
    assert type(reply.frames.f0_hz) is tuple and type(reply.onsets_s) is tuple

    # the same lines as text, with a CRLF or no terminator at all
    assert decode_line(_line(_captured()).decode("ascii"), _ID) == captured
    assert decode_line(_line(_captured(), terminator=b"\r\n"), _ID) == captured
    assert decode_line(_line(_captured(), terminator=b""), _ID) == captured


def test_reply_window_carries_the_gate() -> None:
    reply = decode_line(_line(_set(_reply(), "window.gate_dbfs", -52.0)), _ID)
    assert isinstance(reply, ListenReply) and reply.window.gate_dbfs == -52.0
    assert type(reply.window.gate_dbfs) is float
    assert [f.name for f in dataclasses.fields(ReplyWindow)][-1] == "gate_dbfs"
    assert not any(
        f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING
        for f in dataclasses.fields(ReplyWindow)
    )


def test_decode_refuses_a_missing_or_out_of_range_gate() -> None:
    _refused(_drop(_reply(), "window.gate_dbfs"), "missing")
    for bad in (-95, -90.01, -5, -9.99, True, False, "-45", None):
        _refused(_set(_reply(), "window.gate_dbfs", bad), "gate_dbfs")
    for bad in (float("nan"), float("inf"), float("-inf")):
        _refused(_set(_reply(), "window.gate_dbfs", bad))
    for edge in (-90, -90.0, -10, -10.0):
        reply = decode_line(_line(_set(_reply(), "window.gate_dbfs", edge)), _ID)
        assert isinstance(reply, ListenReply) and reply.window.gate_dbfs == float(edge)


def test_decoded_hop_is_exact_and_must_agree_with_the_analysis() -> None:
    reply = decode_line(_line(_reply()), _ID)
    assert isinstance(reply, ListenReply)
    assert reply.frames.hop_s == 512 / 44100 != 0.0116  # the wire's rounded hop would drift 0.05 s over 58 s of frames
    for wire_hop in (0.0116, 0.01161, 0.011609977):
        assert decode_line(_line(_set(_reply(), "frames.hop_s", wire_hop)), _ID).frames.hop_s == 512 / 44100  # type: ignore[union-attr]
    for wire_hop in (0.0117, 0.0115, 0.01, 0.0232, 1.0):
        _refused(_set(_reply(), "frames.hop_s", wire_hop), "hop")
    # 48 kHz: 512 / 48000 = 0.010667 s, which the wire sends as 0.0107
    at_48k = _set(_set(_reply(), "analysis.sample_rate", 48000), "frames.hop_s", 0.0107)
    exact = decode_line(_line(at_48k), _ID)
    assert isinstance(exact, ListenReply) and exact.frames.hop_s == 512 / 48000
    _refused(_set(_reply(), "analysis.sample_rate", 48000), "hop")


# --------------------------------------------------------------------------- #
# the hostile-wire cases
# --------------------------------------------------------------------------- #


def test_decode_refuses_wrong_id_version_or_types() -> None:
    for make in (_listening, _captured, _reply):
        assert decode_line(_line(make()), _ID) is not None
        for value in (2, 0, True, 1.0, "1", None, [1]):
            _refused({**make(), "v": value}, "version")
        _refused(_drop(make(), "v"), "version")
        for value in ("b" * 32, "", None, 5, _ID.upper(), [_ID]):
            _refused({**make(), "id": value}, "id")
        _refused(_drop(make(), "id"), "id")

    wrong = {
        "listening": [
            ("input_label", 5), ("input_label", "x" * 61), ("channel", "1"), ("channel", 1.0), ("channel", 0),
            ("channels_open", 0), ("channels_open", 2.0), ("sample_rate", None), ("sample_rate", 44100.5),
            ("exclusive", 1), ("exclusive", "false"), ("source", "mic"), ("source", None), ("started_ns", -1),
            ("started_ns", 1.5), ("started_ns", 1 << 63),
        ],
        "captured": [("captured_s", "1"), ("captured_s", -0.1), ("ended_by", 5), ("ended_by", "s" * 61)],
        "reply": [
            ("ok", 1), ("ok", "true"), ("engine", 5), ("engine", "e" * 61), ("engine_version", None),
            ("analysis", []), ("analysis", None), ("window", "x"), ("frames", 5), ("onsets_s", 0.5),
            ("onsets_s", {"0": 0.5}), ("onsets_s", [None]), ("onsets_s", ["0.1"]),
            ("analysis.method", 5), ("analysis.frame_length", 4096.0), ("analysis.frame_length", 0),
            ("analysis.hop_length", 0), ("analysis.hop_length", "512"), ("analysis.sample_rate", 0),
            ("analysis.fmin_hz", 0), ("analysis.fmin_hz", -175.0), ("analysis.fmax_hz", None),
            ("analysis.refined_fraction", 1.01), ("analysis.refined_fraction", -0.01),
            ("window.captured_s", -1), ("window.captured_s", "1.5"), ("window.ended_by", None),
            ("window.waited_s", -0.5), ("window.noise_floor_dbfs", None), ("window.peak_dbfs", "-12"),
            ("window.clipped", 0), ("window.clipped", "false"), ("window.clipped", None), ("window.overflows", -1),
            ("window.overflows", 0.0), ("frames.hop_s", 0), ("frames.hop_s", "0.0116"),
            ("frames.f0_hz", "440"), ("frames.f0_hz", {}), ("frames.f0_hz.1", "440"), ("frames.f0_hz.1", 0),
            ("frames.f0_hz.1", -440.0), ("frames.voiced_p", None), ("frames.voiced_p.0", None),
            ("frames.rms_dbfs.0", None), ("frames.rms_dbfs.0", "-80"), ("frames.rms_dbfs", 7),
        ],
    }
    bodies = {"listening": _listening, "captured": _captured, "reply": _reply}
    for kind, cases in wrong.items():
        for path, value in cases:
            _refused(_set(bodies[kind](), path, value))
    for kind, paths in {
        "listening": ("input_label", "channel", "channels_open", "sample_rate", "exclusive", "source", "started_ns"),
        "captured": ("captured_s", "ended_by"),
        "reply": (
            "engine", "engine_version", "analysis", "window", "frames", "onsets_s", "analysis.method",
            "analysis.frame_length", "analysis.hop_length", "analysis.sample_rate", "analysis.fmin_hz",
            "analysis.fmax_hz", "analysis.refined_fraction", "window.captured_s", "window.ended_by",
            "window.waited_s", "window.noise_floor_dbfs", "window.peak_dbfs", "window.clipped", "window.overflows",
            "window.gate_dbfs",
            "frames.hop_s", "frames.f0_hz", "frames.voiced_p", "frames.rms_dbfs",
        ),
    }.items():
        for path in paths:
            _refused(_drop(bodies[kind](), path), "missing")
    _refused(_set(_reply(), "frames.f0_hz.1", 0), "f0_hz")  # the decoder's own check, before FrameTrack's
    _refused(_set(_reply(), "frames.f0_hz.1", -440.0), "f0_hz")
    # and what sits exactly on a limit is accepted
    assert decode_line(_line(_listening(input_label="x" * 60)), _ID).input_label == "x" * 60  # type: ignore[union-attr]
    assert decode_line(_line(_captured(ended_by="x" * 60)), _ID).ended_by == "x" * 60  # type: ignore[union-attr]
    assert decode_line(_line(_reply(engine="e" * 60, engine_version="v" * 60)), _ID).engine == "e" * 60  # type: ignore[union-attr]


def test_bool_is_not_a_number() -> None:
    numeric = {
        "listening": ("channel", "channels_open", "sample_rate", "started_ns"),
        "captured": ("captured_s",),
        "reply": (
            "analysis.frame_length", "analysis.hop_length", "analysis.sample_rate", "analysis.fmin_hz",
            "analysis.fmax_hz", "analysis.refined_fraction", "window.captured_s", "window.waited_s",
            "window.noise_floor_dbfs", "window.peak_dbfs", "window.overflows", "window.gate_dbfs", "frames.hop_s",
            "frames.f0_hz.1",
            "frames.voiced_p.0", "frames.rms_dbfs.0", "onsets_s.0",
        ),
    }
    bodies = {"listening": _listening, "captured": _captured, "reply": _reply}
    for kind, paths in numeric.items():
        for path in paths:
            for flag in (True, False):
                _refused(_set(bodies[kind](), path, flag), "must be")
    # a bool is a bool, and a whole number is not
    for path in ("exclusive",):
        _refused(_set(_listening(), path, 1))
    _refused(_set(_reply(), "window.clipped", 1))


def test_null_only_where_the_wire_allows_it() -> None:
    for kind, make in (("listening", _listening), ("captured", _captured), ("reply", _reply)):
        body = make()
        for key, value in body.items():
            if key not in ("v", "id", "event", "ok"):
                _refused({**body, key: None})
    reply = _reply()
    for section in ("analysis", "window", "frames"):
        for key in reply[section]:
            _refused(_set(reply, f"{section}.{key}", None))
    decoded = decode_line(_line(_set(reply, "frames.f0_hz", [None, None, 200, None])), _ID)
    assert isinstance(decoded, ListenReply) and decoded.frames.f0_hz == (None, None, 200.0, None)


def test_frame_arrays_equal_length_and_capped() -> None:
    reply = _reply()
    for name in ("f0_hz", "voiced_p", "rms_dbfs"):
        for shorter in (_set(reply, f"frames.{name}", reply["frames"][name][:-1]), _set(reply, f"frames.{name}", [])):
            _refused(shorter, "the frame arrays")
        _refused(_set(reply, f"frames.{name}", reply["frames"][name] + [reply["frames"][name][-1]]), "the frame arrays")

    def sized(count: int) -> dict[str, Any]:
        frames = {"hop_s": 0.0116, "f0_hz": [440.0] * count, "voiced_p": [0.9] * count, "rms_dbfs": [-20.0] * count}
        return _reply(frames=frames, onsets_s=[])

    full = decode_line(_line(sized(MAX_FRAMES)), _ID)
    assert isinstance(full, ListenReply) and len(full.frames.f0_hz) == MAX_FRAMES
    _refused(sized(MAX_FRAMES + 1), "more than 8000")
    empty = decode_line(_line(sized(0)), _ID)
    assert isinstance(empty, ListenReply) and empty.frames.f0_hz == () and empty.onsets_s == ()
    for name in ("voiced_p", "rms_dbfs", "f0_hz"):  # one array over the cap is refused for the cap, not the length
        over = sized(MAX_FRAMES)
        over["frames"][name] = over["frames"][name] + [over["frames"][name][0]]
        _refused(over, "more than 8000")
    onsets = [index / 10000 for index in range(MAX_FRAMES + 1)]
    _refused(_reply(onsets_s=onsets), "more than 8000")
    assert len(decode_line(_line(_reply(onsets_s=onsets[:MAX_FRAMES])), _ID).onsets_s) == MAX_FRAMES  # type: ignore[union-attr]


def test_onsets_are_sorted_and_inside_the_window() -> None:
    def onsets(*values: float) -> tuple[float, ...]:
        decoded = decode_line(_line(_reply(onsets_s=list(values))), _ID)
        assert isinstance(decoded, ListenReply)
        return decoded.onsets_s

    assert onsets() == () and onsets(0.0) == (0.0,) and onsets(0.1, 0.5, 1.5) == (0.1, 0.5, 1.5)  # captured_s is 1.5
    assert onsets(0.5, 0.5) == (0.5, 0.5)
    for bad in ([0.5, 0.2], [0.1, 0.5, 0.4], [-0.001], [1.5001], [0.2, 9.0], [2.0, 0.1]):
        _refused(_reply(onsets_s=bad), "sorted and inside the window")


def test_unknown_reply_fields_never_reach_the_result() -> None:
    clean = _reply()
    noisy = copy.deepcopy(clean)
    noisy["future_field"] = {"nested": [1, 2, {"deeper": None}]}
    noisy["analysis"]["gpu"] = "yes"
    noisy["window"]["temperature"] = 31.5
    noisy["frames"]["confidence"] = [0.5, 0.5, 0.5, 0.5]
    noisy["error"] = "not_an_error_on_an_ok_reply"
    expected = decode_line(_line(clean), _ID)
    assert decode_line(_line(noisy), _ID) == expected
    assert isinstance(expected, ListenReply)
    holders = (expected, expected.analysis, expected.window, expected.frames)
    assert [sorted(vars(holder)) for holder in holders] == [
        ["analysis", "engine", "engine_version", "frames", "onsets_s", "recording", "window"],  # AD-1378 S2 L3b: the ListenReply field set gains recording (a file report), as test_reply_carries_no_samples
        ["fmax_hz", "fmin_hz", "frame_length", "hop_length", "method", "refined_fraction", "sample_rate"],
        ["captured_s", "clipped", "ended_by", "gate_dbfs", "noise_floor_dbfs", "overflows", "peak_dbfs", "waited_s"],
        ["f0_hz", "hop_s", "rms_dbfs", "voiced_p"],
    ]
    # events and refusals too
    for body in (_listening(), _captured()):
        assert decode_line(_line({**body, "extra": [1, 2, 3], "samples": [0.0]}), _ID) == decode_line(_line(body), _ID)
    refusal = _reply(ok=False, error="device_busy", detail="the input is open elsewhere")
    assert decode_line(_line({**refusal, "extra": 1, "frames": {}}), _ID) == ListenRefusal(
        "device_busy", "the input is open elsewhere"
    )
    # an unknown field is ignored whatever it holds, including a number JSON can write but no float can hold
    huge = _line(clean).replace(b'"engine":"librosa"', b'"heard_pitch":1e999,"engine":"librosa"')
    assert decode_line(huge, _ID) == expected


def test_reply_carries_no_samples() -> None:
    assert {f.name for f in dataclasses.fields(ListenReply)} == {
        "engine", "engine_version", "analysis", "window", "frames", "onsets_s",
        "recording",  # AD-1378 S2 L3b: a file report (path and four integers), never samples
    }
    assert {f.name for f in dataclasses.fields(RecordingWritten)} == {"path", "frames", "sample_rate", "channels", "bytes"}
    assert {f.name for f in dataclasses.fields(FrameTrack)} == {"hop_s", "f0_hz", "voiced_p", "rms_dbfs"}
    assert {f.name for f in dataclasses.fields(ListeningEvent)} == {
        "input_label", "channel", "channels_open", "sample_rate", "exclusive", "source", "started_ns",
    }
    assert {f.name for f in dataclasses.fields(CapturedEvent)} == {"captured_s", "ended_by"}

    audio = [0.123456789 + index for index in range(2000)]
    stuffed = _reply(samples=audio, audio=audio, pcm=audio, y=audio, waveform=audio)
    stuffed["frames"] = {**stuffed["frames"], "samples": audio, "y": audio}
    stuffed["window"] = {**stuffed["window"], "samples": audio}
    reply = decode_line(_line(stuffed), _ID)
    assert reply == decode_line(_line(_reply()), _ID)
    assert isinstance(reply, ListenReply)
    longest = max(len(reply.frames.f0_hz), len(reply.frames.voiced_p), len(reply.frames.rms_dbfs), len(reply.onsets_s))
    assert longest == 4 and "0.123456789" not in repr(reply)


def test_refusal_needs_code_and_detail() -> None:
    def refusal(**changes: Any) -> dict[str, Any]:
        return {"v": 1, "id": _ID, "ok": False, "error": "device_busy", "detail": "the input is open elsewhere", **changes}

    assert decode_line(_line(refusal()), _ID) == ListenRefusal("device_busy", "the input is open elsewhere")
    for code in ERROR_CODES:
        decoded = decode_line(_line(refusal(error=code, detail="")), _ID)
        assert decoded == ListenRefusal(code, "")
    assert decode_line(_line(refusal(detail="d" * 300)), _ID) == ListenRefusal("device_busy", "d" * 300)
    for bad in (
        refusal(detail="d" * 301), refusal(error="melted"), refusal(error=None), refusal(error=5), refusal(detail=5),
        refusal(detail=None), refusal(error="BAD_REQUEST"), refusal(error=""), _drop(refusal(), "error"),
        _drop(refusal(), "detail"),
    ):
        _refused(bad)
    # a refusal needs nothing else: no frames, window or analysis
    assert type(decode_line(_line(refusal()), _ID)) is ListenRefusal


def test_line_over_one_mib_refused() -> None:
    base = _captured(pad="")
    room = MAX_LINE_BYTES - len(_line(base, terminator=b""))

    def padded(extra: int) -> dict[str, Any]:
        return {**base, "pad": "x" * (room + extra)}

    for terminator in (b"\n", b"\r\n", b""):
        exact = _line(padded(0), terminator=terminator)
        assert len(exact) - len(terminator) == MAX_LINE_BYTES
        assert decode_line(exact, _ID) == CapturedEvent(captured_s=1.5, ended_by="phrase_end")
        assert decode_line(exact.decode("ascii"), _ID) == CapturedEvent(captured_s=1.5, ended_by="phrase_end")
        over = _line(padded(1), terminator=terminator)
        for raw in (over, over.decode("ascii")):
            with pytest.raises(ValueError, match="1 MiB"):
                decode_line(raw, _ID)
    with pytest.raises(ValueError, match="1 MiB"):
        decode_line(b"{" + b" " * (MAX_LINE_BYTES * 2) + b"}", _ID)  # refused before any parsing


def test_decode_refuses_lines_that_are_not_one_ascii_json_object() -> None:
    good = _line(_captured())

    class _Line(bytes):
        pass

    nested = b'{"v":1,"id":"' + _ID.encode() + b'","event":"captured","x":' + b"[" * 100_000 + b"]" * 100_000 + b"}"
    for bad in (
        b"", b"\n", b"not json", b"[]", b'"event"', b"null", b"5", b'{"v": 1,', good + good,
        good.rstrip(b"\n") + b"\n\n", good.replace(b"{", b"{\n", 1), good.replace(b'"event"', b'"event" \r', 1), nested,
        good.replace(b"captured", b"caf\xc3\xa9", 1), b'{"v":1,"id":"' + _ID.encode() + b'","event":"caf\xc3\xa9"}',
        b"\xff\xfe" + good, _Line(good), bytearray(good), memoryview(good), 5, None, [good], {"v": 1},
        b"{" + b"9" * 5000 + b"}",
    ):
        _refused(bad)  # type: ignore[arg-type]
    _refused("caf\u00e9")
    _refused(good.decode("ascii").replace("captured", "caf\u00e9"))
    _refused(good.decode("ascii").replace('"ended_by"', '"note":"caf\u00e9","ended_by"', 1))  # a field the decoder ignores
    # an escaped non-ASCII character is plain ASCII on the wire, and fine in a field the decoder ignores
    escaped = good.replace(b'"ended_by"', b'"note":"caf\\u00e9","ended_by"', 1)
    assert decode_line(escaped, _ID) == CapturedEvent(captured_s=1.5, ended_by="phrase_end")


def test_decode_refuses_non_finite_numbers_and_repeated_fields() -> None:
    head = b'{"v":1,"id":"' + _ID.encode() + b'","event":"captured","ended_by":"stop",'
    for tail in (b'"captured_s":NaN}', b'"captured_s":Infinity}', b'"captured_s":-Infinity}', b'"captured_s":1e999}',
                 b'"captured_s":1,"unknown":NaN}', b'"captured_s":1,"unknown":Infinity}'):
        _refused(head + tail)
    assert decode_line(head + b'"captured_s":1e308}', _ID) == CapturedEvent(1e308, "stop")
    for repeated in (
        b'{"v":1,"v":1,"id":"' + _ID.encode() + b'","event":"captured","captured_s":1,"ended_by":"stop"}',
        head + b'"captured_s":1,"captured_s":2}',
        head + b'"captured_s":1,"future":1,"future":2}',
    ):
        _refused(repeated, "repeats")
    nested = _line(_reply()).replace(b'"captured_s":1.5,', b'"captured_s":1.5,"captured_s":1.5,', 1)
    _refused(nested, "repeats")
    deep = _line(_reply()).replace(b'"hop_length":512', b'"hop_length":512,"extra":{"a":1,"a":2}', 1)
    _refused(deep, "repeats")
    inside_array = _line(_reply()).replace(b'"f0_hz":[null,', b'"f0_hz":[null,{"a":1,"a":2},', 1)
    _refused(inside_array, "repeats")
    assert len(_line(_reply()).split(b'"v"')) == 2  # the replacements above each changed the line


def test_decode_refuses_unknown_or_ambiguous_lines() -> None:
    _refused(_listening(event="stopped"), "unknown event")
    _refused(_listening(event=None), "unknown event")
    _refused(_listening(event=["listening"]), "unknown event")
    _refused(_listening(ok=True), "both")
    _refused(_reply(event="captured"), "both")
    _refused({"v": 1, "id": _ID}, "neither")
    _refused({"v": 1, "id": _ID, "op": "listen"}, "neither")


def test_protocol_types_are_frozen() -> None:
    samples = (
        decode_line(_line(_listening()), _ID), decode_line(_line(_captured()), _ID), decode_line(_line(_reply()), _ID),
        decode_line(_line({"v": 1, "id": _ID, "ok": False, "error": "device_lost", "detail": ""}), _ID),
    )
    for sample in (*samples, samples[2].analysis, samples[2].window):  # type: ignore[union-attr]
        field = dataclasses.fields(sample)[0].name
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(sample, field, None)
