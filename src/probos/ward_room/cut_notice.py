"""BF-1020 S1 (#1931): Ward Room text the proactive context shows cut says that it is cut.

The proactive context (``proactive.py``) shows each Ward Room channel item up to :data:`ACTIVITY_SHOWN_CHARS`
characters, and each of the agent's own recent posts up to :data:`SELF_POST_PREVIEW_CHARS` characters as a preview.
An item shown shorter than its whole text carries one notice: the characters shown and the whole length.

BF-1020 S4: the notification thread context (``ward_room_router.py``) shows a thread's last replies after one line
that counts the replies before them (:func:`earlier_replies_notice`). That line also names no id and no reader: the
context reaches the one-shot reply path, which offers no lookup, and ``ward_room_lookup`` lists only a thread's
last replies.

A notice names no id; a channel item already starts with its ``[1a2b3c4d]`` mark. An id in the notice would be a
citation two gates check: the content firewall flags ``thread <hex>`` that the thread does not hold
(``ward_room/content_firewall.py``), and BF-922's output gate suppresses an output that cites an id COMPOSE was not
shown (``cognitive/output_grounding.py``), and COMPOSE is not shown the self-monitoring section. So a notice holds no
run of six or more hex characters.

The counts are stated by ``snippet_cut_text`` (``knowledge/records_store.py``, BF-1015 S2), imported, so Ship's
Records and the Ward Room state them in one form. The clause "the rest is not shown here" is the one BF-1015's
notebook read-back notice ends with (``proactive._READ_BACK_REST``). The notice names no reader, because it also
reaches the one-shot proactive think, which offers none. BF-1020 S2: ``ward_room_lookup`` (``ward_room/lookup.py``)
reads a post whole in sections, and the chain's activity section, whose ANALYZE step offers that lookup, ends with
:data:`READER_LINE` when an item in it is cut (:func:`reader_line`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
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
#: BF-1020 S2: how an activity item's notice line starts inside the item's text (it always follows a newline).
_NOTICE_LINE_START = "\n[cut: "
#: BF-1020 S2: the chain's activity section ends with this line when an item in it is cut. It names no id.
READER_LINE = (
    "(An item that ends with [cut: ...] can be read whole with ward_room_lookup: give its post: id as "
    "ward_room_lookup_ref.)"
)


#: BF-1020 S4: the line before the replies the notification thread context shows, when earlier replies are left out.
_EARLIER_REPLIES = "[replies: the last {shown} of {total} are shown; {earlier} earlier {noun} not shown here.]"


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


def earlier_replies_notice(shown: int, total: int) -> str:
    """BF-1020 S4 (#1931): the line before the last ``shown`` of a thread's ``total`` replies in the notification context.

    "" when no reply comes before them: ``total`` at or below ``shown``, ``shown`` below 1, or either count not an
    int (a bool is not one). The counts are written with ``{:,}``, as the S1 notice writes them, so the line holds no
    run of more than three digits; it names no id and no reader.
    """
    if type(shown) is not int or type(total) is not int or shown < 1 or total <= shown:
        return ""
    earlier = total - shown
    noun = "reply is" if earlier == 1 else "replies are"
    return _EARLIER_REPLIES.format(shown=f"{shown:,}", total=f"{total:,}", earlier=f"{earlier:,}", noun=noun)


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


def reader_line(bodies: Iterable[object]) -> str:
    """BF-1020 S2 (#1931): :data:`READER_LINE` when one of ``bodies`` holds a cut notice line, else "".

    A body is an activity item's text as :func:`activity_text` builds it, where a notice is always its own line. A
    body that is not a str holds none. A body that quotes a notice line also counts: the line says only what the
    lookup does for an item that ends with a notice, so it holds wherever it is shown.
    """
    return READER_LINE if any(type(body) is str and _NOTICE_LINE_START in body for body in bodies) else ""
