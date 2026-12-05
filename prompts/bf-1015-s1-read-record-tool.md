# BF-1015 S1 (#1904 slice 1 of 3): `read_record`, a read-only DM tool that reads one Ship's Records entry whole, in sections

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05 -- read-only consult (b1015s1), saved by the orchestrator
**Status:** Ready to build. **Base:** main `4f7096f3` (BF-1013 S2 merged as PR #2060). **Amended by:** the orchestrator, 2026-12-05: the citations were drafted against main `152674fd` plus the S2 candidate `934a839e` and were checked again on `4f7096f3` before the Builder started (see "Re-verified on main `4f7096f3`" below). The S2-dependent ones are listed in their own block. Amended again after review round 1 (Section 10, decided by the Architect in consult b1015r1): Section 10 supersedes Sections 1, 6.1 and 7 where they differ. Amended after review round 2 (Section 11) and after the Linux CI failure of PR #2062 (Section 12, decided by the Architect in consult b1015brake): each supersedes the text it repairs.
**Number:** this is a slice of BF-1015, so no new number is allocated.
**Dependencies:** BF-1013 S2 (#1900) merged. That makes `LOOKUP_TOOL_IDS` exist (see the S2-dependent block).
**Estimated tests:** about 30 new, in `tests/test_bf1015_s1_read_record.py`. One existing pin test is edited.

---

## 1. Problem

A crew member in a DM cannot read one of her own Ship's Records entries in full. Live case, 2026-11-28: Ezri asked for `notebooks/Ezri/self-introspection-gap.md`, which is 1,251 characters. Her `oracle_query` calls returned the entry's first characters only, gave no sign that the text was cut, and gave no path. She then said she had no tool to read a notebook in a DM.

- No agentic tool reads a record by path. Every `read_entry(` caller lives outside `src/probos/tools/` (see Absence Verified, A1).
- `oracle_query` shows no record path. Its entries render as `format_inline()` plus the content (`cognitive/provenance.py:172-178`, `:197-199`; `tools/oracle_query_tool.py:154`). Only the passive perceive renderer prints the path (`cognitive/oracle_service.py:787-788`), and the agentic tool does not use that renderer. Because of this, Anvil's case ("a records search whose result names the path") cannot be met today.
- `RecordsStore.read_entry(path, reader_id, reader_department="")` (`knowledge/records_store.py:1490-1531`) already applies the access rules that are wanted here: containment through `_safe_path` (`:1887-1898`), classification, the reader scope, and BF-970's owner-only rule for a frontmatter that did not load (`:1514-1519`).

## 2. Solution

Add `read_record` (`src/probos/tools/read_record_tool.py`), a Tool-protocol class shaped like `OracleQueryTool`.

- It reads one entry by its records-relative path through `read_entry`.
- It also applies the records search's closed rule (`record_is_readable`), which can only narrow what is read.
- It returns the text after the frontmatter in sections of 4,000 characters. Each section opens with a header that gives its character range, the total, and either the exact next call or the fact that it reaches the end. This is the same shape `read_page` uses (BF-889).

Registration and offer:
- It is registered beside `oracle_query` under the same flag, the same six departments and the same rank grants.
- It is offered through the same department and rank gate (`_GATED_TOOL_IDS`).
- It is routine in the effect table, so BF-1013 S2 counts it as a lookup with no second edit.
- It is in the plan-mode read set.

`oracle_query` also changes: a records-tier entry now names its path on the line after its provenance marker, so an agent can pass a search result straight to `read_record`.

**Heavier designs rejected:**
- *A new `read_record_enabled` flag.* It would add a config field, a profile classification and a second switch for one half of one feature. The read is the second half of the records search, so one flag covers both.
- *Promoting `web_agents._text_section` / `_parse_offset` to a shared module.* That would edit `agents/utility/web_agents.py` for about 20 lines of logic. The tools layer would otherwise import private names from the agents layer. A local copy is kept, with the provenance noted.
- *Returning the frontmatter too.* That is more surface (types, sizes, control characters) for metadata. The body is the record. This is recorded as a limit.
- *A line-window reader (SWE-agent style).* `read_page`'s character offsets are what agents already copy back; one paging vocabulary is simpler.

## 3. Decisions

**(a) Tool contract.**
- Name: `read_record`.
- Params:
  - `path`: str, required, 1 to 256 characters.
  - `offset`: an int of 0 or more, at most 999,999,999. Also accepted: a string of 1 to 9 digits; an integral float; absent, `None` or blank, which mean 0. A bool, a negative number, other strings, lists and so on are refused with `INVALID_OFFSET`.
  - Any other key is refused by `refuse_undeclared_params`.
- Section size: `SECTION_CHARS = 4000`.
- Whole answer: at most `MAX_OUTPUT_CHARS = 5000`. That is below the agentic loop's shipped per-result bound of 6,000 (`config/system.yaml:2468`), so the loop's own `truncate_tool_output` returns the text unchanged (`agentic_loop.py:235`) and never cuts it silently. The tool also stays below the Oracle tool's own 6,000 cap. If an operator sets the bound below 5,000, the loop's elision marker states the cut. It is not silent, and it is recorded as a limit.
- Headers:
  - Whole record: `[read_record: characters 0 to N of N of the record at P. This is the whole record.]`
  - More to come: `... characters a to b of N ... More follows: call read_record again with the same path and offset=b to read the next section.]`
  - Last section: `... characters a to N of N ... This section reaches the end of the record.]`
- An empty record answers with an empty-record header when the offset is 0.
- An offset greater than 0 and at or past the end gets `PAST_END`.

**(b) Reader.**
- The reader comes from `context["agent_id"]`, which `ToolRegistry.check_and_invoke` stamps (`tools/registry.py:494`). It is resolved by BF-679's `make_reader_identity_resolver` (`oracle_service.py:85-134`) to the agent's callsign and its ontology department, the same pair `oracle_query`'s records tier and `publish_finding` use.
- The department is never taken from the call or from the context's `department`. Doing so could widen access beyond what the records search allows.
- An unresolved agent, a resolver that raises, or a malformed answer from the resolver reads as the anonymous reader `("", "")`, which gets ship and fleet documents only.
- A resolved reader id equal to `captain` (`read_entry`'s unrestricted reader, `records_store.py:106`) also reads as anonymous. No crew member holds that id, so the check fails closed.
- After `read_entry`, `record_is_readable(frontmatter, scope="fleet", reader_id=..., reader_department=...)` must also pass. This closes `read_entry`'s one looser case, documented at `records_store.py:195-202`: a `department` document with no `department` field is admitted to a reader who has no department.

**(c) Paths.**
- Accepted form: records-relative, exactly as `read_entry` and the search print it (`notebooks/Ezri/x.md`).
- Refused before the store is asked, with `INVALID_PATH`:
  - a non-str, blank, longer than 256, or not `isprintable()`;
  - containing `\` or `:` (drives, UNC paths, NTFS streams);
  - starting with `/`;
  - an empty part, or any part starting with `.` (covers `..`, `.git`, `.shiprecords.yaml`);
  - a first part of `_archived` in any case;
  - not ending in `.md` in any case.
- Missing file, refused by `read_entry`, refused by the post-check, `_safe_path` `ValueError` (a link escaping the repository), or any exception from the read: all return the same `NO_RECORD` text with the same empty metadata. That way the tool is no existence oracle for another agent's private notebook.
- The dot-part rule matters. `read_entry` reads `.git/logs/HEAD`, which has no frontmatter, as `ship` (`records_store.py:325-326`). Notebook commits are titled `"{callsign} notebook: {topic_slug}"` (`:1035`), so without the rule any crew member could list every private topic.

**(d) Registration and flag.**
- `_register_read_record_tool` in `startup/communication.py`, called right after `_register_oracle_query_tool` (`:842-846`).
- It reuses `agentic_tools.oracle_query_enabled` (`config_models/agentic.py:1033`, default False; `config/system.yaml:672` sets it to true). No field is added, so `check_config_profiles.py` and `check_config_facade.py` see nothing new.
- It needs `records_store`, `registry` and `ontology`, all three in scope at the call site (`:850-852`); if any is missing, it is not registered.
- Departments and ranks: the same six departments as `oracle_query`, with read from `ensign` upward.
- Effect tier: ROUTINE. It reads a store on the ship, and `_safe_path` confines it, not the operator read policy, so it is not in `READ_POLICY_TOOL_IDS`.
- It is added to the plan-mode set, to `_GATED_TOOL_IDS`, and to an offer block beside `oracle_query`.
- Prompt and self-knowledge texts:
  - Every `oracle_query` hit in `sub_tasks/analyze.py` (16), `sub_tasks/query.py`, `cognitive_agent.py` and `action_accounting.py:47` belongs to the AD-696 triage `intended_actions` vocabulary, not the agentic tool set.
  - `ACTION_TAGS` is pinned equal to that vocabulary (`tests/test_bf934_s3_intended_actions_ledger.py:235`), so `read_record` gets **no** entry there. Adding one would break the pin and mean nothing.
  - The agentic `oracle_query` description is frozen in the AD-1179 golden, so it is **not** edited either.
  - The agent learns about the path from `read_record`'s own description and from the new path line.

**(e) Census and pin tests.** See Section 6.2. Only `tests/test_ad1356_s2_tool_effect_table.py` needs an edit. The plan-mode census (`test_ad1156_plan_execute_mode.py:936-950`) picks up the new `read_record_ids = ["read_record"]` block through its regex and stays green only if Section 4 adds the id to `PLAN_MODE_TOOL_IDS`.

**(f) Tests.** See Section 6. Real `RecordsStore` on `tmp_path`, the real resolver, the real registry, the real executor.

**(g) Trackers.** See Section 7.

**(h) Anvil's read-before-write.** See Section 8.

**BF-1013 S2 interplay.** `LOOKUP_TOOL_IDS` is `ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS` (`cognitive/dm/earlier_lookup.py:42`), so adding `read_record` to `ROUTINE_TOOL_IDS` makes an earlier turn's `read_record` call count as a lookup for step 4m with no second edit. Test R21 pins it with one assertion. The this-turn guard (`assess_lookup_claim`, `cognitive/dm/lookup_claim.py:191-200`) already abstains on any attempted call, `read_record` included.

---

## Section 1: New file `src/probos/tools/read_record_tool.py`

```python
"""BF-1015 S1 (#1904): ``read_record``, one Ship's Records entry read whole, by path, in bounded sections.

A crew member in a DM could search Ship's Records (``oracle_query``) but could not read an entry whole: the search shows
the first characters of each entry, and no agentic tool read a record by path (#1904; Ezri, 2026-11-28).

DD-1 Access is ``RecordsStore.read_entry``'s: its containment (``_safe_path``), classification rules, reader scope and
BF-970's rule for a frontmatter that did not load apply unchanged. The tool then applies ``record_is_readable`` (BF-679),
the records search's rule, to the frontmatter it got back. That rule is never looser than ``read_entry`` and closes the
one case where ``read_entry`` is looser: a ``department`` document with no ``department`` field, read by a reader with no
department. The tool reads nothing ``read_entry`` refuses.

DD-2 The reader is the calling agent as BF-679's resolver names it: its callsign and ontology department, as
``oracle_query``'s records tier and ``publish_finding`` resolve it. An agent the resolver cannot name, and one it names
``captain`` (``read_entry``'s unrestricted reader, which no crew member is), read as the anonymous reader: ship and fleet
documents only. The department never comes from the call.

DD-3 One answer for no record: a path naming no file, a document the reader may not read, a path ``_safe_path`` refuses
and a read that raised all get :data:`NO_RECORD`, so the tool does not tell an agent whether another agent's private entry
exists. A path of the wrong shape is refused before the store is asked (:func:`_record_path`).

DD-4 Bounded and stated, as ``read_page`` (BF-889): the text after the frontmatter comes in sections of
:data:`SECTION_CHARS`; each answer opens with the characters it holds, the total, and the next call or the end. An answer
is at most :data:`MAX_OUTPUT_CHARS`, below the agentic loop's shipped per-result bound (6,000), so the loop never cuts it.
``_parse_offset`` mirrors ``agents/utility/web_agents._parse_offset`` (the tools layer does not import the agents layer).

DD-5 Every string this module authors is checked against ``decomposer._CAPABILITY_GAP_RE`` in the tests.

DD-6 Read-only: ``ToolPermission.READ``; no write path.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any

from probos.knowledge.records_store import record_is_readable
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

logger = logging.getLogger(__name__)

TOOL_ID = "read_record"
#: Characters of record text per answer. With the longest header it fits MAX_OUTPUT_CHARS (a test computes it).
SECTION_CHARS = 4000
#: An answer at most. Below ``agentic_loop.tool_result_max_chars`` as shipped (6,000; a test reads system.yaml).
MAX_OUTPUT_CHARS = 5000
MAX_PATH_CHARS = 256
_MAX_OFFSET = 999_999_999
_OFFSET_RE = re.compile(r"[0-9]{1,9}")
#: ``read_entry``'s unrestricted reader id (``records_store._UNRESTRICTED_READER``; a test holds the two equal).
_UNRESTRICTED_READER = "captain"
_ANONYMOUS: tuple[str, str] = ("", "")

ReaderResolver = Callable[[str], tuple[str, str]]

_HEADER_WHOLE = "[read_record: characters 0 to {total} of {total} of the record at {path}. This is the whole record.]"
_HEADER_MORE = (
    "[read_record: characters {start} to {end} of {total} of the record at {path}. More follows: call read_record "
    "again with the same path and offset={end} to read the next section.]"
)
_HEADER_END = (
    "[read_record: characters {start} to {end} of {total} of the record at {path}. This section reaches the end of "
    "the record.]"
)
_HEADER_EMPTY = "[read_record: the record at {path} has no text after its frontmatter (0 characters).]"

NO_RECORD = (
    "read_record: no record at {path} is open to you. The path is relative to Ship's Records, as an oracle_query "
    "entry names it (for example notebooks/<callsign>/<topic>.md). Check it, or search with oracle_query."
)
INVALID_PATH = (
    "read_record: path must name one Ship's Records entry relative to the records root: parts joined by /, ending "
    "in .md, with no ':' and no part that starts with a dot, and nothing under _archived. For example "
    "notebooks/<callsign>/<topic>.md, as an oracle_query entry names it."
)
INVALID_OFFSET = "read_record: offset must be a whole number of 0 or more. Leave it out to read from the start."
PAST_END = (
    "read_record: offset={offset} is at or past the end of the record at {path} ({total} characters). Use an "
    "offset from the last section's header, or leave it out to read from the start."
)


def _record_path(raw: object) -> str | None:
    """The records-relative path ``raw`` names, or None when its shape is refused (DD-3)."""
    if type(raw) is not str:
        return None
    path = raw.strip()
    if not path or len(path) > MAX_PATH_CHARS or not path.isprintable():
        return None
    if "\\" in path or ":" in path or path.startswith("/"):
        return None
    parts = path.split("/")
    if any(not part or part.startswith(".") for part in parts):
        return None
    if parts[0].lower() == "_archived" or not path.lower().endswith(".md"):
        return None
    return path


def _parse_offset(raw: object) -> int | None:
    """``offset`` in characters, >= 0; absent or blank is 0; anything else that is not a whole number is None."""
    if raw is None:
        return 0
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if 0 <= raw <= _MAX_OFFSET else None
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() and 0 <= raw <= _MAX_OFFSET else None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return 0
        if _OFFSET_RE.fullmatch(stripped):
            return int(stripped)
    return None


def _header(path: str, start: int, end: int, total: int) -> str:
    if total == 0:
        return _HEADER_EMPTY.format(path=path)
    if start == 0 and end >= total:
        return _HEADER_WHOLE.format(path=path, total=total)
    if end < total:
        return _HEADER_MORE.format(path=path, start=start, end=end, total=total)
    return _HEADER_END.format(path=path, start=start, end=end, total=total)


def _elapsed(started: float) -> float:
    return (time.monotonic() - started) * 1000.0


class ReadRecordTool:
    """Read-only, sectioned read of one Ship's Records entry. Satisfies the AD-423a ``Tool`` protocol structurally.

    Constructed with the records store and BF-679's reader resolver (constructor injection), as ``PublishFindingTool``.
    """

    def __init__(self, *, records_store: Any, reader_resolver: ReaderResolver) -> None:
        self._records = records_store
        self._resolve_reader = reader_resolver

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Read Record"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return (
            "Read one Ship's Records entry whole, by its path relative to the records root, for example "
            "notebooks/<callsign>/<topic>.md. An oracle_query entry from Ship's Records names its path. Read-only. "
            f"Text comes back in sections of {SECTION_CHARS:,} characters; each section opens with a line giving the "
            "characters it holds and the total, and either the call for the next section or that it is the end. "
            "You read what Ship's Records lets you read: your own entries, your department's, and the ship's."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["path"],
            "properties": {
                "path": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_PATH_CHARS,
                    "description": "The entry's path relative to Ship's Records, e.g. notebooks/<callsign>/<topic>.md.",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Where to start, in characters of the entry's text; take it from the last header.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {
            "type": "string",
            "description": "A header line giving the section's characters and the total, then the section's text.",
        }

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        started = time.monotonic()
        undeclared = refuse_undeclared_params(self, params)
        if undeclared is not None:
            return undeclared
        raw = params if type(params) is dict else {}
        path = _record_path(raw.get("path"))
        if path is None:
            return ToolResult(error=INVALID_PATH, duration_ms=_elapsed(started))
        offset = _parse_offset(raw.get("offset"))
        if offset is None:
            return ToolResult(error=INVALID_OFFSET, duration_ms=_elapsed(started))
        reader_id, reader_department = self._reader(context)
        text = await self._readable_text(path, reader_id, reader_department)
        if text is None:
            return ToolResult(error=NO_RECORD.format(path=path), duration_ms=_elapsed(started))
        total = len(text)
        if offset > 0 and offset >= total:
            return ToolResult(
                error=PAST_END.format(offset=offset, path=path, total=total), duration_ms=_elapsed(started),
            )
        end = min(offset + SECTION_CHARS, total)
        header = _header(path, offset, end, total)
        output = f"{header}\n\n{text[offset:end]}" if total else header
        return ToolResult(
            output=output, duration_ms=_elapsed(started), metadata={"start": offset, "end": end, "total": total},
        )

    def _reader(self, context: Any) -> tuple[str, str]:
        """DD-2: (reader_id, reader_department) for the calling agent; the anonymous reader when it cannot be named."""
        agent_id = context.get("agent_id") if type(context) is dict else None
        if type(agent_id) is not str or not agent_id:
            return _ANONYMOUS
        try:
            resolved = self._resolve_reader(agent_id)
        except Exception:
            logger.warning(
                "BF-1015: records reader resolution raised for agent %s; read_record reads as the anonymous reader",
                agent_id, exc_info=True,
            )
            return _ANONYMOUS
        if type(resolved) is not tuple or len(resolved) != 2:
            return _ANONYMOUS
        reader_id, reader_department = resolved
        if type(reader_id) is not str or type(reader_department) is not str or not reader_id:
            return _ANONYMOUS
        if reader_id == _UNRESTRICTED_READER:
            logger.warning(
                "BF-1015: agent %s resolved to the unrestricted records reader; read_record reads as the anonymous "
                "reader", agent_id,
            )
            return _ANONYMOUS
        return reader_id, reader_department

    async def _readable_text(self, path: str, reader_id: str, reader_department: str) -> str | None:
        """DD-1, DD-3: the entry's text when this reader may read it, else None (one answer for every refusal)."""
        try:
            entry = await self._records.read_entry(path, reader_id, reader_department)
        except Exception:
            logger.warning(
                "BF-1015: read_record could not read %s for reader %r; answered as no record", path, reader_id,
                exc_info=True,
            )
            return None
        if type(entry) is not dict:
            return None
        frontmatter = entry.get("frontmatter")
        content = entry.get("content")
        if not isinstance(frontmatter, dict) or type(content) is not str:
            return None
        if not record_is_readable(
            frontmatter, scope="fleet", reader_id=reader_id, reader_department=reader_department,
        ):
            return None
        return content
```

## Section 2: Registration (`src/probos/startup/communication.py`) and the flag's comments

2a. Insert the registrar between `_register_oracle_query_tool` and `_register_publish_finding_tool`:

SEARCH:
```python
        default_permissions={
            "ensign": "read",
            "lieutenant": "read",
            "commander": "read",
            "senior_officer": "read",
        },
    )


def _register_publish_finding_tool(
```
REPLACE:
```python
        default_permissions={
            "ensign": "read",
            "lieutenant": "read",
            "commander": "read",
            "senior_officer": "read",
        },
    )


def _register_read_record_tool(
    *,
    tool_registry: "ToolRegistry",
    enabled: bool,
    records_store: Any,
    registry: "AgentRegistry",
    ontology: Any,
) -> None:
    """BF-1015 S1 (#1904): register ``read_record`` beside ``oracle_query`` (default-OFF; the same flag).

    The read half of a records search: ``oracle_query`` names a records entry's path and ``read_record`` reads it whole,
    so one flag offers both. The same six departments and rank grants as ``oracle_query`` (read from ``ensign``
    upward). The reader resolver is BF-679's
    :func:`probos.cognitive.oracle_service.make_reader_identity_resolver`, as ``publish_finding`` uses it. Without a
    records store, an agent registry or an ontology there is nothing to read or no reader to name, so it is skipped.
    """
    if (
        not enabled
        or records_store is None
        or registry is None
        or ontology is None
        or tool_registry.get("read_record") is not None
    ):
        return
    from probos.cognitive.oracle_service import make_reader_identity_resolver
    from probos.tools.read_record_tool import ReadRecordTool

    tool_registry.register(
        ReadRecordTool(
            records_store=records_store,
            reader_resolver=make_reader_identity_resolver(registry=registry, ontology=ontology),
        ),
        provider="records",
        tags=["read_record", "records", "knowledge", "read_only"],
        allowed_departments=("engineering", "science", "medical", "security", "operations", "bridge"),
        default_permissions={
            "ensign": "read",
            "lieutenant": "read",
            "commander": "read",
            "senior_officer": "read",
        },
    )


def _register_publish_finding_tool(
```
(The SEARCH anchor also occurs inside `_register_event_log_query_tool`? No. That function grants `"ensign": "none"` (`:75-80`), so the anchor is unique because it ends with the `def _register_publish_finding_tool(` line.)

2b. Call site:

SEARCH:
```python
    _register_oracle_query_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_tools.oracle_query_enabled,
        oracle=oracle,
    )
```
REPLACE:
```python
    _register_oracle_query_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_tools.oracle_query_enabled,
        oracle=oracle,
    )
    _register_read_record_tool(  # BF-1015 S1: the read half of the records search, under the same flag
        tool_registry=tool_registry,
        enabled=config.agentic_tools.oracle_query_enabled,
        records_store=records_store,
        registry=registry,
        ontology=ontology,
    )
```

2c. `src/probos/config_models/agentic.py:1033`. This changes a comment only; the field is unchanged.

SEARCH: `    oracle_query_enabled: bool = False  # AD-1139`
REPLACE: `    oracle_query_enabled: bool = False  # AD-1139; also registers read_record (BF-1015 S1)`

2d. `config/system.yaml`. This adds a comment only, with no value change.

SEARCH:
```yaml
  # carried inline so results arrive explained rather than just appearing.
  oracle_query_enabled: true
```
REPLACE:
```yaml
  # carried inline so results arrive explained rather than just appearing.
  # BF-1015 S1: the same flag registers read_record, which reads one entry whole by path.
  oracle_query_enabled: true
```

## Section 3: The offer and the gate (`src/probos/cognitive/agentic_dispatch.py`)

3a. `_GATED_TOOL_IDS` (`:151-156`):

SEARCH:
```python
_GATED_TOOL_IDS = frozenset(
    {
        "event_log_query", "oracle_query", "publish_finding",
        "discover_work_items", "claim_work_item",
    }
)
```
REPLACE:
```python
_GATED_TOOL_IDS = frozenset(
    {
        "event_log_query", "oracle_query", "publish_finding",
        "discover_work_items", "claim_work_item",
        "read_record",  # BF-1015 S1
    }
)
```

3b. Offer block, after the `oracle_query` block (`:3662-3671`):

SEARCH:
```python
        oracle_ids: list[str] = []
        if registry is not None and registry.get("oracle_query") is not None:
            if registry.check_permission(
                agent_id,
                "oracle_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                oracle_ids = ["oracle_query"]
```
REPLACE:
```python
        oracle_ids: list[str] = []
        if registry is not None and registry.get("oracle_query") is not None:
            if registry.check_permission(
                agent_id,
                "oracle_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                oracle_ids = ["oracle_query"]

        # BF-1015 S1 (#1904): offer the whole-record reader when startup registered it (the oracle_query flag).
        # Read-only; permission-checked like oracle_query, so a denied agent does not see it.
        read_record_ids: list[str] = []
        if registry is not None and registry.get("read_record") is not None:
            if registry.check_permission(
                agent_id,
                "read_record",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                read_record_ids = ["read_record"]
```

3c. The offered list (`:3791`):

SEARCH: `                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids,`
REPLACE: `                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids, *read_record_ids,`

## Section 4: Effect table and plan-mode set

4a. `src/probos/tools/effect_tiers.py:29-35`:

SEARCH:
```python
#: Routine: each reads and stays on the ship. The ten tools agent work called directly before
#: AD-1356 S2, and three code readers.
ROUTINE_TOOL_IDS: Final[frozenset[str]] = frozenset({
    "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill",
    "work_item_status", "read_owned_steps", "recall_artifact", "message_receipts", "load_tools",
    "codebase_query", "codebase_read_source", "read_file",
})
```
REPLACE:
```python
#: Routine: each reads and stays on the ship. The ten tools agent work called directly before
#: AD-1356 S2, three code readers, and read_record (BF-1015 S1: one Ship's Records entry, through
#: ``RecordsStore.read_entry``, confined by the store and not by the read policy).
ROUTINE_TOOL_IDS: Final[frozenset[str]] = frozenset({
    "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill",
    "work_item_status", "read_owned_steps", "recall_artifact", "message_receipts", "load_tools",
    "codebase_query", "codebase_read_source", "read_file",
    "read_record",
})
```

4b. `src/probos/cognitive/agent_mode.py:76-83`:

SEARCH:
```python
    "recall_artifact",
    "oracle_query",
    "self_query",
```
REPLACE:
```python
    "recall_artifact",
    "oracle_query",
    "read_record",  # BF-1015 S1: reads one Ship's Records entry; no write path
    "self_query",
```

## Section 5: `oracle_query` names a records entry's path (`src/probos/tools/oracle_query_tool.py`)

5a. Insert the helpers after `_cap_entry`:

SEARCH:
```python
    if len(rendered) <= _MAX_ENTRY_CHARS:
        return rendered
    keep = _MAX_ENTRY_CHARS - len(_ENTRY_ELISION)
    return rendered[:keep] + _ENTRY_ELISION
```
REPLACE:
```python
    if len(rendered) <= _MAX_ENTRY_CHARS:
        return rendered
    keep = _MAX_ENTRY_CHARS - len(_ENTRY_ELISION)
    return rendered[:keep] + _ENTRY_ELISION


# BF-1015 S1 (#1904): a records entry names its path on its own line after the provenance marker, so the agent can
# read the whole entry with read_record. Records tier only; a path that is not a printable str of at most
# _MAX_PATH_LINE_CHARS characters is left out. The marker line is unchanged.
_MAX_PATH_LINE_CHARS = 256


def _record_path_line(envelope: Any) -> str:
    """``(record path: <path>)`` for a records-tier envelope that carries a usable path, else ""."""
    tag = getattr(envelope, "tag", None)
    if getattr(tag, "source_tier", None) != "records":
        return ""
    metadata = getattr(tag, "metadata", None)
    path = metadata.get("path") if isinstance(metadata, dict) else None
    if type(path) is not str or not path or len(path) > _MAX_PATH_LINE_CHARS or not path.isprintable():
        return ""
    return f"(record path: {path})"


def _entry_text(envelope: Any) -> str:
    """The envelope as ``render()`` gives it, with a records entry's path line after its marker (BF-1015 S1)."""
    line = _record_path_line(envelope)
    if not line:
        return envelope.render()
    return f"{envelope.tag.format_inline()}\n{line}\n{envelope.content}"
```

5b. In `_render`:

SEARCH: `        candidate = f"{out}\n{_cap_entry(envelope.render())}\n"`
REPLACE: `        candidate = f"{out}\n{_cap_entry(_entry_text(envelope))}\n"`

Do NOT edit `OracleQueryTool.description` (frozen in `tests/fixtures/ad1179_tool_definition_golden.json`) or `_ORACLE_DISPOSITION`.

## Section 6: Tests

### 6.1 New file `tests/test_bf1015_s1_read_record.py`

Fixtures:
- A real `RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))` with `await store.initialize()`, as `tests/test_bf949_notebook_reader_identity.py:48-51` builds it.
- A real resolver: `make_reader_identity_resolver(registry=_FakeRegistry([...]), ontology=_FakeOntology({...}))`, with the fakes imported from `tests.test_bf679_oracle_records_reader_identity`. Agents:

| Agent id | Callsign | Type | Department |
|---|---|---|---|
| `agent-ezri` | Ezri | counselor | medical |
| `agent-bravo` | Bravo | engineer | engineering |
| `agent-zephyr` | Zephyr | scientist | science |
| `agent-anvil` | Anvil | engineer | engineering |
| `agent-drift` | Drift | drifter | none (ontology returns None) |
| `agent-cap` | captain | sentinel | science |

- Import `probos.tools.read_record_tool` inside a helper (not at module top), so the file collects on the unfixed code and each test fails on its own.
- A body passed to `write_notebook` must have no leading or trailing whitespace, because `_load_document` strips the body (`records_store.py:328`). Each test asserts the premise `read_entry(...)["content"] == body` as the owner.

| # | Test | Asserts |
|---|---|---|
| R1 | `test_ezri_reads_her_1251_character_entry_whole_in_one_call` | `notebooks/Ezri/self-introspection-gap.md`, private, body exactly 1,251 chars ending `EZRI-TAIL`. Output == `_HEADER_WHOLE` formatted + `"\n\n"` + body; metadata `{"start": 0, "end": 1251, "total": 1251}`. |
| R2 | `test_a_long_entry_walks_to_the_end_by_the_offsets_its_headers_give` | Body of 9,500 chars of position-coded text. Follow `offset=(\d+)` from each header: 3 calls, headers MORE, MORE, END with exact numbers 0-4000, 4000-8000, 8000-9500; concatenated sections == body. |
| R3 | `test_a_digit_string_offset_reads_the_same_section` | `"4000"` and `4000.0` give the same output as `4000`. |
| R4 | `test_another_agents_private_notebook_answers_as_a_missing_path` | Zephyr reads `notebooks/Bravo/reactor-notes.md` (premise: Bravo reads it, and it holds a secret) and `notebooks/Bravo/absent.md`. Each error == `NO_RECORD.format(path=...)`; metadata == `{}`; the secret is in no output, error or log record. |
| R5 | `test_a_department_document_is_refused_to_another_department` | `write_entry(author="Carol", path="reports/eng-brief.md", classification="department", department="engineering")`: Bravo (engineering) reads it; Zephyr (science) gets `NO_RECORD`. Also: Zephyr's context carries `department="engineering"` and is still refused (the department comes only from the resolver). |
| R6 | `test_a_reader_with_no_department_gets_no_department_document_without_a_department_field` | `reports/loose.md`, classification department, no department field. Premise: `read_entry("reports/loose.md", "Drift", "")` returns it. `read_record` as `agent-drift` gets `NO_RECORD`. |
| R7 | `test_an_unparsed_frontmatter_is_private_to_its_owner` | Raw file `notebooks/Bravo/broken.md` with frontmatter `key: [unclosed`. Premise: `records_store._load_document(raw)[2] is True`. Zephyr gets `NO_RECORD`; Bravo reads the body whole. |
| R8 | `test_an_agent_resolved_to_the_unrestricted_reader_reads_as_anonymous` | `agent-cap` (resolves to `captain`): Bravo's private notebook gets `NO_RECORD`; a `ship` report is read. WARNING logged. |
| R9 | `test_an_unresolvable_caller_reads_as_anonymous` | Context `None`, `{}`, `{"agent_id": ""}`, an unknown id, a resolver that raises, and one returning `"x"` or `("a", None)`: Ezri's private entry gets `NO_RECORD` and a ship report is read. |
| R10 | `test_a_path_of_the_wrong_shape_is_refused_before_the_store_is_asked` | Counting wrapper store. Each of `""`, `"  "`, `"/etc/passwd"`, `"C:/Windows/win.ini"`, `"\\\\srv\\share\\x.md"`, `"notebooks\\Ezri\\x.md"`, `"../out.md"`, `"notebooks/../../x.md"`, `"./notebooks/x.md"`, `".git/logs/HEAD"`, `"notebooks/.drafts/x.md"` (that file exists, with no frontmatter), `"_archived/notebooks/Ezri/x.md"`, `"_ARCHIVED/x.md"`, `"notebooks/Ezri/x.yaml"`, `"notebooks/Ezri/x.md:s"`, `"notebooks//x.md"`, `"notebooks/Ezri/"`, `"a"*253+".md"` (257 chars), `"notebooks/Ezri/x\n.md"`, `42`, `None`, `["notebooks/x.md"]`, missing key: error == `INVALID_PATH`, and `read_entry` call count == 0. A valid 256-char path is asked of the store. |
| R11 | `test_a_read_that_raises_answers_as_no_record` | A store whose `read_entry` raises `OSError`, `ValueError` or `UnicodeDecodeError`, and a real store where `notebooks/Ezri/dir.md` is a directory: `NO_RECORD`, no exception, and a WARNING containing `BF-1015`. |
| R12 | `test_bad_offsets_are_refused_and_past_the_end_is_stated` | `-1`, `True`, `1.5`, `"abc"`, `"-5"`, `"1e3"`, `[4000]`, `10**10`, `float("inf")` give `INVALID_OFFSET`. On Ezri's entry, `1251` and `5000` give `PAST_END` with total 1251. On an empty-body entry, offset 0 gives the `_HEADER_EMPTY` output and offset 1 gives `PAST_END`. |
| R13 | `test_an_undeclared_parameter_is_refused` | `{"path": ..., "limit": 10}` returns `refuse_undeclared_params`'s error and the store is not asked. |
| R14 | `test_every_answer_fits_the_loops_bound_untouched` | `yaml.safe_load(config/system.yaml)["agentic_loop"]["tool_result_max_chars"] >= MAX_OUTPUT_CHARS`. The longest header (`_HEADER_MORE` with a 256-char path and 9-digit numbers) + 2 + `SECTION_CHARS` <= `MAX_OUTPUT_CHARS`. A real MORE section at a 256-char path has `len <= MAX_OUTPUT_CHARS`, and `truncate_tool_output(out, max_chars=6000) is out`. |
| R15 | `test_authored_strings_do_not_read_as_a_capability_gap` | Every header, error, description and schema description, formatted with a sample path, has `_CAPABILITY_GAP_RE.search(...) is None`. |
| R16 | `test_registration_needs_the_flag_a_store_a_registry_and_an_ontology` | Real `ToolRegistry` plus `ToolPermissionStore`. `enabled=False`, and each of `records_store` / `registry` / `ontology` set to None, leave `get("read_record") is None`. Enabled with all three: registered once (a second call is a no-op); `check_permission(..., READ)` is True for the six departments x four ranks and False for `hospitality`. `AgenticToolsConfig().oracle_query_enabled is False`. |
| R17 | `test_the_loop_offers_read_record_and_the_entry_reaches_the_next_turn` | `WorkItemAgenticExecutor` with `_agentic_runtime` (from `tests.test_ad1139_oracle_query_tool`) and a scripted LLM that calls `read_record` with Ezri's path, as `agent-ezri`, department medical, rank ensign. `"read_record"` is in the offered names; `EZRI-TAIL` is in `llm.requests[1].prompt`; `denied_tools == []`. This test crosses the seam. |
| R18 | `test_a_captain_grant_does_not_route_around_the_department_gate` | As `test_ad1139...:694-725`, with a grant of `read_record` to `civilian-1` in `hospitality`: `llm.requests[0].tools == []`. |
| R19 | `test_oracle_query_names_a_records_entrys_path_on_its_own_line` | `OracleQueryTool` over a scripted Oracle. A records result with `metadata={"path": "notebooks/Ezri/x.md"}` renders the marker line unchanged, then `(record path: notebooks/Ezri/x.md)`, then the content. An archive result with a `path` key gets no line. A records path that is non-str, `""`, 257 chars, or holds `\n` gets no line. `_entry_text(e).replace(line + "\n", "", 1) == e.render()`. |
| R20 | `test_anvil_finds_his_entry_by_search_and_reads_it_whole_in_the_same_turn` | Real `RecordsStore` holding Anvil's 2,000-char private notebook about `plasma conduit resonance`, ending `ANVIL-TAIL`. Real `OracleService(records_store=store, reader_identity_resolver=resolver)` (`test_bf679...:156-168`). `OracleQueryTool(...).invoke({"query": "plasma conduit resonance", "kind": "records"}, {"agent_id": "agent-anvil"})`: premise `ANVIL-TAIL` not in the output; parse `(record path: (\S+))`; `read_record` with that path, same context, returns the whole body including `ANVIL-TAIL`. |
| R21 | `test_read_record_is_a_routine_lookup_and_a_plan_mode_read` | `tool_tier("read_record", reads_confined=False) == TIER_ROUTINE`; `"read_record"` is in `PLAN_MODE_TOOL_IDS`, `_GATED_TOOL_IDS` and `LOOKUP_TOOL_IDS` (imported inside the test from `probos.cognitive.dm.earlier_lookup`). |
| R22 | `test_the_unrestricted_reader_id_matches_the_store` | `read_record_tool._UNRESTRICTED_READER == records_store._UNRESTRICTED_READER`. |

**B1, on the unfixed code:**
- R1-R18 and R20-R22 fail with `ModuleNotFoundError: probos.tools.read_record_tool`, raised from the in-test import.
- R19 fails its assertion: no path line.
- The edited ET1 (6.2) fails its assertion.
- R6's and R7's premises pass on the base. Their refusals are what fail.

**Mutation table.** The Builder runs it once, against the final tree, and records it as the campaign of record: the base sha and the sha256 of each of the 5 source files. Every mutant must be killed by the named test.

| M | Mutant | Killed by |
|---|---|---|
| M1 | Delete the `record_is_readable` post-check | R6 |
| M2 | Delete the `_UNRESTRICTED_READER` branch | R8 |
| M3 | Take `reader_department` from `context["department"]` | R5 (second half) |
| M4 | Return a distinct error when `read_entry` returns None | R4 |
| M5 | Remove the `try` around `read_entry` | R11 |
| M6 | Drop the dot-part rule | R10 (`.drafts`) |
| M7 | Drop the `_archived` rule | R10 |
| M8 | `end = min(offset + SECTION_CHARS - 1, total)` | R2 |
| M9 | Header next offset `end + 1` | R2 |
| M10 | `offset > total` instead of `>=` | R12 |
| M11 | Clamp negative offsets to 0 | R12 |
| M12 | Accept bool as int | R12 |
| M13 | `SECTION_CHARS = 8000` | R14 |
| M14 | Remove `read_record` from `ROUTINE_TOOL_IDS` | R21, ET1 |
| M15 | Remove it from `PLAN_MODE_TOOL_IDS` | R21, `test_ad1156...:936` |
| M16 | Remove it from `_GATED_TOOL_IDS` | R18, R21 |
| M17 | Path line for any tier | R19 |
| M18 | Path appended to the marker line | R19, `test_bf950...:_entry_marker` users |
| M19 | Registrar ignores `enabled` | R16 |

### 6.2 Edits to existing tests

- `tests/test_ad1356_s2_tool_effect_table.py`:
  - Add `RECORD_READER = frozenset({"read_record"})  # BF-1015 S1` after `BEFORE_S2` (`:40-43`).
  - `:98`: `assert ROUTINE_TOOL_IDS == BEFORE_S2 | CODE_READERS | RECORD_READER`.
  - `:102`: `assert routine_tool_ids(reads_confined=False) == BEFORE_S2 | {"codebase_query"} | RECORD_READER`.
  - In the ET1 docstring, replace "and three code readers;" with "three code readers and read_record (BF-1015 S1);".
  - ET2 (`:122`) holds unchanged once Section 4b lands.
- No other test file is edited. These still hold, checked by search:
  - `test_ad1156_plan_execute_mode.py:948` (the census reads the new offer block, and the id is in `PLAN_MODE_TOOL_IDS`);
  - `test_ad1347_s3_execution.py:587-588`;
  - `test_ad1356_s4_who_decides.py:106-109`;
  - `test_ad1140_publish_finding.py:1115-1116` (subset);
  - `test_ad1378_s0_synth_tool.py:380-381` and `test_ad1378_s1_hearing_tool.py:1254` (they assert their own ids are absent);
  - `test_bf1013_s2_earlier_turn_lookup.py:217` (an equality of sets, unchanged);
  - `test_ad1179_tool_schema_golden.py:48-75` (a fixed set that lists none of the tools added after it, for example `message_receipts`).

### 6.3 Builder commands (PowerShell, from the worktree root)

```
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1015_s1_read_record.py -v -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1356_s4_who_decides.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1347_s3_execution.py tests/test_ad1139_oracle_query_tool.py tests/test_bf950_oracle_result_age.py tests/test_ad1141_crew_loop_sigma.py tests/test_ad1341_s2_inherited_label.py tests/test_bf679_oracle_records_reader_identity.py tests/test_ad1140_publish_finding.py tests/test_ad1153_browser_agentic_loop.py tests/test_ad1179_tool_schema_golden.py tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_bf934_s3_intended_actions_ledger.py -q -n 0
```
- Print no environment variable other than this one.
- Run no broad gate.
- Do not commit.

## Section 7: Trackers

- **PROGRESS.md**, a new head at the top. The first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1015 S1 (<date>), #1904 -- open, slice 1 of 3: a crew member can read one Ship's Records entry whole with read_record.**
  - **The change.** A read-only agentic tool, `read_record` (`tools/read_record_tool.py`), reads one entry by its records-relative path through `RecordsStore.read_entry`, in sections of 4,000 characters. Each section opens with its range, the total and the next call. It is registered beside `oracle_query` under the same flag, departments and rank grants. It is routine in the effect table, so BF-1013 S2 counts it as a lookup, and it is in the plan-mode read set. `oracle_query` now names a records entry's path on the line after its marker.
  - **Access.** `read_entry`'s checks, plus the records search's closed rule for a department document with no department field. A missing path and a refused one get the same answer. The reader is the agent's callsign and ontology department; an agent that cannot be resolved reads as the anonymous reader.
  - **Recorded limits.** The frontmatter is not shown. Paths under `_archived` or a dot-directory, and non-`.md` files, are refused. A record that changes between section reads shifts its offsets. A loop bound set below 5,000 characters cuts a section, with the loop's marker.
  - **Next.** S2: cut notices on the records search. S3: finishing a paged read. Contract `prompts/bf-1015-s1-read-record-tool.md`.
  ```
- **DECISIONS.md**, at the top of Era V, above `### #1900 S2`:
  ```
  ### #1904 S1 -- BF-1015: read_record reads one Ship's Records entry whole, by path, in sections (<date>, #1904)

  - *Scope.* `tools/read_record_tool.py`; its registrar in `startup/communication.py`; the offer, `_GATED_TOOL_IDS`, `ROUTINE_TOOL_IDS` and `PLAN_MODE_TOOL_IDS`; `oracle_query`'s records path line. Contract `prompts/bf-1015-s1-read-record-tool.md`.
  - *Access.* The tool reads only through `read_entry`, then applies `record_is_readable` at fleet scope, which can only narrow. The reader comes from BF-679's resolver, never from the call. Every refusal, a read that raised included, gets one answer, so the tool reveals no other agent's entries.
  - *Path shape.* Relative, `/`-joined, `.md`, no `:`, no dot part, not under `_archived`. `read_entry` reads `.git/logs/HEAD` as a ship document, and its commit subjects name private notebook topics.
  - *Flag.* `agentic_tools.oracle_query_enabled` registers both tools. The read is the second half of the search.
  - *Section.* 4,000 characters; an answer is at most 5,000, under the loop's shipped 6,000 bound, so the loop never cuts it.
  - *Lookup.* Routine, so `LOOKUP_TOOL_IDS` (BF-1013 S2) counts it with no second edit. No `ACTION_TAGS` entry: that set is the triage vocabulary.
  - *Deferred.* Anvil's read-before-write goes to AD-550's owner (contract Section 8).
  ```
- **Commit subject** (the orchestrator commits): `#1904 S1: read_record reads one Ship's Records entry whole, in sections`.
- **PR title**: `#1904 S1: read_record, a DM tool that reads one Ship's Records entry whole`.
- No AD- or BF- token in any subject or title. ASCII only.
- **Ledger pair**: run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`) after the tracker edits. The expected diff:
  - `docs/development/ad-ledger-snapshot.json` changes its `git` header (`captured_at`, `head`, `subject_count`) only, with no BF-1015 token;
  - `docs/development/open-ads-report.md` gains BF-1015 among the allocated-open rows ("a tracker head marks it open");
  - no other row changes state.

  If BF-1015 shows as shipped, a tracker head carries a shipping word or a BF token leads the DECISIONS heading. Fix the text, not the generator.
- **roadmap.md**: no row. Neither BF-1013 slice added one; the issue is the tracker.

**Window.**
- Only one lane's frozen broad gate runs at a time. The gate lock is shared by every lane that is a worktree of `D:\ProbOS` (`docs/development/nightly-gate.md:8`).
- No broad gate starts in a nightly window. The nightly run stage holds or waits on that lock from its start until 05:00 local (`nightly-gate.md:7-8`).
- The orchestrator runs `scripts/run_test_gate.py --preflight-only` and the receipted broad gate. The Builder runs focused tests only.

## Section 8: Note for AD-550's owner (Anvil's read-before-write, deferred; no design)

Anvil (2026-11-28) proposed that a write to an existing notebook entry first shows the writer the entry's current content, so that the writer revises it rather than overwriting it blind. S1 makes the read possible: `read_record` reads an agent's own entry whole. It changes no write path. Whether a notebook write (the `[NOTEBOOK]` path through `write_notebook`, and AD-550's similarity and dedup gate in `check_notebook_similarity`) should require or offer that read first is for AD-550's owner to decide.

## What This Does NOT Change

- `RecordsStore.read_entry`, `record_is_readable`, `_safe_path`, BF-970's unparsed gate and the records search are all unchanged.
- The 200-character records snippet and its missing notice: that is S2 (Fixes 1 and 3).
- `[READ_NOTEBOOK]`'s 500-character cap and `read_page`'s first-section stop: that is S3.
- The HTTP route `routers/records.py:100` (`read_record`, the Captain's and HXI's GET) is untouched. Its name and the tool id coincide; they do not collide, because route functions are not tool ids.
- `ACTION_TAGS`, the AD-696 `oracle_query` intended action, `oracle_query`'s description and disposition, and `PARALLEL_SAFE_TOOL_IDS` are unchanged.
- No config field is added, and no event type.
- `cognitive/dm/earlier_lookup.py`, `lookup_claim.py` and `reply_pipeline.py` are unchanged.

## Acceptance Criteria

1. Ezri, in a DM, reads `notebooks/Ezri/self-introspection-gap.md` whole in one `read_record` call, with a header that says it is the whole record (R1, R17).
2. Another agent's private notebook gets the same answer as a missing path (R4). Department, unparsed-frontmatter and no-department cases are refused as specified (R5-R7).
3. An agent finds its entry through `oracle_query` (whose result names the path) and reads it whole in the same turn (R20).
4. Every section states its range and total, and the next call or the end. No answer exceeds 5,000 characters (R2, R14).
5. `read_record` is routine, a plan-mode read, gated, and in `LOOKUP_TOOL_IDS` (R21).
6. The tool is not registered when the flag is off or no store, registry or ontology is wired (R16).
7. B1 holds, every mutant in 6.1 is killed, and the focused commands in 6.3 pass.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Section 10: Review round 1 repair (2026-12-05)

Round 1 of the review (a GPT-6.1 Sol Diff Reviewer, 55 minutes) returned NOT READY: three P2 findings of ordinary reach and one size finding. The orchestrator reproduced each one on the build host (probe `probe_b1015_r1_findings.py`), and the Architect decided the repair (consult b1015r1, 2026-12-05). Section 1's code block is the BASE text: every SEARCH below matches the file as the first source commit (C1) built it. The repair is local to `src/probos/tools/read_record_tool.py`, `tests/test_bf1015_s1_read_record.py` and the tracker texts; the store, `tools/protocol.py`, registration, the offer and the effect table do not change. The next review round reads this delta and, whole, `read_record_tool.py` (F1 reroutes the read path).

### 10.1 The findings (all reproduced first-hand)

- **F1, the shape rules guard the spelling, not the file read.** Windows maps other spellings to the same file. `_archived./notebooks/Ezri/held.md`, `_ARCHIVED./...`, `_archived /...`, `_archived../...` and `_archived.../...` returned the archived body to its owner (on G: and on C:); `_ARCHI~1/...` did on C:, where the volume makes 8.3 names; a junction inside the records tree to a dot directory returned that directory's frontmatter-less file, which the store treats as `ship`. The plain spellings were refused. `RecordsStore.read_entry` resolves the path (`_safe_path`) and gates an unparsed frontmatter on the RESOLVED target (`records_store.py` near line 1517); the tool's own rules did not.
- **F2, the refusals read as tool defects.** `tools/protocol.py:94-116`: a `ToolResult.error` that starts with `<tool_id>_invalid:` (the caller's input was wrong) or `<tool_id> refused: ` (the policy answered as designed) is skipped by `fault_report.detect_tool_defect` and `fault_detection.collect_tool_fault_batch`. `NO_RECORD`, `INVALID_PATH`, `INVALID_OFFSET`, `PAST_END` and the shared undeclared-parameter text carried neither mark. Through the real `WorkItemAgenticExecutor`, two identical calls for a missing path gave `ToolDefect(tool_id='read_record', count=2)`, whether the run completed or hit `max_iterations`.
- **F3, an answer over the bound.** `refuse_undeclared_params` echoes every unknown key name: one 6,001-character key gave a 6,060-character error, over `MAX_OUTPUT_CHARS`. R14 never reached that branch.
- **F4, size.** `or path.startswith("/")` in `_record_path` is redundant with the empty-part rule (a leading slash makes an empty first part). Mutant X8 of the build run was equivalent.

### 10.2 Decisions (the Architect's, consult b1015r1)

1. **F1, Option A** (ranked A > C > B > D). After the lexical rules pass, the tool resolves the target itself: `root = Path(repo_path).resolve()`, `relative = (root / path).resolve().relative_to(root)`, and applies `_record_path` AGAIN to `relative.as_posix()` (so the length bound applies to the canonical form too: an 8.3 expansion can grow past 256 characters). It READS by the canonical path and prints the canonical path in the header, the next-call hint and `PAST_END`. `NO_RECORD` and `INVALID_PATH` keep printing the caller's spelling. A refusal after resolution (the canonical shape fails, or `relative_to` raises `ValueError`) answers `NO_RECORD`, the same answer whether the file exists. An `OSError`, `RuntimeError` or other failure of `resolve()`, and a store with no `repo_path` (read as `getattr(store, "repo_path", None)`, never `_repo_path`), answer `READ_FAULT` with a WARNING (fail closed). Rejected: B (a store API for a rule that lives only in the tool: the store refuses `_archived` nowhere), C (lexical canonicalisation only: it misses links and whatever alias rule is not listed), D (any agent can type `_archived./`).
2. **F2.** `NO_RECORD` starts `read_record refused: ` (the policy answered: missing, refused by the store, refused by the post-check, refused after resolution). `INVALID_PATH`, `INVALID_OFFSET`, `PAST_END` and the new `UNKNOWN_PARAMETER` start `read_record_invalid: `. A read that raised, a resolve failure and a missing `repo_path` carry NO mark: they are the tool's own failure (`protocol.py:99-103`: the refusal mark is "never for its own failure"), so a broken store stays visible to the defect detector. Their answer is `READ_FAULT`. DD-3 changes accordingly (10.3, E1): the fault answer differs from `NO_RECORD`, so it shows that something at that path failed to read, never the author, classification or content. Recorded limit.
3. **F3.** No echo. `refuse_undeclared_params` is used only to DETECT; the answer is the fixed `UNKNOWN_PARAMETER`. The shared helper is not changed; its echo is considered and deferred (noted in the PR).
4. **F4.** Delete the redundant guard; a test keeps `/notebooks/a.md` refused through the empty-part rule.
5. **Recorded limits** (PROGRESS and DECISIONS): every call re-reads and re-parses the whole entry on the event loop (`read_entry`, as for `oracle_query`'s records tier), so paging through an N-character entry reads about N squared over 4,000 characters; `resolve()` adds a few blocking system calls; a link made between the tool's resolution and the store's is not caught (it needs an operator-made link inside the records tree).

### 10.3 Source edits (`src/probos/tools/read_record_tool.py`), in order

E1, the DD-3 paragraph of the module docstring:

SEARCH:
```python
DD-3 One answer for no record: a path naming no file, a document the reader may not read, a path ``_safe_path`` refuses
and a read that raised all get :data:`NO_RECORD`, so the tool does not tell an agent whether another agent's private entry
exists. A path of the wrong shape is refused before the store is asked (:func:`_record_path`).
```
REPLACE:
```python
DD-3 One answer for no record: a path naming no file, a document the reader may not read, and a path whose target on disk
fails the shape rules again or lies outside the records tree all get :data:`NO_RECORD`, so the tool does not tell an agent
whether another agent's private entry exists. A path of the wrong shape is refused before the store is asked
(:func:`_record_path`), and the same rules run a second time on the canonical target the OS resolves the path to
(:meth:`ReadRecordTool._canonical_target`): the first pass guards the spelling, the second the file, because a trailing dot,
an 8.3 name or a link leads to the file the plain spelling would. Marks (``tools/protocol.py``): :data:`NO_RECORD` is a policy
answer (``read_record refused: ``), the caller-input errors start ``read_record_invalid:``, so neither counts as a tool
defect. A read that raised, a store with no ``repo_path`` and a path the OS cannot resolve are the tool's own failures: they
get :data:`READ_FAULT`, unmarked, so a broken store stays visible to the defect detector. Recorded limit: that answer shows
only that something at that path failed to read.
```

E2, the imports:

SEARCH:
```python
from collections.abc import Callable
from typing import Any
```
REPLACE:
```python
from collections.abc import Callable
from pathlib import Path
from typing import Any
```

E3, the answers (marked texts, the new `UNKNOWN_PARAMETER` and `READ_FAULT`):

SEARCH:
```python
NO_RECORD = (
    "read_record: no record at {path} is open to you. The path is relative to Ship's Records, as an oracle_query "
    "entry names it (for example notebooks/<callsign>/<topic>.md). Check it, or search with oracle_query."
)
INVALID_PATH = (
    "read_record: path must name one Ship's Records entry relative to the records root: parts joined by /, ending "
    "in .md, with no ':' and no part that starts with a dot, and nothing under _archived. For example "
    "notebooks/<callsign>/<topic>.md, as an oracle_query entry names it."
)
INVALID_OFFSET = "read_record: offset must be a whole number of 0 or more. Leave it out to read from the start."
PAST_END = (
    "read_record: offset={offset} is at or past the end of the record at {path} ({total} characters). Use an "
    "offset from the last section's header, or leave it out to read from the start."
)
```
REPLACE:
```python
# tools/protocol.py: a result that starts with ``read_record_invalid:`` (the caller's input was wrong) or
# ``read_record refused: `` (the policy answered as designed) is not counted as a tool defect. READ_FAULT has neither mark.
NO_RECORD = (
    "read_record refused: no record at {path} is open to you. The path is relative to Ship's Records, as an "
    "oracle_query entry names it (for example notebooks/<callsign>/<topic>.md). Check it, or search with oracle_query."
)
INVALID_PATH = (
    "read_record_invalid: path must name one Ship's Records entry relative to the records root: parts joined by /, "
    "ending in .md, with no ':' and no part that starts with a dot, and nothing under _archived. For example "
    "notebooks/<callsign>/<topic>.md, as an oracle_query entry names it."
)
INVALID_OFFSET = "read_record_invalid: offset must be a whole number of 0 or more. Leave it out to read from the start."
UNKNOWN_PARAMETER = "read_record_invalid: this tool takes only path and offset; remove any other parameter."
PAST_END = (
    "read_record_invalid: offset={offset} is at or past the end of the record at {path} ({total} characters). Use an "
    "offset from the last section's header, or leave it out to read from the start."
)
READ_FAULT = "read_record: Ship's Records could not read {path} just now; this is a fault, not an answer about the record."
```

E4, F4, the redundant guard:

SEARCH:
```python
    if "\\" in path or ":" in path or path.startswith("/"):
        return None
```
REPLACE:
```python
    if "\\" in path or ":" in path:
        return None
```

E5, the private exception, before the tool class:

SEARCH:
```python
def _elapsed(started: float) -> float:
    return (time.monotonic() - started) * 1000.0
```
REPLACE:
```python
def _elapsed(started: float) -> float:
    return (time.monotonic() - started) * 1000.0


class _ReadFault(Exception):
    """The tool's own reading failed, which is not an answer about the record: the caller gets READ_FAULT (DD-3)."""
```

E6, `invoke`:

SEARCH:
```python
        started = time.monotonic()
        undeclared = refuse_undeclared_params(self, params)
        if undeclared is not None:
            return undeclared
        raw = params if type(params) is dict else {}
```
REPLACE:
```python
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return ToolResult(error=UNKNOWN_PARAMETER, duration_ms=_elapsed(started))
        raw = params if type(params) is dict else {}
```

E7, `invoke`, the read and the answers that name the path:

SEARCH:
```python
        text = await self._readable_text(path, reader_id, reader_department)
        if text is None:
            return ToolResult(error=NO_RECORD.format(path=path), duration_ms=_elapsed(started))
        total = len(text)
        if offset > 0 and offset >= total:
            return ToolResult(
                error=PAST_END.format(offset=offset, path=path, total=total), duration_ms=_elapsed(started),
            )
        end = min(offset + SECTION_CHARS, total)
        header = _header(path, offset, end, total)
```
REPLACE:
```python
        try:
            found = await self._readable_text(path, reader_id, reader_department)
        except _ReadFault:
            return ToolResult(error=READ_FAULT.format(path=path), duration_ms=_elapsed(started))
        if found is None:
            return ToolResult(error=NO_RECORD.format(path=path), duration_ms=_elapsed(started))
        canonical, text = found
        total = len(text)
        if offset > 0 and offset >= total:
            return ToolResult(
                error=PAST_END.format(offset=offset, path=canonical, total=total), duration_ms=_elapsed(started),
            )
        end = min(offset + SECTION_CHARS, total)
        header = _header(canonical, offset, end, total)
```

E8, `_readable_text`, with the canonical-target step before it:

SEARCH:
```python
    async def _readable_text(self, path: str, reader_id: str, reader_department: str) -> str | None:
        """DD-1, DD-3: the entry's text when this reader may read it, else None (one answer for every refusal)."""
        try:
            entry = await self._records.read_entry(path, reader_id, reader_department)
        except Exception:
            logger.warning(
                "BF-1015: read_record could not read %s for reader %r; answered as no record", path, reader_id,
                exc_info=True,
            )
            return None
```
REPLACE:
```python
    def _canonical_target(self, path: str) -> str | None:
        """DD-3: the records-relative path ``path`` leads to on disk, or None when that target fails the shape rules or lies
        outside the records tree. Raises :class:`_ReadFault` when the store names no root or the path cannot be resolved."""
        root = getattr(self._records, "repo_path", None)
        if root is None:
            logger.warning("BF-1015: the records store names no repo_path; read_record cannot tell where %s leads", path)
            raise _ReadFault
        try:
            base = Path(root).resolve()
            resolved = (base / path).resolve()
        except Exception:
            logger.warning("BF-1015: read_record could not resolve %s", path, exc_info=True)
            raise _ReadFault from None
        try:
            relative = resolved.relative_to(base)
        except ValueError:
            return None
        return _record_path(relative.as_posix())

    async def _readable_text(self, path: str, reader_id: str, reader_department: str) -> tuple[str, str] | None:
        """DD-1, DD-3: (canonical path, text) when this reader may read the entry, else None (one answer for every
        refusal). Raises :class:`_ReadFault` when the tool's own reading fails."""
        target = self._canonical_target(path)
        if target is None:
            return None
        try:
            entry = await self._records.read_entry(target, reader_id, reader_department)
        except Exception:
            logger.warning(
                "BF-1015: read_record could not read %s for reader %r; answered with a fault", target, reader_id,
                exc_info=True,
            )
            raise _ReadFault from None
```

E9, the end of `_readable_text`:

SEARCH:
```python
        ):
            return None
        return content
```
REPLACE:
```python
        ):
            return None
        return target, content
