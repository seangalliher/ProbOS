"""Read a BF-1136 (#2274) untrusted-text frame in a test.

The pattern is written out here and not taken from ``probos.tools.untrusted_text``, so a test that finds a frame also
pins its shape: a one-line notice that names the marker and the source, then the text between two marked lines.
"""

from __future__ import annotations

import re
from typing import Any

_FRAME = re.compile(
    r"The text between the two lines marked (?P<marker>[0-9a-f]{32}) is what (?P<source>[a-z_ ,]+?) returned\."
    r"[^\n]*\nBEGIN UNTRUSTED TEXT (?P=marker)\n(?P<text>.*?)\nEND UNTRUSTED TEXT (?P=marker)",
    re.DOTALL,
)


def web_frames(shown: str) -> list[tuple[str, str, str]]:
    """``(source, marker, text)`` for each whole frame in ``shown``, in order."""
    return [(match["source"], match["marker"], match["text"]) for match in _FRAME.finditer(shown)]


def unframed(shown: str) -> str:
    """``shown`` with each whole frame replaced by the text it holds."""
    return _FRAME.sub(lambda match: match["text"], shown)


def take_frames_off(request: dict[str, Any]) -> int:
    """Put the bare text back into one recorded request, prompt and messages; returns the number of frames."""
    count = len(web_frames(request["prompt"]))
    request["prompt"] = unframed(request["prompt"])
    for message in request["messages"] or ():
        content = message.get("content")
        if isinstance(content, str):
            count += len(web_frames(content))
            message["content"] = unframed(content)
    return count


def frame_token_growth(prompt: str) -> int:
    """What one frame adds to the ``len // 4`` estimate of a flattened prompt's last message, a single tool result."""
    entry = prompt[prompt.rindex("[tool_result:"):]
    assert len(web_frames(entry)) == 1, "premise: the last tool result is one framed web result"
    return len(entry) // 4 - len(unframed(entry)) // 4
