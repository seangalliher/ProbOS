"""AD-1460 (#2343): which quiet members of a group chat are invited before a Captain's question ends, and with which words.

Pure: no I/O, no model. ``routers/thread_fanout.py`` gathers what it needs and sends the texts.

When: the Captain's turn has run its rounds and asks something (``asks_something``): in the words that a CommonMark parser
finds in it, a question mark ends a run, or a word of decision is a run of its own. What an address in a link, an image, a
code span or angle brackets holds is no word. Not in a room that an agent created, a task room or a live call.

Who: a crew member of the room that has never spoken in the thread, was not asked in this turn, is not in free time when
it is chosen and when it is asked (``CognitiveAgent.in_free_time``), whom the ledger of AD-1393 would admit one
more reaction (``CrewAttentionShadow.has_room_for_reaction``; asked and not charged, and without that ledger nobody is
invited), and whose post record shares a word with the question. Most shared words first, then the order of the room; at
most ``MAX_INVITATIONS``. How often: a thread has one such round in its life
(``ChatThreadStore.claim_invitations``). ``[NO_RESPONSE]`` is a full answer: the member's turn ends there (``declines``),
nothing counts it, and no record names who gave it as an answer to an invitation.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from markdown_it import MarkdownIt

MAX_INVITATIONS: Final = 2
#: Of a long question, what an invitation repeats.
MAX_QUESTION_CHARS: Final = 500
#: The key that marks, with True, the group episode of an invited reply: a memory, and no evidence for a dream.
EPISODE_INVITED_KEY: Final = "invited"

# What a code span, an image or an address that is a link of itself leaves among the words: a mark that is none.
_NO_WORD: Final = "\x60"
# A run is what stands between two spaces. A word of decision starts one, after quotes and brackets alone.
_STARTS: Final = r"(?<!\S)[\"'(\[{\u201c\u2018\u00ab\u00bf\u00a1]*"
# It ends the run, as a question mark does: punctuation alone may follow, and no sign that an address can go on with.
_ENDS: Final = r"(?=[^\s\w/\\=&#%+@$~*<>\x60-]*(?!\S))"
# Read over the words that _words gives, and never over the Markdown source of a turn.
_ASKS = re.compile(
    r"(?:\?|" + _STARTS + r"(?:decide|decision|choose|vote|recommend|settle|agree on|should (?:we|i)))" + _ENDS,
    re.IGNORECASE,
)
_NOTHING = re.compile(r"\[NO_RESPONSE\]", re.IGNORECASE)
_WORD = re.compile(r"[a-z]{4,}")
_KEY_CHARS: Final = 6
# Words that many posts and many questions have; they say nothing about whose work a question is.
_COMMON: Final = frozenset(
    "about agent agents also analysis analyze anything been captain could crew data department does everyone from have "
    "into more most need report reports ship should some system systems than that their them then there they think this "
    "using want were what when where which will with would your produce".split()
)


@dataclass(frozen=True)
class MemberPost:
    """What the ship's organization says of one member's post: no score, and nothing that the member has done."""

    agent_id: str
    title: str
    department: str
    about: str
    work: tuple[str, ...] = ()


@functools.cache
def _parser() -> MarkdownIt:
    """The CommonMark parser, imported and made at the first turn that is looked at: never while the setting is off."""
    from markdown_it import MarkdownIt

    class _Reader(MarkdownIt):
        def validateLink(self, url: str) -> bool:
            """A link whose address a page would refuse (``file:``) is a link here too: nothing of it is shown."""
            return True

    return _Reader("commonmark")


def _words(text: str) -> str:
    """The words of a turn: the text of its paragraphs, headings, lists and quotes, with the labels of its links."""
    words: list[str] = []
    for block in _parser().parse(text):
        address = False
        for token in block.children or ():
            if token.info == "auto":  # the two ends of a link whose text is its own address
                address = token.nesting > 0
            if token.type in ("code_inline", "image") or (address and token.type == "text"):
                words.append(_NO_WORD)
            elif token.type == "text":
                words.append(token.content)
            elif token.type in ("softbreak", "hardbreak"):
                words.append("\n")
        words.append("\n")  # a block ends here
    return "".join(words)


def asks_something(text: str) -> bool:
    """Whether a turn asks a question or heads for a decision, by its words (``_words``) alone."""
    return _ASKS.search(_words(text or "")) is not None


def declines(text: object) -> bool:
    """Whether a reply adds nothing, as the fan-out reads one: ``[NO_RESPONSE]`` anywhere, in any case, or no words once
    an echoed scene and the intent tag are out."""
    from probos.avatars.divergence_detector import strip_intent_self_tag  # at use: a decline is all that needs them
    from probos.perception.working_memory import strip_visual_context_block

    words = strip_intent_self_tag(strip_visual_context_block(text)) if isinstance(text, str) else ""
    return not words.strip() or _NOTHING.search(words) is not None


def episode_answers_invitation(episode: object) -> bool:
    """Whether an episode keeps an invited reply. Any other shape reads False."""
    outcomes = episode.get("outcomes") if isinstance(episode, dict) else getattr(episode, "outcomes", None)
    return isinstance(outcomes, list) and any(
        isinstance(outcome, dict) and outcome.get(EPISODE_INVITED_KEY) is True for outcome in outcomes
    )


def _keys(text: str) -> set[str]:
    words = (word for word in _WORD.findall(text.lower()) if word not in _COMMON)
    return {(word[:-1] if word.endswith("s") and len(word) > 4 else word)[:_KEY_CHARS] for word in words}


def invitation_text(question: str, member: MemberPost) -> str:
    """The one question for ``member``, about the piece of its work that shares most words with ``question``. It
    is for the prompt alone: recall and the member's records get the question."""
    wanted = _keys(question)
    pieces = [piece for piece in (*member.work, member.about) if piece]
    piece = max(pieces, key=lambda text: len(wanted & _keys(text)), default=member.title)
    return (
        f"{question.strip()[:MAX_QUESTION_CHARS]}\n\n"
        "The discussion of this question in the room is about to end, and you have not spoken here. You are asked as "
        f"{member.title} ({member.department}). Your work includes: {piece}\n"
        "Does anything from that work, or anything you remember, bear on the question and has not been said here yet? "
        "If yes, say that one thing in a few sentences. If no, answer [NO_RESPONSE]. That is a full answer and needs no "
        "reason."
    )


def choose_quiet_voices(question: str, members: Sequence[MemberPost]) -> dict[str, str]:
    """The members to invite, best first, each with its text. ``members`` are those who can be invited, in the order of
    the room; one whose post shares no word with the question is not chosen."""
    wanted = _keys(question)
    scored = [
        (len(wanted & _keys(" ".join((member.title, member.department, member.about, *member.work)))), member)
        for member in members
    ]
    best = sorted((pair for pair in scored if pair[0]), key=lambda pair: -pair[0])
    return {member.agent_id: invitation_text(question, member) for _, member in best[:MAX_INVITATIONS]}