```

### 10.4 Test edits (`tests/test_bf1015_s1_read_record.py`)

Edit the stubs first: the stub stores that take a valid path (`_CountingStore`, `_RaisingStore`, `_EntryStore`) get a `repo_path` property that returns a real directory (a `tmp_path` child), so the second check can resolve; a stub used to prove a missing `repo_path` has none. Edits to existing functions:

- R10 (`test_a_path_of_the_wrong_shape_is_refused_before_the_store_is_asked`): add the row `"/notebooks/a.md"` (refused through the empty-part rule alone, with the `startswith("/")` guard gone). The valid 256-character row is asked of the stub with the CANONICAL path (assert the path the stub received).
- R11 becomes `test_a_read_that_raises_answers_with_a_fault_and_a_warning`: for the stores that raise `OSError`, `ValueError` or `UnicodeDecodeError`, and the real store where `notebooks/Ezri/dir.md` is a directory: `error == READ_FAULT.format(path=...)`, metadata `{}`, no exception, a WARNING containing `BF-1015`, and `READ_FAULT` is not a caller-input error (`is_caller_input_error("read_record", ...)` is False).
- R13 (`test_an_undeclared_parameter_is_refused`): the answer is `UNKNOWN_PARAMETER` (not the shared helper's text); the store is not asked; ADD the bound branch: one 6,001-character undeclared key gives an error of at most `MAX_OUTPUT_CHARS` characters in which the key does not appear; and each name in `declared_params(tool)` (`path`, `offset`) appears in `UNKNOWN_PARAMETER`, so the text cannot drift from the schema.
- R15 (`test_authored_strings_do_not_read_as_a_capability_gap`): add the formatted `READ_FAULT`, `UNKNOWN_PARAMETER` and the marked `NO_RECORD`, `INVALID_PATH`, `INVALID_OFFSET`, `PAST_END`.

New functions (each imports `probos.tools.read_record_tool` inside a helper, as the rest of the file does):

- R23 `test_refusals_and_caller_errors_are_not_counted_as_tool_defects`: `is_caller_input_error("read_record", text)` is True for `NO_RECORD`, `INVALID_PATH`, `INVALID_OFFSET`, `PAST_END` (each formatted) and `UNKNOWN_PARAMETER`, False for `READ_FAULT`; then through the real `WorkItemAgenticExecutor` (the pattern of R17, a scripted LLM that repeats one call twice, then answers): two identical calls for a missing path, two for a bad offset (`-1`) and two past the end give `outcome.tool_defect is None`; the POSITIVE CONTROL, two identical calls against a store whose `read_entry` raises, give `outcome.tool_defect.tool_id == "read_record"` and `count == 2`.
- R24 `test_a_trailing_dot_or_space_does_not_lead_past_the_archive_rule` (`skipif(sys.platform != "win32")`): a real file `_archived/notebooks/Ezri/held.md` (private, author Ezri); premises: the owner reads it through the store, and the plain spelling is refused by the tool. Each of `_archived./notebooks/Ezri/held.md`, `_ARCHIVED./...`, `_archived /...`, `_archived../...`, `_archived.../...` answers `NO_RECORD.format(path=<that spelling>)`; so does `_archived./notebooks/Ezri/missing.md` (the same answer whether the file exists).
- R25 `test_a_link_to_a_refused_target_is_refused` (all platforms: `_winapi.CreateJunction` on Windows, `os.symlink` elsewhere; `pytest.skip` on `OSError`, never fail; remove the link in a `finally`): a link `notebooks/Ezri/jlink` to `.drafts` (holding a frontmatter-less `x.md`): `notebooks/Ezri/jlink/x.md` answers `NO_RECORD`; a link to the `_archived/notebooks/Ezri` directory answers `NO_RECORD`; a link to an allowed directory reads, and the header names the canonical (target) path.
- R26 `test_the_read_uses_the_canonical_path` (the stub that records the path it receives; real directories; a link or, on Windows, a case variant such as `NOTEBOOKS/ezri/x.md`): the stub receives the canonical path, `_archived./` and link cases never reach it, and the header names the canonical path.
- R27 `test_a_canonical_path_over_the_bound_is_refused`: stand in for `Path` in `read_record_tool` (monkeypatch) so that `resolve()` returns a canonical path of more than `MAX_PATH_CHARS` characters under the base while the request is short: `NO_RECORD` and `read_entry` is never called.
- R28 `test_a_store_with_no_repo_path_answers_with_a_fault_and_is_not_asked`: a stub with no `repo_path`: a valid path answers `READ_FAULT.format(path=...)`, `read_entry` is never called, a WARNING contains `BF-1015`; and a stand-in whose `resolve()` raises `OSError` answers the same.
- R29 `test_an_8_3_short_name_leads_to_the_same_answer` (Windows only; skip when the volume makes no 8.3 names, i.e. `GetShortPathNameW` through `ctypes` returns the long name): the short spelling of the `_archived` directory is refused; the short spelling of an allowed `notebooks/Ezri/<a name longer than 8.3>.md` reads, and the header names the long canonical path. Build the request from the short name the OS returns.

### 10.5 Mutants added (the Builder runs the campaign of record once, against the final tree, M1 to M19 and these)

| M | Mutant | Killed by |
|---|---|---|
| M20 | `_canonical_target` returns `path` unchanged (no second check) | R25, R24 (Windows) |
| M21 | `read_entry` is asked with the caller's `path`, not `target` | R26 |
| M22 | the second check applies every rule but the length bound | R27 |
| M23 | a refusal after resolution raises `_ReadFault` instead of returning None | R24 or R25 (the `NO_RECORD` answer) |
| M24 | a store with no `repo_path` is read as `path` (fail open) | R28 |
| M25 | `READ_FAULT` starts `read_record refused: ` | R23 (the positive control) |
| M26 | `NO_RECORD` starts `read_record: ` (the mark removed) | R23 |
| M27 | `PAST_END` loses its `_invalid` mark | R23 |
| M28 | the undeclared-parameter branch returns the shared helper's text | R13 |
| M29 | `_readable_text` returns the caller's `path`, not `target`, with the text | R26 |

M1 to M19 stand, except that M4's answer and M5's (`R11`) now read against `NO_RECORD` and `READ_FAULT` as 10.2 says, and `X8` is gone with its guard.

### 10.6 Tracker edits (`PROGRESS.md`, `DECISIONS.md`; the ledger pair is regenerated only if `gen_ad_ledger.py --check` asks)

- PROGRESS, the "Access." bullet: after "A missing path and a refused one get the same answer" add "(`read_record refused: ...`, which the defect detector does not count); a read that raised gets a fault text of its own, so a broken store stays visible". The "Recorded limits." bullet gains: "The path rules run again on the file the OS resolves the path to, so a trailing dot, an 8.3 name or a link meets the same refusal as the plain spelling; a link made between the tool's resolution and the store's is not caught. Every call re-reads and re-parses the whole entry on the event loop, so paging through an N-character entry reads about N squared over 4,000 characters. The fault text shows that something at a path failed to read." The "Tests." bullet: 28 test functions (state the case count the Builder measures).
- DECISIONS: the "Access." bullet becomes "... Every refusal gets one answer, so the tool reveals no other agent's entries; a read that raised, a store with no `repo_path` and a path the OS cannot resolve get a fault answer with no mark, because they are the tool's own failure and the defect detector must see a broken store (it shows only that something at that path failed to read)."; the "Path shape." bullet gains "After the shape rules the tool resolves the target (`repo_path`) and applies them again to the canonical path, which it reads and prints (review round 1: `_archived./...` read an archived entry)."; a new bullet "*Marks.* `NO_RECORD` starts `read_record refused: `; `INVALID_PATH`, `INVALID_OFFSET`, `PAST_END` and the undeclared-parameter answer start `read_record_invalid: ` (`tools/protocol.py`), so none counts as a tool defect. The undeclared-parameter answer names no key; the shared helper's unbounded echo is considered and deferred."

### 10.7 Acceptance additions

9. Two identical missing-path, bad-offset or past-end calls leave `outcome.tool_defect` None; two identical calls against a store that raises set it (R23).
10. No spelling or link of a refused path (a trailing dot or space, an 8.3 name, a junction or symlink) reads what the plain spelling could not (R24, R25, R29), and the file read and named in the header is the canonical one (R26).
11. Every answer is at most 5,000 characters, the undeclared-parameter branch included (R13).

### 10.8 Builder commands

As 6.3, with the new file and the 14 neighbouring files; run the repair's focused tests first. The Windows-only tests run here and skip elsewhere; say in the report which ran and which skipped.

## Section 11: Review round 2 repair (2026-12-05)

Round 2 (a fresh GPT-6.1 Sol Diff Reviewer, 30 minutes, on `dbb4d432`) returned NOT READY: two regressions in the source (one P2 of ordinary reach, one P2 reached only by an injected fault), two P3 regressions in the new tests, and two P3 findings that only an injected fault reaches and that are not regressions. The orchestrator reproduced all six on the build host (`probe_b1015_r2_findings.py`, G: and C: volumes). Nothing in the design changes: Section 10's design stands, and this repair is local to `_canonical_target` and four tests. The next review round reads this delta and the consumers it touches (there are none outside `read_record_tool.py` and its test file).

### 11.1 The findings

- **G1, P2, ordinary, a regression of the second check.** `_canonical_target` passes the canonical path through `_record_path`, which trims outer whitespace and returns the trimmed text. A canonical path that starts with a space (a link to a directory named ` reports`, legal on disk) is therefore read as the DIFFERENT record `reports/x.md`: the store follows the link to ` reports/x.md`, the tool read and named `reports/x.md` (reproduced on G: and C:, both files present). The answer describes and returns an entry other than the link's target. Repair: the second check keeps the canonical path as it is or refuses it (`_record_path(canonical) == canonical`); a refusal is the same `NO_RECORD` as every other refusal.
- **G2, P2, injected-only, a regression.** The `getattr(self._records, "repo_path", None)` of `_canonical_target` runs outside the fault boundary, so a `repo_path` getter that raises escapes `invoke` as an exception (zero reads, no warning); the first candidate never read `repo_path`. Repair: the getter runs inside its own `try`; a raise is a WARNING with `BF-1015` and the `READ_FAULT` answer.
- **G3, P3, ordinary, a regression in the tests.** R23's helper says the second request carries the tool's answer and asserts `llm.requests[2]`, the third request. Repair: assert `requests[1]` as well.
- **G4, P3, injected-only, a regression in the tests.** `_short_name` returns the long name when `GetShortPathNameW` returns 0, so a failed call is read as "this volume makes no 8.3 names" and R29 skips. Repair: fail on a zero return (or a return over the buffer), and skip only after a successful call that returns the long name unchanged.
- **G5, P3, injected-only, not a regression, RECORDED, not repaired here.** `isinstance(frontmatter, dict)` in `_readable_text` accepts a `dict` subclass whose `get()` raises, and the exception escapes `invoke`. It escapes in the first candidate too. A real store returns a plain `dict`. The reviewer's smallest repair (`type(frontmatter) is dict`) would refuse every entry if the store ever returned a `dict` subclass, so it is not taken inside a review repair.
- **G6, P3, injected-only, not a regression, RECORDED, not repaired here.** `refuse_undeclared_params` (shared, `tools/protocol.py`) coerces every undeclared key with `str()`, so a key whose `__str__` raises escapes before the parameter check. It escapes in the first candidate too. Tool arguments arrive as JSON, so keys are strings.

### 11.2 Source edit (`src/probos/tools/read_record_tool.py`)

E10, `_canonical_target` whole:

SEARCH:
```python
    def _canonical_target(self, path: str) -> str | None:
        """DD-3: the records-relative path ``path`` leads to on disk, or None when that target fails the shape rules or lies
        outside the records tree. Raises :class:`_ReadFault` when the store names no root or the path cannot be resolved."""
        root = getattr(self._records, "repo_path", None)
        if root is None:
            logger.warning("BF-1015: the records store names no repo_path; read_record cannot tell where %s leads", path)
            raise _ReadFault
        try:
            base = Path(root).resolve()
            resolved = (base / path).resolve()
        except Exception:
            logger.warning("BF-1015: read_record could not resolve %s", path, exc_info=True)
            raise _ReadFault from None
        try:
            relative = resolved.relative_to(base)
        except ValueError:
            return None
        return _record_path(relative.as_posix())
