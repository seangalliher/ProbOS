"""BF-1057 (#2142): the one grammar of an @callsign mention.

A mention is ``@`` followed by a name. With the callsign registry's callsigns (``known_callsigns``), each ``@`` first
tries those callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the
text follows it: ``@O'Brien`` and ``@Number One`` name those callsigns, ``@Tucker's`` names Tucker, and ``@Tuckerman``
does not. Where none matches, and with no callsigns, ``@word`` is read (``@captain``, a name the registry does not
know). Each name is returned as written in the text.

The Ward Room's ``extract_mentions`` (slice 1), the Captain's entry-point parsers in ``crew_profile`` (slice 2a) and
the Knowledge Browser's backlink scan (BF-1073) read mentions here, and every reader of the agent-written
``[CHALLENGE @name game]`` tag reads it by :data:`CHALLENGE_TAG_PATTERN`. Standard library only, so that
``crew_profile`` and ``ward_room`` both import it and neither imports the other.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

#: ``@word``: the reading with no callsigns. ``probos.ward_room.models._MENTION_PATTERN`` is this pattern.
WORD_MENTION_PATTERN: re.Pattern[str] = re.compile(r"@(\w+)")

#: BF-1073 (#2143 F12): the agent-written ``[CHALLENGE @name game]`` tag. The name (group 1) is the bracket text
#: before the last word, 1 to 64 characters with no bracket and no line break (the character rule of the DM tag,
#: ``probos.proactive._DM_OPEN_TAG``); the game (group 2) is that last word. ``[CHALLENGE @Number One tictactoe]``
#: gives ``("Number One", "tictactoe")`` with no callsign list; each reader looks the name up itself. The Ward Room
#: router, the proactive loop's two readers, the DM sanity gate (read and strip) and the DM pipeline's fallback strip
#: use this pattern.
CHALLENGE_TAG_PATTERN: re.Pattern[str] = re.compile(r"\[CHALLENGE\s+@([^\[\]\r\n]{1,64}?)\s+(\w+)\]")


def _ordered_names(known_callsigns: Iterable[str] | None) -> list[str]:
    """The non-empty callsigns, each once, longest first, then by case-folded name (BF-1073, #2143 F8).

    :func:`mention_pattern` and :func:`address_pattern` both try callsigns in this order, so a longer name is tried
    before a name it starts with. ``known_callsigns`` is traversed exactly once.
    """
    return sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))


def mention_pattern(
    known_callsigns: Iterable[str] | None = None, *, lead: str = "", suffix: str = "",
) -> re.Pattern[str]:
    """The pattern of one @mention, after ``lead`` and followed by ``suffix`` (regular expressions with no group;
    default nothing; ``lead`` is BF-1073's).

    With no non-empty callsign in ``known_callsigns`` (None, empty, or only empty strings) it is the lead, the
    ``@word`` pattern and the suffix, with one group. Otherwise the callsigns are tried first, as the module docstring
    says, ignoring case (the flag covers ``lead`` and ``suffix`` too), with two groups (the callsign, the word).
    ``known_callsigns`` is traversed exactly once, so a one-shot iterator is read whole; build the pattern once per
    text and reuse it.
    """
    names = _ordered_names(known_callsigns)
    if not names:
        return re.compile(lead + r"@(\w+)" + suffix)
    alternatives = "|".join(re.escape(name) for name in names)
    return re.compile(rf"{lead}@(?:({alternatives})(?!\w)|(\w+)){suffix}", re.IGNORECASE)


def mention_name(match: re.Match[str]) -> str:
    """The name a :func:`mention_pattern` match read, as written in the text: the callsign, or else the word."""
    return next(group for group in match.groups() if group)


def find_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Every @mention in ``text``, in the order they appear, each as written, repeats kept."""
    return [mention_name(match) for match in mention_pattern(known_callsigns).finditer(text)]


def address_pattern(
    known_callsigns: Iterable[str] | None = None, *, lead: str = "", suffix: str = "", at: bool = False,
) -> re.Pattern[str]:
    r"""The pattern of a name used to address someone, after ``lead`` and before ``suffix`` (regular expressions with
    no group; default nothing). BF-1057 (#2142) slice 2b (D2).

    With no non-empty callsign in ``known_callsigns`` the name is ``(\w+)``, or ``@?(\w+)`` when ``at``: the hand-off
    parsers' reading before slice 2b. Otherwise a callsign written as registered, capitalisation included, and not
    followed by a word character is tried first, then that word: ``O'Brien,`` and ``Number One:`` name those
    callsigns, while ``Number one priority,`` names no one. When ``at``, an ``@`` followed by a callsign in any case
    (the mention grammar) is tried before both. Read the name with :func:`mention_name`. ``known_callsigns`` is
    traversed exactly once.
    """
    names = _ordered_names(known_callsigns)
    word = r"@?(\w+)" if at else r"(\w+)"
    if not names:
        return re.compile(lead + word + suffix)
    alternatives = "|".join(re.escape(name) for name in names)
    mention = rf"@(?i:({alternatives}))(?!\w)|" if at else ""
    return re.compile(rf"{lead}(?:{mention}({alternatives})(?!\w)|{word}){suffix}")
