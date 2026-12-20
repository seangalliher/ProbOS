"""AD-1428 S1 (#2076): how one group chat fan-out's replies spread and converge, measured without an LLM.

The unit of an opinion is one reply's convergence text, read as a set of lowercase words (``text_to_words``): the
text and the reading the AD-915 facilitator and the AD-958 credit use. The spread of a set of replies is 1 minus
their mean pairwise Jaccard similarity (``jaccard_similarity``): 0.0 when every reply uses the same words, 1.0 when
no two share a word, None for fewer than two replies. Convergence is the facilitator's own
``ChatFacilitator.is_converged`` over the last ``convergence_window`` replies, the window AD-958 reads, so this
measure and that credit cannot disagree about whether a fan-out converged.

- ``round0_spread``: each participant's last reply of round 0. A roster that lists an agent twice dispatches it
  twice in one round; its replies count as one opinion, the later one, as in the final spread.
- ``final_spread``: each participant's latest reply. A reply without an agent id is no participant's and is counted
  in neither spread.
- ``first_converged_round``: the first round k, counted from 0, whose replies through round k converge; None if none.
- ``converged_final``: the reading over all the replies.
- ``dissent_count``: when ``converged_final`` holds, the participants whose latest reply's mean Jaccard to the other
  participants' latest replies is below the facilitator's threshold; None otherwise.
- ``spreads_measured``: False when more than ``max_participants`` participants spoke; the two spreads and the dissent
  count are then None because they were not computed, while the counts and the convergence readings stand. True
  otherwise, including when one of those figures is None for its own reason above.

Limits, stated once here: the measure reads wording, not stance. Two replies that agree in other words read as
spread, and two that disagree in shared words read as converged; one model behind every crew member makes wording
alike whatever the evidence. A member who declines ([NO_RESPONSE]) gives no reply, so silent dissent is not seen.
The fan-out's own gate reads the persisted thread, earlier turns included; this measure reads one fan-out's replies,
so it does not replay the gate. The figures compare fan-outs over time; they are no verdict on a chat or on a crew
member, and the dissent figure is a count, never a name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from probos.cognitive.similarity import jaccard_similarity, text_to_words

if TYPE_CHECKING:
    from probos.cognitive.chat_facilitator import ChatFacilitator

MAX_SPREAD_PARTICIPANTS = 32
"""The default ``max_participants``: the most distinct participants whose two spreads and dissent count are computed.
Their cost grows with the square of the participants (each spread reads p(p-1)/2 pairs, the dissent count p(p-1)),
while each convergence reading reads at most the window, whatever the reply count. 32 is above the 18 crew posts of
``config/ontology/organization.yaml``, so a chat of the whole crew is measured in full."""


@dataclass(frozen=True)
class DeliberationMeasure:
    """One fan-out's figures (module docstring). ``convergence_threshold`` and ``convergence_window`` are the values
    they were read with, so rows read under another setting stay interpretable."""

    reply_count: int
    participant_count: int
    round_count: int
    round0_spread: float | None
    final_spread: float | None
    first_converged_round: int | None
    converged_final: bool
    dissent_count: int | None
    spreads_measured: bool
    convergence_threshold: float
    convergence_window: int


def reply_spread(texts: Sequence[str]) -> float | None:
    """1 minus the mean pairwise Jaccard similarity of the word sets of ``texts``; None for fewer than two."""
    words = [text_to_words(text) for text in texts]
    pairs = [jaccard_similarity(words[i], words[j]) for i in range(len(words)) for j in range(i + 1, len(words))]
    return 1.0 - sum(pairs) / len(pairs) if pairs else None


def _latest_by_participant(pairs: Sequence[tuple[str, str]]) -> dict[str, str]:
    """Each participant's last text among ``pairs`` of (agent id, text); a pair without an agent id is skipped."""
    latest: dict[str, str] = {}
    for agent_id, text in pairs:
        if agent_id:
            latest[agent_id] = text
    return latest


def measure_deliberation(
    replies: Sequence[Mapping[str, str]],
    round_ends: Sequence[int],
    *,
    facilitator: ChatFacilitator,
    convergence_window: int,
    max_participants: int = MAX_SPREAD_PARTICIPANTS,
) -> DeliberationMeasure:
    """Measure one fan-out.

    ``replies`` are its ``{"agent_id", "callsign", "text"}`` replies in order, the text being the convergence text.
    ``round_ends[k]`` is how many replies rounds 0 to k hold together; a value outside 0..len(replies) is clamped.
    ``max_participants`` bounds the quadratic figures (``spreads_measured``, module docstring).
    """
    pairs = [(reply.get("agent_id", ""), reply.get("text", "")) for reply in replies]
    ends = [min(max(int(end), 0), len(pairs)) for end in round_ends]

    def _converged(upto: int) -> bool:
        seen = pairs[:upto]
        return facilitator.is_converged(seen[-convergence_window:] if convergence_window > 0 else seen)

    latest = _latest_by_participant(pairs)
    threshold = facilitator.convergence_threshold
    converged_final = _converged(len(pairs))
    spreads_measured = len(latest) <= max_participants
    dissent: int | None = None
    if spreads_measured and converged_final and len(latest) > 1:
        words = {agent_id: text_to_words(text) for agent_id, text in latest.items()}
        dissent = sum(
            1
            for agent_id, own in words.items()
            if sum(jaccard_similarity(own, other) for peer, other in words.items() if peer != agent_id)
            / (len(words) - 1)
            < threshold
        )
    return DeliberationMeasure(
        reply_count=len(pairs),
        participant_count=len(latest),
        round_count=len(ends),
        round0_spread=(
            reply_spread(list(_latest_by_participant(pairs[: ends[0]]).values())) if ends and spreads_measured else None
        ),
        final_spread=reply_spread(list(latest.values())) if spreads_measured else None,
        first_converged_round=next((k for k, end in enumerate(ends) if _converged(end)), None),
        converged_final=converged_final,
        dissent_count=dissent,
        spreads_measured=spreads_measured,
        convergence_threshold=threshold,
        convergence_window=convergence_window,
    )