```
REPLACE:
```python
    def _canonical_target(self, path: str) -> str | None:
        """DD-3: the records-relative path ``path`` leads to on disk, or None when that target lies outside the records
        tree or fails the shape rules. The rules run on the canonical path as it is: they trim outer whitespace, and a
        trimmed path would name another file. Raises :class:`_ReadFault` when the store names no root or the path cannot
        be resolved."""
        try:
            root = getattr(self._records, "repo_path", None)
        except Exception:
            logger.warning("BF-1015: read_record could not read the records store's repo_path", exc_info=True)
            raise _ReadFault from None
        if root is None:
            logger.warning("BF-1015: the records store names no repo_path; read_record cannot tell where %s leads", path)
            raise _ReadFault
        try:
            base = Path(root).resolve()
            resolved = (base / path).resolve()
        except Exception:
            logger.warning("BF-1015: read_record could not resolve %s", path, exc_info=True)
            raise _ReadFault from None
        try:
            relative = resolved.relative_to(base)
        except ValueError:
            return None
        canonical = relative.as_posix()
        return canonical if _record_path(canonical) == canonical else None
```

### 11.3 Test edits (`tests/test_bf1015_s1_read_record.py`)

- **R23's helper `_run_repeated`** (G3): assert the expected text is in `llm.requests[1].prompt` as well as `llm.requests[2].prompt`; say in its docstring that the second request carries the first answer and the third carries both.
- **R28 `test_a_store_with_no_repo_path_answers_with_a_fault_and_is_not_asked`** (G2): add a store whose `repo_path` getter raises `OSError` and whose `read_entry` counts its calls. The answer is `READ_FAULT.format(path=...)`, output None, metadata `{}`, no exception, a WARNING containing `BF-1015`, zero reads, and the answer is not a caller-input error. Keep the existing cases.
- **New R30 `test_a_canonical_path_the_rules_would_change_is_not_read_as_another_record`** (G1; all platforms): a real directory `root` (the `_PathStore`, which records the paths `read_entry` is asked for, holds a `repo_path`), with `reports/x.md` and a directory named with a leading space (` reports`, `\\?\` extended-length prefix on Windows so the name survives) holding `x.md`, and a directory link `notebooks/Ezri/jl` to ` reports` (the `_linked` helper). Premises asserted in the test: both files exist; the link's canonical relative path is exactly ` reports/x.md` (it starts with a space); a control read through a link to a directory with an ordinary name still reads by the canonical path (R26 covers it, so one line here). The request `notebooks/Ezri/jl/x.md` answers `NO_RECORD.format(path="notebooks/Ezri/jl/x.md")`, output None, and the stub was never asked for `reports/x.md` nor for the spaced path (`stub.paths` holds only what the control read added). The test fails on the previous `return _record_path(relative.as_posix())`.
- **`_short_name`** (G4): after the `GetShortPathNameW` call, raise `OSError` when it returns 0 or a length above the buffer (no silent fallback to the long name). R29 skips only when the call succeeded and the short name equals the long name.

### 11.4 Mutants added (the campaign of record runs M1 to M31, whose anchors the orchestrator re-points, and these)

| M | Mutant | Killed by |
|---|---|---|
| M32 | `_canonical_target` returns `_record_path(canonical)` (the trimmed text) | R30 |
| M33 | the `getattr` of `repo_path` moves outside its `try` | R28 (the raising-getter case) |

### 11.5 Builder commands

As 6.3: `tests/test_bf1015_s1_read_record.py` first, then the 14 neighbouring files. Windows-only tests run here; say which ran and which skipped.

## Section 12: Linux CI repair (2026-12-05)

The Windows gate ran twice on `09d61136` (the first run red on an unrelated test, the second green; the boundary test below passed in both) and the Linux CI of PR #2062 failed one test of this slice: `tests/test_bf1015_s1_read_record.py::test_a_path_of_the_wrong_shape_is_refused_before_the_store_is_asked`, `python-tests-shard (3)`, 1 failure in 19,573; five of the seven checks pass (ui-tests, desktop-tests, discord-adapter-tests, python-tests-shard 1 and 2), and the aggregate `python-tests` fails with shard 3. The orchestrator reads that as a boundary fact this contract never stated, not as a design choice. The Architect decided (consult `b1015brake`, the round-three brake, 18:21Z): **Design: holds**; **continue, round four, option B**. The next review round reads this delta and its consumers only: it touches no shared contract (`NO_RECORD`, `READ_FAULT` and `_readable_text` appear nowhere else in `src/`; no store change, no change to the marks protocol, no shape-rule change).

### 12.1 The finding

- **C1, P2, ordinary reach on Linux (not on Windows).** The test's `_LONGEST = "a" * 253 + ".md"` is one path part of 256 characters, which the tool's shape rule accepts (at most 256 characters in all). Linux caps one part at 255 bytes (NAME_MAX; the CI run shows Errno 36 for the 256-character part). `RecordsStore.read_entry` calls `file_path.exists()` (`knowledge/records_store.py:1505-1506`), and `pathlib.Path.exists()` ignores only ENOENT, EBADF, ENOTDIR and ELOOP (and three Windows error codes; on the Windows build host `pathlib._IGNORED_ERRNOS` is `[2, 9, 20, 10062]`, 10062 being ELOOP there), so ENAMETOOLONG raises (`OSError: [Errno 36] File name too long`, CI log of job 145768758954). `_readable_text`'s `except Exception` turned it into `READ_FAULT` plus a WARNING with a traceback, where the contract promises `NO_RECORD` for every path that leads to nothing (the module docstring, DD-3). On Windows the same call returns False, so the Windows gate could not see it. A model that writes such a path would show a store fault and a traceback in the log on a Linux vessel, and two identical calls would count as a tool defect.

### 12.2 Source edit (`src/probos/tools/read_record_tool.py`)

E11a, the imports: add `import errno` before `import logging` (standard-library order).

E11b, `_readable_text`: a raise whose `errno` is `errno.ENAMETOOLONG` is "no such record". Compare with the `errno` constant, never a number (it is 36 on Linux and 38 on Windows). Only the `read_entry` call is covered; `_canonical_target` is left alone. Every other raise keeps the warning and the fault.

SEARCH:
```python
        try:
            entry = await self._records.read_entry(target, reader_id, reader_department)
        except Exception:
            logger.warning(
                "BF-1015: read_record could not read %s for reader %r; answered with a fault", target, reader_id,
                exc_info=True,
            )
            raise _ReadFault from None
