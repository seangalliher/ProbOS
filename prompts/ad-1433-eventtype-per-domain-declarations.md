# AD-1433: `EventType`'s members are declared per domain and composed into the one enum (the srp-size row for `probos.events::EventType` goes)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17

**Status:** ready to build. **Issue:** #1991. **Base:** origin/main `470eb988d165187ad07c5776fec03c62244ca3b3` (2026-12-17).
**Decision:** option (a) of the Architect's read-only consult of 2026-12-17 (per-domain modules of members composed into the one `EventType`, plus a pin of the member set; one slice, and its merge completes #1991 with no live check). Inside the delegated envelope: behaviour-neutral, no control weakened (the gate's finding goes because the class it measured is split, not because the measure changed).
**AD number:** AD-1433, allocated here. `scripts/ad_ceiling.py` on this tree (exit 0): CEILING AD-1432 (GitHub issue titles), NEXT AD-1433. The work needs its own number (rule (c)): it makes a design decision with a `DECISIONS.md` entry (how the registry is declared and composed, and where a new member goes), and the issue body says "It is its own AD".
**Dependencies:** none.
**Estimated tests:** 9 new test functions (15 collected items) in two new files, plus one generated pin module. About 350 authored lines (about 70 production, 230 test, 50 docs and trackers), about 500 moved lines, about 400 generated lines (Size, below).
**License posture:** no new dependency; standard library only (`enum`, `ast`, `pickle`, `copy`, `pkgutil`, `importlib`).

## Section list (for the Builder brief)

| # | What | File | Size |
|---|---|---|---|
| 1 | Build aids, not committed; run `dump` and `pin` on the untouched tree first | `logs/ad1433/members.py`, `logs/ad1433/move_check.py` (new, gitignored by `.gitignore:121`) | about 120 lines: S |
| 2 | The declaration package: `__init__.py` and seven modules, each one contiguous run of the class body, cut unchanged | `src/probos/event_registry/` (new) | 500 moved lines plus about 80 header lines: M (a move) |
| 3 | `EventType` composed with the Enum functional API | `src/probos/events.py` | about 60 lines in, 510 out: S |
| 4 | Tests: neutrality pin (green on base and after), declaration structure (needs the split), the generated pin, one scanner exclusion | `tests/test_ad1433_eventtype_preserved.py`, `tests/test_ad1433_eventtype_declarations.py`, `tests/ad1433_eventtype_members.py` (generated), `tests/test_ad1378_s2_lesson_service.py` | about 230 lines plus 400 generated: M |
| 5 | Baseline row deleted, both pins moved, in the commit of Sections 2 to 4 | `docs/development/architecture-baseline.yaml`, `tests/test_ad1324_srp_layout.py`, `tests/test_ad1270b_architecture_fitness.py` | about 20 lines: XS |
| 6 | Structure map row | `docs/development/structure.md` | 1 line: XS |
| 7 | Trackers | `PROGRESS.md`, `DECISIONS.md` | about 15 lines: XS |
| 8 | Reference-projects row (Revision 1) | `docs/research/reference-projects.md` | 1 line: XS |

**One Builder delegation, two phases.**
- **Phase A (the Builder):** Section 1 first, on the untouched tree (record `git rev-parse HEAD` as BASE). Then Sections 2 to 8 as written, then the two comparisons of Section 1 (`compare` and `move_check.py BASE`); both must print their OK line. Stop and report if an anchor of Section 2 is missing or not unique on the tree, if `--update-baseline` changes anything in the yaml other than deleting the one row, or if either comparison fails.
- **Phase B (the orchestrator):** the red-on-base check, the focused command, the mutation campaign, the Diff Reviewer, the AD ledger pair (Tracking), the broad gate.

**Red-on-base check (phase B, first).** In a scratch worktree at BASE (never the shared stash), copy in the two new test files and the generated pin only. Expected: `tests/test_ad1433_eventtype_preserved.py` all green (it pins what the move must keep, so it holds on the base); `tests/test_ad1433_eventtype_declarations.py` a collection error, `ModuleNotFoundError: No module named 'probos.event_registry'`. If the preserved file is red on the base, stop: its premise does not hold on this tree.

---

## Problem

- `probos.events.EventType` is one class statement, `class EventType(str, Enum):` at `src/probos/events.py:22`, whose last member is at `:529`: a span of 508 lines, above `SRP_MAX_BODY_LINES = 500` (`scripts/check_architecture_principles.py:187`; the span is `end_lineno - lineno + 1` of the `ClassDef`, `:558-567`). It is held as owned debt: `docs/development/architecture-baseline.yaml:690-697` (`key: probos.events::EventType`, `owner: AD-1378`, `review_by: EventType split into per-domain declarations (#1991)`), with the sha pin `tests/test_ad1324_srp_layout.py:44` and the count 93 at `tests/test_ad1270b_architecture_fitness.py:1166-1170`.
- The members carry 394 names (`len(EventType) == 394` at `tests/test_ad1195_durable_event_seam.py:332` and `tests/test_ad1195_event_persistence_contract.py:606`). The class body has no methods (Absence A4) and is grouped by comment headings, in roughly chronological order: a later group can sit far from an earlier one of the same domain (two `AD-607` groups at `:186` and `:364`).
- A member-bearing Enum cannot be extended: "subclassing an enumeration is allowed only if the enumeration does not define any members" (Python Enum HOWTO, Restricted Enum subclassing). So mixins that carry members are not a mechanism for the split.

## Solution (the smallest design)

Move the member lines, unchanged, into seven plain classes (one per module) under a new package `src/probos/event_registry/`; each module holds one contiguous run of the class body, so concatenating them in order gives the base order. `probos.events` imports the seven classes, reads each one's upper-case `str` attributes in definition order (`_member_pairs`), and builds the one `EventType` with the Enum functional API:

```python
EventType = Enum("EventType", _member_pairs(_DECLARATIONS), module=__name__, qualname="EventType", type=str)
```

What this keeps, and the evidence for each:

| Property | Why it holds | Pinned by |
|---|---|---|
| Bases `(str, Enum)`, so `str` equality, hashing, `isinstance(x, str)` and `isinstance(x, EventType)` | CPython 3.12 `EnumType._create_`: `bases = (cls, ) if type is None else (type, cls)` (`Lib/enum.py`, 3.12 branch) | P2 |
| Member order = the order of the pairs | `_create_` writes `classdict[member_name] = member_value` in iteration order into an `_EnumDict` that records insertion order | P1 |
| Pickling of members and of the class by name | `module` and `qualname` given explicitly (Enum HOWTO, Functional API: without a module "pickling will be disabled") | P4 |
| `repr`, `str`, `format`, f-string of a member | the same metaclass path and bases as the class statement | P3, against a class-statement reference |
| `EventType.X`, `EventType["X"]`, `EventType("x")`, `__members__` | standard Enum class | P2, the existing suites |
| The AD-1195 import check | `_assert_persistence_complete(EventType.__members__)` stays the line after the class is built; `event_persistence` is keyed by member NAME (`src/probos/event_persistence.py:1-6`, `:489`) | `tests/test_ad1195_*` |
| The routing table | `ROUTED_VALUES = frozenset(m.value for m in EventType if is_routed(m.name))` (`src/probos/substrate/durable_events.py:59`), `_resolve_member` (`:560-569`) read the class at runtime | `tests/test_ad1195_durable_event_seam.py`, `tests/test_ad1195_durable_producers.py` |
| The docstring | assigned after creation (`EventType.__doc__ = ...`), original text kept, one sentence added | P2 |

