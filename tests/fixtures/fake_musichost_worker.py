"""AD-1378 S0 (#1935): the real music-host worker loop with a stand-in engine, for tests.

Run exactly as the client runs the real worker: ``python -I <this file> --host-config <host.json>``, plus the options
below. Only the engine is fake: ``scripts/musichost_worker.py``'s own ``main`` validates ``host.json``, moves library
prints off stdout, reads each request line, enforces the protocol, serves ``stop``/``health``/``shutdown`` while a phrase
plays, and writes the replies. The engine has no instrument and no device. Its ``play`` runs the worker's real
``expand_curves`` and ``order_note_events`` on the phrase it is given, and sleeps the phrase's length times
``--time-scale``. Nothing here needs a third-party package.

Options (this module takes them; every other argument goes to the worker):

``--time-scale S``     wall seconds slept per second of music (default 0.01).
``--record PATH``      append one JSON line per ``play``: ``{"phrase", "count_in_s", "control_events": [[time, target,
                       value], ...], "note_events": [[time, "<MIDI message in hex>"], ...]}``, the last two being what
                       the real helpers produced.
``--crash-at-note N``  ``os._exit(9)`` when the Nth note-on (counting from 0) is reached, mid-play.
``--hang``             a ``play`` never finishes by itself; it ends when it is stopped or the worker exits.
``--no-instrument``    ``hello`` and ``play`` answer ``no_instrument``.
``--controls a,b``     the controls the engine reports: each name takes its form from ``host.json`` and, if that has
                       none, a 7-bit controller from 20 up. Without it, every control ``host.json`` maps.
``--peak-dbfs X``      the ``peak_dbfs`` its ``play`` reports (default -12.0); ``none`` reports ``null``, as an engine that
                       does not render does. ``--peak-dbfs -90`` simulates a silent instrument. ``peak_scaled`` is true
                       when X is above ``host.json``'s ``max_peak_dbfs``. Use ``--peak-dbfs=-inf`` for an infinity.
``--no-probe``         the engine has no ``probe``, so the worker answers ``unsupported``, as an engine that cannot
                       render does.
``--write-wav``        a ``play`` given ``record_to`` writes a short 24-bit stereo WAV there, at the hello's rate, through the worker's own
                       ``write_recording`` (the real ``.part``, fsync and rename), once the phrase has played in full and was not stopped. Without
                       it the engine accepts ``record_to`` and writes nothing.
``--break-write``      with ``--write-wav``: the write fails, because a directory sits at ``<path>.part`` by the time it starts; the reply then
                       carries ``{"error": "write_failed", ...}``.

``write_host_config`` writes a valid ``host.json`` for it.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import struct
import sys
import threading
import time
from pathlib import Path
from types import ModuleType
from typing import Any

WORKER_PATH = Path(__file__).resolve().parents[2] / "scripts" / "musichost_worker.py"
HOST_CONFIG: dict[str, Any] = {
    "v": 1,
    "engine": "fake",
    "output": {"device": "Fake output", "channels": [1, 2], "exclusive": True, "sample_rate": 48000},
    "pitch_range": [55, 100],
    "max_peak_dbfs": -6.0,
    "click": {"level_dbfs": -18.0},
    "control_rate_hz": 100,
    "legato_overlap_s": 0.0,
    "controls": {
        "expression": {"cc": 11},
        "vibrato_depth": {"cc": 1},
        "vibrato_rate": {"cc": 19},
        "bow_pressure": {"cc": 2},
    },
}
SLEEP_CAP_S = 3600.0
FAKE_DEVICE_RATE = 48000  # the hello's rate when ``output.sample_rate`` is absent or null (null is the device's own rate)
FIRST_FREE_CC = 20
CRASH_EXIT_CODE = 9


def load_worker() -> ModuleType:
    """``scripts/musichost_worker.py`` as a module, loaded by path (``-I`` puts no script directory on ``sys.path``)."""
    spec = importlib.util.spec_from_file_location("musichost_worker", WORKER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_host_config(directory: Path, **overrides: Any) -> Path:
    """``<directory>/host.json``: ``HOST_CONFIG`` with the given top-level keys replaced."""
    path = directory / "host.json"
    path.write_text(json.dumps({**HOST_CONFIG, **overrides}), encoding="utf-8")
    return path


def _peak(text: str) -> float | None:
    return None if text.lower() in ("none", "null") else float(text)


def parse_options(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--time-scale", type=float, default=0.01)
    parser.add_argument("--record", type=Path, default=None)
    parser.add_argument("--crash-at-note", type=int, default=None)
    parser.add_argument("--hang", action="store_true")
    parser.add_argument("--no-instrument", action="store_true")
    parser.add_argument("--controls", default=None)
    parser.add_argument("--peak-dbfs", type=_peak, default=-12.0)
    parser.add_argument("--no-probe", action="store_true")
    parser.add_argument("--write-wav", action="store_true")
    parser.add_argument("--break-write", action="store_true")
    return parser.parse_known_args(argv)


class FakeEngine:
    """A stand-in for the real engine: no instrument and no audio, but the real curve and note-event helpers."""

    def __init__(self, config: dict[str, Any], options: argparse.Namespace, worker: ModuleType) -> None:
        self.config = config
        self.options = options
        self.worker = worker
        configured = config["controls"]
        names = sorted(configured) if options.controls is None else [name for name in options.controls.split(",") if name]
        self.controls = {
            name: configured.get(name, {"cc": FIRST_FREE_CC + position}) for position, name in enumerate(names)
        }

    def describe(self) -> dict[str, Any]:
        self._require_instrument()
        output = self.config.get("output", {})
        configured_rate = output.get("sample_rate")
        return {
            "engine": "fake",
            "engine_version": "1",
            "instrument": "Fake violin",
            "controls": sorted(self.controls),
            "control_map": {name: self.worker.control_target(form) for name, form in self.controls.items()},
            "control_rate_hz": self.config["control_rate_hz"],
            "legato_overlap_s": self.config["legato_overlap_s"],
            "state_sha256": None,
            "pitch_range": self.config["pitch_range"],
            "sample_rate": FAKE_DEVICE_RATE if configured_rate is None else configured_rate,
            "output": output.get("device", "Fake output"),
            "exclusive": output.get("exclusive", False),
            "max_peak_dbfs": self.config["max_peak_dbfs"],
        }

    def play(self, phrase: dict[str, Any], cancel: threading.Event, record_to: str | None = None) -> dict[str, Any]:
        worker = self.worker
        self._require_instrument()
        low, high = self.config["pitch_range"]
        for note in phrase["notes"]:
            if not low <= note["pitch"] <= high:
                raise worker.EngineError("out_of_range", f"pitch {note['pitch']} is outside {low} to {high}")
        count_in_s = worker.count_in_seconds(phrase["click"])
        control_events = worker.expand_curves(
            phrase["curves"], self.controls, rate_hz=self.config["control_rate_hz"], count_in_s=count_in_s,
        )
        note_events = worker.order_note_events(
            phrase["notes"], count_in_s=count_in_s, legato_overlap_s=self.config["legato_overlap_s"],
        )
        if self.options.record is not None:
            line = {
                "phrase": phrase,
                "count_in_s": count_in_s,
                "control_events": [list(event) for event in control_events],
                "note_events": [[at, message.hex()] for at, message in note_events],
            }
            with self.options.record.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(line) + "\n")
        print(f"fake engine: {len(note_events)} note events, {len(control_events)} control events")
        played_s = count_in_s + max(note["start_s"] + note["dur_s"] for note in phrase["notes"]) + phrase["tail_s"]
        started_ns = time.perf_counter_ns()
        self._sleep_through(note_events, played_s, cancel)
        peak = self.options.peak_dbfs
        return {
            "played_s": played_s,
            "peak_dbfs": peak,
            "peak_scaled": peak is not None and peak > self.config["max_peak_dbfs"],
            "control_events": len(control_events),
            "started_ns": started_ns,
            "ended_ns": time.perf_counter_ns(),
            **self._recording(record_to, cancel),
        }

    def _recording(self, record_to: str | None, cancel: threading.Event) -> dict[str, Any]:
        """``{"recording": ...}`` as the real engine answers it: written only for a phrase that played in full and was not stopped."""
        if record_to is None or not self.options.write_wav or cancel.is_set():
            return {}
        rate = self.describe()["sample_rate"]
        channels = self.worker.RENDER_CHANNELS
        pcm = b"".join(struct.pack("<i", frame * 997 % 4000000 - 2000000)[:3] * channels for frame in range(rate // 20))
        if self.options.break_write:
            os.mkdir(record_to + ".part")
        return {"recording": self.worker.write_recording(record_to, pcm, rate, channels)}

    def probe(self, controls: list[str] | None) -> dict[str, Any]:
        names = sorted(self.controls) if controls is None else controls
        for name in names:
            if name not in self.controls:
                raise self.worker.EngineError("unknown_control", f"the instrument has no control named {name!r}")
        return {
            "effects": {
                name: {
                    "rms_db_delta": 6.0,
                    "centroid_hz_delta": 150.0,
                    "param_moved": self.controls[name].get("param"),
                }
                for name in names
            },
        }

    def close(self) -> None:
        pass

    def _require_instrument(self) -> None:
        if self.options.no_instrument:
            raise self.worker.EngineError("no_instrument", "the fake engine has no instrument loaded")

    def _sleep(self, seconds: float, cancel: threading.Event) -> None:
        if cancel.wait(min(max(seconds, 0.0) * self.options.time_scale, SLEEP_CAP_S)):
            raise self.worker.EngineError("cancelled", "the phrase was stopped")

    def _sleep_through(self, note_events: list[tuple[float, bytes]], played_s: float, cancel: threading.Event) -> None:
        if self.options.hang:
            cancel.wait()
            raise self.worker.EngineError("cancelled", "the phrase was stopped")
        elapsed = 0.0
        note_on_count = 0
        for at, message in note_events:
            self._sleep(at - elapsed, cancel)
            elapsed = at
            if message[0] == self.worker.NOTE_ON:
                if note_on_count == self.options.crash_at_note:
                    os._exit(CRASH_EXIT_CODE)
                note_on_count += 1
        self._sleep(played_s - elapsed, cancel)


class FakeEngineWithoutProbe(FakeEngine):
    """An engine without ``probe``, which the worker answers ``unsupported`` (an engine that cannot render, H3)."""

    probe = None  # type: ignore[assignment]


def main() -> int:
    options, rest = parse_options(sys.argv[1:])
    worker = load_worker()
    engine_class = FakeEngineWithoutProbe if options.no_probe else FakeEngine
    return worker.main(rest, engine_factory=lambda config: engine_class(config, options, worker))


if __name__ == "__main__":
    sys.exit(main())