```
REPLACE:
```python
        try:
            entry = await self._records.read_entry(target, reader_id, reader_department)
        except Exception as exc:
            if isinstance(exc, OSError) and exc.errno == errno.ENAMETOOLONG:
                return None  # no file can carry a name this long here, so there is no such record
            logger.warning(
                "BF-1015: read_record could not read %s for reader %r; answered with a fault", target, reader_id,
                exc_info=True,
            )
            raise _ReadFault from None
```
(One `except Exception` with the check inside, not a second `except OSError` clause: the warning and the fault stay written once.)

E11c, the module docstring's DD-3 paragraph: after the sentence that ends `only that something at that path failed to read.` add: `One raise is an answer: ENAMETOOLONG from the store's read (Linux caps one part of a path at 255 bytes, NAME_MAX, and ``Path.exists`` lets the error through) says that no file can carry the name, so it gets :data:`NO_RECORD` and no warning.` Reflow the lines to the paragraph's width.

### 12.3 Test edits (`tests/test_bf1015_s1_read_record.py`)

- **Imports:** `import errno` after `import contextlib`.
- **`_LONGEST`** (line 49): `"reports/" + "a" * 245 + ".md"`, 256 characters in all with no part over 255, so it reaches the store on every platform. Say so in a comment. `_TOO_LONG` (257 characters, one part) stays: the shape rule refuses it before the store is asked. The assertions of `test_a_path_of_the_wrong_shape_is_refused_before_the_store_is_asked` need no other change (the length pair `(256, 257)`, the `counting.calls` assertion and the `NO_RECORD` assertion all still hold).
- **New constant `_LONG_PART = "a" * 253 + ".md"`** (256 characters, one part: accepted by the shape rule, refused by Linux (CI Errno 36)).
- **New R31 `test_a_name_no_file_can_carry_answers_no_record_and_not_a_fault`** (all platforms; no skip): `_RaisingStore(OSError(errno.ENAMETOOLONG, os.strerror(errno.ENAMETOOLONG)), store.repo_path)`; the request is `_LONG_PART`; the answer is `NO_RECORD.format(path=_LONG_PART)`, output None, metadata `{}`, and no WARNING record contains `BF-1015`. The docstring says why (Linux CI, 2026-12-05). The test fails on the previous `except Exception:` (it answers `READ_FAULT`).
- **`test_a_read_that_raises_answers_with_a_fault_and_a_warning`:** add the case `pytest.param(OSError(errno.EACCES, "Permission denied"), id="os-error-with-another-errno")`, so the narrowness is pinned by an OSError that carries an `errno` as well as by the existing one that carries none.
- The count becomes 31 test functions and 41 cases (verify with `--collect-only`).

