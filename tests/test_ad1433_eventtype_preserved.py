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
