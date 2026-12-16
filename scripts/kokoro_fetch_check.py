"""BF-1081 (#1880): the installer's test line, sent to the Kokoro worker as ASCII bytes.

``scripts/kokoro-fetch.ps1`` (step 3) runs it with the Kokoro venv's Python:
``<venv python> -I scripts/kokoro_fetch_check.py --worker W --model M --voices V --output O``.
It starts the worker as the installer always has (``<the same python> -I W --model M --voices V
--threads 4 --default-voice af_heart``), writes one request line, closes the worker's stdin,
copies the worker's stdout to its own unchanged and exits with the worker's exit code. The
worker's stderr is this process's, so its messages reach the console.

Why a driver: Windows PowerShell 5.1, in a console whose input code page is UTF-8, writes a
UTF-8 BOM before anything it pipes to a native program. The worker's protocol is one ASCII JSON
line (``scripts/kokoro_worker.py``), so a piped line was refused (exit 3) after a good install.
The bytes here are the ones ProbOS writes (``src/probos/audio/tts/resident.py``):
``json.dumps(..., ensure_ascii=True)`` encoded as ASCII, then a line feed.

Standard library only. It runs in the Kokoro venv's interpreter and imports nothing from it;
ProbOS never imports this file.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import IO

TEST_TEXT = "Kokoro is ready, Captain."
TEST_VOICE = "af_heart"
WORKER_THREADS = "4"
#: The worker's own codes are 0, 2 and 3 (``scripts/kokoro_worker.py``); these two are the driver's.
EXIT_CANNOT_START_WORKER = 4
EXIT_WORKER_ABNORMAL = 5


def request_line(output_file: str) -> bytes:
    """The one request: an ASCII JSON object and a line feed, never a BOM."""
    payload = {"text": TEST_TEXT, "output_file": output_file, "voice": TEST_VOICE, "speed": 1.0}
    return json.dumps(payload, ensure_ascii=True).encode("ascii") + b"\n"


def worker_command(python: str, worker: str, model: str, voices: str) -> list[str]:
    """The worker's command line, as the installer ran it before BF-1081."""
    return [
        python, "-I", worker,
        "--model", model, "--voices", voices,
        "--threads", WORKER_THREADS, "--default-voice", TEST_VOICE,
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BF-1081: speak the installer's test line through the Kokoro worker")
    parser.add_argument("--worker", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--voices", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--python", default=sys.executable, help="the worker's interpreter (default: this one)")
    return parser


def main(argv: list[str] | None = None, *, stdout: IO[bytes] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = stdout if stdout is not None else sys.stdout.buffer
    try:
        result = subprocess.run(
            worker_command(args.python, args.worker, args.model, args.voices),
            input=request_line(args.output),
            stdout=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        print(f"BF-1081: cannot start the Kokoro worker: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return EXIT_CANNOT_START_WORKER
    out.write(result.stdout)
    out.flush()
    if not 0 <= result.returncode <= 255:
        print(f"BF-1081: the Kokoro worker ended abnormally (code {result.returncode})", file=sys.stderr, flush=True)
        return EXIT_WORKER_ABNORMAL
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