Rejected designs (one line each):
- **Migrate the call sites to per-domain enums** (option (b)): hundreds of files in `src/` and `tests/` name `EventType` (the orchestrator's count, 2026-12-17: 166 and 265); a diff that conflicts with every lane, for no behaviour the issue needs.
- **One functional `Enum(...)` call holding all 394 pairs in `events.py`:** it removes the class statement the gate measures and declares nothing per domain: gaming the gate, which the issue rejects.
- **Fill the class namespace from inside a short class body** (`vars().update(...)`, which works because `_EnumDict.update` routes through `__setitem__` in 3.12): it relies on an implementation detail of class-body namespaces, and static analysers see no more members than with the functional API.
- **Per-domain `str, Enum` classes composed into `EventType`:** two enum identities per name (`BuildEvent.X == EventType.X` by `str` equality, `is` false), an invitation to emit the wrong one.

The decisions:
1. **Contiguous runs, not a re-sort by domain.** Member order is part of the behaviour this change keeps (rule (d)), so each module is a run of the base order. The module names describe the main groups each run holds; they are not a clean domain partition (Recorded, left for later, item 2).
2. **Plain classes as the declaration form,** so the member lines move byte-for-byte (same indentation, same inline comments) and the move is checkable line by line (`move_check.py`). Their attribute values are plain `str`; a test pins that no module under `src/probos` other than `events.py` imports the package (D4).
3. **`_member_pairs` refuses** any public attribute that is not an upper-case name bound to a `str` (`TypeError` naming the class and attribute, at import): the Propagate tier, because a stray helper would otherwise become an event member.
4. **The pin of the base's pairs tolerates additions.** It checks that each base pair is present, with its value, in the base's relative order; a member added later passes. Counts stay with the two existing `len(EventType) == 394` pins, so a lane that adds an event edits the same places as today plus the declaration module.

## Section 1 -- build aids (not committed)

Create `logs/ad1433/members.py`:

```python
"""AD-1433 build aid, not committed: EventType's (name, value) pairs.

Run from the worktree root with the repository's interpreter:
  python logs/ad1433/members.py dump <out.json>   the pairs of this tree, in member order
  python logs/ad1433/members.py pin               write tests/ad1433_eventtype_members.py from this tree
  python logs/ad1433/members.py compare <a> <b>   exit 1 at the first difference
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import probos  # noqa: E402
from probos.events import EventType  # noqa: E402

if os.path.realpath(Path(probos.__file__).parent) != os.path.realpath(ROOT / "src" / "probos"):
    raise SystemExit(f"probos imported from {probos.__file__}, not from this worktree's src")

PIN = ROOT / "tests" / "ad1433_eventtype_members.py"
HEAD = (
    '"""AD-1433 (#1991): the (name, value) pairs of EventType on the tree the per-domain split started from.\n'
    "\n"
    "Generated by the build aid of prompts/ad-1433-eventtype-per-domain-declarations.md; not edited by hand.\n"
    "tests/test_ad1433_eventtype_preserved.py checks that each pair is kept, with its value, in this order.\n"
    "A member deleted on purpose later is deleted here in the same commit.\n"
    '"""\n'
    "\n"
    "FROZEN_PAIRS: tuple[tuple[str, str], ...] = (\n"
)


def pairs() -> list[list[str]]:
    return [[name, member.value] for name, member in EventType.__members__.items()]


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else ""
    if mode == "dump":
        Path(argv[2]).write_text(json.dumps(pairs(), indent=1) + "\n", encoding="utf-8")
        print(f"{len(pairs())} pairs written to {argv[2]}")
    elif mode == "pin":
        body = "".join(f"    ({json.dumps(name)}, {json.dumps(value)}),\n" for name, value in pairs())
        PIN.write_bytes((HEAD + body + ")\n").encode("utf-8"))
        print(f"{len(pairs())} pairs written to {PIN.relative_to(ROOT).as_posix()}")
    elif mode == "compare":
        before = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        after = json.loads(Path(argv[3]).read_text(encoding="utf-8"))
        for index, (old, new) in enumerate(zip(before, after)):
            if old != new:
                print(f"first difference at {index}: {old} != {new}")
                return 1
        if len(before) != len(after):
            print(f"lengths differ: {len(before)} != {len(after)}")
            return 1
        print(f"identical: {len(after)} pairs")
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
```

Create `logs/ad1433/move_check.py`:

```python
"""AD-1433 build aid, not committed: each moved line is byte-identical to its line on the base.

  python logs/ad1433/move_check.py <BASE>
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

ANCHORS = (
    ("pipelines.py", "PipelineNames", "    # Build pipeline"),
    ("crew.py", "CrewNames", "    # Ward Room"),
    ("collective.py", "CollectiveNames", "    # AD-479: Federation hardening event types (Wave 91)"),
    ("tool_use.py", "ToolUseNames", "    # Communication register"),
    ("perception_security.py", "PerceptionSecurityNames", "    # AD-733-1: AttachmentStore retention telemetry."),
    ("channels_memory.py", "ChannelMemoryNames", "    # AD-802: DM pairing for channel-adapter inbound from unknown senders."),
    ("cognition_training.py", "CognitionTrainingNames", "    # Pinned knowledge (AD-579a)"),
)
END = "# AD-1195: the import fails while a member is neither declared nor grandfathered."
REGISTRY = Path("src/probos/event_registry")
MEMBER = re.compile(r"    [A-Z][A-Z0-9_]* = ")


def _lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").split("\n")


def base_chunks(base: str) -> list[list[str]]:
    shown = subprocess.run(
        ["git", "show", f"{base}:src/probos/events.py"], capture_output=True, check=True,
    ).stdout.decode("utf-8")
    lines = _lines(shown)
    for _, _, anchor in ANCHORS:
        if lines.count(anchor) != 1:
            raise SystemExit(f"anchor not unique or missing on the base: {anchor!r}")
    starts = [lines.index(anchor) for _, _, anchor in ANCHORS]
    if starts != sorted(starts):
        raise SystemExit("anchors are out of order on the base")
    stops = starts[1:] + [lines.index(END)]
    chunks = []
    for start, stop in zip(starts, stops):
        chunk = lines[start:stop]
        while chunk and not chunk[-1].strip():
            chunk.pop()
        chunks.append(chunk)
    return chunks


def moved_chunk(module: str, cls: str) -> list[str]:
    lines = _lines((REGISTRY / module).read_text(encoding="utf-8"))
    tree = ast.parse("\n".join(lines))
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    doc = node.body[0]
    assert isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant), module
    assert lines[doc.end_lineno] == "", f"{module}: one blank line after the class docstring"
    assert all(not line.strip() for line in lines[node.end_lineno:]), f"{module}: nothing after the class"
    return lines[doc.end_lineno + 1 : node.end_lineno]


def main(argv: list[str]) -> int:
    chunks = base_chunks(argv[1])
    total = 0
    for (module, cls, _), expected in zip(ANCHORS, chunks):
        moved = moved_chunk(module, cls)
        if moved != expected:
            for index, (old, new) in enumerate(zip(expected, moved)):
                if old != new:
                    print(f"{module}: line {index + 1} differs:\n  base:  {old!r}\n  moved: {new!r}")
                    return 1
            print(f"{module}: {len(expected)} base lines, {len(moved)} moved lines")
            return 1
        members = sum(1 for line in moved if MEMBER.match(line))
        total += members
        print(f"{module}: {len(moved)} lines, {members} members, identical")
    tree = ast.parse(Path("src/probos/events.py").read_text(encoding="utf-8"))
    if any(isinstance(n, ast.ClassDef) and n.name == "EventType" for n in tree.body):
        print("events.py still has a class statement EventType")
        return 1
    print(f"moved: {total} members in {len(ANCHORS)} modules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
```

Run on the **untouched** tree, from the worktree root, with `d:/ProbOS/.venv/Scripts/python.exe`:
1. `git rev-parse HEAD` -> BASE (record it in the build report).
2. `python logs/ad1433/members.py dump logs/ad1433/before.json`
3. `python logs/ad1433/members.py pin` (writes `tests/ad1433_eventtype_members.py`; it is committed in Section 4's commit).

After Sections 2 to 6: `python logs/ad1433/members.py dump logs/ad1433/after.json`, `python logs/ad1433/members.py compare logs/ad1433/before.json logs/ad1433/after.json` (expect `identical: N pairs`, N = 394 on base `470eb988`) and `python logs/ad1433/move_check.py BASE` (expect seven `identical` lines and `moved: N members in 7 modules`). Paste both outputs into the build report.

If main moves before the commit and touches `src/probos/events.py`: merge main first, take the new merge result as BASE, and rerun steps 2 and 3 and the cut from there (the anchors are heading lines, so members added inside a run travel with it).

## Section 2 -- `src/probos/event_registry/` (new)

**The cut.** For each row, cut from the anchor line (inclusive) up to the next row's anchor (exclusive); the last row ends at the last member line before the blank lines that precede `# AD-1195: the import fails while a member is neither declared nor grandfathered.`. Drop trailing blank lines of a run (on BASE `470eb988` there is one, line 65). Paste each run, unchanged, as the body of its class. Line numbers are those of BASE `470eb988` and are for orientation only; the anchors decide.

| Module | Class | Anchor (exact full line, 4-space indent) | BASE lines | Groups it holds |
|---|---|---|---|---|
| `pipelines.py` | `PipelineNames` | `    # Build pipeline` | 29-64 | build, self-modification, design, trust and routing, transporter |
| `crew.py` | `CrewNames` | `    # Ward Room` | 66-181 | Ward Room, skill telemetry, limited duty, dream and system mode, agent lifecycle, assignments, work items, capability and skill requests, capability enablement, exogenous attention, scheduled tasks, notifications, OS activity, initiative, NL pipeline, bridge, counselor |
| `collective.py` | `CollectiveNames` | `    # AD-479: Federation hardening event types (Wave 91)` | 182-220 | federation hardening and memory security, then the collective cognition and qualification metrics registered after them |
| `tool_use.py` | `ToolUseNames` | `    # Communication register` | 221-272 | communication register, convergence and orders, tools, browser, credentials |
| `perception_security.py` | `PerceptionSecurityNames` | `    # AD-733-1: AttachmentStore retention telemetry.` | 273-339 | attachments, vision and peer observation, agentic loop, security, operations, backup, secrets, audit |
| `channels_memory.py` | `ChannelMemoryNames` | `    # AD-802: DM pairing for channel-adapter inbound from unknown senders.` | 340-397 | DM pairing, verification, resources and models, Ready Room, channels, recreation, memory security, MCP, optimization, observability, deliberation, knowledge |
| `cognition_training.py` | `CognitionTrainingNames` | `    # Pinned knowledge (AD-579a)` | 398-529 | pinned knowledge, boot camp, bills, tiered trust, cognitive queue and dispatch, sub-tasks, consultation, self-improvement, organization, creative expression, hearing, lessons, crew development, holodeck, discovery, SPC, DAG execution |

Runs: 36 + 116 + 39 + 52 + 67 + 58 + 132 = 500 lines on BASE (29-529 is 501 lines, less blank line 65). The largest class span is about 135 lines.

`src/probos/event_registry/__init__.py` (new, exactly):

```python
"""Per-domain declarations of the ``EventType`` members (AD-1433, #1991).

Each module holds one plain class whose upper-case attributes are member names bound to their
event type strings: one contiguous run of the class body that ``probos.events`` had before AD-1433,
moved unchanged. ``probos.events`` composes the classes, in the order of its ``_DECLARATIONS``,
into the one ``EventType``; import ``EventType`` from ``probos.events``, not these classes.
A new member goes into the module whose groups it joins, and needs its AD-1195 row in
``probos/event_persistence.py`` as before. These modules import nothing (both rules are pinned
by ``tests/test_ad1433_eventtype_declarations.py``).
"""
```

Each of the seven modules (new) is this header, with the module's docstring summary from the table, then the run. `pipelines.py` shown; the other six differ only in the summary phrase and the class name:

```python
"""Event member declarations: build, self-modification and design pipelines, trust and routing, transporter (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class PipelineNames:
    """Member declarations: an upper-case name bound to its event type string."""

    <the run, from "    # Build pipeline" through its last member line, unchanged>
```

Docstring summary phrases, verbatim:
- `crew.py`: `Event member declarations: Ward Room, skills, duty, agent lifecycle, assignments, work items, requests, attention, scheduling, notifications, sensors, bridge and counselor (AD-1433, #1991).`
- `collective.py`: `Event member declarations: federation hardening and memory security, then the collective cognition metrics registered after them (AD-1433, #1991).`
- `tool_use.py`: `Event member declarations: communication register, convergence and orders, tools, browser and credentials (AD-1433, #1991).`
- `perception_security.py`: `Event member declarations: attachments, vision and peer observation, agentic loop, security, operations, backup, secrets and audit (AD-1433, #1991).`
- `channels_memory.py`: `Event member declarations: DM pairing, verification, resources and models, channels, recreation, memory security, MCP, observability and knowledge (AD-1433, #1991).`
- `cognition_training.py`: `Event member declarations: pinned knowledge, boot camp, bills, cognitive dispatch, consultation, self-improvement, organization, hearing, lessons, holodeck and DAG execution (AD-1433, #1991).`

No `from __future__` line and no other import in these files (D5). The fence check for these seven files is the header above plus `move_check.py`, not a full fenced body.

## Section 3 -- `src/probos/events.py`

**3a.** SEARCH:
```python
from typing import Any

from probos.event_persistence import assert_complete as _assert_persistence_complete
```
REPLACE:
```python
from typing import Any

from probos.event_persistence import assert_complete as _assert_persistence_complete
from probos.event_registry.channels_memory import ChannelMemoryNames
from probos.event_registry.cognition_training import CognitionTrainingNames
from probos.event_registry.collective import CollectiveNames
from probos.event_registry.crew import CrewNames
from probos.event_registry.perception_security import PerceptionSecurityNames
from probos.event_registry.pipelines import PipelineNames
from probos.event_registry.tool_use import ToolUseNames
```

**3b.** After the cut of Section 2, the class header and the AD-1195 line are separated only by blank lines. SEARCH (the text as it stands after the cut: the docstring's closing line, three blank lines, then the AD-1195 comment):
```python
class EventType(str, Enum):
    """Registry of all ProbOS event types.

    Grouped by domain.  The string value matches the existing event type
    strings for backward compatibility with HXI WebSocket consumers.
    """



# AD-1195: the import fails while a member is neither declared nor grandfathered.
_assert_persistence_complete(EventType.__members__)
```
REPLACE:
```python
#: AD-1433 (#1991): the member declarations, in registry order. Each class holds one
#: contiguous run of the class body this module had before AD-1433, so the order of
#: ``EventType.__members__`` is the order it had then.
_DECLARATIONS: tuple[type, ...] = (
    PipelineNames,
    CrewNames,
    CollectiveNames,
    ToolUseNames,
    PerceptionSecurityNames,
    ChannelMemoryNames,
    CognitionTrainingNames,
)


def _member_pairs(declarations: tuple[type, ...]) -> list[tuple[str, str]]:
    """The (name, value) pairs of ``declarations``, class by class, in definition order.

    Names that begin with an underscore are skipped. Any other attribute must be an
    upper-case name bound to a ``str``; anything else raises ``TypeError`` when this
    module imports, so a helper placed in a declaration class does not become a member.
    """
    pairs: list[tuple[str, str]] = []
    for declaration in declarations:
        for name, value in vars(declaration).items():
            if name.startswith("_"):
                continue
            if not (name.isupper() and isinstance(value, str)):
                raise TypeError(
                    f"AD-1433: {declaration.__qualname__}.{name} is not an event member "
                    "declaration (an upper-case name bound to a str)"
                )
            pairs.append((name, value))
    return pairs


# The functional API with ``type=str`` gives the bases ``(str, Enum)``, as the class
# statement did; ``module`` and ``qualname`` keep members and the class picklable by name.
EventType = Enum(
    "EventType",
    _member_pairs(_DECLARATIONS),
    module=__name__,
    qualname="EventType",
    type=str,
)
EventType.__doc__ = """Registry of all ProbOS event types.

    Grouped by domain.  The string value matches the existing event type
    strings for backward compatibility with HXI WebSocket consumers.
    The members are declared in ``probos.event_registry`` (AD-1433).
    """


# AD-1195: the import fails while a member is neither declared nor grandfathered.
_assert_persistence_complete(EventType.__members__)
```

Nothing else in `events.py` changes: the module docstring, the imports above, the `# Event type registry` banner and everything from `# Base event` (BASE `:536`) on stay as they are. Expected length after: about 745 lines (1,215 less about 510 cut, plus about 45).

## Section 4 -- tests

### 4a. `tests/ad1433_eventtype_members.py` (generated by `members.py pin` on BASE; not hand-written, not fenced)

Its content is HEAD from Section 1 plus one `("NAME", "value"),` line per pair. The reviewer regenerates it on BASE and compares bytes.

### 4b. `tests/test_ad1433_eventtype_preserved.py` (new, exactly; green on BASE and after)

```python
"""AD-1433 (#1991): what the per-domain split of EventType keeps.

Each test here holds on the class statement EventType was before AD-1433 and on the composed
class after it: the (name, value) pairs of the base in their order, the class identity, how a
member prints, and pickling and copying.
"""

from __future__ import annotations

import copy
import json
import pickle
from enum import Enum

import pytest

from probos.events import EventType
from tests.ad1433_eventtype_members import FROZEN_PAIRS


class _Reference(str, Enum):
    """A class-statement enum of EventType's shape: what each member printed like before AD-1433."""

    BUILD_STARTED = "build_started"


def _current_pairs() -> list[tuple[str, str]]:
    return [(name, member.value) for name, member in EventType.__members__.items()]


def test_every_base_pair_is_kept_with_its_value_and_order() -> None:
    assert len(FROZEN_PAIRS) > 300  # premise: the generated list, not an empty stub
    frozen_names = [name for name, _ in FROZEN_PAIRS]
    assert len(set(frozen_names)) == len(frozen_names)
    current = dict(_current_pairs())
    assert [name for name in frozen_names if name not in current] == []  # dropped or renamed
    assert [(name, value, current[name]) for name, value in FROZEN_PAIRS if current[name] != value] == []
    kept = set(frozen_names)
    assert [name for name, _ in _current_pairs() if name in kept] == frozen_names  # members added later may sit anywhere


def test_eventtype_keeps_its_class_identity() -> None:
    assert EventType.__module__ == "probos.events"
    assert EventType.__qualname__ == "EventType"
    assert EventType.__name__ == "EventType"
    assert EventType.__bases__ == (str, Enum)
    assert EventType.__doc__.startswith("Registry of all ProbOS event types.")
    member = EventType.BUILD_STARTED
    assert isinstance(member, EventType) and isinstance(member, str)
    assert EventType("build_started") is member
    assert EventType["BUILD_STARTED"] is member
    assert member == "build_started"
    assert hash(member) == hash("build_started")


def test_a_member_prints_as_a_class_statement_member_does() -> None:
    member, reference = EventType.BUILD_STARTED, _Reference.BUILD_STARTED

    def same(of_member: str, of_reference: str) -> bool:
        return of_member == of_reference.replace("_Reference", "EventType")

    assert same(repr(member), repr(reference))
    assert same(str(member), str(reference))
    assert same(format(member), format(reference))
    assert same(f"{member}", f"{reference}")
    assert json.dumps({"type": member}) == json.dumps({"type": reference})
    assert (member.name, member.value) == (reference.name, reference.value)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_members_and_the_class_round_trip_through_pickle_and_copy(protocol: int) -> None:
    for member in (EventType.BUILD_STARTED, EventType.SPC_RULE_VIOLATED):
        assert pickle.loads(pickle.dumps(member, protocol)) is member
        assert copy.copy(member) is member
        assert copy.deepcopy(member) is member
    assert pickle.loads(pickle.dumps(EventType, protocol)) is EventType
```

### 4c. `tests/test_ad1433_eventtype_declarations.py` (new, exactly; needs the split)

```python
"""AD-1433 (#1991): the per-domain declarations EventType is composed from.

``probos.event_registry`` holds one plain class per module; ``probos.events`` composes them,
in the order of ``_DECLARATIONS``, with ``_member_pairs``. These tests pin that each declaration
module is composed once, what ``_member_pairs`` accepts and refuses, and the import boundary
of the package: only ``probos/events.py`` names it, and its modules import nothing.
"""

from __future__ import annotations

import ast
import importlib
import pkgutil
from pathlib import Path

import pytest

import probos
import probos.event_registry
from probos import events

SRC = Path(probos.__file__).parent
REGISTRY = "event_registry"

_FORMS = (
    "import probos.event_registry\n"
    "from probos.event_registry import crew\n"
    "from probos import event_registry\n"
    "from .event_registry.crew import CrewNames\n"
    "from . import event_registry\n"
    "importlib.import_module('probos.event_registry.crew')\n"
)


def _names_the_registry(tree: ast.AST) -> list[int]:
    """Line numbers of each import of the declaration package, in any form, and of a dotted-name string of it."""
    hits: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            hits += [node.lineno for alias in node.names if alias.name.split(".")[:2] == ["probos", REGISTRY]]
        elif isinstance(node, ast.ImportFrom):
            parts = (node.module or "").split(".")
            by_alias = any(alias.name == REGISTRY for alias in node.names) and (parts == ["probos"] or node.level > 0)
            if REGISTRY in parts or by_alias:
                hits.append(node.lineno)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith(f"probos.{REGISTRY}"):
            hits.append(node.lineno)
    return hits


def test_every_declaration_module_is_composed_exactly_once() -> None:
    declared: list[type] = []
    for info in pkgutil.iter_modules(probos.event_registry.__path__):
        module = importlib.import_module(f"probos.event_registry.{info.name}")
        classes = [
            value for name, value in vars(module).items()
            if isinstance(value, type) and not name.startswith("_") and value.__module__ == module.__name__
        ]
        assert len(classes) == 1, info.name
        declared.append(classes[0])
    assert declared  # premise: the package holds declaration modules
    assert len(events._DECLARATIONS) == len(set(events._DECLARATIONS))
    assert set(events._DECLARATIONS) == set(declared)


def test_member_pairs_reads_upper_case_str_attributes_in_definition_order() -> None:
    class _TwoNames:
        """A docstring is not a member."""

        SECOND = "second"
        FIRST = "first"
        _helper = 3

    assert events._member_pairs((_TwoNames,)) == [("SECOND", "second"), ("FIRST", "first")]


@pytest.mark.parametrize(("attribute", "value"), [("lower_case", "x"), ("NOT_A_STR", 1)])
def test_member_pairs_refuses_an_attribute_that_is_not_a_member_declaration(attribute: str, value: object) -> None:
    stray = type("_StrayNames", (), {"GOOD": "good", attribute: value})
    with pytest.raises(TypeError, match=f"AD-1433: _StrayNames.{attribute} is not an event member declaration"):
        events._member_pairs((stray,))


def test_only_probos_events_names_the_declaration_package() -> None:
    assert len(_names_the_registry(ast.parse(_FORMS))) == 6  # premise: the scan sees each form
    files = sorted(SRC.rglob("*.py"))
    assert len(files) > 500  # premise: the scan reads the real tree
    naming = {
        path.relative_to(SRC).as_posix()
        for path in files
        if _names_the_registry(ast.parse(path.read_text(encoding="utf-8")))
    }
    assert naming == {"events.py"}


def test_the_declaration_modules_import_nothing() -> None:
    files = sorted((SRC / REGISTRY).glob("*.py"))
    assert len(files) >= 2  # premise: __init__ and at least one declaration module
    importing = {
        path.name
        for path in files
        if any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
    }
    assert importing == set()
```

### 4d. `tests/test_ad1378_s2_lesson_service.py`

`test_single_emission_owner` scans every `src/probos` file for the two lesson members by attribute name and by string constant (`:1716-1718`), skipping the declaration files (`:1734`). `LESSON_CHANGED = "lesson_changed"` moves to `event_registry/cognition_training.py`, whose string constant the scan would count as a second module naming the member. Updated, not deleted; the reason is inline.

SEARCH:
```python
        rel = path.relative_to(SRC).as_posix()
        if rel in ("events.py", "event_persistence.py"):  # the declarations: the enum member and its DURABLE row
            continue
```
REPLACE:
```python
        rel = path.relative_to(SRC).as_posix()
        # AD-1433 (#1991): the member lines moved from events.py into event_registry/; they are declarations, not routes
        if rel in ("events.py", "event_persistence.py") or rel.startswith("event_registry/"):  # the enum member and its DURABLE row
            continue
```

## Section 5 -- architecture baseline and its two pins (same commit as Sections 2 to 4)

1. `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --update-baseline`. Expected `git diff docs/development/architecture-baseline.yaml`: the deletion of the eight lines of the `probos.events::EventType` row (BASE `:690-697`) and nothing else (`source_commit` is carried over, `:1131`). Anything else: stop and report.
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` exits 0.
3. `tests/test_ad1324_srp_layout.py`: compute the LF-normalised sha256 of the new yaml (the test's own rule, `:80-82`) and replace the value at `:44`. Append to the comment block above it (after the BF-1020 S2 lines, `:40-43`), verbatim except the hash:
   ```python
   # AD-1433 (#1991) deleted the EventType srp-size row: its members moved into per-domain declaration classes under
   # probos.event_registry, the largest about 135 lines, and EventType is composed in events.py; the architecture
   # checker requires the row and its pin to follow in the same commit. The pin before AD-1433 was
   # a315e2f411ea4f03b978bb1d651292df2e945db9fbb498616cec9a0891ee69ef.
   ```
4. `tests/test_ad1270b_architecture_fitness.py`: `"current": 93,` and `"baseline": 93,` (`:1168-1169`) become 92; append below `:1165`:
   ```python
       # AD-1433 (#1991) took it from 93 to 92: EventType's members moved into per-domain declaration classes.
   ```

If another PR changes the yaml before this one merges: merge main, rerun step 1, recompute step 3; the hash is not merged by hand (issue body).

## Section 6 -- `docs/development/structure.md`

SEARCH:
```
| `events.py`, `ws_event_stream.py` | Typed event registry and the HXI `/ws/events` stream |
```
REPLACE:
```
| `events.py`, `event_registry/`, `ws_event_stream.py` | Typed event registry (`EventType`, composed in `events.py` from the per-domain member declarations in `event_registry/`) and the HXI `/ws/events` stream |
```

## Section 7 -- trackers

Exact text in Tracking below.

## Section 8 -- `docs/research/reference-projects.md` (Revision 1)

The prior-art review examined AG-UI (the repository's rule: the caller applies the row update in its next docs change; `docs/research/reference-projects.md`, How to use it). SEARCH:
```
| AG-UI | never | never | none in the repository |
```
REPLACE:
```
| AG-UI | 2026-12-17 | checked | AD-1433 (#1991) Prior Art, `prompts/ad-1433-eventtype-per-domain-declarations.md` (one `EventType` discriminator documented in categories; nothing to adopt) |
```

---

## Tests

| # | Name | What it proves | Base | Mutants it kills |
|---|---|---|---|---|
| P1 | `test_every_base_pair_is_kept_with_its_value_and_order` | each base pair present, same value, same relative order; additions tolerated | green | M1, M2, M3, M4, M5, M6, M12 |
| P2 | `test_eventtype_keeps_its_class_identity` | module, qualname, name, bases `(str, Enum)`, docstring, lookups, `str` equality and hash | green | M8, M9, M10, M11 |
| P3 | `test_a_member_prints_as_a_class_statement_member_does` | `repr`, `str`, `format`, f-string, JSON of a member equal a class-statement member's | green | M10 |
| P4 | `test_members_and_the_class_round_trip_through_pickle_and_copy` (6 protocols) | members and the class pickle by name; `copy`/`deepcopy` give the member | green | M8, M9 |
| D1 | `test_every_declaration_module_is_composed_exactly_once` | each module has one public class, each in `_DECLARATIONS` once | collection error | M6, M15 |
| D2 | `test_member_pairs_reads_upper_case_str_attributes_in_definition_order` | order kept, underscore names and docstring skipped | collection error | M12 (if applied inside `_member_pairs`) |
| D3 | `test_member_pairs_refuses_an_attribute_that_is_not_a_member_declaration` (2 cases) | lower-case name or non-`str` value -> `TypeError` naming class and attribute | collection error | M7 |
| D4 | `test_only_probos_events_names_the_declaration_package` | no module under `src/probos` but `events.py` imports or names the package | collection error | M13 |
| D5 | `test_the_declaration_modules_import_nothing` | the package's files have no import statement | collection error | M14 |

### Existing tests that must stay green (and why)

- `tests/test_events.py` (string identity `:48-70`, registry completeness `:401-442`: a regex over `src` for `_emit_event("...")` calls; the declaration modules hold no calls).
- `tests/test_ad1195_event_persistence_contract.py` (DECL-1 at `:451`: members against `DECLARATIONS`; `:419-432` imports `probos.events` in a subprocess with `PYTHONPATH` = `src`), `tests/test_ad1195_durable_event_seam.py` (`:332` count), `tests/test_ad1195_durable_producers.py` (`:32` `_ROUTED` from iteration; `:151-161` parses producer files, none of them `events.py`), `tests/test_ad1195_eventlog_pair_freeze.py` (`:334-338` scans every `src/probos` file for `.log(...)` calls; `:220-233` reads module-level string constants only; the declaration classes hold class-level assignments and no calls).
- `tests/test_ad1326_procedure_challenger.py:2391-2400`: counts `ast.Attribute`/`ast.Name` loads of `PROCEDURE_CHALLENGE_DECIDED`; the moved line is a `Name` store.
- `tests/test_ad1378_s2_lesson_service.py` (Section 4d), `tests/test_ad680_public_runtime_api.py:87-88` (annotation strings), `tests/test_hxi_events.py`, `tests/test_dispatch_wiring.py`.
- `tests/test_ad1270b_architecture_fitness.py`, `tests/test_ad1324_srp_layout.py` (Section 5).

## Focused command

```
d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1433_eventtype_preserved.py tests/test_ad1433_eventtype_declarations.py tests/test_events.py tests/test_ad1195_event_persistence_contract.py tests/test_ad1195_durable_event_seam.py tests/test_ad1195_durable_producers.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1378_s2_lesson_service.py tests/test_ad1326_procedure_challenger.py tests/test_ad680_public_runtime_api.py tests/test_hxi_events.py tests/test_dispatch_wiring.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py
```

Durations from `tests/fixtures/file_durations.json`: about 226 s for the 9 measured files (`ad1270b` 93.8, `ad1195_durable_event_seam` 69.7, `hxi_events` 41.6, `ad1195_eventlog_pair_freeze` 8.2, `ad680` 5.5, `dispatch_wiring` 3.9, `ad1195_durable_producers` 1.5, `ad1195_event_persistence_contract` 1.4, `events` 0.4). Not measured: `ad1378_s2_lesson_service`, `ad1326_procedure_challenger`, `ad1324_srp_layout`, the two new files.

## Mutation table (each mutant tied to its killer)

| ID | Mutant | Killer |
|---|---|---|
| M1 | delete the line `    NODE_START = "node_start"` from `cognition_training.py` (drop) | P1; also the import of `probos.events` (AD-1195 `assert_complete`, stale row) |
| M2 | rename `SPC_RULE_VIOLATED` to `SPC_RULE_BROKEN` in `cognition_training.py` (rename) | P1; also the import (stale and undeclared) |
| M3 | change the value `"spc_rule_violated"` to `"spc_rule_breached"` | P1 (the AD-1195 check reads names, so P1 is the one killer) |
| M4 | swap two adjacent member lines inside `crew.py` (reorder) | P1 |
| M5 | swap `CrewNames` and `CollectiveNames` in `_DECLARATIONS` (reorder of runs) | P1 |
| M6 | drop `ToolUseNames` from `_DECLARATIONS` | P1, D1; also the import (stale rows) |
| M7 | `_member_pairs` without the upper-case and `str` check | D3 |
| M8 | `module="probos.event_registry"` | P2, P4 |
| M9 | `qualname="Events"` | P2, P4 |
| M10 | `type=str` removed | P2, P3; also `tests/test_events.py::TestEnumStringIdentity` |
| M11 | the `EventType.__doc__` assignment removed | P2 |
| M12 | `EventType = Enum("EventType", sorted(_member_pairs(_DECLARATIONS)), ...)` | P1 |
| M13 | `src/probos/routers/hearing.py` gains `from probos.event_registry.cognition_training import CognitionTrainingNames` | D4 |
| M14 | `pipelines.py` gains `import os` | D5 |
| M15 | a new `src/probos/event_registry/extra.py` with `class ExtraNames:` holding `EXTRA_PROBE = "extra_probe"`, not added to `_DECLARATIONS` | D1 |

Run each against its named killer (M1, M2, M6: the named test and the import error both count) and record the result in the build report. The campaign of record is the one run on the files the build commits; a Builder or reviewer whose files have the same sha256 does not repeat it.

## Size, and how the reviewer verifies a move

- Diff: about +1,330 / -530 lines. Of the additions, about 500 are the moved member and comment lines, about 400 the generated pin, about 350 authored (Sections 2 headers, 3, 4b, 4c, 4d, 5, 6, 7). The 600-line guide is exceeded by the move and the generated pin; the authored part is under it. The move is not split across commits: the checker and its pins require the row and the split in one commit, and an intermediate tree with half the members moved would not import (AD-1195).
- The Builder proves the move with `move_check.py BASE` (each moved line byte-identical to its base line, member counts per module) and `members.py compare` (the full ordered list of pairs identical).
- The reviewer reruns both on the committed tree, regenerates the pin on BASE and compares it byte for byte, and reads the diff with `git diff --color-moved=dimmed-zebra BASE -- src/probos/events.py src/probos/event_registry/`: the member lines show as moved, and the new text is the module headers, the `__init__` docstring and Section 3's composer.

## Files other lanes edit often, and what a conflict looks like

- `src/probos/events.py` (the HXI lane and every lane that adds an event). A branch that inserted a member inside the class body conflicts with this change's deletion of that body. Resolution after this merges: put the new member line into the `event_registry` module that holds its neighbouring heading (or the module whose groups it joins), drop the class hunk, and keep the branch's `len(EventType)` pins and `event_persistence.py` row as they were; `tests/ad1433_eventtype_members.py` needs no edit (P1 tolerates additions). If such a branch merges first, this build merges main and restarts from Section 1 on the new BASE.
- `docs/development/architecture-baseline.yaml`, `tests/test_ad1324_srp_layout.py`, `tests/test_ad1270b_architecture_fitness.py`: a conflict on the sha or count pin; rerun `--update-baseline` and recompute (Section 5).
- `tests/test_ad1195_event_persistence_contract.py:606`, `tests/test_ad1195_durable_event_seam.py:332`: not edited here, so no conflict from this change.
- `PROGRESS.md`, `DECISIONS.md` (top insertions) and the ledger pair (regenerated).

## What the Captain sees

- Nothing at runtime: the same event names, values and order reach the HXI WebSocket, events.db and every consumer (the comparisons and P1 to P4).
- In an editor: an IDE or type checker that found `EventType.X` by reading the class statement does not find it in the composed class. Measured on a probe of the same composition (Revision 1; pyright 1.1.414): in standard mode each `EventType.X` is reported as an unknown attribute (`reportAttributeAccessIssue`, an error) and has the type Unknown; in off mode nothing is reported and the type is Any; an annotation `event_type: EventType` still resolves. Completion, hover and go-to-definition for members are lost. No type checker runs in CI (Absence A5).
- A lane that adds an event writes the member line in an `event_registry` module instead of `events.py`.

## What This Does NOT Change

- The call sites of `EventType`, `probos.event_persistence` (its tables and `assert_complete`), `probos.substrate.durable_events`, `ws_event_stream.py`, the typed event dataclasses in `events.py`.
- The HXI (`ui/`): it matches event strings it writes itself (Absence A2), and the strings are unchanged.
- The SRP threshold and the checker (`scripts/check_architecture_principles.py`).
- The two existing count pins of 394.

## Recorded, left for later

1. **Static analysis of the composed enum:** the loss is measured (What the Captain sees). A probe of one shape restored member resolution (pyright 1.1.414, standard mode: `EventType.X` is `Literal[EventType.X]`, one `reportMissingModuleSource` warning): `events.py` imports `EventType` from a generated stub module under `if TYPE_CHECKING:` and builds the enum in the `else:` branch, with a test that pins the stub's pairs against the runtime members. Not in this slice; it is the follow-up if the loss proves costly.
2. **A re-sort of members by domain:** it changes member order, which this slice keeps; it needs a decision that the order is not a contract (no reader of the order was found: `ROUTED_VALUES` is a frozenset, the AD-1195 tests sort), and a regenerated pin.
3. **Moving each member's AD-1195 row next to its declaration:** a different file and test contract.

## Tracking (exact text; ASCII; insert at the top of `PROGRESS.md`, above whatever entry is first at build time, and at the top of `DECISIONS.md` Era V, above its first `###` entry)

`PROGRESS.md`:
```
**AD-1433 (2026-12-17), #1991 -- EventType's members are declared per domain and composed into the one enum.**
- `probos.events.EventType` was one class statement spanning 508 lines on the base, above the 500-line SRP review trigger (`scripts/check_architecture_principles.py:187`), held as owned debt since AD-1378 S1 H4.
- Its member lines moved unchanged into seven declaration classes under `src/probos/event_registry/`, each one contiguous run of the former class body, and `probos.events` composes them in that order with the Enum functional API (`type=str`, `module` and `qualname` set). The build compared the ordered list of (name, value) pairs before and after and checked each moved line against its base line; tests pin the base pairs and their order, the class identity, how a member prints, pickling, and the import boundary of the new package.
- The `srp-size` row for `probos.events::EventType` is deleted; the count is back to 92 and the baseline sha pin moved with it.
- Not changed: the call sites of `EventType`, `probos.event_persistence`, the routing code and the HXI. An editor or type checker that found members by reading the class statement does not find them in the composed class (pyright 1.1.414, standard mode, reports each `EventType.X` as an unknown attribute; no type checker runs in CI).
- Tests: 9 new functions in two files and a generated pin of the base pairs; mutation: 15 rows, 12 killed by their named cases and three (a member dropped, a member renamed, a declaration class left out) by the import check that trips first; with that check switched off, the pairs test kills each of the three. Contract `prompts/ad-1433-eventtype-per-domain-declarations.md`.
```

`DECISIONS.md` (Era V):
```
### AD-1433 -- EventType is composed from per-domain declaration classes (2026-12-17, #1991)
- **The rule.** EventType members are declared in `src/probos/event_registry/`: one plain class per module, upper-case names bound to their event strings. `probos.events` composes the classes, in the order of `_DECLARATIONS`, into the one `EventType` with the Enum functional API (`type=str`, `module=__name__`, `qualname="EventType"`); a public attribute that is not an upper-case name bound to a str is a TypeError at import. Code imports `EventType` from `probos.events`; a test pins that no other module under `src/probos` imports the declarations. A new member goes into the module whose groups it joins, with its AD-1195 row in `event_persistence.py` as before.
- **Why.** The class statement spanned 508 lines, above the 500-line SRP trigger. An Enum that defines members cannot be subclassed, so mixins that carry members are not available; the functional API keeps one class, one identity per member, the member order and the call sites as they are.
- **Rejected.** Moving the call sites to per-domain enums (hundreds of files in src and tests, a diff that the other lanes' work would conflict with); one functional call holding every pair in `events.py` (it removes the class statement the gate measures and declares nothing per domain); filling the class namespace from inside a short class body (an implementation detail of the enum namespace, and no better for static analysis); per-domain enums composed into EventType (two enum identities per name).
```

AD ledger: regenerated, not hand-edited. These entries introduce AD-1433, so after the tracker commit the orchestrator regenerates `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` with `scripts/gen_ad_ledger.py` and commits the pair; `gen_ad_ledger.py --check` exits 0. The Builder does not touch the pair. The entry heads above carry none of the ledger's status words (`gen_ad_ledger.py:126-131`) in their first 120 characters.

Commit subjects (the repository form; tracker, commit and PR text scan clean for the substrings fix, clos and resolv in any case):
1. `#1991: the build prompt of the EventType per-domain declarations (Refs #1991)`
2. `#1991: EventType's members move into per-domain declaration classes composed in events.py (Refs #1991)` (Sections 2 to 6, with the generated pin; one commit, so the yaml row, both pins and the split land together)
3. `#1991: the tracker entries of the EventType per-domain declarations (Refs #1991)`
4. `#1991: the regenerated AD ledger pair for the EventType per-domain declarations (Refs #1991)`

PR title: `#1991: EventType's members are declared per domain and composed into the one enum (AD-1433)`

PR body:
```
Refs #1991

EventType's member lines move, unchanged, from one 508-line class statement in src/probos/events.py into seven declaration classes under src/probos/event_registry/, each one contiguous run of the former class body. probos.events composes them in that order with the Enum functional API (type=str, module and qualname set), so EventType.X, the string values, the member order, the bases (str, Enum), pickling and the AD-1195 import check read one composed class.

Evidence of a move: the ordered list of (name, value) pairs is identical before and after (build aid, output in the build report), and each moved line is byte-identical to its base line (`git diff --color-moved` shows them as moved). tests/test_ad1433_eventtype_preserved.py holds on the base and after; tests/test_ad1433_eventtype_declarations.py pins the composition and the import boundary of the new package.

The srp-size row for probos.events::EventType is deleted; the srp-size count goes from 93 to 92 and the baseline sha pin moves in the same commit.

For other lanes: a new event member now goes into the event_registry module whose groups it joins (and its AD-1195 row into event_persistence.py, as before). A branch that inserted a member into the old class body conflicts in events.py; move the line into the matching module.

Not changed: call sites, event_persistence, durable routing, the HXI. An editor or type checker that found members by reading the class statement does not find them in the composed class (pyright 1.1.414, standard mode, reports each EventType.X as an unknown attribute: 115 such errors in the three files that name the members most, counselor.py, workforce.py and decomposer.py, against none on the base; no type checker runs in CI).

Contract: prompts/ad-1433-eventtype-per-domain-declarations.md (AD-1433).

Size findings: <n> (filled in by the orchestrator from the review; `0` too)
```

## Acceptance Criteria

- [ ] Red-on-base check recorded: the preserved file green, the declarations file a collection error naming `probos.event_registry`.
- [ ] `members.py compare` prints `identical: N pairs` and `move_check.py BASE` prints seven `identical` lines (outputs in the build report).
- [ ] No class statement `EventType` in `src/probos/events.py`; seven declaration modules and `__init__.py` under `src/probos/event_registry/`, headers as fenced.
- [ ] `scripts/check_architecture_principles.py --check` exits 0; the yaml diff is the one eight-line row; srp-size `current` and `baseline` are 92; the sha pin matches the new yaml.
- [ ] The focused command passes at `-n 0`.
- [ ] Each mutant run against its named killer, result recorded. The tracker's "15 rows, each killed by its named case" is true only after this campaign; if a row survives, that line changes before the commit.
- [ ] Tracker text as given, ASCII, inserted above the first entry at build time; commit subjects and PR body as given.
- [ ] The AG-UI row of `docs/research/reference-projects.md` as in Section 8.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Diff Reviewer: properties to verify

1. Each line of the seven declaration modules below its class docstring is byte-identical to a line of `EventType`'s body on BASE, in the same order, and together they are that body without its inter-run blank line (rerun `move_check.py BASE`); no member line is edited, added or dropped by this commit.
2. `EventType` is built once, by `Enum("EventType", _member_pairs(_DECLARATIONS), module=__name__, qualname="EventType", type=str)`, and `_assert_persistence_complete(EventType.__members__)` is the next statement after the docstring assignment.
3. `_member_pairs` skips underscore names, raises `TypeError` for any other attribute that is not an upper-case name bound to a `str`, and keeps definition order; `_DECLARATIONS` lists the seven classes in the anchor order of Section 2.
4. The declaration modules import nothing; only `events.py` imports them.
5. `tests/ad1433_eventtype_members.py` equals the output of `members.py pin` on BASE, byte for byte.
6. `tests/test_ad1378_s2_lesson_service.py` changes only the exclusion at `:1734` and its inline reason; the yaml loses only the one row; the two pins change only as Section 5 states.
7. No file outside Sections 2 to 8's list changes in the Builder's commits.

## Verified Against Codebase (2026-12-17, tree `470eb988`)

Searches by ripgrep (the Grep tool) over the worktree; `git grep` is denied under the bridge.

```
grep -n "class EventType" src/probos/events.py
  22: class EventType(str, Enum):
grep -n "ESCALATION_EXHAUSTED\|# AD-1195\|_assert_persistence_complete" src/probos/events.py
  15: from probos.event_persistence import assert_complete as _assert_persistence_complete
  529:     ESCALATION_EXHAUSTED = "escalation_exhausted"
  532: # AD-1195: the import fails while a member is neither declared nor grandfathered.
  533: _assert_persistence_complete(EventType.__members__)
read src/probos/events.py:22-29, 60-65, 182-401, 505-536
  27-29: '    """', '', '    # Build pipeline'; 65: blank; 530-531: blank; 536: '# ----' (Base event banner)
grep -n "^    # " src/probos/events.py   (4-space headings, each anchor of Section 2 appears once)
  29 Build pipeline; 66 Ward Room; 182 AD-479: Federation hardening event types (Wave 91); 221 Communication register;
  273 AD-733-1: AttachmentStore retention telemetry.; 340 AD-802: DM pairing for channel-adapter inbound from unknown senders.;
  398 Pinned knowledge (AD-579a)
grep -n "SRP_MAX_BODY_LINES\|span = " scripts/check_architecture_principles.py
  187: SRP_MAX_BODY_LINES = 500
  559:                 span = (node.end_lineno or node.lineno) - node.lineno + 1
grep -n "source_commit" scripts/check_architecture_principles.py
  1131:         "source_commit": previous.get("source_commit", ""),
grep -n "unranked = " scripts/check_architecture_principles.py
  1062:     unranked = sorted(scan.top_level - set(layers))     (report only; layers at architecture-baseline.yaml:12-17)
grep -n -A8 "probos.events::EventType" docs/development/architecture-baseline.yaml
  691: key: probos.events::EventType ... 695: owner: AD-1378 ... 697: review_by: EventType split into per-domain declarations (#1991)
grep -n "ARCHITECTURE_BASELINE_SHA256" tests/test_ad1324_srp_layout.py
  44: ARCHITECTURE_BASELINE_SHA256 = "a315e2f411ea4f03b978bb1d651292df2e945db9fbb498616cec9a0891ee69ef"
  82:     assert hashlib.sha256(normalized).hexdigest() == ARCHITECTURE_BASELINE_SHA256
grep -n "93" tests/test_ad1270b_architecture_fitness.py
  1165:     # AD-1378 S1 H4 took it from 92 to 93: EventType re-crossed 500 lines.
  1168:         "current": 93,
  1169:         "baseline": 93,
grep -n "len(EventType)" tests
  tests/test_ad1195_durable_event_seam.py:332:    assert len(EventType) == 394
  tests/test_ad1195_event_persistence_contract.py:606:    assert len(EventType) == 394
grep -n "def assert_complete\|must not import" src/probos/event_persistence.py
  4: equality and pickling stay untouched. It must not import ``probos.events``:
  489: def assert_complete(member_names: Iterable[str]) -> None:
grep -n "ROUTED_VALUES\|EventType" src/probos/substrate/durable_events.py
  38: from probos.events import EventType
  59: ROUTED_VALUES: frozenset[str] = frozenset(m.value for m in EventType if is_routed(m.name))
  562:     if isinstance(member, EventType):
  566:     found = EventType.__members__.get(member)
grep -n 'rel in ("events.py"' tests/test_ad1378_s2_lesson_service.py
  1734:         if rel in ("events.py", "event_persistence.py"):  # the declarations: the enum member and its DURABLE row
grep -n "^SRC = " tests/test_ad1378_s2_lesson_service.py
  78: SRC = Path(__file__).resolve().parents[1] / "src" / "probos"
grep -n "PROCEDURE_CHALLENGE_DECIDED" tests/test_ad1326_procedure_challenger.py
  2391:     # (d) references to EventType.PROCEDURE_CHALLENGE_DECIDED (its definition in events.py is not a reference)
grep -n "ast.parse\|rglob" tests/test_ad1195_durable_producers.py tests/test_ad1195_eventlog_pair_freeze.py
  durable_producers.py:153 (parses _PRODUCER_FILES, :35-76, none is events.py); eventlog_pair_freeze.py:324, :337
grep -n "SMOKE_TEST_FILES" -A3 scripts/select_tests.py
  390: SMOKE_TEST_FILES ... 392: "tests/test_events.py",
grep -n "Selected gate status" .github/agents/orchestrator.agent.md
  181: - **Selected gate status (AD-1391 S5):** not in effect.
grep -n "requires-python" pyproject.toml ; grep -n "python-version" .github/workflows/ci.yml
  pyproject.toml:9: requires-python = ">=3.12" ; ci.yml:54: python-version: '3.12'
grep -n "events.py" docs/development/structure.md
  31: | `events.py`, `ws_event_stream.py` | Typed event registry and the HXI `/ws/events` stream |
grep -n "^/logs" .gitignore
  121: /logs/*
CPython 3.12 Lib/enum.py (fetched 2026-12-17): EnumType._create_: bases = (cls, ) if type is None else (type, cls);
  pairs consumed in order into classdict (an _EnumDict that records insertion order); module/qualname written into classdict;
  module None and not inferable -> _make_class_unpicklable. _EnumDict.update routes through __setitem__.
```

## Absence Verified (2026-12-17, tree `470eb988`)

```
A1 CLAIM: among the source scanners found, only test_ad1378_s2_lesson_service would count a declaration module as a naming site
   RUN:   rg -n '"events\.py"|probos/events' tests ; rg -n 'isinstance\(\w+, ast\.Constant\) and \w+\.value (in|==)' tests
   FOUND: test_ad1378_s2_lesson_service.py:1718,:1734 (member names and values: needs 4d); test_ad1195_eventlog_pair_freeze.py:389
          (path premise only); test_ad1378_s2_boundaries.py:53 (scans for store method names); test_ad1270_night_orders_recall.py:103
          (emit calls only); the rest compare unrelated literals
   HOLDS: for these searches. 81 test files call rglob("*.py"); they were not read one by one (Facts not verified, 2).
A2 CLAIM: no generated or mirrored list of event names outside Python
   RUN:   rg -l 'build_queue_item|hearing_mute_changed' . ; rg -n 'EventType|probos\.events' scripts ui/scripts ui/src/types .github
   FOUND: ui/src/store/useStore.ts, useHearingStore.ts, components and their tests (hand-written literals); no hit in the second search
   HOLDS: yes; the HXI writes its own strings, which this change keeps.
A3 CLAIM: nothing reads EventType's source or pickles it in src
   RUN:   rg -n 'getsource.*EventType|EventType.*getsource|pickle.*EventType|EventType\.__doc__|EventType\.__module__' src tests ;
          rg -n 'import pickle|pickle\.(dumps|loads)' src
   FOUND: none ; src/probos/voice/proposal.py:14 (a docstring mention)
   HOLDS: yes.
A4 CLAIM: EventType's class body has no methods or decorators
   RUN:   rg -n '^    (def |@|_[a-z_]+_ =)' src/probos/events.py
   FOUND: first hit :552 (BaseEvent.to_dict), after the class end :529
   HOLDS: yes.
A5 CLAIM: no type checker or linter runs in CI or pre-commit
   RUN:   rg -n 'mypy|pyright|pytype' pyproject.toml .pre-commit-config.yaml .github/workflows requirements*.txt ;
          rg -n 'line-length|\[tool\.ruff|ruff' pyproject.toml ruff.toml .github/workflows/ci.yml .pre-commit-config.yaml
   FOUND: none ; none
   HOLDS: yes.
A6 CLAIM: no probos.event_registry exists yet, and no test pins the srp-size key elsewhere
   RUN:   glob src/probos/event_registry/** ; glob src/probos/event* ; rg -n 'probos\.events::' tests scripts docs/development
   FOUND: none ; events.py, event_persistence.py ; architecture-baseline.yaml:691 only
   HOLDS: yes.
A7 CLAIM: no helper data file pattern collides; helper modules in tests/ exist
   RUN:   glob tests/*.{json,txt,yaml} ; rg -n 'from tests\.' tests/test_ad1195_durable_producers.py
   FOUND: none ; :29 from tests.test_ad1195_durable_event_seam import ... (and tests/bf934_world.py is a non-test helper)
   HOLDS: yes; testpaths = ["tests"] (pyproject.toml:182) and no python_files override, so tests/ad1433_eventtype_members.py is not collected.
```

## Prior Art and Blind Spots

Internal:
- AD-527 (`prompts/archive/ad-527-typed-event-system.md`) built the registry as one `str, Enum` for HXI string compatibility; kept (the composed class has the same bases).
- AD-1195 keyed persistence by member NAME in a stdlib leaf that does not import `probos.events` (`event_persistence.py:1-6`); that is what makes the composition invisible to the census. Absorbed: the import check stays the statement after the class is built.
- AD-1270 (#1324, modular owners) is the umbrella of this debt; AD-1355 S1 and AD-1378 S1 H4 are the row's history (`tests/test_ad1324_srp_layout.py:29-39`).

External (date used: 2026-12-17):
- Python Enum HOWTO, Functional API and Restricted Enum subclassing (https://docs.python.org/3.12/howto/enum.html): absorbed. Members cannot be inherited, and the functional API needs `module` (and `qualname` for protocol 4) to pickle by name.
- CPython 3.12 `Lib/enum.py` (https://raw.githubusercontent.com/python/cpython/3.12/Lib/enum.py): absorbed as evidence for bases and order (Solution table).
- pyright configuration defaults (https://github.com/microsoft/pyright/blob/main/docs/configuration.md): `reportAttributeAccessIssue` is "none" in off mode and "error" in basic and standard; `reportInvalidTypeForm` is "warning" in off mode. Recorded as the editor trade-off; deferred (Recorded, left for later, item 1).
- A combined-enum write-up (https://levelup.gitconnected.com/a-problem-with-combined-enum-in-python-c3e065597794) uses the same functional-API composition and warns about tooling; same trade-off, nothing new.
- AG-UI event model (https://docs.ag-ui.com/concepts/events): one `EventType` discriminator whose events are documented in categories (lifecycle, text message, tool call, state management, activity, special). Consistent with one enum whose declarations are grouped; nothing to adopt beyond that. Reference-projects row: AG-UI was "never" reviewed (overdue); examined here at "checked" depth.
- `aenum.extend_enum`: rejected (a new dependency to mutate an enum after creation).

Blind spots named:
1. Editors: member resolution for `EventType.X` from the class statement is lost (measured in Revision 1: What the Captain sees; the follow-up is item 1 above).
2. Open branches of other lanes that edit the class body conflict (Files other lanes edit often).
3. A lane may add a declaration module and not compose it: D1 catches it, and the AD-1195 check fails at import if the members have rows.
4. A member line added to the "wrong" module changes only its own position in the order; the pin tolerates it.
5. Source scanners that count any `src` file holding an event string: one found and updated (4d); others not read (Facts not verified).
6. The public-text scan's scope over moved source lines: some moved member names contain the scanned substrings (for example names ending in `_RESOLVED` or `_CLOSED`); they are moved, not written anew, and renaming them would change behaviour. If the scan rejects the commit for them, stop and report; do not rename.

## Revision 1, 2026-12-17 (the orchestrator, before the build; measured facts, one docs row and a text form; no design choice)

- **The editor effect is measured.** The drafting call could not run a type checker, so its text said "not measured". The orchestrator ran pyright 1.1.414 on a probe of the same composition: a functional `Enum(..., type=str)` built from pairs read off a plain class, next to a class-statement reference enum. In standard mode `Composed.X` is reported as `Cannot access attribute "X" for class "type[Composed]"` (`reportAttributeAccessIssue`) and typed Unknown, where the reference gives `Literal[Reference.X]`; in off mode nothing is reported and the type is Any; a parameter annotated with the composed class resolves in both modes. The same probe with `EventType` imported under `if TYPE_CHECKING:` from a stub module (a `.pyi` holding the class statement) and built by the functional call in the `else:` branch gave `Literal[EventType.X]` for each member and one `reportMissingModuleSource` warning, and the runtime path was unchanged. The four places that said "not measured" or "unmeasured" now state this, and item 1 of "Recorded, left for later" names the probed shape. The probe files are not committed.
- **The composition was run on the real data** before the build (outside the repository, on the 394 base members): the order, the values, `repr`, `str`, `format`, JSON, equality, hash, pickling at every protocol, `copy`, `deepcopy` and the assignment of `__doc__` all match the class statement.
- **The public-text scan** (blind spot 6) is the orchestrator's check of commit messages, the pull request body, comments and the tracker text for the substrings fix, clos and resolv. It does not read source files, so the moved member names are outside it and nothing is renamed.
- **Section 8** applies the reference-projects row that the drafting call left to its caller (it was allowed one file).
- **The PR body** starts with `Refs #1991` and carries a `Size findings:` line, as the pull request check requires; the closing generated-by line is dropped. Nothing else of it changes.

## Revision 2, 2026-12-17 (the orchestrator, after the phase B campaign; two wording corrections from measurements, no design choice)

- **The mutation line of the tracker said more than the campaign shows.** "15 rows, each killed by its named case" does not hold for M1 (a member dropped), M2 (a member renamed) and M6 (a declaration class dropped): under each, the import of `probos.events` fails first (the AD-1195 check lists the stale and undeclared names; under M6 a typed event's default also names a dropped member), so the named test cases are not collected. The campaign on the candidate: M3 to M5 and M7 to M14 and M15 are killed by their named cases (M10 also by five cases of the existing `TestEnumStringIdentity`), and M1, M2 and M6 by the import check. With the AD-1195 call turned into `None`, so that the import works, the same drop and rename are killed by the pairs test, and a class left out of the composition (`ChannelMemoryNames`, the one class whose absence leaves the import working, because every other class holds a member that a typed event's default names) by the pairs test and the composition test. The tracker line now says so.
- **The editor effect on the real tree.** The three files that name `EventType` members most (`counselor.py` 52, `workforce.py` 39, `decomposer.py` 25 accesses) report 115 `Cannot access attribute` errors for `type[EventType]` under pyright 1.1.414 in standard mode on the candidate, and none on the base (186 errors in all in the three files plus the probe file, against 70). A first run analysed nothing (pyright ignores absolute `include` paths), and a known-bad probe file now sits in every run so that a run that analyses nothing cannot read as clean. The PR body states the three numbers; the follow-up of item 1 under Recorded, left for later stands unchanged.
- **The tree-walking test files** (130 on the candidate: every test file that calls `rglob`, `os.walk`, `glob("**` or `glob.glob`): 6 of them are in the focused command, and the other 124 ran in one sweep: 8,146 passed and 52 skipped, none failed. This replaces the drafting call's "not read one by one" (Facts not verified, 2) with a run.
