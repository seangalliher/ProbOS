"""AD-1457 (#2325): what the sender of a turn says about the view that it hands on: two counts, a time and a flag.

A Ward Room notice carries the last replies of its thread, and a chat turn the last entries of its history. What was left
out is known only where the cut is made, and the receipt is written where the think ends (``perception_receipts``). The
note goes from the one to the other in the intent's parameters. It is there only while receipts are on, and it holds no
text and no id. ``CognitiveAgent.perceive`` takes it out of what the turn thinks about (``without_note``), so that no
prompt and no key of a kept decision changes with it.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Final

#: The parameter of an intent that carries the note.
VIEW_NOTE_PARAM: Final = "_view_note"


@dataclass(frozen=True)
class ViewNote:
    """What was handed on of a thread or a history. ``at_limit`` is None when the sender cannot say."""

    shown: int
    left_out: int
    read_at: float
    at_limit: bool | None

    def as_param(self) -> dict[str, Any]:
        """The note as one parameter of an intent, in values that JSON can carry."""
        return {VIEW_NOTE_PARAM: asdict(self)}

    @classmethod
    def from_params(cls, params: object) -> ViewNote | None:
        """The note in ``params``, or None when there is none or a value of it is not of its type."""
        raw = params.get(VIEW_NOTE_PARAM) if type(params) is dict else None
        if type(raw) is not dict:
            return None
        shown, left_out = raw.get("shown"), raw.get("left_out")
        read_at, at_limit = raw.get("read_at"), raw.get("at_limit")
        if type(shown) is not int or type(left_out) is not int or min(shown, left_out) < 0:
            return None
        if type(read_at) is not float or not math.isfinite(read_at):
            return None
        if at_limit is not None and type(at_limit) is not bool:
            return None
        return cls(shown, left_out, read_at, at_limit)


def without_note(params: Any) -> Any:
    """The parameters of an intent without the note: the same object when it has none, else a copy."""
    if type(params) is not dict or VIEW_NOTE_PARAM not in params:
        return params
    return {name: value for name, value in params.items() if name != VIEW_NOTE_PARAM}