### 12.4 Mutants added (the campaign of record runs M1 to M33 and these; M36 and M37 are the orchestrator's)

| M | Mutant | Killed by |
|---|---|---|
| M34 | the condition becomes `False` (the clause is dropped) | R31 |
| M35 | the condition becomes `isinstance(exc, OSError)` (every OSError is "no record") | the `os-error` and `os-error-with-another-errno` fault cases (and the directory case) |
| M36 | the condition becomes `isinstance(exc, OSError) and exc.errno is not None` | the `os-error-with-another-errno` and directory cases of the fault test |
| M37 | the condition compares `exc.errno == 36` | R31 (red on Windows, where the constant is 38) |

### 12.5 Considered and deferred

- **A test-only repair** (the multi-part `_LONGEST` and nothing else): rejected. On a Linux vessel a name no file can carry would answer as a store fault with a traceback, noise anyone can trigger.
- **A part-length rule in the tool** (refuse a part over Linux's 255-byte NAME_MAX as `INVALID_PATH`): rejected. It hard-codes a per-file-system limit and moves the accepted boundary, which is a contract change.
- **`RecordsStore.read_entry` mapping ENAMETOOLONG to None:** deferred. It fixes every caller but changes a shared store this slice does not touch, and the next review would read the whole candidate.
- The recorded P3 findings (G5, G6, F7, F8) and the bf679 flake stay where they are: nothing else is folded into this round.

### 12.6 Builder commands

`tests/test_bf1015_s1_read_record.py` first (run the two new or changed tests before the source edit and show that they fail, then after it), then the 14 neighbouring files of 6.3. Windows-only tests run here; say which ran and which skipped. Do not commit.

## Verified Against Codebase (2026-12-05)

Main `152674fd`. Files that S2 does not touch are identical in the S2 candidate `934a839e` (`git diff 152674fd HEAD --stat` lists 8 files, none below except the S2 block).

```
src/probos/tools/oracle_query_tool.py
  72-73: _MAX_ENTRY_CHARS = 1200 / _MAX_OUTPUT_CHARS = 6000
  125:   def _cap_entry(rendered: str) -> str:
  132-135: if len(rendered) <= _MAX_ENTRY_CHARS: ... return rendered[:keep] + _ENTRY_ELISION
  154:   candidate = f"{out}\n{_cap_entry(envelope.render())}\n"
  368-372: truncate_tool_output(text, max_chars=_MAX_OUTPUT_CHARS)
src/probos/cognitive/provenance.py
  166-178: def format_inline(self) -> str: ... marker = f"[source:{self.source_tier} relevance:..."
  197-199: def render(self) -> str: return f"{self.tag.format_inline()}\n{self.content}"
src/probos/cognitive/oracle_service.py
  85:   def make_reader_identity_resolver(
  123:  callsign = getattr(agent, "callsign", "") or agent_type
  129:  resolved = ontology.get_agent_department(agent_type)
  787-788: if "path" in r.metadata and r.metadata["path"]: meta_parts.append(r.metadata["path"])   (passive renderer)
  1106-1112: source_tier="records", ... metadata={"path": r.get("path", ""), ...}
  1157-1158: metadata={"path": metadata.get("path", ""), ...}
src/probos/knowledge/records_store.py
  44-54:  _SUBDIRS (... "bills", "consultations", "_archived")
  73-78:  _CLASSIFICATION_LEVELS private 0, department 1, ship 2, fleet 3
  106:    _UNRESTRICTED_READER = "captain"
  153:    def record_is_readable(
  195-202: One deliberate departure from ``read_entry``: a ``department`` record that carries no ``department`` ...
  221-224: return bool(reader_department) and reader_department == frontmatter.get("department", "")
  325-326: if block is None: return {}, raw, False
  328:    return frontmatter, rest.strip(), unparsed
  450:    if rel_path.startswith("_archived/"):
  1029:   path = f"notebooks/{callsign}/{topic_slug}.md"
  1035:   message=f"{callsign} notebook: {topic_slug}",
  1490-1495: async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict | None:
  1505:   file_path = self._safe_path(path)
  1509:   raw = file_path.read_text(encoding="utf-8")
  1527:   if doc_class == "department" and reader_department != doc_dept and reader_id != doc_author:
  1531:   return {"frontmatter": frontmatter, "content": content, "path": path}
  1887-1898: def _safe_path ... raise ValueError(f"Path traversal denied: {user_path!r}")
src/probos/startup/communication.py
  29:     from probos.substrate.registry import AgentRegistry
  84-129: def _register_oracle_query_tool( ... six departments ... "ensign": "read" ...
  132:    def _register_publish_finding_tool(
  173:    from probos.cognitive.oracle_service import make_reader_identity_resolver
  842-846: _register_oracle_query_tool(tool_registry=..., enabled=config.agentic_tools.oracle_query_enabled, oracle=oracle,)
  850-852: records_store=records_store, registry=registry, ontology=ontology,
src/probos/config_models/agentic.py
  1033:   oracle_query_enabled: bool = False  # AD-1139
config/system.yaml
  669-672: # AD-1139: agents can READ ... oracle_query_enabled: true
  2446:   agentic_loop:
  2468:   tool_result_max_chars: 6000
src/probos/config.py
  3030-3032: tool_result_max_chars: int = Field(default=0, ge=0,
src/probos/cognitive/swe_harness/agentic_loop.py
  211:    def truncate_tool_output(
  235-236: if max_chars <= 0 or len(text) <= max_chars: return text
src/probos/cognitive/agentic_dispatch.py
  151-156: _GATED_TOOL_IDS = frozenset({"event_log_query", "oracle_query", "publish_finding", ...})
  3662-3671: oracle_ids ... registry.check_permission(agent_id, "oracle_query", ToolPermission.READ, ...)
  3787-3797: tool_ids = list(dict.fromkeys([... *event_log_ids, *oracle_ids, ...]))
  4230-4236: _context.update({"agent_id": agent_id, "department": department, "rank": rank, ...})
src/probos/tools/registry.py
  362:    async def check_and_invoke(
  494:    ctx["agent_id"] = agent_id
src/probos/tools/protocol.py
  81-91:  class ToolResult: output / error / duration_ms / metadata
  196:    def refuse_undeclared_params(tool: Any, params: Any) -> ToolResult | None:
src/probos/tools/effect_tiers.py
  29-35:  ROUTINE_TOOL_IDS ... "codebase_query", "codebase_read_source", "read_file",
  39:     READ_POLICY_TOOL_IDS = frozenset({"codebase_read_source", "read_file"})
  47:     def tool_tier(tool_id: object, *, reads_confined: bool) -> str:
src/probos/cognitive/agent_mode.py
  68-83:  PLAN_MODE_TOOL_IDS ... "recall_artifact", "oracle_query", "self_query", ...
src/probos/agents/utility/web_agents.py
  121:    _SECTION_CHARS = 8000
  139-147: _SECTION_HEADER_MORE / _SECTION_HEADER_END
  218-242: def _parse_offset(raw: object) -> int | None:
  709-715: if offset >= len(text): ... "is at or past the end of the page text"
src/probos/cognitive/action_accounting.py
  36-49:  ACTION_TAGS ... "oracle_query": ActionTag(how="a lookup run between triage and COMPOSE (AD-696)"),
src/probos/cognitive/dm/lookup_claim.py
  191-200: def assess_lookup_claim ... if type(invocations) is not ToolInvocations or invocations.attempted or invocations.succeeded: return None
src/probos/cognitive/decomposer.py
  52-59:  _CAPABILITY_GAP_RE = re.compile(
src/probos/routers/records.py
  100:    async def read_record(          (HTTP route; not a tool id)
  136-145: entry = await store.read_entry(path, reader_id=reader) ... "Not found or access denied"
tests/test_ad1356_s2_tool_effect_table.py   40-43 BEFORE_S2; 98; 102; 122
tests/test_ad1156_plan_execute_mode.py      81-84 _WITHHELD; 936-950 census (regex r'_ids = \["([a-z_]+)"\]')
tests/test_ad1347_s3_execution.py           587-588
tests/test_ad1356_s4_who_decides.py         105-109
tests/test_ad1140_publish_finding.py        1115-1116
tests/test_ad1139_oracle_query_tool.py      56-59 marker regex; 86-117 _ScriptedLLM/_NoToolLLM; 231-256 _agentic_runtime; 694-725; 729-761
tests/test_bf950_oracle_result_age.py       55-59 _entry_marker (first line after "\n[source:")
tests/test_bf679_oracle_records_reader_identity.py  115-143 fakes; 156-168 _oracle(...)
tests/test_bf949_notebook_reader_identity.py        48-51 _store
tests/test_ad1179_tool_schema_golden.py     48-75 EXPECTED_TOOL_IDS
tests/test_bf934_s3_intended_actions_ledger.py      235 assert offered == set(accounting.ACTION_TAGS) ...
scripts/gen_ad_ledger.py   130-131 status regexes; 207-220 DECISIONS heading must start with AD-/BF- after markup to count
docs/development/nightly-gate.md   7-8 launcher at 01:00; run stage waits on the shared gate lock until 05:00
```

### S2-dependent citations (check these again on the new main; S2 = BF-1013 S2, #1900)

```
src/probos/cognitive/dm/earlier_lookup.py
  33:  from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS
  42:  LOOKUP_TOOL_IDS: frozenset[str] = ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS
  51-56: _lookup_in_trace: for name in analyse_trace(entries).tools_used: if name in LOOKUP_TOOL_IDS
src/probos/cognitive/dm/reply_pipeline.py
  2511-2517: earlier = await earlier_turn_lookup(...); if earlier is None: suffix += LOOKUP_DISCLOSURE
tests/test_bf1013_s2_earlier_turn_lookup.py
  217: assert LOOKUP_TOOL_IDS == ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS
```

If S2 is parked instead of merged:
- `earlier_lookup.py` does not exist, R21's `LOOKUP_TOOL_IDS` assertion must be removed, and the premise "a tool added to the effect table counts as a lookup with no second edit" no longer holds.
- `read_record` would still count for the this-turn guard (`lookup_claim.py:195`, main), but not for an earlier turn.
- Re-decide before building.

## Re-verified on main `4f7096f3` (2026-12-05, the orchestrator)

BF-1013 S2 merged as PR #2060 (merge `4f7096f3`, tree `0f889ee8`). Run on that tree before the Builder starts:

- `git diff --name-only 934a839e 4f7096f3` (the consult's tree to the new main): 66 paths. 59 are under `ui/`, 2 are the ledger pair, 2 are under `prompts/`, 1 is `src/probos/audio/tts/kokoro_backend.py` (one docstring line), and `PROGRESS.md` and `DECISIONS.md` hold the S2 and AD-738f S2b entries. No source or test file this contract cites changed.
- A check script read the contract's own code blocks against the base tree: all 11 SEARCH/REPLACE blocks of Sections 2 to 5 match exactly once in their files at `4f7096f3` and apply in order; every edited `.py` file compiles; `config/system.yaml` loads and `agentic_tools.oracle_query_enabled` is true; Section 1's code block parses (270 lines).
- The S2-dependent block above holds at the same lines: `earlier_lookup.py:33`, `:42`, `:51-56`; `reply_pipeline.py:2511-2517`; `tests/test_bf1013_s2_earlier_turn_lookup.py:217`.
- Trackers (Section 7): `PROGRESS.md` line 3 is the BF-1013 S2 head, so the new head goes above it; `DECISIONS.md` line 13 is `### #1900 S2`, the first entry of Era V, so the new entry goes above it.
- Consumers of the effect table, by `Grep "ROUTINE_TOOL_IDS|routine_tool_ids|direct_tool_ids|ELEVATED_TOOL_IDS|tool_tier\("` over `src/`: `tools/effect_tiers.py` (the table), `cognitive/dm/earlier_lookup.py` (BF-1013 S2) and `agent_work_runner.py:632`. The last one passes `direct_tool_ids(...)` to `ToolCallConfinement`, so with the default settings (routine tier `auto`) an agent-work run that is offered `read_record` calls it directly, as it does `oracle_query`. The offer is the same machinery for both: `WorkItemAgenticExecutor` and the offer block are in `agentic_dispatch.py` (`:2534`, `:3662-3791`). ET1 pins the table's routine set, which `direct_tool_ids` derives from.
- The `"oracle_query"` literals in `src/`, by `Grep`: `action_accounting.py:47` and `cognitive_agent.py:6564` (the AD-696 triage vocabulary, excluded by Section 3(d)), and the sites Sections 2 to 4 edit (`agentic_dispatch.py:153`, `:3663-3671`; `agent_mode.py:78`; `startup/communication.py:101`, `:110`; `effect_tiers.py:32`). None other.

## Absence Verified (2026-12-05)

```
A1 CLAIM: no agentic tool reads a Ship's Records entry by path
   RUN:   Grep "\.read_entry\(" src/probos
   FOUND: commands_gap.py:60, diagnostic_context.py:414, backlinks.py:273, archive_promotion.py:315,372, semantic.py:767,
          dreaming.py:983,1130, proactive.py:2929,3011,4029, recreation/history.py:198, violin/practice_record.py:547,580,
          routers/gaps.py:30, routers/records.py:136
   HOLDS: yes -- none under src/probos/tools/
A2 CLAIM: no tool id "read_record" exists
   RUN:   Grep "read_record" src/probos ; tests
   FOUND: routers/records.py:100 (HTTP route fn), diagnostic_context.py:406 (_read_record_excerpt), violin/lesson.py:509
          (_read_record), records_git_reading (read_records_git); tests/test_ad1145_provo_projection.py (route)
   HOLDS: yes -- no tool, registry or effect-table id
A3 CLAIM: oracle_query's output names no record path
   RUN:   Read provenance.py:166-199, oracle_query_tool.py:138-167
   FOUND: render() = format_inline() + "\n" + content; format_inline carries tier, relevance, age only
   HOLDS: yes -- only the passive renderer (oracle_service.py:787-788) prints a path
A4 CLAIM: no test enumerates read_entry callers or holds an exact registered-tool count that a new registrar breaks
   RUN:   Grep "READ_ENTRY|read_entry_callers|\"read_entry\"" tests ; Grep "_register_oracle_query_tool|_register_publish_finding_tool" tests
   FOUND: test_bf966 (_PATHS names the method), test_ad1358_s1 / test_bf932 (spies); registrar users: sigma_rig, ad1139,
          ad1140, ad1141, ad1341_s2 -- each calls the registrars it needs and never _register_read_record_tool
   HOLDS: yes
A5 CLAIM: ACTION_TAGS needs no read_record entry
   RUN:   Grep "ACTION_TAGS" tests
   FOUND: test_bf934_s3_intended_actions_ledger.py:235 pins set(accounting.ACTION_TAGS) to the analyze prompts' tags
   HOLDS: yes -- read_record is not a triage tag
A6 CLAIM: no BF-1013 / BF-1015 roadmap row exists
   RUN:   Grep "BF-1013" docs/development ; Grep "BF-1015" PROGRESS.md DECISIONS.md docs/development/*
   FOUND: open-ads-report.md:308 (BF-1013 only); no BF-1015 anywhere
   HOLDS: yes
A7 CLAIM: no admission census test covers a read-only records tool
   RUN:   Glob tests/*census*.py ; Grep "oracle_query|records_store|tools/" in them
   FOUND: test_ad1346_admission_file_write_census.py:61 (_RECORDS, writes only)
   HOLDS: yes
```

## Prior Art and Blind Spots

**Internal.**
- BF-889 `read_page` sections (`web_agents.py:117-242`): **absorbed**. Same header shape and offset semantics, so agents copy `offset=` back the same way.
- AD-1361 (`prompts/ad-1361-tool-results-state-the-whole-and-refusals-name-the-next-action.md`): **absorbed**. Every section states the whole, and every refusal names the next action.
- BF-679 resolver and `record_is_readable`: **absorbed** (DD-1, DD-2).
- `routers/records.py:136-145` "Not found or access denied": **absorbed** as one answer for missing or denied.
- AD-725 `dm_targeted_lookup` (one-shot search): **considered**. It is the non-agentic path and stays untouched.

**External.** Date used: 2026-12-05; one bounded search.
- MCP reference filesystem server `read_text_file` (`path` plus `head` or `tail`; whole file otherwise): **adapted**. A whole read by default is kept, but character sections replace head and tail, because the loop bounds by characters and the middle of a record must be reachable.
- SWE-agent's windowed viewer and OpenCode's truncate-and-save, both already in `docs/research/reference-projects.md`: **rejected** for line windows and spill files. The record already is a file, and an offset reads it.
- Reference-projects rows: none re-reviewed. Whether any listed project is overdue was not checked in this read-only run (considered, deferred).

**Blind spots settled here:**
1. `.git/logs/HEAD` through `read_entry` would list private notebook topics (dot-part rule).
2. `read_entry`'s empty-department looseness (post-check).
3. A decode error or a directory path that answered differently would be an existence oracle (one answer).
4. NTFS stream paths (`:` refused).
5. A crew member resolved to `captain` (anonymous).
6. The loop's own cut of an oversized section (5,000 cap).
7. The search gave no path (Section 5).

**Considered, deferred:**
- Showing the frontmatter.
- Reading `_archived` entries.
- A record edited between section reads (offsets shift; each header states the current total).
- Spoofed header text inside a body (the real header is always first).
- The HTTP route's 400-versus-404 split on a `UnicodeDecodeError` (`routers/records.py:139-145`), a possible existence signal on the Captain's route. Outside this slice; the orchestrator should file it.
