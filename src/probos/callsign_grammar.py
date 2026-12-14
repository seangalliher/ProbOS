"""BF-1057 (#2142): the one grammar of an @callsign mention.

A mention is ``@`` followed by a name. With the callsign registry's callsigns (``known_callsigns``), each ``@`` first
tries those callsigns, longest first and ignoring case, and takes one only when a non-word character or the end of the
text follows it: ``@O'Brien`` and ``@Number One`` name those callsigns, ``@Tucker's`` names Tucker, and ``@Tuckerman``
does not. Where none matches, and with no callsigns, ``@word`` is read (``@captain``, a name the registry does not
know). Each name is returned as written in the text.

The Ward Room's ``extract_mentions`` (slice 1) and the Captain's entry-point parsers in ``crew_profile`` (slice 2a)
read mentions here. Standard library only, so that ``crew_profile`` and ``ward_room`` both import it and neither
imports the other.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

#: ``@word``: the reading with no callsigns. ``probos.ward_room.models._MENTION_PATTERN`` is this pattern.
WORD_MENTION_PATTERN: re.Pattern[str] = re.compile(r"@(\w+)")


def mention_pattern(known_callsigns: Iterable[str] | None = None, *, suffix: str = "") -> re.Pattern[str]:
    """The pattern of one @mention, followed by ``suffix`` (a regular expression with no group; default nothing).

    With no non-empty callsign in ``known_callsigns`` (None, empty, or only empty strings) it is the ``@word`` pattern
    plus the suffix, with one group. Otherwise the callsigns are tried first, as the module docstring says, ignoring
    case, with two groups (the callsign, the word). ``known_callsigns`` is traversed exactly once, so a one-shot
    iterator is read whole; build the pattern once per text and reuse it.
    """
    names = sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))
    if not names:
        return re.compile(r"@(\w+)" + suffix)
    alternatives = "|".join(re.escape(name) for name in names)
    return re.compile(rf"@(?:({alternatives})(?!\w)|(\w+)){suffix}", re.IGNORECASE)


def mention_name(match: re.Match[str]) -> str:
    """The name a :func:`mention_pattern` match read, as written in the text: the callsign, or else the word."""
    return next(group for group in match.groups() if group)


def find_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Every @mention in ``text``, in the order they appear, each as written, repeats kept."""
    return [mention_name(match) for match in mention_pattern(known_callsigns).finditer(text)]
