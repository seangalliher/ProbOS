# BF-1015 S2 (#1904 slice 2 of 3): a Ship's Records snippet that was cut says so, and `[READ_NOTEBOOK]` returns a normal entry whole

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05 -- read-only consult (b1015s2ro), saved by the orchestrator
**Status:** Ready to build. **Base:** main `a59f5781` (BF-1015 S1 merged as PR #2062; merge commit `a59f5781`, tree `949cd798`). **Amended by:** the orchestrator, 2026-12-06: the contract was drafted against main `4f7096f3` plus S1's candidate `98fc1c73` and was checked again on `a59f5781` before the Builder starts (see "Re-verified on main `a59f5781`" below). S1 changed after the draft (three review amendments and a Linux CI repair), so the S1-dependent citations are re-pointed to its final text, and the length-limit test paths of Section 8.1 are built from two parts, as S1's are. Section 8.3 is corrected after milestone M1 (a third existing test needs one line; see its `test_ad1294` bullet). Review round 1 (2026-12-06) found one P1 and four ordinary-reach P2 defects in the candidate `aa5199fb`; Section 10 (the last section) repairs them and supersedes the parts of Sections 2 to 9 that its first paragraph names.
**Number:** a slice of BF-1015. No new number is allocated.
**Dependencies:** S1 merged: `read_record`, `_record_path_line` and `_entry_text` in `tools/oracle_query_tool.py`, and the `read_record` offer block in `cognitive/agentic_dispatch.py`.
**Estimated tests:** 14 new test functions (about 22 cases) in `tests/test_bf1015_s2_cut_notices.py`; after Section 10, 19 functions and 24 cases. Two existing pin tests get edits.

---

## 1. Problem

Ezri's `oracle_query` calls (2026-11-28) returned the first 200 characters of her 1,251-character entry with no sign that it was cut. Done when, from the issue: "An `oracle_query` records result that is clipped says so, and gives the record's path and total length", and "`[READ_NOTEBOOK]` returns the whole of a normal entry, or a cut notice".

- **Two cuts, no total.**
  - Keyword search: `"snippet": content_text[:200]` (`knowledge/records_store.py:530`).
  - Semantic index: `"snippet": content[:_RECORD_SNIPPET_CHARS]` (`knowledge/semantic.py:453`), where `_RECORD_SNIPPET_CHARS = 200` and its comment says it "Mirrors RecordsStore.search's snippet width" (`:32`).
  - The Oracle passes the snippet on as the result's content (`cognitive/oracle_service.py:1107`, `:1152`). The metadata holds only `path` and `frontmatter` (`:1109-1112`, `:1157-1162`).
  - So neither the agentic renderer nor the passive one knows the body's length.
- **The renderers.**
  - Agentic: `_entry_text` (S1, `tools/oracle_query_tool.py:156-161`) gives the marker line, the path line and the content.
  - Passive: one line per result, `{provenance} (score, by, path) {content[:300]}` (`oracle_service.py:787-800`). It is injected for every ORACLE-tier recall (`cognitive_agent.py:12061-12067`) and in `sub_tasks/query.py:274`.
- **`[READ_NOTEBOOK]`.**
  - The read-back is `entry.get("content", "")[:500]` (`proactive.py:3019`).
  - The self-monitoring pull reads back `top.get("snippet", "")[:300]` of a 200-character snippet (`:2999`).
  - Neither says it was cut. `_notebook_block_lines` renders `[open tag, snippet, close tag]` (`cognitive_agent.py:1110-1125`).
- **The proactive cycle cannot call a tool.** The conversational agentic loop runs only for "a 1:1 `direct_message` (not group / ward-room / proactive)" (`cognitive_agent.py:4891-4895`; `config_models/agentic.py:511`). `[READ_NOTEBOOK]` is parsed in the proactive cycle only (`proactive.py:3605`).

## 2. Solution

1. **The store owns the snippet width and the body length.**
   - `records_store.py` gains:
     - `SEARCH_SNIPPET_CHARS = 200`;
     - `CONTENT_CHARS_KEY = "content_chars"`;
     - `snippet_cut_text(shown, total)`, the one rule for "is this a cut, and how much".
   - Keyword search rows carry `content_chars = len(content_text)`.
   - The semantic index's width is tied to the store's constant.
2. **The Oracle carries the total on every records result** as `metadata["content_chars"]` (an int, or None when not counted).
   - Keyword path: from the row.
   - Semantic path:
     - a snippet shorter than the width is the whole body, so its length is the total;
     - otherwise the entry is read once, as the same reader, through `read_entry`;
     - a failed or refused read gives None.
   - **No index field is added and nothing is re-indexed.** Old rows and new rows behave the same.
3. **The agentic renderer** (`oracle_query`) puts one notice line after S1's path line and before the content:
   - `[snippet: 200 of 1,251 characters; read the whole record with read_record path=notebooks/Ezri/self-introspection-gap.md]`, when the run offers `read_record`;
   - `[snippet: 200 of 1,251 characters]` otherwise.
   - The executor tells the tool whether the run offers `read_record` through a new context key.
4. **The passive renderer** appends ` [snippet: 200 of 1,251 characters]` to a records line. The path is already in that line's parentheses. It names no tool.
5. **`[READ_NOTEBOOK]` reads back up to 4,000 characters**, and states a cut past that.
   - The self-monitoring pull's 200-character read-back states its cut too, and names the `[READ_NOTEBOOK <topic>]` tag that would show more.
   - The tag's pattern is hoisted to a module constant, so the notice offers only a tag that the parser accepts.

**Heavier designs rejected:**
- *A `content_chars` field in the semantic index plus a re-index of old rows.* The live vessel has semantic retrieval on (`config/system.yaml:787`), and its index held 2,455 records (`runtime.py:3985-3987`). Old rows would show no total until rewritten, or would need a migration that re-embeds every record. A read per long hit (at most `k`, which is 3 from both callers) gives an exact total for every row.
- *Pointing `[READ_NOTEBOOK]` to `read_record`.* The proactive cycle runs no tool loop (A2), so the pointer could not be acted on in that cycle.
- *Notices in the crew consult renderer (`crew_executor._render_commons_entry`) and AD-725's DM lookup.* Neither is named by the issue. Recorded under "considered, deferred".

## 3. Decisions

**(a) The search-result change.**
- Key: `content_chars`. It is the length of the body that `read_entry` and `read_record` return. Both strip the text after the frontmatter (`records_store.py:328`, `:362`), so the notice's total equals `read_record`'s header total.
- Keyword path: `CONTENT_CHARS_KEY: len(content_text)` on each row (`:526-531`). It is additive: the HTTP route `/api/records/search` and AD-725's `k=v` dump gain the key.
- Semantic path: `_semantic_body_chars` (Section 3) works it out at query time:
  - `len(snippet)` when the snippet is shorter than 200;
  - else `len(read_entry(path, reader)["content"])`;
  - else None. A raised exception is logged at WARNING with `BF-1015 S2`.
- Oracle: both conversions put `CONTENT_CHARS_KEY` in `OracleResult.metadata`, normalised to an int of 0 or more, else None. `ProvenanceEnvelope` keeps that same dict as `tag.metadata` (`provenance.py:216`).
- **Shipped data:** no index row changes and no backfill. An old row is read like a new one. A row whose record cannot be read (deleted, refused, raising) gives None, and the notice says the record "may be longer".
- Fusion keeps the first payload, the semantic one (`oracle_service.py:228-230`), unchanged.

**(b) The notice.**
- One rule, `snippet_cut_text(shown, total)`, serves both renderers:
  - a known total larger than the shown text gives `"{shown:,} of {total:,} characters"`;
  - an unknown total with exactly 200 characters shown gives `"the first 200 characters; the record may be longer"`;
  - anything else gives `""`, which means no notice. An entry whose body is 200 characters or fewer gets none.
- **Agentic.** Records tier only. Position: marker line, path line (S1, unchanged), notice line, content. The marker line is unchanged, so BF-950's `_entry_marker` and S1's R19 still hold.
  - It names `read_record path=<path>` only when both hold:
    - the context carries `RECORD_READER_OFFERED_KEY` (`"read_record_offered"`) with the value `True`;
    - the path is one the S1 path line would print.
  - The executor sets the key in its authoritative `_context.update` to `"read_record" in tool_ids`. That list is final after the plan-mode filter (`agentic_dispatch.py:3801-3826`) and already holds the department/rank permission check (`:3676-3685`).
  - A caller cannot inject the key: extras are allowlisted (`:122-141`).
  - With the flag off or the permission denied, `read_record` is not in `tool_ids`, and the notice names no tool.
- **Passive.** ` [snippet: <counts>]` appended to a records line. It never names a tool, because the passive section reaches proactive, Ward Room and single-pass turns.
- **Size.** The longest agentic records entry (a 256-character path, both lines, a 200-character snippet) stays under `_MAX_ENTRY_CHARS = 1200`, so `_cap_entry` never cuts the notice. Test C14 pins this.

**(c) Fix 3: raise the bound, with a cut notice.**
- `NOTEBOOK_READ_BACK_CHARS = 4000`. Reasons:
  - It holds a normal entry. Ezri's is 1,251. A live sample, `notebooks/Ezri/crew-morale-baseline.md`, is about 1,900 characters by its line lengths.
  - It equals `read_record`'s section and the semantic index's embedded body (`semantic.py:31`).
  - The read-back appears only in the cycle after an explicit `[READ_NOTEBOOK]`, about 1,000 tokens once.
  - It may raise the AD-1122 sensorium telemetry warning (10,000 characters, debounced; `cognitive_agent.py:10070-10072`). That is telemetry, not a cap.
- `_notebook_read_back(topic, snippet, frontmatter, *, total_chars=None)` adds `"cut_notice"`:
  - `""` when `total_chars` is not an int or is not larger than the shown text;
  - if the shown text is under 4,000 and `[READ_NOTEBOOK <topic>]` matches the parser's pattern: `[read back: 200 of 1,251 characters of this entry. [READ_NOTEBOOK warp-coil] reads up to 4,000 characters of it next cycle.]`;
  - otherwise: `[read back: 4,000 of 9,500 characters of this entry; the rest is not shown here.]`.
- Callers:
  - the pending read passes `body[:4000]` and `total_chars=len(body)`;
  - the pull passes `total_chars=top.get(CONTENT_CHARS_KEY)`.
- `_notebook_block_lines` puts the notice on its own line, before `</notebook>`.
- **The 150-character previews are out of scope.** They are `recent_posts` bodies (`proactive.py:2794`) and the notebook index preview (`:2935`). The first lists her own posts for self-similarity and is not a read. The second is not rendered: the index line shows topics only (`cognitive_agent.py:9722-9726`). A notice on each would add noise to every cycle without serving a read.

**(d) Census and pin tests:** Section 8.3. **(e) Tests:** Section 8. **(f) Trackers and Window:** Section 9.

---

## Section 1: `src/probos/knowledge/records_store.py`

1a. SEARCH:
```python
_SEARCH_BM25_K1 = 1.5
_SEARCH_BM25_B = 0.75
_SEARCH_LIMIT = 20
```
REPLACE:
```python
_SEARCH_BM25_K1 = 1.5
_SEARCH_BM25_B = 0.75
_SEARCH_LIMIT = 20
#: BF-1015 S2 (#1904): a search result's snippet is the first SEARCH_SNIPPET_CHARS characters of its record's body
#: (the keyword search here; the semantic index in knowledge/semantic.py uses the same width). CONTENT_CHARS_KEY
#: holds the body's whole length, so a reader of the result can say when the snippet is a cut.
SEARCH_SNIPPET_CHARS = 200
CONTENT_CHARS_KEY = "content_chars"


def snippet_cut_text(shown: object, total: object) -> str:
    """BF-1015 S2 (#1904): how much of a record a shown snippet is, or ``""`` when it is the whole body.

    ``total`` is the body's length as the search counted it: an int of 0 or more; anything else (None, a bool)
    is unknown. A known total longer than the snippet gives ``"200 of 1,251 characters"``. An unknown total with
    a snippet of exactly SEARCH_SNIPPET_CHARS characters, the width a cut leaves, gives
    ``"the first 200 characters; the record may be longer"``. Every other case is not a cut and gives ``""``.
    """
    if type(shown) is not str:
        return ""
    count = len(shown)
    if type(total) is int and total >= 0:
        return f"{count:,} of {total:,} characters" if total > count else ""
    if count == SEARCH_SNIPPET_CHARS:
        return f"the first {count:,} characters; the record may be longer"
    return ""
```

1b. SEARCH:
```python
            "score": coverage,
            "snippet": content_text[:200],
        }, block, md_file))
```
REPLACE:
```python
            "score": coverage,
            "snippet": content_text[:SEARCH_SNIPPET_CHARS],
            CONTENT_CHARS_KEY: len(content_text),  # BF-1015 S2: the whole body's length, for the cut notice
        }, block, md_file))
```

## Section 2: `src/probos/knowledge/semantic.py`

2a. SEARCH:
```python
    FRONTMATTER_UNPARSED_KEY,  # BF-940 slice 4 (L19): owned by the store
    _CLASSIFICATION_LEVELS,
```
REPLACE:
```python
    FRONTMATTER_UNPARSED_KEY,  # BF-940 slice 4 (L19): owned by the store
    SEARCH_SNIPPET_CHARS,  # BF-1015 S2 (#1904): owned by the store
    _CLASSIFICATION_LEVELS,
```

2b. SEARCH: `_RECORD_SNIPPET_CHARS = 200       # Mirrors RecordsStore.search's snippet width.`
REPLACE: `_RECORD_SNIPPET_CHARS = SEARCH_SNIPPET_CHARS  # BF-1015 S2: the store's width, one constant (the Oracle relies on it)`

## Section 3: `src/probos/cognitive/oracle_service.py`

3a. SEARCH: `from probos.knowledge.archive_store import LABEL_THIS_CREW, inheritance_label  # AD-1341 S2`
REPLACE:
```python
from probos.knowledge.archive_store import LABEL_THIS_CREW, inheritance_label  # AD-1341 S2
from probos.knowledge.records_store import (  # BF-1015 S2 (#1904)
    CONTENT_CHARS_KEY,
    SEARCH_SNIPPET_CHARS,
    snippet_cut_text,
)
```

3b. SEARCH:
```python
        if len(fused) >= k:
            break
    return fused
```
REPLACE:
```python
        if len(fused) >= k:
            break
    return fused


def _body_chars(value: Any) -> int | None:
    """BF-1015 S2 (#1904): a record body's length as its search counted it, or None when it was not counted."""
    return value if type(value) is int and value >= 0 else None


async def _semantic_body_chars(
    records_store: Any,
    path: Any,
    snippet: Any,
    *,
    reader_id: str,
    reader_department: str,
) -> int | None:
    """BF-1015 S2 (#1904): the length of a semantic hit's record body, for its cut notice.

    The index row holds the body's first ``SEARCH_SNIPPET_CHARS`` characters and not its length, and rows already
    indexed are kept as they are. A shorter snippet is the whole body, so its length is the answer with no read.
    Otherwise the entry is read once, as this reader, through ``read_entry`` (the rules the search applies). A
    missing, refused or failed read gives None, and the notice then says the record may be longer.
    """
    if type(snippet) is not str:
        return None
    if len(snippet) < SEARCH_SNIPPET_CHARS:
        return len(snippet)
    if records_store is None or type(path) is not str or not path:
        return None
    try:
        entry = await records_store.read_entry(path, reader_id=reader_id, reader_department=reader_department)
    except Exception:
        logger.warning(
            "BF-1015 S2: could not read record %s to count its length; its cut notice gives no total",
            path, exc_info=True,
        )
        return None
    content = entry.get("content") if type(entry) is dict else None
    return len(content) if type(content) is str else None
```

3c. Keyword conversion. SEARCH:
```python
                metadata={
                    "path": r.get("path", ""),
                    "frontmatter": r.get("frontmatter", {}),
                },
```
REPLACE:
```python
                metadata={
                    "path": r.get("path", ""),
                    "frontmatter": r.get("frontmatter", {}),
                    CONTENT_CHARS_KEY: _body_chars(r.get(CONTENT_CHARS_KEY)),  # BF-1015 S2
                },
```

3d. Semantic conversion. SEARCH:
```python
            content = metadata.get("snippet", "") or (r.get("document", "") or "")
            results.append(OracleResult(
                source_tier="records",
                content=content,
                score=max(0.0, min(score, 1.0)),
                metadata={
                    "path": metadata.get("path", ""),
                    "frontmatter": _decode_record_frontmatter(
                        metadata.get("frontmatter_json", ""),
                    ),
                },
```
REPLACE:
```python
            content = metadata.get("snippet", "") or (r.get("document", "") or "")
            # BF-1015 S2 (#1904): the body's length, for the cut notice; the index row does not hold it.
            body_chars = await _semantic_body_chars(
                self._records_store, metadata.get("path", ""), metadata.get("snippet", ""),
                reader_id=reader_id, reader_department=reader_department,
            )
            results.append(OracleResult(
                source_tier="records",
                content=content,
                score=max(0.0, min(score, 1.0)),
                metadata={
                    "path": metadata.get("path", ""),
                    "frontmatter": _decode_record_frontmatter(
                        metadata.get("frontmatter_json", ""),
                    ),
                    CONTENT_CHARS_KEY: body_chars,
                },
```

3e. Passive renderer (`query_formatted`). SEARCH:
```python
            line += f") {content_preview}"

            if char_count + len(line) + 1 > max_chars:
                break
```
REPLACE:
```python
            line += f") {content_preview}"
            # BF-1015 S2 (#1904): a records snippet cut from a longer record says so, with the shown and total
            # length; the path is in the parentheses above. No tool is named: this section also reaches turns that
            # cannot call one (proactive, Ward Room and single-pass replies).
            if r.source_tier == "records":
                cut = snippet_cut_text(content_preview, r.metadata.get(CONTENT_CHARS_KEY))
                if cut:
                    line += f" [snippet: {cut}]"

            if char_count + len(line) + 1 > max_chars:
                break
```

## Section 4: `src/probos/tools/oracle_query_tool.py`

4a. SEARCH: `from probos.tools.protocol import ToolResult, ToolType`
REPLACE:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
from probos.tools.protocol import ToolResult, ToolType
```

4b. Replace S1's helper block whole. SEARCH (S1's text, `:138-161`):
```python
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
REPLACE:
```python
# BF-1015 S1 (#1904): a records entry names its path on its own line after the provenance marker, so the agent can
# read the whole entry with read_record. Records tier only; a path that is not a printable str of at most
# _MAX_PATH_LINE_CHARS characters is left out. The marker line is unchanged.
_MAX_PATH_LINE_CHARS = 256

#: BF-1015 S2 (#1904): the agentic executor sets this context key to True when the run offers read_record
#: (cognitive/agentic_dispatch.py, the run's context), so a cut notice names that tool only where it can be called.
RECORD_READER_OFFERED_KEY = "read_record_offered"
_CUT_NOTICE = "[snippet: {counts}]"
_CUT_NOTICE_READ = "[snippet: {counts}; read the whole record with read_record path={path}]"


def _record_path(envelope: Any) -> str:
    """A records-tier envelope's path when it is a printable str of 1 to _MAX_PATH_LINE_CHARS characters, else ""."""
    tag = getattr(envelope, "tag", None)
    if getattr(tag, "source_tier", None) != "records":
        return ""
    metadata = getattr(tag, "metadata", None)
    path = metadata.get("path") if isinstance(metadata, dict) else None
    if type(path) is not str or not path or len(path) > _MAX_PATH_LINE_CHARS or not path.isprintable():
        return ""
    return path


def _record_path_line(envelope: Any) -> str:
    """``(record path: <path>)`` for a records-tier envelope that carries a usable path, else ""."""
    path = _record_path(envelope)
    return f"(record path: {path})" if path else ""


def _cut_notice(envelope: Any, *, record_reader: bool) -> str:
    """BF-1015 S2: ``[snippet: ...]`` for a records-tier entry whose content is a cut of its record, else "".

    It names read_record and the path only when the run offers read_record and the path is usable.
    """
    tag = getattr(envelope, "tag", None)
    if getattr(tag, "source_tier", None) != "records":
        return ""
    metadata = getattr(tag, "metadata", None)
    total = metadata.get(CONTENT_CHARS_KEY) if isinstance(metadata, dict) else None
    counts = snippet_cut_text(getattr(envelope, "content", None), total)
    if not counts:
        return ""
    path = _record_path(envelope)
    if record_reader and path:
        return _CUT_NOTICE_READ.format(counts=counts, path=path)
    return _CUT_NOTICE.format(counts=counts)


def _entry_text(envelope: Any, *, record_reader: bool = False) -> str:
    """The envelope as ``render()`` gives it, with a records entry's path line (BF-1015 S1) and cut notice (S2).

    Order: marker line (unchanged), path line, notice line, content.
    """
    lines = [
        line
        for line in (_record_path_line(envelope), _cut_notice(envelope, record_reader=record_reader))
        if line
    ]
    if not lines:
        return envelope.render()
    return "\n".join([envelope.tag.format_inline(), *lines, envelope.content])
```

4c. SEARCH: `def _render(envelopes: list[Any]) -> tuple[str, int]:`
REPLACE: `def _render(envelopes: list[Any], *, record_reader: bool = False) -> tuple[str, int]:`

4d. SEARCH: `        candidate = f"{out}\n{_cap_entry(_entry_text(envelope))}\n"`
REPLACE: `        candidate = f"{out}\n{_cap_entry(_entry_text(envelope, record_reader=record_reader))}\n"`

4e. SEARCH:
```python
        envelopes = await self._commons_envelopes(query, tiers, actor)
        text, rendered = _render(envelopes)
```
REPLACE:
```python
        envelopes = await self._commons_envelopes(query, tiers, actor)
        # BF-1015 S2: only the executor sets this key, and only to whether the run offers read_record.
        record_reader = type(context) is dict and context.get(RECORD_READER_OFFERED_KEY) is True
        text, rendered = _render(envelopes, record_reader=record_reader)
```

Do NOT edit `OracleQueryTool.description`. It is frozen in `tests/fixtures/ad1179_tool_definition_golden.json`. Do not edit `_ORACLE_DISPOSITION` either.

## Section 5: `src/probos/cognitive/agentic_dispatch.py`

5a. SEARCH:
```python
    wire_secret_masked_event,
)
from probos.tools.protocol import (
```
REPLACE:
```python
    wire_secret_masked_event,
)
from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY  # BF-1015 S2 (#1904)
from probos.tools.protocol import (
```

5b. SEARCH:
```python
                "rank": rank,
                "thread_id": thread_id,
            }
        )
```
REPLACE:
```python
                "rank": rank,
                "thread_id": thread_id,
                # BF-1015 S2 (#1904): oracle_query's cut notice names read_record only when this run offers it.
                RECORD_READER_OFFERED_KEY: "read_record" in tool_ids,
            }
        )
```

## Section 6: `src/probos/proactive.py`

6a. SEARCH: `from probos.cognitive.provenance import iso_utc, record_write_time`
REPLACE:
```python
from probos.cognitive.provenance import iso_utc, record_write_time
from probos.knowledge.records_store import CONTENT_CHARS_KEY  # BF-1015 S2 (#1904)
```

6b. SEARCH:
```python
def _notebook_read_back(topic: str, snippet: str, frontmatter: Any) -> dict[str, Any]:
```
REPLACE:
```python
# BF-1015 S2 (#1904): [READ_NOTEBOOK] reads an entry back up to this many characters, which holds a normal entry whole
# (Ezri's is 1,251). Past it the block says how much it shows. The proactive cycle runs no tool loop, so it cannot page.
NOTEBOOK_READ_BACK_CHARS = 4000
# AD-504's tag, parsed in _extract_and_execute_actions; a read-back notice offers a tag only if it parses.
_READ_NOTEBOOK_TAG_RE = re.compile(r"\[READ_NOTEBOOK\s+([\w-]+)\]")
_READ_BACK_MORE = (
    "[read back: {shown:,} of {total:,} characters of this entry. {tag} reads up to {bound:,} characters of it "
    "next cycle.]"
)
_READ_BACK_REST = "[read back: {shown:,} of {total:,} characters of this entry; the rest is not shown here.]"


def _read_back_cut_notice(topic: Any, shown: str, total: Any) -> str:
    """BF-1015 S2: ``""`` when the read-back is the whole entry, else how much of it the block shows.

    ``total`` is the entry body's length (an int); anything else was not counted and gives no notice. When a
    ``[READ_NOTEBOOK]`` of this topic would show more, the notice gives that tag; otherwise it says the rest is not
    shown.
    """
    if type(total) is not int or total <= len(shown):
        return ""
    tag = f"[READ_NOTEBOOK {topic}]"
    if len(shown) < NOTEBOOK_READ_BACK_CHARS and type(topic) is str and _READ_NOTEBOOK_TAG_RE.fullmatch(tag):
        return _READ_BACK_MORE.format(shown=len(shown), total=total, tag=tag, bound=NOTEBOOK_READ_BACK_CHARS)
    return _READ_BACK_REST.format(shown=len(shown), total=total)


def _notebook_read_back(
    topic: str, snippet: str, frontmatter: Any, *, total_chars: Any = None,
) -> dict[str, Any]:
```

6c. In the same function. SEARCH:
```python
        "revision": revision if type(revision) is int and revision >= 1 else None,
    }
```
REPLACE:
```python
        "revision": revision if type(revision) is int and revision >= 1 else None,
        # BF-1015 S2 (#1904): "" for a whole entry; _notebook_block_lines renders it inside the block.
        "cut_notice": _read_back_cut_notice(topic, snippet, total_chars),
    }
```
Add one sentence to the docstring: "``cut_notice`` (BF-1015 S2) states a read-back shorter than its entry."

6d. The pull. SEARCH:
```python
                            top.get("snippet", "")[:300],
                            top.get("frontmatter"),
                        )
```
REPLACE:
```python
                            top.get("snippet", "")[:300],
                            top.get("frontmatter"),
                            total_chars=top.get(CONTENT_CHARS_KEY),  # BF-1015 S2
                        )
```

6e. The pending read. SEARCH:
```python
                        if entry:
                            result["notebook_content"] = _notebook_read_back(
                                topic_slug,
                                entry.get("content", "")[:500],
                                entry.get("frontmatter"),
                            )
```
REPLACE:
```python
                        if entry:
                            body = entry.get("content", "")
                            body = body if type(body) is str else ""
                            # BF-1015 S2 (#1904): a normal entry whole; a cut past the bound is stated.
                            result["notebook_content"] = _notebook_read_back(
                                topic_slug,
                                body[:NOTEBOOK_READ_BACK_CHARS],
                                entry.get("frontmatter"),
                                total_chars=len(body),
                            )
```

6f. The parser. SEARCH:
```python
        read_nb_pattern = r'\[READ_NOTEBOOK\s+([\w-]+)\]'
        for match in re.finditer(read_nb_pattern, text):
```
REPLACE:
```python
        # BF-1015 S2: the module's pattern, which a read-back notice also checks its tag against.
        for match in _READ_NOTEBOOK_TAG_RE.finditer(text):
```
SEARCH: `        text = re.sub(read_nb_pattern, '', text).strip()`
REPLACE: `        text = _READ_NOTEBOOK_TAG_RE.sub('', text).strip()`

## Section 7: `src/probos/cognitive/cognitive_agent.py`

SEARCH:
```python
    if revision is not None:
        attributes += f' revision="{revision}"'
    return [f"<notebook {attributes}>", nb_content["snippet"], "</notebook>"]
```
REPLACE:
```python
    if revision is not None:
        attributes += f' revision="{revision}"'
    # BF-1015 S2 (#1904): a read-back shorter than its entry says so, after the text (proactive._read_back_cut_notice).
    notice = nb_content.get("cut_notice")
    if type(notice) is str and notice:
        return [f"<notebook {attributes}>", nb_content["snippet"], notice, "</notebook>"]
    return [f"<notebook {attributes}>", nb_content["snippet"], "</notebook>"]
```

## Section 8: Tests

### 8.1 New file `tests/test_bf1015_s2_cut_notices.py`

**Imports and helpers.**
- From S1's tests (`tests.test_bf1015_s1_read_record`): `_text`, `_resolver`, `_agents`, `_ontology`, `_EZRI_PATH`, `_tool`, `_whole` and `_read_record_module`.
- From `tests.test_bf679_oracle_records_reader_identity`: `_oracle`.
- From `tests.test_bf949_notebook_reader_identity`: `_store`.
- From `tests.test_bf950_oracle_result_age`: `_self_monitoring`, `_sensorium_render` and `_proactive_render`.
- From `tests.test_ad1139_oracle_query_tool`: `_ScriptedLLM`, `_RecordingOracle`, `_result` and `_agentic_runtime`.
- From `tests.test_self_monitoring`: `_make_loop`, `_make_runtime` and `_make_agent`.
- Every new name is imported **inside the test** (`snippet_cut_text`, `SEARCH_SNIPPET_CHARS`, `RECORD_READER_OFFERED_KEY`, `_entry_text`, `NOTEBOOK_READ_BACK_CHARS`, `_READ_NOTEBOOK_TAG_RE`, `_READ_BACK_*`). That way the file collects on the base and each test fails on its own.
- A local `permissions` fixture, as S1's (`ToolPermissionStore`, `start`/`stop`).

**Bodies.** Each is built with S1's `_text`, which asserts its own length and that the text has no surrounding whitespace:

| Name | Call | Length |
|---|---|---|
| EZRI | `_text("Ezri's note on the introspection gap.", 1251, "EZRI-TAIL")` | 1,251 |
| B200 | `_text("Short note on the introspection gap.", 200, "B200")` | 200 |
| B150 | `_text("Short note on the introspection gap.", 150, "B150")` | 150 |
| COIL | `_text("Zephyr's engineering notes on the warp coil.", 1251, "COIL-TAIL")` | 1,251 |

Paths of the length limit:
- `LONGEST = "reports/" + "a" * 245 + ".md"`: 8 + 245 + 3 = 256 characters in parts of 7 and 248, which is accepted. It is built from two parts, as S1's `_LONGEST` is, so that no part passes 255 bytes: on Linux a part over 255 bytes makes `Path.exists()` raise `ENAMETOOLONG` (the first Linux CI run of S1's pull request failed on a 256-character part; S1's contract, Section 12). This file only renders envelopes with these paths, but a later test could hand one to a store. Say so in a comment.
- `TOO_LONG = "reports/" + "a" * 246 + ".md"`: 8 + 246 + 3 = 257 characters, which is refused.

`EXPECTED_READ` = `f"[snippet: 200 of 1,251 characters; read the whole record with read_record path={_EZRI_PATH}]"`. `EXPECTED_PLAIN` = `"[snippet: 200 of 1,251 characters]"`.

| # | Test | Asserts |
|---|---|---|
| C1 | `test_the_keyword_search_counts_each_records_body` | Real store with EZRI (`write_notebook("Ezri", "self-introspection-gap", ..., department="medical")`), B200 at `notebooks/Ezri/b200.md` and B150 at `notebooks/Ezri/b150.md`. `store.search("introspection gap", scope="ship", reader_id="Ezri", reader_department="medical")`: by path, `content_chars` is 1251, 200 and 150; each `snippet == body[:200]`. |
| C2 | `test_snippet_cut_text_states_a_cut_and_only_a_cut` | `("x"*200, 1251)` gives `"200 of 1,251 characters"`. `("x"*200, None)`, `("x"*200, True)` and `("x"*200, -1)` give `"the first 200 characters; the record may be longer"` (a total that is not an int of 0 or more is unknown, as `snippet_cut_text`'s docstring says; the first draft of this row listed `-1` under `""`, which contradicted that docstring and the code, corrected after the M2 run). Each of `("x"*200, 200)`, `("x"*150, 150)`, `("x"*200, 150)`, `("x"*199, None)`, `("x"*201, None)` and `(None, 500)` gives `""`. Arithmetic: a 4,000-character shown text with a total of 9,500 gives `"4,000 of 9,500 characters"`. |
| C3 | `test_ezri_finds_her_entry_and_the_notice_names_read_record_only_when_offered` | Real store with EZRI; `OracleQueryTool(oracle=_oracle(records_store=store, resolver=_resolver()))`; `{"query": "introspection gap", "kind": "records"}`. **Context `{"agent_id": "agent-ezri", KEY: True}`:** with `i` the index of the marker line, `lines[i]` fully matches `\[source:records relevance:\d\.\d{2}(?: age:\d+[smhd]( STALE)?)?\]`; `lines[i+1] == f"(record path: {_EZRI_PATH})"`; `lines[i+2] == EXPECTED_READ`; `lines[i+3] == EZRI[:200]`; `"EZRI-TAIL"` is not in the output. Parse `read_record path=(\S+)\]`, then call S1's `_tool(store)` with that path and the same context: output `== _whole(module, path, EZRI)`. **Contexts `{"agent_id": "agent-ezri"}` and `{..., KEY: "yes"}`:** `lines[i+2] == EXPECTED_PLAIN`, and `"read_record"` is not in the output. |
| C4 | `test_an_entry_of_200_characters_or_fewer_carries_no_notice` | Real store with B200 and B150 only (no new import). Neither `oracle_query` (context `{"agent_id": "agent-ezri"}`) nor `query_formatted("introspection gap", agent_id="agent-ezri", tiers=["records"])` contains `"[snippet:"`. Each body is in the output whole. Passes on the base and after. |
| C5 | `test_the_semantic_path_counts_the_body_with_no_new_index_field` | Real `SemanticKnowledgeLayer(db_path=tmp_path/"semantic", episodic_memory=None)` (start and stop as `test_ad1138...:53-60`). `store.set_semantic_indexer(layer)`, then write EZRI and B150. A counting wrapper around the store records `read_entry` paths and delegates. Premise: the rows of `layer.search("introspection gap", types=["records"], limit=5, include_episodes=False, records_scope="ship", reader_id="Ezri", reader_department="medical")` hold no `content_chars` key. `oracle._query_records_semantic("introspection gap", k=5, reader_id="Ezri", reader_department="medical")` gives, by path, `metadata["content_chars"]` of 1251 and 150. `read_entry` was called exactly once, for `_EZRI_PATH`. |
| C6 | `test_a_semantic_hit_whose_record_cannot_be_read_has_no_total` | As C5, with EZRI only. (i) The wrapper's `read_entry` raises `OSError`: `content_chars is None`, and a WARNING containing `BF-1015 S2` is logged. (ii) The real store with the EZRI file unlinked after indexing: `content_chars is None`. (iii) `OracleQueryTool` over `_RecordingOracle([_result("records", "x"*200, metadata={"path": _EZRI_PATH})])` with the key True renders `"[snippet: the first 200 characters; the record may be longer; read the whole record with read_record path=" + _EZRI_PATH + "]"`. |
| C7 | `test_the_passive_oracle_section_states_the_cut_and_names_no_tool` | Real store with EZRI and B150; keyword Oracle as in C3. `out = await oracle.query_formatted("introspection gap", agent_id="agent-ezri", tiers=["records"])`. The line containing `_EZRI_PATH` ends with `f") {EZRI[:200]} {EXPECTED_PLAIN}"`. The B150 line has no `"[snippet:"`. `"read_record"` is not in `out`. |
| C8 | `test_the_loop_tells_oracle_query_whether_read_record_is_offered` (parametrised `with_reader` True/False) | `ToolRegistry` with the permission store. `_register_oracle_query_tool(tool_registry=..., enabled=True, oracle=_oracle(records_store=store, resolver=_resolver()))`. When `with_reader`, also `_register_read_record_tool(tool_registry=..., enabled=True, records_store=store, registry=_agents(), ontology=_ontology())`. `_ScriptedLLM({"query": "introspection gap", "kind": "records"}, needle=EXPECTED_READ if with_reader else EXPECTED_PLAIN)`. `WorkItemAgenticExecutor(llm_client=llm).run(agent_id="agent-ezri", ..., department="medical", rank="ensign", max_iterations=3, tier="standard", runtime=_agentic_runtime(...))`. Asserts: the offered names (`llm.requests[0].tools`) contain `"read_record"` exactly when `with_reader`; the needle is in `llm.requests[1].prompt`; when not `with_reader`, `"read_record path="` is not in that prompt; `outcome.final_text == "commons consulted"`. This test crosses the executor-to-tool seam. |
| C9 | `test_entry_text_puts_the_notice_after_the_path_line_for_records_only` | Envelopes `ProvenanceEnvelope.from_oracle_result(_result(...))`, with `P = "notebooks/Ezri/x.md"`. (1) Records, `"x"*200`, `{"path": P, "content_chars": 1251}`, `record_reader=True`: the 4 lines are `[marker, "(record path: P)", EXPECTED_READ with P, "x"*200]`. (2) The same with `record_reader=False`: line 3 is `EXPECTED_PLAIN`. (3) Archive tier, same metadata: `_entry_text(e, record_reader=True) == e.render()`. (4) Records, path `TOO_LONG` (257), cut, reader True: 3 lines `[marker, EXPECTED_PLAIN, "x"*200]`. (5) `content_chars=200` with `"x"*200`: `_entry_text(e, record_reader=True).replace("(record path: P)\n", "", 1) == e.render()`. (6) `"x"*10` with `{"path": P}`: as in S1's R19, the path line and no notice. |
| C10 | `test_read_notebook_returns_a_normal_entry_whole` | Real store with EZRI. `result = await _self_monitoring(store, "Ezri", pending="self-introspection-gap")`. `notebook_content["snippet"] == EZRI`; `notebook_content["cut_notice"] == ""`. In `_sensorium_render(result)` and `await _proactive_render(result)`, the line before `</notebook>` ends with `EZRI-TAIL`, and `"[read back:"` is absent. |
| C11 | `test_a_read_back_past_the_bound_says_so` (parametrised: 4000, 4001, 9500) | A `_text` body of that length at `notebooks/Ezri/long.md`, read with `pending="long"`. The snippet equals `body[:4000]` (for 4000, the whole body). The notice is `""` for 4000. For 4001 it is `"[read back: 4,000 of 4,001 characters of this entry; the rest is not shown here.]"` and for 9500 `"... 4,000 of 9,500 ..."`. In both renderers the notice is the line just before `</notebook>`. |
| C12 | `test_the_self_monitoring_pull_names_the_read_that_shows_more` (parametrised: slug `warp-coil`, slug `coil.v2`) | Real store with COIL as Zephyr's notebook under that slug (`department="engineering"`). `result = await _self_monitoring(store, "Zephyr")`, with no pending read (the pull runs). The snippet is `COIL[:200]`. For `warp-coil`, the notice is `"[read back: 200 of 1,251 characters of this entry. [READ_NOTEBOOK warp-coil] reads up to 4,000 characters of it next cycle.]"`. For `coil.v2` it is `"[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]"`. **Chain, `warp-coil` only:** take the tag out of the notice with `_READ_NOTEBOOK_TAG_RE`. Set up a loop and runtime as `tests/test_self_monitoring.py:667-674` does, and call `await loop._extract_and_execute_actions(agent, f"Reviewing. {tag}")`. Then `loop._pending_notebook_reads[agent.id] == "warp-coil"`, and `_self_monitoring(store, "Zephyr", pending="warp-coil")` returns the snippet `== COIL`, with `cut_notice == ""`. |
| C13 | `test_authored_strings_do_not_read_as_a_capability_gap` | Formatted with sample values: `_CUT_NOTICE`, `_CUT_NOTICE_READ`, both `snippet_cut_text` outputs, the passive suffix, `_READ_BACK_MORE` and `_READ_BACK_REST`. Each has `_CAPABILITY_GAP_RE.search(...) is None`. |
| C14 | `test_one_snippet_width_and_a_bounded_entry` | `semantic._RECORD_SNIPPET_CHARS == records_store.SEARCH_SNIPPET_CHARS == 200`. `NOTEBOOK_READ_BACK_CHARS == 4000`. The longest agentic entry fits: a records envelope at `LONGEST` (256 characters), `"x"*200`, `content_chars=999_999_999`, relevance 0.99 and an age, with `record_reader=True`, has `len(_entry_text(...)) <= _MAX_ENTRY_CHARS`, so `_cap_entry` returns it unchanged. |

**B1, on the base (S1 merged, S2 not applied):**
- C1, C5 and C6 (i) and (ii) fail: there is no `content_chars`.
- C2, C3, C6 (iii), C8, C9, C11, C12, C13 and C14 fail at their in-test import (`ImportError`).
- C7 fails: there is no notice.
- C10 fails: the snippet is `EZRI[:500]`.
- C4 passes (compatibility).
- The two edited pins (8.3) fail their equality.

**Mutation table.** The Builder runs it once, on the final tree, and records it as the campaign of record: the base sha and the sha256 of each of the 7 source files. Every mutant must be killed by the named test.

| M | Mutant | Killed by |
|---|---|---|
| M1 | Search row `content_chars = len(content_text[:200])` | C1, C3 |
| M2 | `snippet_cut_text`: `total >= count` | C2, C4 |
| M3 | Unknown rule `count >= SEARCH_SNIPPET_CHARS` | C2 |
| M4 | `_semantic_body_chars` returns None for a snippet of 200 or more (no read) | C5 |
| M5 | It reads even for a short snippet | C5 (read count) |
| M6 | Remove its `try` | C6 (i) |
| M7 | Notice for every tier | C9 (3) |
| M8 | The tool ignores the context key (always names `read_record`) | C3, C8 (False) |
| M9 | The executor sets the key `True` | C8 (False) |
| M10 | Notice before the path line | C3, C9 (1) |
| M11 | Passive notice removed | C7 |
| M12 | Passive notice names `read_record` | C7 |
| M13 | `NOTEBOOK_READ_BACK_CHARS = 500` | C10, C14 |
| M14 | Read-back rule `total < len(shown)` instead of `total <= len(shown)` | C11 (4000) |
| M15 | Tag offered whatever the slug | C12 (`coil.v2`) |
| M16 | `_notebook_block_lines` drops the notice | C11 |
| M17 | The pull does not pass `total_chars` | C12 |
| M18 | `_READ_NOTEBOOK_TAG_RE` as `[\w]+` | C12 (chain) |
| M19 | `{total}` without `:,` | C3, C2 |
| M20 | `snippet_cut_text` accepts a negative total as known (`type(total) is int` without `and total >= 0`) | C2 (`-1`) |

### 8.2 What the new file does not do

It starts no live vessel. It reads no `%LOCALAPPDATA%` data. It patches no private attribute except the S1 and BF-950 harnesses' own use of `_pending_notebook_reads`. It builds no real file system path with a part over 255 bytes, makes no symlink or junction without S1's `sys.platform` skip pattern, and calls nothing Windows-only without a `sys.platform` skip: the Linux CI runs the whole file, and the Windows gate cannot see a Linux-only failure (S1's lesson).

### 8.3 Edits to existing tests (census, by search)

- `tests/test_bf679_oracle_records_reader_identity.py:741`: becomes `assert set(row) == {"path", "frontmatter", "score", "snippet", "content_chars"}  # BF-1015 S2: the body's length, for the cut notice`.
- `tests/test_ad1138_records_semantic_index.py:486`: becomes `assert set(r.metadata) == {"path", "frontmatter", "content_chars"}  # BF-1015 S2`. Line 465 compares two computed lists and still holds.
- `tests/test_ad1294_read_provenance_rendering.py:96-104` (`_oracle_with`, a census correction found by the M1 run on 2026-12-06): after `svc._match_reason_enabled = False` add `svc._records_store = None  # BF-1015 S2: the semantic conversion passes the store to _semantic_body_chars before it decides to count`, and change the docstring's "the two attributes below" to "the three attributes below". Why: `test_two_authors_render_distinct_bylines_over_the_oracle_path` and `..._over_the_crew_path` failed with `AttributeError: 'OracleService' object has no attribute '_records_store'` at `oracle_service.py:1206`. The double builds the service with `__new__` and sets two attributes, and Section 3d's call site reads `self._records_store` as an argument, so the read happens before `_semantic_body_chars` can return early for a short snippet. With the attribute set to `None` the file passes (31 tests). The census had listed this file as short snippets only. The two other `__new__` doubles in `tests/` (`test_ad607_memory_security.py:454`, `test_ad686c_semantic_stats.py:11`) never reach `_query_records_semantic`. In production `OracleService.__init__` always sets the attribute (`oracle_service.py:431`) and the class reads it directly elsewhere (`:702`, `:1146`), so the source keeps the contract's text.
- Checked by search, unchanged:
  - `test_bf949_notebook_reader_identity.py:37-43, :358-365`: the `RecordsStore.search` caller census. S2 adds no `.search(` call; `_semantic_body_chars` calls `read_entry`.
  - `test_bf950_oracle_result_age.py:55-59`: `_entry_marker` reads the first line after `\n[source:`, which is unchanged.
  - S1's `test_bf1015_s1_read_record.py:792-827` (R19): 10-character content, no total, no notice. `:829-853` (R20): 2,000-character body, context without the key; its path regex `\(record path: (\S+)\)` does not match the notice.
  - `test_ad1139_oracle_query_tool.py:429, :454, :498`: records contents of 4,000 or more characters with no total. They are not 200 long, so they get no notice. `:152`, `:195`: short snippets.
  - `test_ad988_retrieval_reason.py:240-267` (episodic only), `test_memory_architecture.py:105`: short snippets.
  - `test_self_monitoring.py:428-470`, `test_bf950...:336-539`: short bodies; they check `<notebook` tags and `snippet` substrings only.
  - `test_ad1324_srp_layout.py:42-48`: S2 adds no method to any class. Every new function is module level.
  - `test_ad1179_tool_schema_golden.py`: no description changes.

### 8.4 Builder commands (PowerShell, from the worktree root)

```
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
d:/ProbOS/.venv/Scripts/python.exe -c "import probos.cognitive.agentic_dispatch, probos.tools.oracle_query_tool, probos.proactive, probos.cognitive.oracle_service, probos.knowledge.semantic"
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1015_s2_cut_notices.py -v -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1015_s1_read_record.py tests/test_bf679_oracle_records_reader_identity.py tests/test_ad1138_records_semantic_index.py tests/test_ad1139_oracle_query_tool.py tests/test_bf950_oracle_result_age.py tests/test_bf949_notebook_reader_identity.py tests/test_self_monitoring.py tests/test_ad1294_read_provenance_rendering.py tests/test_ad988_retrieval_reason.py tests/test_memory_architecture.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad1357_context_manifest.py tests/test_ad1341_s2_inherited_label.py tests/test_ad1140_publish_finding.py tests/test_ad1141_crew_loop_sigma.py tests/test_bf952_records_keyword_search.py tests/test_bf940_frontmatter_framing.py tests/test_bf940_s3_route_serialisation.py tests/test_records_store.py tests/test_layer_boundaries.py tests/test_ad1324_srp_layout.py tests/test_ad1179_tool_schema_golden.py tests/test_counselor_therapeutic.py tests/test_graduated_zones.py -q -n 0
```
- Print no environment variable other than this one.
- Run no broad gate.
- Do not commit. The orchestrator commits by plumbing.
- Staging files with unrelated Captain work: none expected. Stage by explicit path only.

## Section 9: Trackers and Window

- **PROGRESS.md**, a new head above the BF-1015 S1 head (line 3). Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1015 S2 (<date>), #1904 -- open, slice 2 of 3: a cut Ship's Records snippet says so, and [READ_NOTEBOOK] returns a normal entry whole.**
  - **The change.** Records search results carry the body's length (`content_chars`): the keyword search counts it; the Oracle's semantic path counts a short snippet and reads a long hit once as the same reader. `oracle_query` puts `[snippet: 200 of 1,251 characters; read the whole record with read_record path=...]` after the path line, naming read_record only when the run offers it; the passive Oracle section appends `[snippet: 200 of 1,251 characters]`. `[READ_NOTEBOOK]` reads back up to 4,000 characters and states a cut past that; the self-monitoring pull's 200-character read-back names the tag that shows more.
  - **Recorded limits.** A semantic hit whose record cannot be read shows "may be longer" with no total. More notice text can fit fewer `oracle_query` entries in its 6,000-character budget (the omission note states it). The crew consult renderer, AD-725's lookup and the 150-character previews are unchanged.
  - **Next.** S3: finishing a paged read. Contract `prompts/bf-1015-s2-cut-notices.md`.
  ```
- **DECISIONS.md**, above `### #1904 S1` (line 13):
  ```
  ### #1904 S2 -- BF-1015: a cut Ship's Records snippet says so; [READ_NOTEBOOK] reads back 4,000 characters (<date>, #1904)

  - *Scope.* `records_store.py` (width, `content_chars`, `snippet_cut_text`), `semantic.py` (width tie), `oracle_service.py` (both conversions, the passive line), `oracle_query_tool.py` (notice), `agentic_dispatch.py` (context key), `proactive.py` and `cognitive_agent.py` (read-back). Contract `prompts/bf-1015-s2-cut-notices.md`.
  - *Total at query time.* No index field and no re-index: a semantic hit's total is its snippet's length when shorter than 200, else one `read_entry` as the same reader; failure gives "may be longer".
  - *Tool named only when callable.* The executor sets `read_record_offered` from the final offer; callers cannot inject it (extras allowlist). The passive section never names a tool.
  - *Fix 3.* The proactive cycle runs no tool loop, so the read-back is raised to 4,000 with a cut notice instead of a pointer to read_record.
  - *Not changed.* The 150-character previews (not reads), the crew consult renderer, AD-725's lookup.
  ```
- **Commit subject** (the orchestrator commits): `#1904 S2: a cut records snippet says so, and READ_NOTEBOOK returns a normal entry whole`. **PR title:** `#1904 S2: cut notices on the records search and a whole READ_NOTEBOOK read-back`. Neither has an AD- or BF- token. ASCII only.
- **Ledger pair.** Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`) after the tracker edits. Expected diff:
  - `ad-ledger-snapshot.json` changes its `git` header only;
  - `open-ads-report.md` keeps BF-1015 allocated-open;
  - no other row changes state.

  If BF-1015 shows as shipped, fix the text, not the generator.
- **roadmap.md:** no row. The issue is the tracker. #1904 stays open until S3.
- **Window.**
  - One lane's frozen broad gate runs at a time; the gate lock is shared by every worktree of `D:\ProbOS` (`docs/development/nightly-gate.md:8`).
  - No broad gate starts in a nightly window: the nightly run stage holds or waits on that lock until 05:00 local (`nightly-gate.md:7-8`).
  - The orchestrator runs `scripts/run_test_gate.py --preflight-only` and the receipted broad gate. The Builder runs focused tests only, and none while another lane's broad gate holds the host.

## What This Does NOT Change

- Records search ranking, result count and access rules. `read_entry`, `record_is_readable`, `read_record` and S1's path line and marker line.
- The semantic index rows, `index_record`, `reindex_records` and `_RECORD_DOC_CHARS`. Nothing is re-indexed.
- `OracleQueryTool.description`, `_ORACLE_DISPOSITION`, `_MAX_ENTRY_CHARS` and `_MAX_OUTPUT_CHARS`.
- `crew_executor._render_commons_entry`, `query_refs` and `MemoryRef`. `dm_targeted_lookup._stringify` gains `content_chars=N` through the row, and nothing else.
- The 150-character previews (`proactive.py:2794`, `:2935`).
- No config field and no event type. The effect table and plan-mode set are unchanged.

## Acceptance Criteria

1. Ezri's 1,251-character entry, found by `oracle_query`, shows `[snippet: 200 of 1,251 characters; read the whole record with read_record path=notebooks/Ezri/self-introspection-gap.md]` after its path line, and `read_record` with that path returns it whole (C3, C8).
2. The notice names `read_record` only when the run offers it (C3, C8). The passive section states the cut and names no tool (C7).
3. An entry of 200 characters or fewer carries no notice (C4). The semantic path gives the same totals with no index change (C5). An unreadable hit says "may be longer" (C6).
4. `[READ_NOTEBOOK]` returns a normal entry whole (C10) and states a cut past 4,000 (C11). The pull's notice names a tag that the parser accepts, and following it returns the entry whole (C12).
5. B1 holds, every mutant is killed, and the commands in 8.4 pass.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-05)

Tree `98fc1c73` (main `4f7096f3` plus S1). Outside S1's files it equals `4f7096f3`.

```
src/probos/knowledge/records_store.py
  19-22: imports cognitive.provenance, execution.command_env, utils (no cognitive.oracle_service / agentic_dispatch)
  272-274: _SEARCH_BM25_K1 / _SEARCH_BM25_B / _SEARCH_LIMIT = 20
  314-328: _load_document ... return frontmatter, rest.strip(), unparsed
  349-362: _search_read_document ... return frontmatter, rest.strip(), block, unparsed   (block None -> raw)
  526-531: ranked.append((key, {"path", "frontmatter", "score", "snippet": content_text[:200]}, block, md_file))
  877-886: index_record(path=path, content=content, ...)   (write path)
  897: def set_semantic_indexer   990: async def write_notebook(callsign, topic_slug, content, *, department=...)
  1490-1495: async def read_entry(self, path, reader_id, reader_department="")   1505-1507: missing file -> None
src/probos/knowledge/semantic.py
  20-26: from probos.knowledge.records_store import (FRONTMATTER_UNPARSED_KEY, _CLASSIFICATION_LEVELS, ...)
  31: _RECORD_DOC_CHARS = 4000   32: _RECORD_SNIPPET_CHARS = 200  # Mirrors RecordsStore.search's snippet width.
  446-457: metadatas=[{"type", "path", ..., "snippet": content[:_RECORD_SNIPPET_CHARS], ...}]   (no length)
  553-561: results.append({"type", "id", "document", "score", "metadata": metadatas[i]})
  683-790: reindex_records; 792-818: _indexed_record_paths (skips rows it holds)
src/probos/runtime.py  3985-3987: "stranded 1,955 of 2,455 records"
config/system.yaml  787: semantic_index_enabled: true   673: oracle_query_enabled: true   2469: tool_result_max_chars: 6000
src/probos/cognitive/oracle_service.py
  22: from probos.knowledge.archive_store import LABEL_THIS_CREW, inheritance_label  # AD-1341 S2
  177-247: _fuse_record_results; 228-230 first writer (semantic) wins the payload; 245-247 break / return fused
  744-810: query_formatted; 787-788 path in meta; 791 content_preview = r.content[:300]; 800 line += f") {content_preview}"
  1088-1115: _query_records_keyword; 1096 self._records_store.search; 1107 content=r.get("snippet"...); 1109-1112 metadata
  1117-1165: _query_records_semantic(query_text, *, k, reader_id, reader_department); 1152 content=...; 1157-1162 metadata
src/probos/cognitive/provenance.py  197-199 render(); 216 metadata=result.metadata
src/probos/cognitive/cognitive_agent.py
  1110-1125: _notebook_block_lines ... return [f"<notebook {attributes}>", nb_content["snippet"], "</notebook>"]
  4891-4895: _conversational_agentic_will_run: "a 1:1 direct_message (not group / ward-room / proactive)"
  9722-9733, 11634-11649: both renderers (index line shows topics; block via _notebook_block_lines)
  10070-10072: sensorium warning_chars 10_000 (telemetry)
  12061-12067: oracle.query_formatted(..., k_per_tier=3, max_chars=2000)
src/probos/cognitive/sub_tasks/query.py  274: formatted = await oracle.query_formatted(
src/probos/config_models/agentic.py  511: "group / ward-room / proactive / vision turns keep the single-pass path"
src/probos/proactive.py
  9: import re   49: from probos.cognitive.provenance import iso_utc, record_write_time
  341-358: _notebook_read_back(topic, snippet, frontmatter) -> {"topic","snippet","updated","revision"}
  2794: "body": p["body"][:150]   2935: preview = entry_data["content"][:150]...
  2987-3001: search(dept, ..., directory=f"notebooks/{callsign}") ... top.get("snippet", "")[:300], top.get("frontmatter"),
  3011-3021: read_entry(f"notebooks/{callsign}/{topic_slug}.md", ...) ... entry.get("content", "")[:500]
  3605-3611: read_nb_pattern = r'\[READ_NOTEBOOK\s+([\w-]+)\]' ... re.sub(read_nb_pattern, '', text).strip()
src/probos/cognitive/agentic_dispatch.py
  89-95: from probos.tools.executor import (...) / from probos.tools.protocol import (
  122-141: _AGENTIC_EXTRA_CONTEXT_KEYS (no read_record_offered)
  3801-3826: tool_ids = list(dict.fromkeys([...])) ... plan-mode filter   4244-4251: _context.update({...})
src/probos/cognitive/decomposer.py  52-59: _CAPABILITY_GAP_RE
tests/test_bf679_oracle_records_reader_identity.py  156-168 _oracle(...); 741 set(row) == {"path","frontmatter","score","snippet"}
tests/test_ad1138_records_semantic_index.py  53-60 layer fixture; 465; 486 set(r.metadata) == {"path", "frontmatter"}
tests/test_bf949_notebook_reader_identity.py  37-43 _RECORDS_SEARCH_CALLERS; 48-51 _store; 333-365 census
tests/test_bf950_oracle_result_age.py  55-59 _entry_marker; 89-135 _self_monitoring/_sensorium_render/_proactive_render/_notebook_tags
tests/test_ad1139_oracle_query_tool.py  56-59; 65-74 _RecordingOracle; 86-117 _ScriptedLLM; 202-215 _result; 231-256 _agentic_runtime; 429; 454; 498
tests/test_self_monitoring.py  177 _make_agent (id "agent-1"); 194 _make_runtime; 218 _make_loop; 662-711 READ_NOTEBOOK parsing
tests/test_ad1324_srp_layout.py  42-48 TARGETS
docs/development/nightly-gate.md  8: the shared gate lock
```

### S1-dependent citations (check these again on the new main)

```
src/probos/tools/oracle_query_tool.py  48 import; 72 _MAX_ENTRY_CHARS = 1200; 138-161 S1 helper block (4b SEARCH);
                                       164 def _render(envelopes: list[Any]) -> tuple[str, int]:; 180 candidate line; 293-294 invoke
src/probos/cognitive/agentic_dispatch.py  155 "read_record" in _GATED_TOOL_IDS; 3674-3685 read_record_ids; 3805 *read_record_ids
src/probos/startup/communication.py  84-88 _register_oracle_query_tool(tool_registry, enabled, oracle); 132-138 _register_read_record_tool(..., records_store, registry, ontology); 891
src/probos/tools/read_record_tool.py  55 TOOL_ID = "read_record"; 69 _HEADER_WHOLE
tests/test_bf1015_s1_read_record.py  47 _EZRI_PATH; 102-131 _agents/_ontology/_resolver/_tool; 154-155 _whole; 164-169 _text; 792-827 R19; 829-853 R20
PROGRESS.md 3 (S1 head); DECISIONS.md 13 (### #1904 S1)
```
If a review repair renames any of these, re-point the SEARCH blocks and test imports before building. 4b's SEARCH must match S1's merged text exactly.

## Re-verified on main `a59f5781` (2026-12-06, the orchestrator)

BF-1015 S1 merged as PR #2062 (merge commit `a59f5781`, tree `949cd798`, the gated tree). Run on that tree before the Builder starts:

- `git diff --stat 98fc1c73 a59f5781` over the files this contract cites (the draft's S1 candidate to the merged main): two files differ, `src/probos/tools/read_record_tool.py` (+77/-23) and `tests/test_bf1015_s1_read_record.py` (+501/-12), the work of S1's three review amendments and its Linux CI repair. Every other cited file is byte-identical.
- A check script read this contract's own code blocks against the `a59f5781` tree: all 24 SEARCH/REPLACE pairs of Sections 1 to 7 match exactly once and apply in order, and each of the 7 edited `.py` files compiles.
- A second script checked 57 line citations of the non-S1 files (each cited text must appear within its cited line range; a deliberately wrong citation is reported as a miss): 0 misses.
- The S1-dependent block above holds at the lines it gives; Section 8.3's two S1 test citations (R19 and R20) were re-pointed to `:792-827` and `:829-853`. `_entry_text` is at `tools/oracle_query_tool.py:156-161`, `read_record_ids` at `agentic_dispatch.py:3676-3685`, and the tuple that holds `*read_record_ids`, with the plan-mode filter after it, at `:3801-3826`.
- The helpers Section 8.1 imports exist: S1's `_read_record_module` (`:96`), `_text` (`:164`), `_resolver` (`:123`), `_agents` (`:102`), `_ontology` (`:113`), `_EZRI_PATH` (`:47`), `_tool` (`:127`) and `_whole` (`:154`); `_oracle` (`test_bf679_oracle_records_reader_identity.py:156`), `_store` (`test_bf949_notebook_reader_identity.py:48`), `_self_monitoring` (`test_bf950_oracle_result_age.py:89`), `_sensorium_render` (`:109`), `_proactive_render` (`:114`), `_ScriptedLLM` (`test_ad1139_oracle_query_tool.py:86`), `_RecordingOracle` (`:65`), `_result` (`:202`), `_agentic_runtime` (`:231`), `_make_loop` (`test_self_monitoring.py:218`), `_make_runtime` (`:194`) and `_make_agent` (`:177`).
- Trackers (Section 9): `PROGRESS.md` line 3 is the S1 head, so the S2 head goes above it; `DECISIONS.md` line 13 is `### #1904 S1`, so the S2 entry goes above it.

## Absence Verified (2026-12-05)

```
A1 CLAIM: no "content_chars" key exists in src
   RUN:   Grep "content_chars" src/probos
   FOUND: config_models/agentic.py:932,934,1036; publish_finding_tool.py:276,293,304,350,469; claims.py:50-51; communication.py:185,229,907 -- all max_content_chars
   HOLDS: yes
A2 CLAIM: the proactive cycle runs no tool loop
   RUN:   Grep "agentic|READ_NOTEBOOK" src/probos/proactive.py ; Grep "WorkItemAgenticExecutor\(" src/probos
   FOUND: proactive.py none with "agentic"; executor built at cognitive_agent.py:2548 (work items), :4967 (DM, gated by :4891-4895), :5808, delegate_task_tool.py:467, finalize.py:2598,3859
   HOLDS: yes
A3 CLAIM: [READ_NOTEBOOK] is parsed in one place
   RUN:   Grep "read_nb_pattern|READ_NOTEBOOK" src/probos
   FOUND: proactive.py:257 (docstring), 3604-3611, 3994 (comment); cognitive_agent.py:9729, 11643 (prompt text)
   HOLDS: yes
A4 CLAIM: no test pins _notebook_read_back or an exact notebook_content dict, nor semantic._RECORD_SNIPPET_CHARS
   RUN:   Grep "_notebook_read_back|notebook_content\"\] ==|_RECORD_SNIPPET_CHARS" tests
   FOUND: none
   HOLDS: yes
A5 CLAIM: no test pins the executor's tool context as an exact dict
   RUN:   Grep "== \{\s*\"agent_id\"|set\(context\)|set\(ctx\)" tests
   FOUND: test_ad1187_agent_work_pull.py:1071 (agent_work_runner's claim context), test_browser_session_lifecycle.py:1411 (a test-built dict)
   HOLDS: yes
A6 CLAIM: no test pins the records search row's or the records OracleResult's key set, other than the two edited in 8.3
   RUN:   Grep "\"snippet\"" tests ; Grep "set\(\w+\.metadata\)" tests
   FOUND: test_bf679...:741 and test_ad1138...:486 (edited); the others build rows or check substrings
   HOLDS: yes
A7 CLAIM: S2 adds no RecordsStore.search caller (BF-949 census)
   RUN:   the census rule (test_bf949...:347-354) over the new code: .search( with a receiver naming records
   FOUND: _semantic_body_chars calls records_store.read_entry; no new .search(
   HOLDS: yes
```

## Prior Art and Blind Spots

**Internal.**
- S1's `read_record` and its path line: **absorbed**. The notice points to them.
- BF-889 `read_page` section headers (`web_agents.py:139-147`) and AD-1361 (a tool result states the whole): **absorbed**. Shown and total are given, with the next action where one exists.
- BF-950's read-back dating (`_notebook_read_back`): **extended**, not replaced.
- BF-684's "the rows already indexed stay" (`semantic.py:705-716`): **respected**. That is why the total is counted at query time.

**External.** Date used: 2026-12-05; one bounded search.
- [Vercel, tool output design](https://vercel.com/academy/build-ai-agent-harness/tool-output-design): cap the output, then say how much was cut, with the total. **Absorbed** in "200 of 1,251".
- [Building Effective AI Coding Agents for the Terminal (arXiv 2603.05344)](https://arxiv.org/pdf/2603.05344): a recovery hint tailored to what the current agent can do. **Absorbed** as the conditional `read_record` naming and the `[READ_NOTEBOOK]` hint.
- [everruns-core truncation_info](https://docs.rs/crate/everruns-core/0.9.0/source/src/truncation_info.rs): a resume hint paired with the next offset. **Considered.** `read_record` takes the path, and S1's headers carry offsets.
- [Same Simulation, Different Evidence (arXiv 2610.26836)](https://arxiv.org/pdf/2610.26836): agents often leave a truncated report's full file unopened. **Recorded as a blind spot**: a notice is necessary, not sufficient. Whether to read on is S3's subject.
- [Pydantic AI tool-output limits](https://pydantic.dev/docs/ai/harness/tool-output-limits/index.md) (spill versus truncate): **rejected**. The record already is the spill, and `read_record` reads it.
- Reference-projects rows: none relevant is overdue (harness rows were reviewed after 2026-09-06). The overdue rows (Hermes Agent 2026-06-06, MCP Apps, AgentSkills.io, AG-UI) do not bear on cut notices: **considered, deferred**.

**Blind spots settled here:**
1. Most semantic rows on the live vessel predate any new field, so the total is counted at query time.
2. A notice naming a tool the agent is not offered, so the name depends on the run's offer.
3. The passive section reaching tool-less turns, so it names no tool.
4. A pointer to a tag the parser would reject (a dotted slug), so the tag is checked against the parser's own pattern.
5. A notice cut by `_cap_entry`, prevented by C14.
6. A body of exactly 200 characters falsely called cut, prevented by the strict rule.

**Considered, deferred:**
- Notices in `crew_executor._render_commons_entry` (400-character entries, no path) and in AD-725's lookup.
- Fusion preferring the keyword axis's known total over a semantic None (done in review round 1: Section 10, F6).
- The sensorium telemetry warning on a 4,000-character read-back cycle.

---

## Section 10: Round-1 repair (2026-12-06)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (b1015s2r1), appended by the orchestrator.

Applies to the committed candidate `aa5199fb` (tree `a9d3b21e`). This section replaces the parts of Sections 2 to 9 that it names: the semantic rule in 3(a), Section 3's `_semantic_body_chars`, the `tool_ids` sentence in 3(b), rows C5 and C6 (ii) of 8.1, mutants M4 and M5, and the tracker sentences quoted in 10.6. Everything else in Sections 1 to 9 stays as it is, including the notice wording, the 4,000-character bound and the context key's name.

### 10.0 Decisions

| F | Decision | Reason |
|---|---|---|
| F1 (P1) | Repair with design (A): every semantic hit is read once as the same reader. If `read_entry` returns None, the hit is dropped. | The index row can be stale after a failed best-effort update (`set_semantic_indexer(None)` reproduces it). `read_entry` makes the current access decision, and it is the same check `read_record` applies. |
| F5 (P2, ordinary) | Repair with (A): the "snippet under 200 is the whole body" shortcut is removed. | The shortcut trusted a stale row. The read gives the current length, so the notice says `150 of 1,251`. |
| F6 (P2) | Repair: fusion keeps a length that either axis counted. When both counted, the keyword axis wins. | Treated as ordinary reach, though rare: `records_store.py:1586-1590` names a sharing violation as a real way for a read of an existing file to fail. The change is eight lines and needs no new state. |
| F2 (P2, ordinary under AD-1189) | Repair: set the key to `"read_record" in offered_names`. | `offered_names` holds what the first offer actually showed, after dedupe and after `present()` withheld tools (`agentic_dispatch.py:3985-3988`, `tool_manifest.py:217-222`). A later `load_tools` does not set the key. The cost is a missed pointer; the notice never names a tool the model cannot call. |
| F3 (P2, ordinary) | Repair: add the public predicate `record_path_accepted` to `read_record_tool.py`. The notice names `read_record` only for a path that predicate accepts exactly as printed. | `read_record`'s own `_record_path` (`read_record_tool.py:100-114`) is the authority. The tools-to-tools import stays inside one layer (`layer-import` ranks top-level packages; `check_architecture_principles.py:521`). |
| F4 (P2, ordinary) | Repair: use `.removesuffix(".md")` at `proactive.py:3031`. | After the change, topic + ".md" is always the file's own name. A queued slug comes only from `_READ_NOTEBOOK_TAG_RE` (`[\w-]+`, so it has no dot), and the read path at `proactive.py:3046` appends ".md", so nothing else in S2's chain changes. `notebook_quality.py:98, :230` uses the same idiom but offers no tag, so it goes to the follow-ups (10.8). |
| F9 (P3) | Correct the two texts. | `OracleService()` takes no required argument (`tests/test_ad686_oracle_semantic_tier.py:45`). C4 passes on the base source by design. |
| F7, F8 | Follow-up, no repair (10.8). | Only an injected fault reaches them, and neither is a regression from the base. |

**D1 ranking: A, then B, then C.**
- **A, chosen.**
  - Correctness: each total is the record's length at query time.
  - Access control: what `read_entry` decides now overrides the index metadata. The search filter is never looser than `read_entry` (`test_bf679...:652-659` documents the one divergence, and it is on the closed side), so a hit is dropped only when the row is stale or the file is gone.
  - Compatibility: the change only removes hits.
    - A store with no `read_entry`, or one that raises, keeps the hit with no total.
    - So does a missing store: Tier 2 runs only when there is a store (`oracle_service.py:702`).
  - Cost: at most k reads per query (3 from both callers). The reviewer measured three extra reads at k=3, at a median of 1.8 ms each on a copy of the live vessel.
- **B, rejected.** `read_entry` returns None both for a refusal and for a missing file (`records_store.py:1530-1531`, `:1549-1552`), so telling them apart takes a second I/O call that can race. Keeping the hit of a deleted record also has no value: its text belongs to a record that no longer exists, and `read_record` would answer `NO_RECORD`.
- **C, rejected.** It keeps showing text the record now refuses to this reader.
- **Snippet refresh: no.** The text shown stays as indexed. For a hit that survives, the reader may read the record now, so stale text is a freshness problem, not an access one. Refreshing it would change every semantic payload. This is follow-up 10.8 (iv).
- **F1's older exposure: no separate issue.** The Oracle is the only caller that passes `records_scope` (`oracle_service.py:1195`), and `semantic.py:522-523` drops records whenever no scope is passed. So (A) ends the exposure everywhere. Record it in DECISIONS (10.6) and in the PR body.

### 10.1 Source edits (SEARCH/REPLACE against `aa5199fb`, applied in order; each SEARCH matches once)

**E1. `src/probos/cognitive/oracle_service.py`: the import (`:23-27`).** `SEARCH_SNIPPET_CHARS` is no longer used.

SEARCH:
```python
from probos.knowledge.records_store import (  # BF-1015 S2 (#1904)
    CONTENT_CHARS_KEY,
    SEARCH_SNIPPET_CHARS,
    snippet_cut_text,
)
```
REPLACE:
```python
from probos.knowledge.records_store import (  # BF-1015 S2 (#1904)
    CONTENT_CHARS_KEY,
    snippet_cut_text,
)
```

**E2. The same file: fusion state (`:218-220`).**

SEARCH:
```python
    by_path: dict[str, OracleResult] = {}
    best_score: dict[str, float] = {}
    rankings: list[list[str]] = []
```
REPLACE:
```python
    by_path: dict[str, OracleResult] = {}
    best_score: dict[str, float] = {}
    known_chars: dict[str, int] = {}  # BF-1015 S2: a body length an axis counted, by path
    rankings: list[list[str]] = []
```

**E3. The same file: fusion loop (`:235-236`).**

SEARCH:
```python
            by_path.setdefault(path, result)
        rankings.append(ranking)
```
REPLACE:
```python
            by_path.setdefault(path, result)
            # BF-1015 S2 (#1904): keep a body length either axis counted for this path. The keyword axis is read
            # second, so its count wins when both counted; each is the record's length at this query.
            counted = _body_chars((result.metadata or {}).get(CONTENT_CHARS_KEY))
            if counted is not None:
                known_chars[path] = counted
        rankings.append(ranking)
```

**E4. The same file: fused result (`:243-249`).**

SEARCH:
```python
        fused.append(OracleResult(
            source_tier=source.source_tier,
            content=source.content,
            score=best_score.get(path, source.score),
            metadata=source.metadata,
            provenance=source.provenance,
        ))
```
REPLACE:
```python
        metadata = source.metadata
        counted = known_chars.get(path)
        if (
            counted is not None
            and isinstance(metadata, dict)
            and _body_chars(metadata.get(CONTENT_CHARS_KEY)) != counted
        ):
            # BF-1015 S2: the payload's axis did not count the body, or counted it differently. A copy carries the
            # count, so the input result is not changed.
            metadata = {**metadata, CONTENT_CHARS_KEY: counted}
        fused.append(OracleResult(
            source_tier=source.source_tier,
            content=source.content,
            score=best_score.get(path, source.score),
            metadata=metadata,
            provenance=source.provenance,
        ))
```

**E5. The same file: replace `_semantic_body_chars` whole (`:260-290`).**

SEARCH:
```python
async def _semantic_body_chars(
    records_store: Any,
    path: Any,
    snippet: Any,
    *,
    reader_id: str,
    reader_department: str,
) -> int | None:
    """BF-1015 S2 (#1904): the length of a semantic hit's record body, for its cut notice.

    The index row holds the body's first ``SEARCH_SNIPPET_CHARS`` characters and not its length, and rows already
    indexed are kept as they are. A shorter snippet is the whole body, so its length is the answer with no read.
    Otherwise the entry is read once, as this reader, through ``read_entry`` (the rules the search applies). A
    missing, refused or failed read gives None, and the notice then says the record may be longer.
    """
    if type(snippet) is not str:
        return None
    if len(snippet) < SEARCH_SNIPPET_CHARS:
        return len(snippet)
    if records_store is None or type(path) is not str or not path:
        return None
    try:
        entry = await records_store.read_entry(path, reader_id=reader_id, reader_department=reader_department)
    except Exception:
        logger.warning(
            "BF-1015 S2: could not read record %s to count its length; its cut notice gives no total",
            path, exc_info=True,
        )
        return None
    content = entry.get("content") if type(entry) is dict else None
    return len(content) if type(content) is str else None
```
REPLACE:
```python
async def _semantic_hit_body(
    records_store: Any,
    path: Any,
    *,
    reader_id: str,
    reader_department: str,
) -> tuple[bool, int | None]:
    """BF-1015 S2 (#1904): whether a semantic hit is shown, and its record body's length for the cut notice.

    The index row holds neither, and it can be stale: its best-effort update can fail after the record is
    rewritten (a narrower classification, a longer body). So each hit is read once, as this reader, through
    ``read_entry``, the access decision read_record also applies. ``read_entry`` giving None (the reader may not
    read the record now, or it is gone) drops the hit: ``(False, None)``. A read that raises keeps the hit with no
    total and logs a WARNING. A hit with no store or no usable path cannot be read and is kept with no total.
    Otherwise ``(True, len(content))``. The row's text is shown as indexed; it is not refreshed from the read.
    """
    if records_store is None or type(path) is not str or not path:
        return True, None
    try:
        entry = await records_store.read_entry(path, reader_id=reader_id, reader_department=reader_department)
    except Exception:
        logger.warning(
            "BF-1015 S2: could not read record %s to count its length; its cut notice gives no total",
            path, exc_info=True,
        )
        return True, None
    if entry is None:
        return False, None
    content = entry.get("content") if type(entry) is dict else None
    return True, (len(content) if type(content) is str else None)
```

**E6. The same file: the semantic conversion (`:1204-1209`).**

SEARCH:
```python
            # BF-1015 S2 (#1904): the body's length, for the cut notice; the index row does not hold it.
            body_chars = await _semantic_body_chars(
                self._records_store, metadata.get("path", ""), metadata.get("snippet", ""),
                reader_id=reader_id, reader_department=reader_department,
            )
            results.append(OracleResult(
```
REPLACE:
```python
            # BF-1015 S2 (#1904): the reader's current access decision and the body's length. The index row holds
            # neither and may be stale, so a hit the reader may not read now (or whose record is gone) is not shown.
            shown, body_chars = await _semantic_hit_body(
                self._records_store, metadata.get("path", ""),
                reader_id=reader_id, reader_department=reader_department,
            )
            if not shown:
                continue
            results.append(OracleResult(
```

**E7. `src/probos/cognitive/agentic_dispatch.py` (`:4251-4252`).**

SEARCH:
```python
                # BF-1015 S2 (#1904): oracle_query's cut notice names read_record only when this run offers it.
                RECORD_READER_OFFERED_KEY: "read_record" in tool_ids,
```
REPLACE:
```python
                # BF-1015 S2 (#1904): oracle_query's cut notice names read_record only when this run's first offer
                # shows its definition (offered_names, filled by _build_tools above). A tool AD-1189 withheld cannot
                # run until load_tools loads it, and a later load does not set this key.
                RECORD_READER_OFFERED_KEY: "read_record" in offered_names,
```

**E8. `src/probos/tools/read_record_tool.py`: the public predicate (after `_record_path`, `:112-117`).**

SEARCH:
```python
    if parts[0].lower() == "_archived" or not path.lower().endswith(".md"):
        return None
    return path


def _parse_offset(raw: object) -> int | None:
```
REPLACE:
```python
    if parts[0].lower() == "_archived" or not path.lower().endswith(".md"):
        return None
    return path


def record_path_accepted(raw: object) -> bool:
    """BF-1015 S2 (#1904): True when this tool accepts ``raw``, exactly as given, as its ``path`` (DD-3).

    oracle_query's cut notice names read_record only for such a path, so the call it suggests is not refused for
    the path's shape. A path accepted only after stripping is refused here: the notice prints it unstripped.
    """
    return type(raw) is str and _record_path(raw) == raw


def _parse_offset(raw: object) -> int | None:
```

**E9. `src/probos/tools/oracle_query_tool.py`: the import, the key's comment and `_cut_notice` (`:48-49`, `:144-145`, `:172`, `:182-183`).**

SEARCH:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
from probos.tools.protocol import ToolResult, ToolType
```
REPLACE:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
from probos.tools.protocol import ToolResult, ToolType
from probos.tools.read_record_tool import record_path_accepted  # BF-1015 S2 round 1
```
SEARCH:
```python
#: BF-1015 S2 (#1904): the agentic executor sets this context key to True when the run offers read_record
#: (cognitive/agentic_dispatch.py, the run's context), so a cut notice names that tool only where it can be called.
```
REPLACE:
```python
#: BF-1015 S2 (#1904): the agentic executor sets this context key to True when the run's first offer shows
#: read_record's definition (cognitive/agentic_dispatch.py, the run's context), so a cut notice names that tool only
#: where it can be called.
```
SEARCH:
```python
    It names read_record and the path only when the run offers read_record and the path is usable.
```
REPLACE:
```python
    It names read_record and the path only when the run offers read_record and read_record accepts the path as
    printed (``record_path_accepted``); otherwise it is the plain count notice.
```
SEARCH:
```python
    path = _record_path(envelope)
    if record_reader and path:
```
REPLACE:
```python
    path = _record_path(envelope)
    # Round 1: read_record's own shape check, so the call the notice suggests is not refused for the path's shape.
    if record_reader and record_path_accepted(path):
```

**E10. `src/probos/proactive.py` (`:3031`).**

SEARCH:
```python
                            top.get("path", "").split("/")[-1].replace(".md", ""),
```
REPLACE:
```python
                            # BF-1015 S2 round 1: one ".md" off the end, so the topic is the file's own name and
                            # a [READ_NOTEBOOK] tag offered for it queues a read of that same file.
                            top.get("path", "").split("/")[-1].removesuffix(".md"),
```

### 10.2 Test edits (`tests/test_bf1015_s2_cut_notices.py` unless named; against `aa5199fb`)

**T1 (F9). Module docstring (`:6-7`).**

SEARCH:
```python
``WorkItemAgenticExecutor`` and the proactive loop's self-monitoring pull. Every name S2 adds is imported inside the
test that uses it, so the file collects on the unfixed code and each test fails on its own.
```
REPLACE:
```python
``WorkItemAgenticExecutor`` and the proactive loop's self-monitoring pull. Every name S2 adds is imported inside the
test that uses it, so the file collects on the unfixed code and every test but one fails there on its own. That
one, ``test_an_entry_of_200_characters_or_fewer_carries_no_notice`` (C4), pins compatibility and passes on both.
```

**T2. Imports (`:20-23`, `:29`).** These names already exist on the base source, so they are imported at module level.

SEARCH:
```python
from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.provenance import ProvenanceEnvelope
```
REPLACE:
```python
from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.oracle_service import OracleResult, _fuse_record_results
from probos.cognitive.provenance import ProvenanceEnvelope
from probos.cognitive.swe_harness.tool_call import ToolCallRequest
```
SEARCH:
```python
from tests.test_ad1139_oracle_query_tool import _RecordingOracle, _ScriptedLLM, _agentic_runtime, _result
```
REPLACE:
```python
from tests.test_ad1139_oracle_query_tool import _RecordingOracle, _ScriptedLLM, _agentic_runtime, _result
from tests.test_ad1189_deferred_tool_schemas import _HeavyTool, _ScriptedLLM as _StepLLM
```

**T3. `_ReadCounter` gains the keyword axis (`:94`).**

SEARCH:
```python
        return await self._store.read_entry(path, reader_id, reader_department)
```
REPLACE:
```python
        return await self._store.read_entry(path, reader_id, reader_department)

    async def search(self, *args: Any, **kwargs: Any) -> Any:
        """The real store's keyword search, not counted (the Oracle's keyword axis calls it)."""
        return await self._store.search(*args, **kwargs)
```

**T4. C5: every hit is read (`:231`).**

SEARCH:
```python
    assert reads.paths == [_EZRI_PATH]
```
REPLACE:
```python
    assert sorted(reads.paths) == sorted([_EZRI_PATH, _B150_PATH])  # round 1: every hit is read once, short or long
```

**T5. C6 (ii): a hit whose record is gone is dropped (`:252-257`).**

SEARCH:
```python
    (store.repo_path / _EZRI_PATH).unlink()
    unlinked = await _oracle(records_store=store, semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [r.metadata["path"] for r in unlinked] == [_EZRI_PATH]  # premise: the index row outlives the file
    assert [r.metadata["content_chars"] for r in unlinked] == [None]
```
REPLACE:
```python
    (store.repo_path / _EZRI_PATH).unlink()
    rows = await layer.search(
        "introspection gap", types=["records"], limit=5, include_episodes=False,
        records_scope="ship", reader_id="Ezri", reader_department="medical",
    )
    assert [row["metadata"]["path"] for row in rows] == [_EZRI_PATH]  # premise: the index row outlives the file
    unlinked = await _oracle(records_store=store, semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert unlinked == []  # round 1: read_entry gives None for a record that is gone, so the hit is not shown
```

**T6 (F4). C12: a third case and a check on the topic (`:414-418`, `:428-430`).**

SEARCH:
```python
        pytest.param(
            "coil.v2", "[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]", id="coil.v2",
        ),
    ],
)
```
REPLACE:
```python
        pytest.param(
            "coil.v2", "[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]", id="coil.v2",
        ),
        # Round 1: ".md" inside the name is kept, so the topic is the file's own name, has a dot, and offers no tag.
        pytest.param(
            "coil.md-v2", "[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]",
            id="coil.md-v2",
        ),
    ],
)
```
SEARCH:
```python
    notebook = result["notebook_content"]
    assert notebook["snippet"] == COIL[:200]
```
REPLACE:
```python
    notebook = result["notebook_content"]
    assert notebook["topic"] == slug  # round 1: the file name less one ".md"
    assert notebook["snippet"] == COIL[:200]
```

**T7. New tests C15 to C19, appended after C14 (`:501-502`).**

SEARCH:
```python
    assert len(text) <= _MAX_ENTRY_CHARS
    assert _cap_entry(text) == text
```
REPLACE:
````python
    assert len(text) <= _MAX_ENTRY_CHARS
    assert _cap_entry(text) == text


async def test_a_semantic_hit_the_reader_may_no_longer_read_is_dropped(store: RecordsStore, layer: Any) -> None:
    """Round 1 (F1): indexed as ship-readable, then made private while the best-effort index update was lost."""
    store.set_semantic_indexer(layer)
    await store.write_notebook(
        "Ezri", "self-introspection-gap", EZRI, department="medical", classification="ship",
    )
    store.set_semantic_indexer(None)  # the index update of the next write is lost (the documented failure mode)
    await store.write_notebook(
        "Ezri", "self-introspection-gap", EZRI, department="medical", classification="private",
    )
    rows = await layer.search(
        "introspection gap", types=["records"], limit=5, include_episodes=False,
        records_scope="ship", reader_id="Wesley", reader_department="science",
    )
    assert [row["metadata"]["path"] for row in rows] == [_EZRI_PATH]  # premise: the stale row still admits Wesley
    assert await store.read_entry(_EZRI_PATH, "Wesley", "science") is None  # premise: the record refuses him now

    oracle = _oracle(records_store=store, semantic_layer=layer, enabled=True)
    assert await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id="Wesley", reader_department="science",
    ) == []
    # Tier 2's one entry (OracleService.query, which oracle_query and the passive section both use): absent there too.
    assert await oracle._query_records(
        "introspection gap", k=3, reader_id="Wesley", reader_department="science",
    ) == []

    own = await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in own] == [(_EZRI_PATH, 1251)]  # author reads

    unwired = await _oracle(semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in unwired] == [(_EZRI_PATH, None)]  # no store


async def test_a_stale_short_semantic_row_gets_the_current_total(store: RecordsStore, layer: Any) -> None:
    """Round 1 (F5): a row indexed at 150 characters, then the record rewritten to 1,251 while the update was lost."""
    from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY

    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "b150", B150, department="medical")
    store.set_semantic_indexer(None)
    await store.write_notebook("Ezri", "b150", EZRI, department="medical")
    assert len(B150) == 150 < 200 < 1251 == len(EZRI)  # premise: the row's snippet is short, the record is not

    reads = _ReadCounter(store)
    semantic = await _oracle(records_store=reads, semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.content, r.metadata["content_chars"]) for r in semantic] == [
        (_B150_PATH, B150, 1251),  # the row's text as indexed (not refreshed), and the record's current length
    ]
    assert reads.paths == [_B150_PATH]

    oracle_query = OracleQueryTool(
        oracle=_oracle(records_store=store, semantic_layer=layer, enabled=True, resolver=_resolver()),
    )
    searched = await oracle_query.invoke(
        {"query": "introspection gap", "kind": "records"},
        {"agent_id": "agent-ezri", RECORD_READER_OFFERED_KEY: True},
    )
    assert searched.error is None
    lines = searched.output.splitlines()
    marker = _marker_index(lines)
    assert lines[marker + 1] == f"(record path: {_B150_PATH})"
    # 150 shown of 1,251: 150 < 1,251, so it is a cut; fusion keeps the semantic payload (150 characters).
    expected = "[snippet: 150 of 1,251 characters; read the whole record with read_record path=" + _B150_PATH + "]"
    assert lines[marker + 2] == expected


async def test_fusion_keeps_a_body_length_either_axis_counted(store: RecordsStore, layer: Any) -> None:
    """Round 1 (F6): the payload comes from the semantic axis; its length may come from either axis."""
    from probos.knowledge.records_store import CONTENT_CHARS_KEY

    def hit(metadata: dict[str, Any]) -> OracleResult:
        return OracleResult(
            source_tier="records", content="x" * 200, score=0.5, metadata=metadata, provenance="[ship's records]",
        )

    for semantic_total, keyword_total, expected in ((None, 1251, 1251), (1251, 1300, 1300), (1251, None, 1251),
                                                    (None, None, None)):
        semantic_metadata = {"path": _EZRI_PATH, CONTENT_CHARS_KEY: semantic_total}
        fused = _fuse_record_results(
            [hit(semantic_metadata)], [hit({"path": _EZRI_PATH, CONTENT_CHARS_KEY: keyword_total})], k=3,
        )
        assert [r.metadata[CONTENT_CHARS_KEY] for r in fused] == [expected], (semantic_total, keyword_total)
        assert semantic_metadata == {"path": _EZRI_PATH, CONTENT_CHARS_KEY: semantic_total}  # input not changed
    unkeyed = {"path": _EZRI_PATH}
    assert _fuse_record_results([hit(unkeyed)], [hit({"path": _EZRI_PATH})], k=3)[0].metadata is unkeyed

    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    failing = _ReadCounter(store, error=OSError("the record cannot be read"))
    results = await _oracle(records_store=failing, semantic_layer=layer, enabled=True)._query_records(
        "introspection gap", k=3, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in results] == [(_EZRI_PATH, 1251)]
    assert failing.paths == [_EZRI_PATH]  # the semantic read raised; the keyword axis counted 1,251


async def test_a_read_record_withheld_from_the_first_offer_is_not_named(
    store: RecordsStore, permissions: ToolPermissionStore,
) -> None:
    """Round 1 (F2): with AD-1189 on, read_record is registered and permitted but withheld behind load_tools."""
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    tool_registry = ToolRegistry()
    tool_registry.set_permission_store(permissions)
    _register_oracle_query_tool(
        tool_registry=tool_registry, enabled=True, oracle=_oracle(records_store=store, resolver=_resolver()),
    )
    _register_read_record_tool(
        tool_registry=tool_registry, enabled=True, records_store=store, registry=_agents(), ontology=_ontology(),
    )
    # AD-1189's large probe: withholding it shrinks the offer whatever the two real definitions weigh, so it arms.
    tool_registry.register(_HeavyTool())
    runtime = _agentic_runtime(tool_registry=tool_registry, permission_store=permissions)
    runtime.config.agentic_tools.deferred_tool_schema_threshold_bytes = 1  # every deferrable definition is withheld
    llm = _StepLLM([
        [ToolCallRequest(name="load_tools", arguments={"names": ["oracle_query"]}, id="load-oracle")],
        [ToolCallRequest(
            name="oracle_query", arguments={"query": "introspection gap", "kind": "records"}, id="oracle-call",
        )],
        "commons consulted",
    ])

    outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="agent-ezri",
        instructions="Look up your note before answering.",
        task_text="What did you write about the introspection gap?",
        runtime=runtime,
        department="medical",
        rank="ensign",
        max_iterations=4,
        tier="standard",
    )

    first = {tool["function"]["name"] for tool in llm.requests[0].tools}
    assert "load_tools" in first and not first & {"oracle_query", "read_record"}, first  # premise: both withheld
    second = {tool["function"]["name"] for tool in llm.requests[1].tools}
    assert "oracle_query" in second and "read_record" not in second, second  # premise: only oracle_query loaded
    assert len(llm.requests) == 3
    assert EXPECTED_PLAIN in llm.requests[2].prompt
    assert "read_record path=" not in llm.requests[2].prompt
    assert outcome.final_text == "commons consulted"


def test_the_notice_names_read_record_only_for_a_path_read_record_accepts() -> None:
    """Round 1 (F3): S1's path line prints any printable path of up to 256 characters; read_record refuses more."""
    from probos.knowledge.records_store import CONTENT_CHARS_KEY
    from probos.tools.oracle_query_tool import _entry_text

    refused = [
        "notebooks/Ezri/.handover.md",  # a part that starts with a dot (a real notebook on the vessel)
        "_archived/notebooks/Ezri/x.md",
        "notebooks/Ezri/x.txt",
        "notebooks//x.md",
        "notebooks/Ezri/a:b.md",
        "notebooks\\Ezri\\x.md",
        " notebooks/Ezri/x.md",  # read_record strips it, so the notice would print a string it does not read
    ]
    for path in refused:
        envelope = _envelope("records", "x" * 200, {"path": path, CONTENT_CHARS_KEY: 1251})
        assert _entry_text(envelope, record_reader=True).split("\n") == [
            envelope.tag.format_inline(), f"(record path: {path})", EXPECTED_PLAIN, "x" * 200,
        ], path

    from probos.tools.read_record_tool import record_path_accepted

    accepted = ["notebooks/Ezri/x.md", _EZRI_PATH, LONGEST]
    assert [path for path in accepted if not record_path_accepted(path)] == []
    assert [path for path in refused if record_path_accepted(path)] == []
    assert not record_path_accepted(None) and not record_path_accepted("") and not record_path_accepted(TOO_LONG)
    module = _read_record_module()
    for path in [*accepted, *refused, TOO_LONG]:
        assert record_path_accepted(path) is (module._record_path(path) == path), path  # read_record's own rule
````

**T8 (F9). `tests/test_ad1294_read_provenance_rendering.py` (`:99-100`, `:105`).**

SEARCH:
```python
    ``__new__`` bypasses a constructor that needs the whole runtime; the three
    attributes below are the only ones the paths under test read.
```
REPLACE:
```python
    ``__new__`` sets only the three attributes below, the only ones the paths
    under test read (``OracleService()`` itself takes no required argument).
```
SEARCH:
```python
    svc._records_store = None  # BF-1015 S2: the semantic conversion passes the store to _semantic_body_chars before it decides to count
```
REPLACE:
```python
    svc._records_store = None  # BF-1015 S2: no store, so the semantic conversion reads nothing and keeps each hit
```

### 10.3 Rows of 8.1 that change, new rows, and B1

| # | Change | Fails on `aa5199fb` because | Fails on `a59f5781` |
|---|---|---|---|
| C5 | `read_entry` is called once per hit: the paths are `{_EZRI_PATH, _B150_PATH}`. The totals stay 1251 and 150 (both now from the read). | Only the long hit is read: `[_EZRI_PATH]`. | No `content_chars` (unchanged). |
| C6 (ii) | With the file unlinked, the index row is still in `layer.search` (premise), and `_query_records_semantic` returns `[]`. (i) and (iii) are unchanged. | The hit is kept with `None`. | The hit is kept, so `[]` fails. |
| C12 | Third case `coil.md-v2`: notice `[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]`. Every case also asserts `topic == slug`. | The topic is `coil-v2`, so the notice offers `[READ_NOTEBOOK coil-v2]`. | No `cut_notice` key. |
| C15 | F1, as in T7. Wesley's semantic and fused results are `[]`. Ezri's is `[(_EZRI_PATH, 1251)]`. With no store: `[(_EZRI_PATH, None)]`. | The refused hit is kept: `[hit]`. | The stale hit is shown. |
| C16 | F5. The semantic result is `(_B150_PATH, B150, 1251)`, and `read_entry` is called once. The rendered notice is `[snippet: 150 of 1,251 characters; ... path=notebooks/Ezri/b150.md]`. | The total is 150 with no read, so there is no notice. | No key. |
| C17 | F6. The fused totals are 1251, 1300, 1251 and None for the four cases, and the input metadata is not changed. With no count on either axis, the payload is passed on as the same object. The chain with a raising semantic read gives `(_EZRI_PATH, 1251)`. | Fusion keeps the semantic `None` and 1251. | `ImportError` on `CONTENT_CHARS_KEY`. |
| C18 | F2. The first offer shows `load_tools` without `oracle_query` or `read_record`. After the load, `oracle_query` is shown and `read_record` still is not. The third prompt holds `EXPECTED_PLAIN` and not `read_record path=`. | The key comes from `tool_ids`, so the notice names `read_record`. | There is no notice. |
| C19 | F3. Each of the 7 refused shapes renders `[marker, path line, EXPECTED_PLAIN, content]`. The predicate equals `read_record`'s `_record_path(p) == p` on all 11 paths. | The notice names `read_record` for `.handover.md` (the first refused path). | `TypeError`: `_entry_text` has no `record_reader`. |

**B1 after the repair.** The file has 19 test functions and 24 cases:
- C8 has 2 cases, C11 has 3 and C12 has 3.
- On `a59f5781`, 23 of the 24 cases fail and C4 passes.
- On `aa5199fb`, C5, C6, C12 (`coil.md-v2`), C15, C16, C17, C18 and C19 fail. Every other case passes.

### 10.4 Mutation table changes

Rows that change:

| M | Mutant | Killed by |
|---|---|---|
| M4 (replaced) | `_semantic_hit_body` returns `(True, None)` with no read | C5 (totals), C16 |
| M5 (replaced) | The short-snippet shortcut is restored in the conversion (a snippet under 200 gives its own length, no read) | C5 (read count), C16 |
| M6 (target moved) | `_semantic_hit_body` loses its `try` | C6 (i) |
| M9 (killer added) | The executor sets the key `True` | C8 (False), C18 |
| M21 | A None read keeps the hit (`return True, None`) | C15, C6 (ii) |
| M22 | A raised read drops the hit | C6 (i) |
| M23 | No store drops every hit | C15 (no-store case) |
| M24 | Fusion passes `source.metadata` as it is (ignores `known_chars`) | C17 |
| M25 | The semantic count wins (`known_chars.setdefault`) | C17 (1251, 1300) |
| M26 | Fusion writes the count into the input metadata in place | C17 (input not changed) |
| M27 | The executor key is `"read_record" in tool_ids` | C18 |
| M28 | `_cut_notice` drops `record_path_accepted` (`and path`) | C19 |
| M29 | `record_path_accepted` returns `_record_path(raw) is not None` | C19 (the leading-space path) |
| M30 | The pull's topic uses `.replace(".md", "")` | C12 (`coil.md-v2`) |

**Campaign of record.** Record the base sha and the sha256 of 8 source files: the 7 of Section 8 plus `tools/read_record_tool.py`.
- Rerun every mutant whose file changed in this repair:
  - `oracle_service.py`: M4, M5, M6, M11, M12, M21 to M26;
  - `oracle_query_tool.py`: M7, M8, M10, M28;
  - `agentic_dispatch.py`: M9, M27;
  - `proactive.py`: M13 to M15, M17, M18, M30;
  - `read_record_tool.py`: M29.
- `records_store.py`, `semantic.py` and `cognitive_agent.py` do not change, so M1 to M3, M16, M19 and M20 keep their earlier result.

### 10.5 Census for the drop rule (by search)

- **Only `None` from `read_entry` drops a hit.**
  - A fake store without `read_entry` keeps the hit: the `AttributeError` is caught, a WARNING is logged and the total is None. That covers `tests/test_ad1139_oracle_query_tool.py:132-155` (`_FakeRecordsStore`, used at `:536-565`), whose assertions still hold.
  - A `MagicMock` store raises `TypeError` on `await` and keeps the hit.
  - An `AsyncMock` store returns a `MagicMock`, which keeps the hit with no total.
- **Semantic rows with no file behind them:**
  - `test_ad1138_records_semantic_index.py:568-585` (`_Layer`, `reports/a.md`, which does not exist): the hit is now dropped. The test asserts only the captured kwargs, so it still passes.
  - The `__new__` double at `test_ad1294...:96-106` has no store, so it keeps its hits.
  - `test_bf679`, `test_ad1138` (`:471-516`), `test_ad1140:1333-1357` and `tests/ablation/sigma_rig.py:327-359` write real files through the store. Their readers pass `read_entry`, because the search filter is never looser than it.
- **Fusion:** the hand-built results in `test_bf684_records_index_coverage.py:189-268` carry no `content_chars`, so their metadata passes through unchanged.
- **SRP layout:** S2 still adds no method to any class (`test_ad1324_srp_layout.py`); `record_path_accepted` is module level.

### 10.6 Trackers

**PROGRESS.md (substring replacements; each matches once).**
- `the Oracle's semantic path counts a short snippet and reads a long hit once as the same reader.` becomes `the Oracle's semantic path reads each hit once as the same reader, shows a hit only if that reader may read the record now, and fusion keeps a length either axis counted.`
- `naming read_record only when the run offers it;` becomes `naming read_record only when the run's first offer shows it and read_record accepts the path;`
- `- **Recorded limits.** A semantic hit whose record cannot be read shows "may be longer" with no total.` becomes `- **Recorded limits.** A semantic hit whose read raises shows "may be longer" unless the keyword axis counted the record. A hit the reader may no longer read, or whose record is gone, is not shown; this also ends an exposure older than S2 (a stale index row, left by a failed best-effort index update, showed text the record now refuses). A stale row's text is shown as indexed, with the record's current total.`
- `has 14 test functions (18 cases)` becomes `has 19 test functions (24 cases)`.
- `17 of the 18 cases fail` becomes `23 of the 24 cases fail`.

**DECISIONS.md.**
- **Line 16** (the whole bullet) becomes:

  `- *Total and access at query time.* No index field and no re-index: each semantic hit is read once with read_entry as the same reader (at most k reads a query). None (refused now, or gone) drops the hit, because the index row can be stale after a failed best-effort update, and this ends an exposure older than S2. A raised read keeps the hit with no total ("may be longer"). Fusion keeps a length either axis counted, the keyword one when both did. A stale row's text is not refreshed. Round 1 of review replaced the first rule (a snippet under 200 is the whole body, with no read), which trusted a stale row and discarded a refusal.`
- **Line 17**: `The executor sets \`read_record_offered\` from the final offer;` becomes `The executor sets \`read_record_offered\` from the names the first offer shows (\`offered_names\`, after AD-1189 deferral), and the notice names the tool only for a path read_record's own shape check accepts (\`record_path_accepted\`);`.
- **After line 18** (`- *Fix 3.* ...`), add:

  `- *Pull topic (round 1).* The self-monitoring pull's topic is the file name less one ".md" (removesuffix), so a [READ_NOTEBOOK] tag it offers queues a read of that same file.`

After the edits, run `scripts/gen_ad_ledger.py` again as in Section 9. The expected diff is unchanged.

### 10.7 Builder commands (in addition to 8.4)

- **Focused list:** add `tests/test_ad1189_deferred_tool_schemas.py` (its helpers are now imported) and `tests/test_bf684_records_index_coverage.py` (fusion).
- **Architecture check:** run `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py`. It must still report `layer-import=0`.
- **Imports:** the import line of 8.4 also imports `probos.tools.read_record_tool`.
- **No commit:** the orchestrator commits.

### 10.8 Follow-ups (one consolidated issue at the end of the wave; not repaired here)

1. **F7 (P2, injected only).**
   - Defect: a records `OracleResult` built by a caller with an exactly 200-character content and no `content_chars` key gets the "may be longer" notice in both renderers.
   - Reach: none in production. Both conversions always set the key (`oracle_service.py:1162`, `:1218`), and fusion passes their metadata on.
   - Smallest repair: in `_cut_notice` and in the passive line, treat a missing key as "not a search result" and show no notice. Only an explicit None means unknown.
2. **F8 (P2, injected only, older than S2).**
   - Defect: `query_formatted` raises `TypeError` at `", ".join(meta_parts)` (`oracle_service.py:830-832`) when `metadata["path"]` is not a str.
   - Reach: none in production. The keyword rows and the index metadata always hold str paths.
   - Smallest repair: append the path at `:831` only when `type(path) is str`.
3. **(P3)** `knowledge/notebook_quality.py:98, :230` uses the same `.replace(".md", "")` topic fallback. It is not in S2's chain (no tag is offered from it). The repair is `.removesuffix(".md")`.
4. **(P3, older than S2)**
   - Defect: a stale but still readable semantic row shows its old text, as indexed. S2 now states the current total, so the cut is visible.
   - Smallest repair: replace the payload with `content[:SEARCH_SNIPPET_CHARS]` from the read (E5 already holds it). This changes every semantic payload, so it needs its own review.

### 10.9 What this repair does not change

- The notice wording, `snippet_cut_text`, `RECORD_READER_OFFERED_KEY`'s name, the 4,000 bound and S1's path line (it still prints every printable path of up to 256 characters).
- `read_record`'s behaviour: it gains a public predicate only.
- The semantic index rows, and the ranking and order of fusion.

### Verified Against Codebase (2026-12-06, `aa5199fb`)

```
oracle_service.py:23-27    import block with SEARCH_SNIPPET_CHARS (only other use :277, removed by E5)
oracle_service.py:218-220  by_path / best_score / rankings
oracle_service.py:235-236  by_path.setdefault(path, result) / rankings.append(ranking)
oracle_service.py:243-249  fused.append(OracleResult(... metadata=source.metadata ...))
oracle_service.py:260-290  async def _semantic_body_chars(...)
oracle_service.py:702      if self._records_store and "records" in active_tiers:
oracle_service.py:1195     records_scope=_RECORDS_QUERY_SCOPE  (the only records_scope= in src/)
oracle_service.py:1204-1209 body_chars = await _semantic_body_chars(...)
records_store.py:1529-1555 read_entry: None when the file is missing (:1531) or denied (:1550, :1552)
semantic.py:522-523        records dropped when records_scope is None
agentic_dispatch.py:3906   offered_names: set[str] = set()
agentic_dispatch.py:3985-3988 offered_names.add(_offered) after dedupe and present()
agentic_dispatch.py:4251-4252 RECORD_READER_OFFERED_KEY: "read_record" in tool_ids,
tool_manifest.py:217-222   a withheld name not visible goes to loadable, not shown
registry.py:324-326        no default_permissions matrix -> READ for all ranks
read_record_tool.py:100-114 _record_path; :112-114 the SEARCH anchor of E8
oracle_query_tool.py:48-49, :144-145, :172, :182-183  E9 anchors
proactive.py:3031          .split("/")[-1].replace(".md", "")
tests/test_ad1189_deferred_tool_schemas.py:113 _HeavyTool; :220 _ScriptedLLM(script)
tool_manifest.py:370       load_tools takes "names"
```
