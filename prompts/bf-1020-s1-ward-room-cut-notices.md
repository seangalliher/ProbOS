# BF-1020 S1 (#1931 slice 1 of 4): Ward Room text the proactive context shows cut says that it is cut, with the shown and whole counts

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08, review round 1 (F1-F4: the notices carry no id; D4's bounds restated)
**Status:** ready to build. **Base:** main `3c2bfa8c`. **Dependencies:** BF-1015 S2 (merged: `snippet_cut_text`). **Estimated tests:** 22 new functions, 29 cases, in `tests/test_bf1020_s1_cut_notices.py`; no existing test changes.
**Allocates:** no AD or BF number (BF-1020 is #1931).

## 1. Problem

A crew member's proactive think shows Ward Room text cut to a set length, and nothing says it was cut:

- `ThreadManager.get_recent_activity` (`src/probos/ward_room/threads.py:377-424`) cuts each thread title to 200 characters and each body to 500 (`:396-397`, `:416`).
- `proactive.py` builds the department, All Hands and Recreation items from those cut fields and cuts them again: title, newline and body together, to 500 (`:2362-2367`, `:2401-2406`, `:2445-2450`).
- Self-monitoring shows each of the agent's own posts cut to 150 characters (`proactive.py:2827`).

The renderers print `body` unchanged (`cognitive/cognitive_agent.py:9873-9875`, `:11561`, `:9700`, `:11604`). A 4,000-character Captain post therefore reads as a whole 500-character post, which matches the crew reports on #1931 (Ezri's "truncated to 150 characters"; Medical's "was truncated in my view").

## 2. Solution

- **New `src/probos/ward_room/cut_notice.py`.**
  - `activity_text(item)` builds one channel item as the context shows it:
    - the `[<id8>] ` mark (the existing code's mark, with its existing rule),
    - the text up to `ACTIVITY_SHOWN_CHARS` (500),
    - and, when that is less than the whole item, a notice on its own line: `[cut: 500 of 4,023 characters of this thread; the rest is not shown here.]` (`this post` for a reply).
  - `preview_cut_notice(shown, total)` gives `[preview: 150 of 600 characters of your post; the rest is not shown here.]`.
  - No notice names an id (D2). The counts come from `snippet_cut_text` (`knowledge/records_store.py:282-297`), imported. The closing clause is BF-1015's read-back clause (`proactive.py:351`).
- **The store** adds `title_chars` and `body_chars` to activity items: the whole lengths, measured before its own cuts. No existing key changes.
- **`proactive.py`** builds all three activity sites with `activity_text`. Self-monitoring keeps `body` as the 150-character preview and adds a `cut_notice` key. The self-similarity score (`proactive.py:2838-2841`) reads `body`, so it stays free of notice words.
- **The two self-monitoring renderers** print `cut_notice` after the preview.

Heavier designs not taken:
- Moving the store's cut to its consumers would change `body` for every reader. The issue only needs a count.
- Naming `ward_room_lookup` in the notice would point to a reader that shows 400 characters (`ward_room/lookup.py:47`, `:442`); that waits for slice 2.
- Naming the post in the notice (round 1's design; D2 records why it was withdrawn).

## 3. Decisions

- **D1 Counts.**
  - Shown: the characters of item text shown.
  - Whole: `title_chars` + 1 + `body_chars` for a thread with both a title and a body, otherwise the count of the one part present.
  - When the count for a part the item shows is not an int, or is below the length of the text the item holds for that part, the item shows no notice.
- **D2 No id in a notice (review round 1, option A).**
  - A notice holds no run of six or more hex characters. The activity item keeps its existing `[<id8>]` mark, with the existing rule: `post_id`, or `id` when the item has no `post_id` key; a `post_id` of None or "" gives no mark (F4: the round-1 docstring claimed a wider fallback than the code; the rule is now stated as the base code has it, and pinned by a test).
  - Why: an id in a notice is a citation that two gates check. (a) F2: the content firewall flags `thread <hex>` that the thread context does not hold (`content_firewall.py:25-27`, `:258-269`), so a reply quoting `of thread 1a2b3c4d` was stored with `[UNVERIFIED -- phantom_thread_ref]`. (b) F1: BF-922's output gate grounds an output's ids on `composer_world_text` (`evaluate.py:477`, `compose.py:577`), which does not hold the self-monitoring section, so an output citing an own-post id the preview notice introduced was suppressed as `confabulation_detected` and became `[NO_RESPONSE]`. At base no own-post id reached self-monitoring at all.
  - Why not B (`thread:<id8>` in the activity notice, none in the preview): it repeats an id the item's mark already carries, adds a second spelling of an id that no reader in slice 1 consumes (D3), and leaves the next firewall or gate pattern to be met by wording alone.
  - Why not C (`thread:<id8>` plus the self-monitoring text in COMPOSE's prompt): it moves slice 1 into `compose.py` and BF-922's grounding seam, widening what the confabulation gate counts as shown for every chain, and lengthens every COMPOSE prompt, to carry an id nobody reads yet.
  - Recorded so the Captain can overrule it.
- **D3 No reader named.** The notice says the rest is not shown. Slice 2 makes `ward_room_lookup` read a post whole in sections and adds the reader clause on the chain renderer, where ANALYZE offers the lookup (`cognitive/sub_tasks/analyze.py:190-194`, `:412-416`).
- **D4 Budget.** The notice is outside the 500 (and the 150). Per think: at most 10 activity items (department 5, All Hands 3, Recreation 2: `proactive.py:2353`, `:2380`, `:2419`) and at most 5 own-post previews (the agency tier's `posts`, `proactive.py:2763-2766`, `:2806-2807`), so at most 15 notices. For a whole count below 100,000,000 the longest activity notice is 79 characters (`[cut: 500 of 99,999,999 characters of this thread; ...]`) and the longest preview notice 81, so at most 10 x 79 + 5 x 81 = 1,195 characters of notice text, 1,210 with the newline or space before each. Both lengths are pinned by a test.
- **D5 Shared wording.** By import: `snippet_cut_text`, so Ship's Records and the Ward Room state counts in one form (`{:,}`, so a count holds no run of more than three digits). By copy: the clause "the rest is not shown here." (`proactive._READ_BACK_REST`, which is private). `_counts` passes only an int total of 0 or more to `snippet_cut_text`, because that function's answer for an unknown total is worded for records. The notice wording holds no run of six or more hex characters and no `thread` followed by whitespace; a test checks it with the gate's own `cited_ids` and `shown_hex_runs`.
- **D6 Registry and architecture.** The new module has no class, no database access and no task. Expected: declarations, store modules, undeclared and baselined all +0 (28/75/47/47 at base; 29/75/46/46 if BF-1019 merges first; round 1 measured 29/75/46/46); srp-size +0 (93), layer-import +0 (0), db-connect +0 (30), unowned-task +0 (13).
- **D7 What slices 2-4 must meet before a notice or a cut text names a post.** Any handle a later slice puts in text a crew member reads (the reader clause of S2, S3's episode and recall notices) must: (1) not be flagged by the content firewall when a crew member quotes it in a reply to that thread (no `thread` + whitespace + hex, and fewer than `hex_id_threshold` ungrounded hex ids); (2) be grounded for BF-922's output gate wherever the output may cite it: the handle appears in `composer_world_text` or in `intent_entity_ids`, or the gate is extended in that slice's own contract; (3) be proved by a round trip through the real firewall (`MessageStore.create_post`) and the real `EvaluateHandler`, not by the two halves separately.

## 4. Later slices

- **S2. A whole post by id, in sections.**
  - `ward_room_lookup` of a post or thread id renders that post's body whole, in sections of `read_record_tool.SECTION_CHARS` (4,000).
  - ANALYZE names an optional `ward_room_lookup_offset`; the headers copy `read_record`'s `_HEADER_MORE`/`_HEADER_END`.
  - AD-621's `_visible` check (`lookup.py:525-536`) is unchanged, and a post the asker may not see reads as not found (`lookup.py:378`).
  - The S1 helper then adds the reader clause on the chain renderer only. How the post is named for that reader, and how that name is grounded, is S2's design question under D7.
  - Needs from S1: `cut_notice.py`.
- **S3. Episodes.**
  - The reply episode's cut `user_input` and `reflection` (`messages.py:346`, `:357`) and the thread episode's title cut (`threads.py:600`) carry the S1 notice. The post id is already in `anchors.source_origin_id` (`messages.py:371`).
  - Recall's `[trimmed]` (`proactive.py:2194-2195`, `:2241-2242`) names the post, under D7.
  - Needs from S1: `_counts` and the wording. Needs from S2: the reader clause.
- **S4. Remaining previews.**
  - The notification thread context (`ward_room_router.py:549`) says how many earlier replies it leaves out.
  - The mention payload `body_preview` (`threads.py:532`, `messages.py:280`) gets a notice if it is found to reach a prompt.
  - Needs from S1: the wording.

## 5. Paths that carry Ward Room text to a crew member

| Path | Cut | Where | Slice |
|---|---|---|---|
| Department, All Hands, Recreation activity | 500 | `threads.py:396-397,416`; `proactive.py:2362-2367,2401-2406,2445-2450` | S1 |
| Self-monitoring, own posts | 150 | `proactive.py:2827` | S1 |
| `ward_room_lookup` | 400 per body, 2,000 render | `lookup.py:47-48,442,449-451` | S2 |
| Reply and thread episodes; recall | 500, 300, 100; `[trimmed]` | `messages.py:346,357`; `threads.py:600`; `proactive.py:2194-2195,2241-2242` | S3 |
| Notification thread context | whole body; last 5 replies | `ward_room_router.py:537-556` | S4 |
| Mention payload | 200 | `threads.py:532`; `messages.py:280` | S4 |
| Similarity, id lookup, echo claims, metrics | internal | `proactive.py:3119,4165`; `_helpers.py:151` | stay as they are |

## 6. Implementation

### Section 1: the notice

CREATE: `src/probos/ward_room/cut_notice.py`

```python
"""BF-1020 S1 (#1931): Ward Room text the proactive context shows cut says that it is cut.

The proactive context (``proactive.py``) shows each Ward Room channel item up to :data:`ACTIVITY_SHOWN_CHARS`
characters, and each of the agent's own recent posts up to :data:`SELF_POST_PREVIEW_CHARS` characters as a preview.
An item shown shorter than its whole text carries one notice: the characters shown and the whole length.

A notice names no id; a channel item already starts with its ``[1a2b3c4d]`` mark. An id in the notice would be a
citation two gates check: the content firewall flags ``thread <hex>`` that the thread does not hold
(``ward_room/content_firewall.py``), and BF-922's output gate suppresses an output that cites an id COMPOSE was not
shown (``cognitive/output_grounding.py``), and COMPOSE is not shown the self-monitoring section. So a notice holds no
run of six or more hex characters.

The counts are stated by ``snippet_cut_text`` (``knowledge/records_store.py``, BF-1015 S2), imported, so Ship's
Records and the Ward Room state them in one form. The clause "the rest is not shown here" is the one BF-1015's
notebook read-back notice ends with (``proactive._READ_BACK_REST``). The notice names no reader: ``ward_room_lookup``
(``ward_room/lookup.py``) shows a post up to ``MAX_BODY_CHARS`` (400) characters, fewer than this context shows.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from probos.knowledge.records_store import snippet_cut_text

#: A channel item's text (a thread's title, a newline and its body; a reply's body) is shown up to this many characters.
ACTIVITY_SHOWN_CHARS = 500
#: Self-monitoring shows each of the agent's own recent posts up to this many characters.
SELF_POST_PREVIEW_CHARS = 150
#: The ``[1a2b3c4d]`` mark before a channel item names this many leading characters of its id.
_MARK_CHARS = 8

_ACTIVITY_CUT = "[cut: {counts} of this {kind}; the rest is not shown here.]"
_PREVIEW_CUT = "[preview: {counts} of your post; the rest is not shown here.]"


def _mark(item: Mapping[str, Any]) -> str:
    """``"[<id8>] "`` for the item's ``post_id``, or its ``id`` when it has no ``post_id`` key; else "".

    The rule of the code this replaces: a ``post_id`` of None or "" gives no mark even when ``id`` is set, and a
    value that is not a non-empty str gives none.
    """
    value = item.get("post_id", item.get("id"))
    return f"[{value[:_MARK_CHARS]}] " if type(value) is str and value else ""


def _counts(shown: str, total: object) -> str:
    """``"500 of 4,023 characters"`` when ``total`` is an int of 0 or more above ``len(shown)``, else "".

    A total that is not an int, or is below 0, gives "" here: ``snippet_cut_text`` words its answer for such a total
    for records.
    """
    if type(total) is not int or total < 0:
        return ""
    return snippet_cut_text(shown, total)


def preview_cut_notice(shown: str, total: object) -> str:
    """BF-1020 S1: the notice for a self-monitoring preview ``shown`` of one of the agent's posts.

    ``total`` is the post's length. "" when the preview is the whole post or ``total`` is not an int of 0 or more.
    """
    counts = _counts(shown, total)
    return _PREVIEW_CUT.format(counts=counts) if counts else ""


def _whole_chars(item: Mapping[str, Any], title: str, body: str) -> int | None:
    """The item's whole length, from the store's ``title_chars`` and ``body_chars``.

    Each part the item shows (a non-empty title or body) adds its count; a thread with both adds 1 for the newline
    between them. None when the count of a shown part is not an int or is below the length of the text the item
    holds for that part.
    """
    total = 1 if title and body else 0
    for part, key in ((title, "title_chars"), (body, "body_chars")):
        if not part:
            continue
        count = item.get(key)
        if type(count) is not int or count < len(part):
            return None
        total += count
    return total


def activity_text(item: Mapping[str, Any]) -> str:
    """BF-1020 S1: one channel item as the proactive context shows it.

    The text is the item's mark (see ``_mark``), then the item's text up to ACTIVITY_SHOWN_CHARS characters, then, on
    its own line, the cut notice when the text shown is shorter than the whole item. A thread's text is its title, a
    newline and its body; an item with only one of them shows that one. A title or body that is not a str counts as
    empty. The notice calls a ``thread`` item this thread and any other this post, and names no id.
    """
    raw_title = item.get("title")
    raw_body = item.get("body")
    title = raw_title if type(raw_title) is str else ""
    body = raw_body if type(raw_body) is str else ""
    text = f"{title}\n{body}" if title and body else (title or body)
    shown = text[:ACTIVITY_SHOWN_CHARS]
    head = _mark(item)
    counts = _counts(shown, _whole_chars(item, title, body))
    if not counts:
        return head + shown
    kind = "thread" if item.get("type") == "thread" else "post"
    return f"{head}{shown}\n" + _ACTIVITY_CUT.format(counts=counts, kind=kind)
```

### Section 2: the store's whole lengths

**P-TH-1** (`src/probos/ward_room/threads.py`)

SEARCH:
```
                    "title": row[2][:200],
                    "body": row[3][:500],
                    "created_at": row[4],
```
REPLACE:
```
                    "title": row[2][:200],
                    "body": row[3][:500],
                    # BF-1020 S1 (#1931): the whole lengths before the cuts above, for the cut notice.
                    "title_chars": len(row[2]),
                    "body_chars": len(row[3]),
                    "created_at": row[4],
```

**P-TH-2** (`src/probos/ward_room/threads.py`)

SEARCH:
```
                    "type": "reply",
                    "author": row[1] or "unknown",
                    "body": row[2][:500],
```
REPLACE:
```
                    "type": "reply",
                    "author": row[1] or "unknown",
                    "body": row[2][:500],
                    "body_chars": len(row[2]),  # BF-1020 S1 (#1931): the whole body's length, for the cut notice
```

### Section 3: the proactive context

**P-PR-1** (`src/probos/proactive.py`)

SEARCH:
```
from probos.types import AnchorFrame, IntentMessage, Priority
from probos.utils import format_duration
from probos.ward_room.content_firewall import strip_unverified_label  # BF-934 A5
```
REPLACE:
```
from probos.types import AnchorFrame, IntentMessage, Priority
from probos.utils import format_duration
from probos.ward_room.content_firewall import strip_unverified_label  # BF-934 A5
from probos.ward_room.cut_notice import SELF_POST_PREVIEW_CHARS, activity_text, preview_cut_notice  # BF-1020 S1 (#1931)
```

**P-PR-2** (`src/probos/proactive.py`, the department channel)

SEARCH:
```
                                    # BF-224: Include both title AND body for threads.
                                    # Previously used title-only via a.get("title", a.get("body", "")),
                                    # so agents could never read thread body content.
                                    "body": (f"[{(a.get('post_id', a.get('id', '')) or '')[:8]}] " if a.get("post_id", a.get("id")) else "")
                                        + (
                                            (a["title"] + "\n" + a["body"])[:500]
                                            if a.get("title") and a.get("body")
                                            else (a.get("title") or a.get("body", ""))[:500]
                                        ),
```
REPLACE:
```
                                    # BF-224: title and body for threads. BF-1020 S1 (#1931): a cut item ends with its notice.
                                    "body": activity_text(a),
```

**P-PR-3** (`src/probos/proactive.py`, All Hands)

SEARCH:
```
                                    # BF-224: Include both title AND body for threads
                                    "body": (f"[{(item.get('post_id', item.get('id', '')) or '')[:8]}] " if item.get("post_id", item.get("id")) else "")
                                        + (
                                            (item["title"] + "\n" + item["body"])[:500]
                                            if item.get("title") and item.get("body")
                                            else (item.get("title") or item.get("body", ""))[:500]
                                        ),
                                    "channel": "All Hands",
```
REPLACE:
```
                                    # BF-224: title and body for threads. BF-1020 S1 (#1931): a cut item ends with its notice.
                                    "body": activity_text(item),
                                    "channel": "All Hands",
```

**P-PR-4** (`src/probos/proactive.py`, Recreation)

SEARCH:
```
                                    # BF-224: Include both title AND body for threads
                                    "body": (f"[{(item.get('post_id', item.get('id', '')) or '')[:8]}] " if item.get("post_id", item.get("id")) else "")
                                        + (
                                            (item["title"] + "\n" + item["body"])[:500]
                                            if item.get("title") and item.get("body")
                                            else (item.get("title") or item.get("body", ""))[:500]
                                        ),
                                    "channel": "Recreation",
```
REPLACE:
```
                                    # BF-224: title and body for threads. BF-1020 S1 (#1931): a cut item ends with its notice.
                                    "body": activity_text(item),
                                    "channel": "Recreation",
```

**P-PR-5** (`src/probos/proactive.py`, self-monitoring)

SEARCH:
```
                if posts:
                    result["recent_posts"] = [
                        {
                            "body": p["body"][:150],
                            "age": format_duration(time.time() - p["created_at"]),
                        }
                        for p in posts
                    ]
```
REPLACE:
```
                if posts:
                    result["recent_posts"] = [
                        {
                            "body": p["body"][:SELF_POST_PREVIEW_CHARS],
                            "age": format_duration(time.time() - p["created_at"]),
                            # BF-1020 S1 (#1931): "" for a whole post; names no id. Kept out of "body", which the similarity below reads.
                            "cut_notice": preview_cut_notice(p["body"][:SELF_POST_PREVIEW_CHARS], len(p["body"])),
                        }
                        for p in posts
                    ]
```

### Section 4: the self-monitoring renderers

**P-CA-1** (`src/probos/cognitive/cognitive_agent.py`, `_sensorium_ext_self_monitoring`)

SEARCH:
```
            sm_parts.append("Your recent posts (review before adding):")
            for p in recent_posts:
                age_str = f"[{p['age']} ago]" if p.get("age") else ""
                sm_parts.append(f"  - {age_str} {p['body']}")
```
REPLACE:
```
            sm_parts.append("Your recent posts (review before adding):")
            for p in recent_posts:
                age_str = f"[{p['age']} ago]" if p.get("age") else ""
                notice = p.get("cut_notice")  # BF-1020 S1 (#1931): "" or absent when the preview is the whole post
                sm_parts.append(f"  - {age_str} {p['body']}" + (f" {notice}" if notice else ""))
```

**P-CA-2** (`src/probos/cognitive/cognitive_agent.py`, `_build_user_message`, proactive think)

SEARCH:
```
                    pt_parts.append("Your recent posts (review before adding to the discussion):")
                    for p in recent_posts:
                        age_str = f"[{p['age']} ago]" if p.get("age") else ""
                        pt_parts.append(f"  - {age_str} {p['body']}")
```
REPLACE:
```
                    pt_parts.append("Your recent posts (review before adding to the discussion):")
                    for p in recent_posts:
                        age_str = f"[{p['age']} ago]" if p.get("age") else ""
                        notice = p.get("cut_notice")  # BF-1020 S1 (#1931): "" or absent when the preview is the whole post
                        pt_parts.append(f"  - {age_str} {p['body']}" + (f" {notice}" if notice else ""))
```

### Section 5: tests

CREATE: `tests/test_bf1020_s1_cut_notices.py`

```python
"""BF-1020 S1 (#1931): Ward Room text the proactive context shows cut says that it is cut.

A real WardRoomService on tmp_path holds the posts; the proactive loop builds the context from it, and the
agent's renderers print what the crew member reads. A notice names no id, so quoting it trips neither the content
firewall nor BF-922's output gate. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive.circuit_breaker import CognitiveCircuitBreaker
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.config import FirewallConfig
from probos.crew_profile import Rank
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.substrate.agent import BaseAgent
from probos.ward_room import WardRoomService
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.cut_notice import (
    ACTIVITY_SHOWN_CHARS,
    SELF_POST_PREVIEW_CHARS,
    activity_text,
    preview_cut_notice,
)

REF = "1a2b3c4d-0000-4000-8000-000000000001"
PREVIEW_NOTICE = "[preview: 150 of 600 characters of your post; the rest is not shown here.]"


def _cut(shown: int, total: int, kind: str) -> str:
    return f"[cut: {shown:,} of {total:,} characters of this {kind}; the rest is not shown here.]"


async def _ward_room(tmp_path: Any) -> WardRoomService:
    svc = WardRoomService(db_path=str(tmp_path / "wr.db"))
    await svc.start()
    return svc


async def _channel(svc: WardRoomService, *, name: str = "", department: str = "") -> Any:
    for channel in await svc.list_channels():
        if (name and channel.name == name) or (department and channel.department == department):
            return channel
    raise AssertionError(f"the Ward Room made no channel {name or department}")


def _context_loop(rt: Any) -> ProactiveCognitiveLoop:
    """The loop as tests/test_proactive.py builds it to call _gather_context."""
    loop = ProactiveCognitiveLoop.__new__(ProactiveCognitiveLoop)
    loop._cooldown = 300
    loop._agent_cooldowns = {}
    loop._circuit_breaker = CognitiveCircuitBreaker()
    loop._llm_status = "operational"
    loop._llm_failure_count = 0
    loop._runtime = rt
    return loop


def _runtime(svc: WardRoomService) -> Any:
    rt = MagicMock(spec=ProbOSRuntime)
    rt.episodic_memory = None
    rt.bridge_alerts = None
    rt.event_log = None
    rt.ontology = None
    rt.ward_room = svc
    rt.ward_room_router = None
    return rt


def _engineer() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = "eng-1"
    agent.agent_type = "builder"
    return agent


def _monitoring() -> dict[str, Any]:
    return {
        "recent_posts": [
            {"body": "a" * 150, "age": "5m", "cut_notice": PREVIEW_NOTICE},
            {"body": "whole post", "age": "9m", "cut_notice": ""},
        ],
    }


class TestActivityText:
    def test_a_whole_thread_shows_title_and_body_with_no_notice(self) -> None:
        item = {"type": "thread", "post_id": REF, "title": "T", "body": "short", "title_chars": 1, "body_chars": 5}
        assert activity_text(item) == "[1a2b3c4d] T\nshort"

    def test_a_reply_that_fits_exactly_has_no_notice(self) -> None:
        item = {"type": "reply", "post_id": REF, "body": "x" * 500, "body_chars": 500}
        assert activity_text(item) == "[1a2b3c4d] " + "x" * 500

    def test_a_reply_one_character_longer_than_shown_states_the_counts(self) -> None:
        item = {"type": "reply", "post_id": REF, "body": "x" * 500, "body_chars": 501}
        assert activity_text(item) == "[1a2b3c4d] " + "x" * 500 + "\n" + _cut(500, 501, "post")

    def test_a_thread_counts_title_newline_and_body(self) -> None:
        item = {
            "type": "thread", "post_id": REF, "title": "Counts", "body": "y" * 500,
            "title_chars": 6, "body_chars": 3402,
        }
        shown = ("Counts\n" + "y" * 500)[:ACTIVITY_SHOWN_CHARS]
        assert activity_text(item) == f"[1a2b3c4d] {shown}\n" + _cut(500, 6 + 1 + 3402, "thread")

    def test_a_title_only_thread_needs_no_body_count(self) -> None:
        item = {"type": "thread", "post_id": REF, "title": "t" * 200, "body": "", "title_chars": 600}
        assert activity_text(item) == "[1a2b3c4d] " + "t" * 200 + "\n" + _cut(200, 600, "thread")

    def test_an_item_with_no_id_has_the_notice_and_no_mark(self) -> None:
        item = {"type": "reply", "body": "z" * 500, "body_chars": 900}
        assert activity_text(item) == "z" * 500 + "\n" + _cut(500, 900, "post")

    def test_an_item_with_id_but_no_post_id_key_shows_the_id(self) -> None:
        item = {"type": "reply", "id": REF, "body": "ok", "body_chars": 2}
        assert activity_text(item) == "[1a2b3c4d] ok"

    @pytest.mark.parametrize("post_id", [None, ""])
    def test_an_empty_post_id_gives_no_mark_even_with_an_id_as_before(self, post_id: Any) -> None:
        item = {"type": "reply", "post_id": post_id, "id": REF, "body": "ok", "body_chars": 2}
        assert activity_text(item) == "ok"

    @pytest.mark.parametrize("count", [None, "900", 499])
    def test_a_body_count_that_is_missing_not_an_int_or_short_gives_no_notice(self, count: Any) -> None:
        item: dict[str, Any] = {"type": "reply", "post_id": REF, "body": "x" * 500}
        if count is not None:
            item["body_chars"] = count
        assert activity_text(item) == "[1a2b3c4d] " + "x" * 500

    def test_a_title_count_below_the_title_gives_no_notice(self) -> None:
        item = {
            "type": "thread", "post_id": REF, "title": "abc", "body": "y" * 500,
            "title_chars": 1, "body_chars": 1000,
        }
        assert activity_text(item) == "[1a2b3c4d] " + ("abc\n" + "y" * 500)[:500]

    def test_a_title_that_is_not_a_str_counts_as_empty(self) -> None:
        item = {"type": "thread", "post_id": REF, "title": 42, "body": "b", "body_chars": 1}
        assert activity_text(item) == "[1a2b3c4d] b"


class TestPreviewCutNotice:
    def test_a_cut_preview_states_the_counts(self) -> None:
        assert preview_cut_notice("a" * 150, 600) == PREVIEW_NOTICE

    def test_a_whole_post_has_no_notice(self) -> None:
        assert preview_cut_notice("abc", 3) == ""

    @pytest.mark.parametrize("total", [None, -1, True])
    def test_a_total_that_is_not_an_int_of_0_or_more_gives_no_notice(self, total: Any) -> None:
        assert preview_cut_notice("a" * 200, total) == ""


class TestNoticeBounds:
    @pytest.mark.parametrize("total", [501, 4_023, 99_999_999])
    def test_a_notice_cites_no_id_and_holds_no_hex_run(self, total: int) -> None:
        notices = [
            activity_text({"type": kind, "post_id": REF, "body": "x" * 500, "body_chars": total}).splitlines()[-1]
            for kind in ("thread", "reply")
        ]
        notices.append(preview_cut_notice("a" * 150, total))
        for notice in notices:
            assert notice.startswith(("[cut: ", "[preview: "))
            # BF-922's own extractors: quoting the notice adds no id for the output gate or the firewall to ground.
            assert (cited_ids(notice), shown_hex_runs(notice)) == ((), ())

    def test_the_longest_notices_for_a_count_under_100_million_are_79_and_81_characters(self) -> None:
        item = {"type": "thread", "post_id": REF, "body": "x" * 500, "body_chars": 99_999_999}
        assert len(activity_text(item).splitlines()[-1]) == 79
        assert len(preview_cut_notice("a" * 150, 99_999_999)) == 81


@pytest.mark.asyncio
async def test_recent_activity_items_carry_whole_lengths_and_keep_their_cuts(tmp_path: Any) -> None:
    svc = await _ward_room(tmp_path)
    try:
        channel = await _channel(svc, department="engineering")
        thread = await svc.create_thread(
            channel_id=channel.id, author_id="agent-aaa", title="T" * 250, body="B" * 600,
            author_callsign="Cortez",
        )
        reply = await svc.create_post(
            thread_id=thread.id, author_id="agent-bbb", body="R" * 700, author_callsign="Lynx",
        )
        activity = await svc.get_recent_activity(channel.id, since=0.0, limit=10)
    finally:
        await svc.stop()
    items = {item["post_id"]: item for item in activity}
    opened = items[thread.id]
    assert (len(opened["title"]), opened["title_chars"]) == (200, 250)
    assert (len(opened["body"]), opened["body_chars"]) == (500, 600)
    replied = items[reply.id]
    assert (len(replied["body"]), replied["body_chars"]) == (500, 700)
    assert "title_chars" not in replied


@pytest.mark.asyncio
async def test_long_posts_reach_the_proactive_context_and_its_renderer_with_their_cut_notice(tmp_path: Any) -> None:
    title = "Episode counts by date"
    long_body = "".join(f"row {i:04d} | count {i * 7}\n" for i in range(400))[:4000]
    assert (len(title), len(long_body)) == (22, 4000)
    svc = await _ward_room(tmp_path)
    try:
        engineering = await _channel(svc, department="engineering")
        all_hands = await _channel(svc, name="All Hands")
        recreation = await _channel(svc, name="Recreation")
        captain = await svc.create_thread(
            channel_id=engineering.id, author_id="captain-1", title=title, body=long_body,
            author_callsign="Captain",
        )
        short = await svc.create_post(
            thread_id=captain.id, author_id="agent-bbb", body="Acknowledged, Captain.", author_callsign="Chapel",
        )
        briefing = await svc.create_thread(
            channel_id=all_hands.id, author_id="agent-ccc", title="Briefing", body="Short.",
            author_callsign="Reyes",
        )
        long_reply = await svc.create_post(
            thread_id=briefing.id, author_id="agent-ccc", body="status " * 200, author_callsign="Reyes",
        )
        chess = await svc.create_thread(
            channel_id=recreation.id, author_id="agent-ddd", title="Chess", body="move " * 300,
            author_callsign="Nova",
        )
        context = await _context_loop(_runtime(svc))._gather_context(_engineer(), trust_score=0.7)
    finally:
        await svc.stop()

    items = {item["post_id"]: item for item in context["ward_room_activity"]}
    captain_notice = _cut(500, 22 + 1 + 4000, "thread")
    assert items[captain.id]["body"] == (
        f"[{captain.id[:8]}] " + (title + "\n" + long_body)[:ACTIVITY_SHOWN_CHARS] + "\n" + captain_notice
    )
    assert items[short.id]["body"] == f"[{short.id[:8]}] Acknowledged, Captain."
    assert items[long_reply.id]["channel"] == "All Hands"
    assert items[long_reply.id]["body"] == (
        f"[{long_reply.id[:8]}] " + ("status " * 200)[:500] + "\n" + _cut(500, 1400, "post")
    )
    assert items[chess.id]["channel"] == "Recreation"
    assert items[chess.id]["body"] == (
        f"[{chess.id[:8]}] " + ("Chess\n" + "move " * 300)[:500] + "\n" + _cut(500, 1506, "thread")
    )
    rendered = CognitiveAgent.__new__(CognitiveAgent)._sensorium_situation_ward_room_activity(
        {"_context_parts": context},
    )
    assert captain_notice in rendered.splitlines()


@pytest.mark.asyncio
async def test_a_reply_quoting_a_cut_notice_is_stored_unflagged_by_the_content_firewall(tmp_path: Any) -> None:
    title = "Hull survey"
    body = "plate " * 700
    svc = await _ward_room(tmp_path)
    try:
        engineering = await _channel(svc, department="engineering")
        thread = await svc.create_thread(
            channel_id=engineering.id, author_id="captain-1", title=title, body=body, author_callsign="Captain",
        )
        context = await _context_loop(_runtime(svc))._gather_context(_engineer(), trust_score=0.7)
        items = {item["post_id"]: item for item in context["ward_room_activity"]}
        notice = items[thread.id]["body"].splitlines()[-1]
        assert notice == _cut(500, len(title) + 1 + len(body), "thread")
        # The default firewall over a crew member below scan_trust_threshold (0.65), wired as startup/finalize.py wires it.
        trust = MagicMock()
        trust.get_score = MagicMock(return_value=0.55)
        firewall = ContentFirewall(trust_network=trust, emit_event_fn=MagicMock(), config=FirewallConfig())
        svc._messages.set_content_firewall(firewall)
        svc._threads.set_content_firewall(firewall)
        quoting = f"I read only part of it: {notice}"
        quoted = await svc.create_post(
            thread_id=thread.id, author_id="agent-eng", body=quoting, author_callsign="LaForge",
        )
        # Control: the round-1 wording ("thread <id8>") quoted the same way is flagged, so the firewall is live here.
        naming = f"The rest of thread {thread.id[:8]} is not shown."
        named = await svc.create_post(
            thread_id=thread.id, author_id="agent-eng", body=naming, author_callsign="LaForge",
        )
    finally:
        await svc.stop()
    assert quoted.body == quoting
    assert named.body == f"[UNVERIFIED \u2014 phantom_thread_ref] {naming}"


@pytest.mark.asyncio
async def test_own_long_posts_reach_self_monitoring_as_previews_that_say_so(tmp_path: Any) -> None:
    svc = await _ward_room(tmp_path)
    try:
        all_hands = await _channel(svc, name="All Hands")
        thread = await svc.create_thread(
            channel_id=all_hands.id, author_id="agent-zzz", title="Rounds", body="Report.", author_callsign="Ogawa",
        )
        await svc.create_post(thread_id=thread.id, author_id="agent-1", body="alpha " * 100, author_callsign="Bones")
        await svc.create_post(thread_id=thread.id, author_id="agent-1", body="bravo " * 100, author_callsign="Bones")
        trust = MagicMock()
        trust.get_score = MagicMock(return_value=0.55)
        rt = SimpleNamespace(
            ward_room=svc, episodic_memory=None, _records_store=None, _lifecycle_state="warm_boot",
            _start_time_wall=time.time() - 7200, trust_network=trust,
        )
        agent = SimpleNamespace(
            id="agent-1", agent_type="medical_agent", callsign="Bones", rank=Rank.LIEUTENANT,
            department="medical", sovereign_id="agent-1",
        )
        loop = ProactiveCognitiveLoop(interval=120.0, cooldown=300.0)
        monitoring = await loop._build_self_monitoring_context(agent, "Bones", rt)
    finally:
        await svc.stop()

    previews = {p["body"]: p for p in monitoring["recent_posts"]}
    for word in ("alpha ", "bravo "):
        assert previews[(word * 100)[:SELF_POST_PREVIEW_CHARS]]["cut_notice"] == PREVIEW_NOTICE
    # The score reads the previews alone: two posts with no word in common score 0.0.
    assert monitoring["self_similarity"] == 0.0


def test_the_sensorium_prints_a_preview_notice_after_its_preview() -> None:
    sensed = CognitiveAgent.__new__(CognitiveAgent)._sensorium_ext_self_monitoring(
        {"_context_parts": {"self_monitoring": _monitoring()}},
    )
    lines = sensed.splitlines()
    assert "  - [5m ago] " + "a" * 150 + " " + PREVIEW_NOTICE in lines
    assert "  - [9m ago] whole post" in lines


@pytest.mark.asyncio
async def test_the_proactive_think_prompt_prints_a_preview_notice_after_its_preview() -> None:
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent._recent_post_count = 0
    agent._temporal_context = None
    agent._build_temporal_context = lambda: ""
    agent._format_memory_section = lambda memories: ["(memories)"]
    prompt = await agent._build_user_message({
        "intent": "proactive_think",
        "params": {
            "context_parts": {"self_monitoring": _monitoring()},
            "trust_score": 0.65,
            "agency_level": "suggestive",
            "rank": "lieutenant",
            "duty": None,
        },
    })
    lines = prompt.splitlines()
    assert "  - [5m ago] " + "a" * 150 + " " + PREVIEW_NOTICE in lines
    assert "  - [9m ago] whole post" in lines
```

### Section 6: trackers

**P-T1** (`PROGRESS.md`; the new entry goes directly under the title)

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1020 S1 (2026-12-08), #1931 slice 1 of 4 -- Ward Room text the proactive context shows cut now says so, with the shown and whole counts.**
- **The change.** New `ward_room/cut_notice.py`. `ThreadManager.get_recent_activity` items gain `title_chars` (threads) and `body_chars` (threads and replies), the whole lengths; `title` and `body` keep their 200 and 500 cuts. The department, All Hands and Recreation items of a proactive think are built by `activity_text`, which ends a cut item with a line such as `[cut: 500 of 4,023 characters of this thread; the rest is not shown here.]`. Self-monitoring's own-post previews (150 characters) carry `cut_notice` (`[preview: 150 of 600 characters of your post; the rest is not shown here.]`), which both renderers print after the preview; the self-similarity score still reads the preview alone. A notice names no id (review round 1: an id in it tripped the content firewall's phantom-thread check and BF-922's output gate); the item keeps its existing `[id8]` mark.
- **Not in this change.** The notice names no reader: `ward_room_lookup` shows a post up to 400 characters. Slice 2 reads a post whole by id in sections and names that reader, with a handle the firewall and the output gate accept; slice 3 the Ward Room episode's cut and recall; slice 4 the remaining previews. Guard `tests/test_bf1020_s1_cut_notices.py`. Contract `prompts/bf-1020-s1-ward-room-cut-notices.md`.
```

**P-T2** (`DECISIONS.md`; the new entry goes directly under the Era V heading)

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1020 S1 -- a Ward Room item the proactive context shows cut states its counts, and names no id (2026-12-08, #1931)

- *Scope.* New `src/probos/ward_room/cut_notice.py`; `ward_room/threads.py` (`get_recent_activity` items); `proactive.py` (the department, All Hands and Recreation items; self-monitoring's own-post previews); `cognitive/cognitive_agent.py` (the two renderers of those previews); `tests/test_bf1020_s1_cut_notices.py`. Contract `prompts/bf-1020-s1-ward-room-cut-notices.md`.
- *Slicing.* By mechanism: S1 the notice on the proactive context; S2 a post read whole by id in sections through `ward_room_lookup`, with AD-621's visibility, after which the notice names that reader where ANALYZE offers it; S3 a Ward Room episode's cut text names its post (the id is already in `anchors.source_origin_id`) and recall says so; S4 the remaining previews (the notification context's omitted replies, the mention payload).
- *Counts.* Shown is the characters of item text shown (a thread's title, a newline and its body; a reply's body). Whole is `title_chars` + 1 + `body_chars` for a thread with both, else the count of the one part; the store measures both on the whole column before its own cuts, which stay. An item without a usable count shows no notice.
- *No id in a notice.* Review round 1 found that an id in the notice is a citation two gates check: a reply quoting `of thread 1a2b3c4d` was stored with the firewall's `phantom_thread_ref` label, and an output citing an own-post id the preview notice introduced was suppressed by BF-922's output gate, which grounds ids on what COMPOSE is shown (not the self-monitoring section). The notice therefore holds no run of six or more hex characters; the item keeps its existing `[id8]` mark. Rejected: `thread:<id8>` in the activity notice (a second spelling of an id no slice-1 reader consumes) and rendering the self-monitoring text into COMPOSE's prompt (widens what the confabulation gate counts as shown, for every chain). A later slice that names a post in text a crew member reads must use a handle the firewall accepts when quoted and the output gate grounds, proved by one round trip through both.
- *Wording.* The counts come from `snippet_cut_text` (BF-1015 S2), imported, so Ship's Records and the Ward Room state them in one form; the clause "the rest is not shown here." is BF-1015's read-back clause. S1 names no reader: `ward_room_lookup` shows a post up to 400 characters, fewer than the context.
- *Budget.* The notice is outside the 500 (and the 150). Per think at most 10 activity items (5, 3, 2) and 5 own-post previews, so at most 15 notices; for a whole count below 100,000,000 the longest is 79 characters (activity) and 81 (preview), at most 1,195 characters of notice text in all.
- *Similarity.* The preview notice is its own key, so self-similarity reads the preview text alone.
```

## 7. Tests

22 functions, 29 cases (23 unit cases, 6 integration functions).

| Test | What it runs |
|---|---|
| `TestActivityText` (11 functions, 14 cases) | `activity_text` on dicts: whole, exact fit, one over, title+newline+body, title only, no id (notice, no mark), `id` only (mark), a `post_id` of None or "" with an `id` (no mark, as at base: F4), a bad or short body count, a short title count, a title that is not a str |
| `TestPreviewCutNotice` (3 functions, 5 cases) | `preview_cut_notice`: cut, whole, a total that is None, -1 or True |
| `TestNoticeBounds` (2 functions, 4 cases) | Every notice (thread, reply, preview; totals 501, 4,023, 99,999,999) gives empty `cited_ids` and `shown_hex_runs` (F1); the longest notices are 79 and 81 characters (D4) |
| `test_recent_activity_items_carry_whole_lengths_and_keep_their_cuts` | A real `WardRoomService` on `tmp_path`: 250/600/700-character title and bodies; `get_recent_activity` keys |
| `test_long_posts_reach_the_proactive_context_and_its_renderer_with_their_cut_notice` | Real store, then `_gather_context` (all three channel sites), then `_sensorium_situation_ward_room_activity`, with a 4,000-character Captain thread |
| `test_a_reply_quoting_a_cut_notice_is_stored_unflagged_by_the_content_firewall` | F2. Real store, then `_gather_context`, then the generated notice quoted in a reply through `create_post` with the default `ContentFirewall` (trust 0.55): stored unlabelled; the control quoting `thread <id8>` is stored with `[UNVERIFIED -- phantom_thread_ref]` |
| `test_own_long_posts_reach_self_monitoring_as_previews_that_say_so` | Real store, then `_build_self_monitoring_context`: notice per post, self-similarity 0.0 |
| `test_the_sensorium_prints_a_preview_notice_after_its_preview` | `_sensorium_ext_self_monitoring` |
| `test_the_proactive_think_prompt_prints_a_preview_notice_after_its_preview` | `_build_user_message`, proactive think |

Every test is deterministic: there is no LLM and nothing sleeps. The context and self-monitoring tests read `time.time()` only to compute their look-back windows, as the code does. The firewall test wires the firewall through `svc._messages` and `svc._threads`, as `startup/finalize.py:5879-5881` and `tests/test_bf934_s2_secondary_gates.py:409-411` do; `WardRoomService` has no public setter.

F1 is tested at the notice (the gate's own extractors find nothing to ground), not through a model-driven chain: with no id in the notice there is nothing for `EvaluateHandler` to reject, and the base `[id8]` marks of the activity section are unchanged by this slice.

## 8. Mutation table

| # | Mutation | Killed by |
|---|---|---|
| M1 | `threads.py` thread item without `title_chars` | store test; context test (Captain and Chess notices missing) |
| M2 | `body_chars` measured on the cut body (`len(row[3][:500])`) | store test (600 vs 500) |
| M3 | reply item without `body_chars` | store test; context test (All Hands reply) |
| M4 | department site keeps the old expression | context test (Captain item); firewall test (no notice line) |
| M5 | All Hands site keeps the old expression | context test (long reply) |
| M6 | Recreation site keeps the old expression | context test (Chess item) |
| M7 | `_whole_chars` without the +1 for the newline | `test_a_thread_counts_title_newline_and_body`; context test; firewall test |
| M8 | `_whole_chars` asks a count for an empty part | `test_a_title_only_thread_needs_no_body_count` |
| M9 | `count < len(part)` removed | `test_a_title_count_below_the_title_gives_no_notice` |
| M10 | `type(count) is not int` removed | parametrized None and "900" (comparison raises TypeError) |
| M11 | `_counts` without `total < 0` | preview total -1 (`snippet_cut_text` then answers in its records wording) |
| M12 | `_counts` without its type check | preview total None (raises TypeError) |
| M13 | `kind` always "post" | thread tests |
| M14 | the activity notice names the id again (`of this {kind} {id8}`, or round 1's `of {kind} {id8}`) | every exact-string activity test; `test_a_notice_cites_no_id_and_holds_no_hex_run`; the firewall test (round 1's form is flagged) |
| M15 | the preview notice names the post id again | `test_a_cut_preview_states_the_counts`; `test_a_notice_cites_no_id_and_holds_no_hex_run`; self-monitoring test |
| M16 | `id` fallback for the mark dropped | `test_an_item_with_id_but_no_post_id_key_shows_the_id` |
| M17 | mark widened to `post_id or id` (F4's documented-but-absent fallback) | `test_an_empty_post_id_gives_no_mark_even_with_an_id_as_before` |
| M18 | a non-str title used as is | `test_a_title_that_is_not_a_str_counts_as_empty` |
| M19 | preview notice appended into `body` | self-monitoring test (previews keyed by body; similarity above 0.0) |
| M20 | `cut_notice` total taken from the preview | self-monitoring test (no notice) |
| M21 | sensorium renderer drops the notice | `test_the_sensorium_prints_a_preview_notice_after_its_preview` |
| M22 | proactive-think renderer drops the notice | `test_the_proactive_think_prompt_prints_a_preview_notice_after_its_preview` |

Equivalent mutant: `type(total) is not int` changed to `not isinstance(total, int)` in `_counts`. With `True` (1) as the total, `snippet_cut_text` gives "" anyway.

## 9. Focused command and gate

The set was built by search: every test file that names `get_recent_activity`, `_build_self_monitoring_context`, `_sensorium_ext_self_monitoring` or `_sensorium_situation_ward_room_activity`, plus BF-084's store-cut test, the two content-firewall test files, the layer test and the architecture test. Limit: files that reach `_gather_context` only through a think without naming these symbols are left to the broad gate.

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1020_s1_cut_notices.py tests/test_bf084_truncation_and_manuals.py tests/test_ward_room.py tests/test_proactive.py tests/test_proactive_quality.py tests/test_self_monitoring.py tests/test_ad632b_query_handler.py tests/test_ad646b_chain_parity.py tests/test_ad623_dm_convergence.py tests/test_ad576_llm_unavailability.py tests/test_bf923_episodic_recall_callers.py tests/test_circuit_breaker.py tests/test_duty_schedule.py tests/test_ad577_temporal_sequence.py tests/test_ad629_reply_gate.py tests/test_ad550_notebook_dedup.py tests/test_ad630_leadership_feedback.py tests/test_ad635f_clinical_proactive_context.py tests/test_bf949_notebook_reader_identity.py tests/test_bf925_silent_guards.py tests/test_bf950_oracle_result_age.py tests/test_counselor_therapeutic.py tests/test_graduated_zones.py tests/test_ad529_contagion_firewall.py tests/test_bf1021_content_firewall_ids.py tests/test_layer_boundaries.py tests/test_ad1270b_architecture_fitness.py -q -n 0
```

Then the ledger pair, `scripts/gen_ad_ledger.py`, and the single broad gate once the reviewed tree is committed: `scripts/run_test_gate.py --label bf1020-s1 --receipt logs/gates/bf1020-s1.receipt.json`.

## 10. What This Does NOT Change

- `ward_room_lookup` (rendering, bounds, AD-621 check), the ANALYZE prompts and the QUERY step.
- BF-922's output gate (`output_grounding.py`, `evaluate.py`), `composer_world_text` and COMPOSE's prompt.
- The content firewall's patterns, thresholds and thread context (BF-1021, AD-529).
- The `[id8]` mark's rule and every existing activity key; the store's own 200 and 500 cuts.
- Ward Room episodes, recall's `[trimmed]`, the notification thread context, mention payloads.
- BF-1015's records paths, BF-1013's lookup claim conditionals, Ward Room moderation, the HXI and the REST routers.

## 11. Review properties

- P1: every proactive-context item whose shown text is shorter than the whole item ends with exactly one notice line; an item shown whole has none.
- P2: the whole count equals the stored post's length (title, 1 and body for a thread with both).
- P3: no existing `get_recent_activity` key changes name or value, and the `[id8]` mark's rule is the base rule.
- P4: the self-similarity score reads the preview text only.
- P5: no notice names a reader.
- P6: the new module holds no class, no database access and no task; the counts in D6 hold.
- P7: no test reads live data, calls an LLM or sleeps.
- P8: no notice holds an id: `cited_ids` and `shown_hex_runs` of every notice are empty, and a reply quoting a notice is stored by the default firewall without a label.
- P9: D4's bounds: at most 15 notices per think, the longest 79 (activity) and 81 (preview) characters for a whole count below 100,000,000.

## 12. PR body

```
BF-1020 S1 (#1931 slice 1 of 4): Ward Room text the proactive context shows cut says so

- New ward_room/cut_notice.py: activity_text and preview_cut_notice; counts from BF-1015's snippet_cut_text.
- get_recent_activity items gain title_chars and body_chars (whole lengths); no existing key changes.
- Department, All Hands and Recreation items end a cut with "[cut: N of M characters of this thread|post; the rest is not shown here.]".
- Self-monitoring previews carry cut_notice; both renderers print it; self-similarity reads the preview alone.
- A notice names no id, so quoting it trips neither the content firewall nor BF-922's output gate; items keep their [id8] mark.
- Tests: tests/test_bf1020_s1_cut_notices.py (real WardRoomService on tmp_path, the real firewall, no LLM).

Refs #1931
```

## 13. Live check (Captain, after restart)

1. Post an INFORM-mode thread of about 3,000 characters in one department channel, for example Science. INFORM threads notify no one (`ward_room_router.py:461-463`), but the department activity path shows them (`proactive.py:2351-2376` does not filter on mode). Use a title of 20 to 40 characters. The last paragraph asks: "If this post reached you cut, reply quoting the line that begins [cut:".
2. After the department's next proactive cycle, a reply should quote `[cut: 500 of <title length + 1 + body length> characters of this thread; the rest is not shown here.]`.
3. The stored reply should not begin with `[UNVERIFIED` (a crew member below trust 0.65 is scanned). A reply that quotes the line and then also names other ids may still be flagged for those.
4. No log records the proactive prompt text (the journal keeps a hash: `cognitive/journal.py:37`). The evidence is the reply in the thread and its reply episode (`[Ward Room reply] ...`).
5. If the HXI cannot post in INFORM mode, a DISCUSS post works too, but notified crew see the post whole, so only crew who were not notified will quote the line.

## 14. Acceptance Criteria

- Every block in section 6 applies, and each SEARCH occurs exactly once at `3c2bfa8c`.
- The focused command passes.
- The architecture and registry counts match D6.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-07 `3c2bfa8c`; re-checked 2026-12-08 for round 1)

```
rg -n "get_recent_activity" src/probos
  ward_room/threads.py:377, ward_room/service.py:408-411, cognitive/sub_tasks/query.py:74,
  proactive.py:2351, 2385, 2429, 3119, 4165
threads.py:386-421   SELECT id, author_callsign, title, body ... "title": row[2][:200], "body": row[3][:500], "post_id": row[0]; reply "body": row[2][:500]
ward_room/models.py:110-111,130   title TEXT NOT NULL, body TEXT NOT NULL (threads), body TEXT NOT NULL (posts)
proactive.py:50-53   records_store CONTENT_CHARS_KEY import; types; utils; ward_room.content_firewall import
proactive.py:2359-2367, 2400-2407, 2444-2451   the three "body" builders ([:500] on title + "\n" + body)
proactive.py:2353, 2380, 2419   get_recent_activity limit=5 (department), limit=3 (All Hands), limit=2 (Recreation)
proactive.py:2763-2766, 2806-2807   tier "posts" 0/3/5/5; get_posts_by_author(callsign, limit=tier["posts"], ...)
proactive.py:2824-2831   "body": p["body"][:150]
proactive.py:2838-2841   word_sets = [text_to_words(p["body"]) for p in posts_for_sim]
proactive.py:997-999     _default_cooldown returns self._cooldown
proactive.py:351         _READ_BACK_REST = "[read back: ...; the rest is not shown here.]"
knowledge/records_store.py:282-297   snippet_cut_text -> f"{count:,} of {total:,} characters" if total > count else ""
ward_room/content_firewall.py:25-27   _PHANTOM_THREAD_RE = r'thread\s+(?:[a-f0-9-]{6,}|#\d+)', re.IGNORECASE
ward_room/content_firewall.py:110-167   scan_post: captain and trust >= scan_trust_threshold pass; checks hex ids, phantom refs, metrics (< low_trust)
ward_room/content_firewall.py:244-269   _check_hex_ids (ungrounded_ids/shown_hex_runs); _check_phantom_refs -> ["phantom_thread_ref"]
ward_room/messages.py:192-211   create_post: thread context = last 5 post bodies; flagged body = f"[UNVERIFIED \u2014 {reasons}] {body}"
config_models/crew.py:398-405   FirewallConfig: scan_trust_threshold 0.65, hex_id_threshold 2
startup/finalize.py:5873-5881   ContentFirewall(...); ward_room._messages / ._threads .set_content_firewall
tests/test_bf934_s2_secondary_gates.py:409-411   same wiring in a test
cognitive/output_grounding.py:24, 28   _CITED_ID = \b(?=[0-9]*[a-f])[0-9a-f]{6,}\b; _GIVEN_RUN = [0-9a-f]{6,}
cognitive/output_grounding.py:63-80   shown_hex_runs, cited_ids, ungrounded_ids
cognitive/sub_tasks/compose.py:577   def composer_world_text(context, prior_results)
cognitive/sub_tasks/evaluate.py:477   _shown = shown_hex_runs(composer_world_text(context, prior_results), *intent_entity_ids(context))
cognitive/cognitive_agent.py:9697-9700, 11601-11604   "Your recent posts (review before adding...)" renderers
cognitive/cognitive_agent.py:9857-9877, 11550-11561   ward room activity renderers print a.get('body')
cognitive/cognitive_agent.py:5989, 6608-6611   lookup once per chain; only with a communication action
cognitive/sub_tasks/analyze.py:190-194, 412-416   ANALYZE offers ward_room_lookup
ward_room/lookup.py:47-48, 442, 449-451   MAX_BODY_CHARS = 400; MAX_RENDER_CHARS = 2000; _clip
ward_room/lookup.py:525-536   _visible: channel members or DM participants
ward_room/channels.py:76-134   default channels: All Hands, one per department, Recreation
cognitive/standing_orders.py:42   "builder": "engineering"
ward_room/service.py:307, 423, 477   create_channel, create_thread, create_post signatures
tests/test_proactive.py:822-858   _gather_context recipe; tests/test_self_monitoring.py:194-221, 573-593 recipes
tests/test_bf1021_content_firewall_ids.py:47-57   the default-config firewall over a MagicMock trust network
tests/test_bf084_truncation_and_manuals.py:94-99   store body cut held at 500 (unchanged here)
tests/test_self_monitoring.py:261   len(body) == 150 (unchanged here)
PROGRESS.md:1 "# ProbOS Progress" (once); DECISIONS.md:11 "Civilization (Phases 31-36)" (once)
```

Notice lengths (computed, pinned by `test_the_longest_notices_for_a_count_under_100_million_are_79_and_81_characters`): `[cut: ` 6 + `500 of 99,999,999 characters` 28 + ` of this ` 9 + `thread` 6 + `; the rest is not shown here.]` 30 = 79; `[preview: ` 10 + 28 + ` of your post` 13 + 30 = 81.

## 16. Absence Verified (2026-12-07; round 1 additions 2026-12-08)

- CLAIM: nothing in `src` reads `body_preview`. RUN: `rg -n "body_preview" src/probos`. FOUND: `threads.py:30,55,75,532`, `messages.py:280` (producers only). HOLDS: yes.
- CLAIM: no REST router or HXI path calls `get_recent_activity`. RUN: `rg -n "get_recent_activity" src/probos`. FOUND: the list in section 15. HOLDS: yes.
- CLAIM: no test pins the exact key set of activity items or source-scans the changed lines. RUN: `rg -n "keys\(\)|== \{\"type\"" tests/test_ward_room.py tests/test_proactive*.py`; `rg -n "\[:150\]|row\[3\]\[:500\]|BF-224" tests`. FOUND: none, and `test_ad577_temporal_sequence.py:71` and `test_ad629_reply_gate.py:70,90`, which reimplement the logic locally. HOLDS: yes.
- CLAIM: the store applies no length limit when a body is written. RUN: `rg -n "len\(body\)|MAX_BODY|max_body" src/probos/ward_room`. FOUND: `lookup.py:47,414,423,425,442` only. HOLDS: yes.
- CLAIM: the content firewall has no pattern besides the three checks that a notice could match. RUN: `rg -n "re\.compile|def _check" src/probos/ward_room/content_firewall.py`. FOUND: `_PHANTOM_THREAD_RE` (:25), `_FABRICATED_METRIC_RE` (:29; units ms, %, seconds..., bytes, packets, baseline, spikes: "characters" is not one), `_LEADING_LABELS_RE` (:44, labels only); checks `_check_hex_ids`, `_check_phantom_refs`, `_check_fabricated_metrics`. HOLDS: yes.
- CLAIM: `WardRoomService` has no public way to attach the firewall. RUN: `rg -n "set_content_firewall\(|ContentFirewall\(" -g "*.py"`. FOUND: `threads.py:180`, `messages.py:54` (definitions), `finalize.py:5879,5881` and `test_bf934_s2_secondary_gates.py:410-411` (both through `_messages`/`_threads`). HOLDS: yes.

## 17. Prior Art and Blind Spots

- Internal: BF-1015 S2 and S3 (the cut-notice convention, imported and copied as D5 states); BF-889 `read_page` and BF-1015 S1 `read_record` sections (the S2 shape); AD-1347 S4 lookup (the S2 reader, AD-621 visibility); BF-922 output grounding and AD-529/BF-1021 content firewall (the two gates D2 and D7 answer to).
- External: not searched. This is a bug report on ProbOS's own context plumbing. `docs/research/reference-projects.md` was not examined (considered, deferred).
- Blind spots and follow-ups:
  - A crew member who does not know `ward_room_lookup` cannot yet ask for the rest (S2).
  - The notification path shows the whole post but leaves out earlier replies without saying so (S4).
  - The sensorium budget might trim a long Ward Room section; not checked.
  - QUERY (`cognitive/sub_tasks/query.py:74`) copies the activity items, so the two new int keys `title_chars` and `body_chars` reach ANALYZE's and COMPOSE's "Prior Data" and travel in the NATS envelope (round-1 reviewer's note; the consumers accepted the shape). Not a defect; a later slice that trims Prior Data may drop them.
  - Slices 2 to 4 must meet D7 before any text a crew member reads names a post: a handle the content firewall accepts when quoted, grounded for BF-922's output gate, proved by one round trip through both.
  - The base `[id8]` marks of the activity section are what a crew member cites today; whether COMPOSE is shown them (and so whether the output gate grounds them) is unchanged by this slice and was not measured here.
