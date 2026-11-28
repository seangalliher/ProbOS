"""AD-1328 S1 repair (R6): the argv probe the shell oracle runs.

Appends the arguments this process received, as one JSON line, to its own file ``<AD1328_PROBE_LOG>.<pid>``; prints
nothing. Started by the shells under test, never imported. One file per process (#1820 bf-983 F1): the probes of a
pipeline start at about the same instant, and on Windows two appends to one file can lose one of the lines. Mode "a"
still appends when a later probe of the same row reuses the pid of one that has exited.
"""

import json
import os
import sys

with open(f"{os.environ['AD1328_PROBE_LOG']}.{os.getpid()}", "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
