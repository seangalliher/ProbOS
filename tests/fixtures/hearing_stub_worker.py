"""A stand-in for ``scripts/hearing_worker.py`` in the smoke tests (AD-1378 S1, H3). Standard library only.

``hearing_smoke.py`` starts it as ``<python> -I <this file> <mode flag> ...``. It reads a JSON plan from the file named by
the ``HEARING_STUB_PLAN`` environment variable: ``{"record": FILE, "<mode flag>": {"stdout": [lines], "stderr": [lines],
"exit": code, "write": true}}``. It writes its own command line to ``record`` (and whether it ran isolated), prints the
planned lines for the mode flag it was given, writes a four-byte file at the ``--capture-clip`` path when ``write`` is true,
and exits with the planned code. It opens no device and imports nothing but the standard library.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

MODES = ("--devices", "--selftest", "--clip", "--level", "--capture-clip")


def main(argv: list[str]) -> int:
    plan = json.loads(Path(os.environ["HEARING_STUB_PLAN"]).read_text(encoding="utf-8"))
    if "record" in plan:
        Path(plan["record"]).write_text(json.dumps({"argv": argv, "isolated": bool(sys.flags.isolated)}), encoding="utf-8")
    mode = next((arg for arg in argv if arg in MODES), None)
    step = plan.get(mode, {})
    for line in step.get("stdout", []):
        print(line, flush=True)
    for line in step.get("stderr", []):
        print(line, file=sys.stderr, flush=True)
    if step.get("write") and mode == "--capture-clip":
        Path(argv[argv.index("--capture-clip") + 1]).write_bytes(b"RIFF")
    return int(step.get("exit", 0))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
