"""AD-1358 S3 (#1750): a one-to-one reply that brings up a shared past nobody raised, checked against the record.

Greeted with "Hello Ezri", an agent answered "Last time you beat me twice", and nothing stored supports it. The wording
only selects a sentence; stored evidence decides. ``check_shared_history`` is the pipeline step's one call:

1. ``find_shared_history_claims`` finds sentences that name a past time and an event between the agent and the Captain.
   Quotes, questions and uncertain wording are passed over, and so is what the Captain's own message raised.
2. A claimed result is held against the AD-526a game records. Any other claim is held against the agent's own rooms,
   where her lines about a past or an uncertain event do not count (``_told_by_her``), and against the Captain's words
   in her episodes. In a room, once a claim on the same subject is found in a row that is not his, only his rows after
   it count. Without a verdict the claim under check stays as it is.
3. The first unsupported sentence is rewritten by the agent in one bounded model call, and only that sentence, if
   ``_replaceable`` finds it plain. If it does not, if the call does not work out, and for every further claim, her
   words stay and ``honest_note`` says that no record was found.

The search for a claim reads a masked copy of the reply: a slip there costs a missed claim or a note too many. Before
a sentence is replaced, ``_replaceable`` looks at that place in the reply itself.

The ship's own words in the note do not say that a claim is false, and a revision that uses a listed form of denial is
not taken. This module stores nothing and changes no trust score or recall activation. The episode reader may renew the
checksum of an old row, as it does for its other callers. A claim is logged with what became of it, unless a read fails.

Layer: COGNITIVE. The records and episode modules are imported inside the functions that need them.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Coroutine, Sequence
from dataclasses import dataclass
from typing import Any, Final

from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.dm.lookup_claim import mask_quoted
from probos.types import LLMRequest

__all__ = [
    "SharedHistoryClaim",
    "SharedHistoryOutcome",
    "check_shared_history",
    "find_shared_history_claims",
    "honest_note",
]

logger = logging.getLogger(__name__)

#: The longest wait for the one revision; the reply then goes out with the note.
REVISION_TIMEOUT_SECONDS: float = 20.0
_REVISION_TIER: Final = "standard"
_REVISION_TOKENS: Final = 160
_REVISION_CHARS: Final = 300
_MESSAGE_CHARS: Final = 2_000
#: Bounds of one check: claims looked at, rooms, rows of each room, episodes.
_MAX_CLAIMS: Final = 4
_ROOMS: Final = 8
_ROWS: Final = 400
_EPISODES: Final = 100
_NOTE_CLAIM_CHARS: Final = 120
#: The Captain's name in the game records (``RecreationService``).
_CAPTAIN: Final = "Captain"

_RESULT: Final = "result"
_TALK: Final = "talk"
_ME: Final = "me"
_THEM: Final = "opponent"

_APOS = "['\u2019]"
_HAVE = r"(?:" + _APOS + r"(?:ve|d)|\s+have|\s+had)?"
_ADVERB = r"(?:\s+(?:just|already|also|once|even|really|actually|both|absolutely|completely))?"
_BEAT = r"\s+(?:beat|beaten|defeated|crushed|trounced|thrashed|outplayed)\s+"
_NUMBER = r"(?:\d{1,3}|two|three|four|five|six|seven|eight|nine|ten)"

#: One sentence of the scan text (``_scan``).
_SENTENCE = re.compile(r"[^.!?\r\n]+[.!?]*")
#: A tag, for the search: ``<...>`` or ``[...]``, with a link's target, to the end of the line when it has no end.
_TAG = re.compile(r"<(?=[A-Za-z/!])[^<>\r\n]*>?|\[[^\[\]\r\n]*\]?(?:\(\S{0,500}\)|\([^()\r\n]*\))?")
#: Stops that do not end a sentence: after a short form, in a number or a name, and three dots before a small letter.
_INNER_STOP = re.compile(
    r"\b(?:Dr|Mr|Mrs|Ms|Prof|Lt|Cmdr|Capt|St|vs|e\.g|i\.e)\.|\b[ap]\.m\.(?=\s+[a-z])"
    r"|(?<!\.)\.{2,}(?=\s*[a-z])|(?<=\w)\.(?=[a-z0-9])"
)
_LEAD = "\x00 \t*_#>-"
#: Used by ``_replaceable``.
_WHOLE_TAG = re.compile(r"<[A-Za-z/!][^<>\[\]\r\n]*>|\[[^<>\[\]\r\n]*\](?!\()")
_MARKUP = re.compile(r"[<>\[\]`\"\u201c\u201d|\\]")
#: ``_replaceable``: text without a mark, a bracket or a stop before its end.
_ONE_SENTENCE = re.compile(r"[^.!?\u2026*_~#()]+(?:\.|[!?]+)?")
#: ``_parted``: ``!``, ``?``, or one full stop after a word in small letters or of five letters or more. Another
#: capitalised word can be a short form ("Adm.").
_SENTENCE_END = re.compile(r"(?:[!?]|(?<![\w.'\u2019-])(?:[a-z][\w'\u2019-]*|[A-Z][\w'\u2019-]{4,})\.)$")
_PAST = re.compile(
    r"\b(?:last\s+(?:time|night|week|month|year|game|match|round|session)|yesterday|previously"
    r"|the\s+other\s+(?:day|night|week)|a\s+while\s+(?:ago|back)"
    r"|(?:a\s+few|a\s+couple\s+of|several|some|an?|one|" + _NUMBER + r")\s+(?:hours?|days?|weeks?|months?|years?)\s+ago"
    r"|twice|thrice|" + _NUMBER + r"\s+times|remember\s+(?:when|how|that\s+time)|back\s+when"
    r"|(?:in|during|from)\s+our\s+last)\b",
    re.IGNORECASE,
)
_REMEMBER = re.compile(r"\bremember\s+(?:when|how|that\s+time)\b", re.IGNORECASE)
_GAME_WORD = re.compile(
    r"\b(?:games?|match(?:es)?|rounds?|rematch|tic[- ]?tac[- ]?toe|chess|checkers|connect\s+four)\b", re.IGNORECASE,
)
#: (side that won, wording that is enough by itself, wording that needs a game word in the sentence).
_RESULTS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    (
        _THEM,
        re.compile(r"\byou" + _HAVE + _ADVERB + _BEAT + r"me\b(?!\s+to\b)", re.IGNORECASE),
        re.compile(r"\b(?:you" + _HAVE + _ADVERB + r"\s+won|I" + _HAVE + _ADVERB + r"\s+lost)\b", re.IGNORECASE),
    ),
    (
        _ME,
        re.compile(r"\bI" + _HAVE + _ADVERB + _BEAT + r"you\b(?!\s+to\b)", re.IGNORECASE),
        re.compile(r"\b(?:I" + _HAVE + _ADVERB + r"\s+won|you" + _HAVE + _ADVERB + r"\s+lost)\b", re.IGNORECASE),
    ),
)
_TALKED = re.compile(
    r"\b(?:you|we)" + _HAVE + _ADVERB + r"\s+(?:told|said|mentioned|asked|promised|agreed|talked|spoke|spoken|discussed"
    r"|played|worked|decided|shared|described|explained|showed|gave|taught|sent|met|planned|argued|watched|built)\b"
    r"|\bI" + _HAVE + _ADVERB + r"\s+(?:told|asked|promised|showed|gave|taught|sent)\s+you\b",
    re.IGNORECASE,
)
#: Uncertain wording anywhere in the sentence, and a condition before the event: not a claim.
_UNSURE = re.compile(
    r"\bnot\s+(?:sure|certain)\b|\bI\s+(?:think|believe|guess|assume|suppose)\b"
    r"|\bno\s+(?:stored\s+|clear\s+)?(?:records?|memor(?:y|ies)|recollection)\b"
    r"|(?:n" + _APOS + r"t|\bnot|\bcannot)\s+(?:\w+\s+)?(?:remember|recall|know|find|see)\b",
    re.IGNORECASE,
)
_CONDITION = re.compile(r"\b(?:if|whether|unless|maybe|perhaps|possibly|might|may|imagine|pretend)\b", re.IGNORECASE)
_TIMES = re.compile(r"\b(?:(twice)|(thrice)|(" + _NUMBER + r")\s+times)\b", re.IGNORECASE)
_NUMBERS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
#: The Captain raised a result himself.
_RESULT_WORD = re.compile(
    r"\b(?:beat|beaten|won|wins?|winning|lost|lose|loses|losing|defeat\w*|score|tally)\b", re.IGNORECASE,
)

#: How step 5 and the shell label the Captain's own words in an episode of a one-to-one talk.
_CAPTAIN_SAID = re.compile(r"\[1:1 with [^\]\r\n]*\] Captain:\s")

_WORD = re.compile(r"[\w'\u2019]+")
#: Words of four letters or more that say nothing about what a claim is about.
_COMMON = frozenset(
    """
    about after again ago also another anything around asked away back because been before being both came captain come
    could days didn does doing done down each eight even evening ever every everything feel feeling five four from gave
    glad going gone good great hard have having hello here hour hours into just keep kind know last later least less like
    little made make many maybe mean mentioned month months more morning most much need never next nice night nine once
    only other over people planned played previously promised really remember right said same seen sent session seven
    shared should showed since some something soon sorry spoke spoken still such sure taken talk talked talking taught
    tell than thank thanks that their them then there these they thing things think this those though thought three
    thrice through time times today together told tomorrow tonight took twice until very want wanted watched week weeks
    well went were what when where which while whole will with without wonder worked would year years yesterday your
    yours agreed argued built decided described discussed explained http https
    """.split()
)

_NOTE_LEAD: Final = "No stored record was found for this:"
_NOTE_PLAIN = str.maketrans(
    {'"': "'", "\u201c": "'", "\u201d": "'", "`": "'", "[": "(", "]": ")", "<": "(", ">": ")"}
)
#: What a revision may not hold.
_FORMAT = re.compile(r"[\[\]<>`\"\u201c\u201d*_~#|\\]|^(?:[-+]|\d+[.)])\s")
#: What it must hold: two ASCII letters side by side.
_WORDED = re.compile(r"[A-Za-z]{2}")
#: More than one sentence: a word after a stop. ``_INNER_STOP`` is taken out first.
_MORE = re.compile(r"(?:[.!?]|\u2026(?!\s*[a-z]))\W*\w")
_ENDED = re.compile(r"[.!?\u2026][)'\u2019]*$")
#: Wording that can tell a missing record as a false event. Looked for after ``_UNSURE`` is taken out, so "I'm not sure
#: we played" passes. It is wide on purpose: a sound sentence it refuses costs the note, not the reply.
_NOT = r"(?:\s+not\b|n" + _APOS + r"t\b)"
_DENIAL = re.compile(
    r"\b(?:never|none|nothing|neither|nobody|no\s+one)\b"
    r"|\b(?:did|have|has|had|is|was|were|are)" + _NOT + r"|" + _APOS + r"s\s+not\b"
    r"|\b(?:(?:could|would|do|does)" + _NOT + r"|ca(?:nnot|n\s+not|n" + _APOS + r"t))\s+have\b"
    r"|\b(?:there|we)\s+(?:is|are|was|were|have|had|has\s+been|have\s+been)\s+no\b"
    r"|\bno\s+(?:such|earlier|previous|past|prior)\b"
    r"|\b(?:false|untrue|incorrect|wrong|mistaken|fiction(?:al)?|imaginary|imagined|invented|fabricated|misspoke)\b"
    r"|\bmade\s+(?:it|that|this|them)\s+up\b|\bmade[- ]up\b|\byet\s+to\b|\bfirst\s+time\s+(?:we|you|I)\b"
    r"|\b(?:our|the)\s+(?:very\s+)?first\s+(?:ever\s+)?(?:game|match|talk|conversation|meeting)\b",
    re.IGNORECASE,
)

#: What the log says became of a claim that was held against the record.
_OUTCOMES: Final[dict[bool | None, str]] = {True: "supported", False: "no record found", None: "not known"}
#: Revision calls that were told to stop and have not ended yet. Kept here so that they are owned until they do.
_ENDING: set[asyncio.Future[Any]] = set()


@dataclass(frozen=True)
class SharedHistoryClaim:
    """One sentence of a reply that claims a shared past, with its place in the reply."""

    start: int
    end: int
    text: str
    kind: str  # "result" or "talk"
    side: str = ""  # a result: who won, "me" or "opponent"
    count: int = 0  # a result: how many times
    game: bool = False
    words: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SharedHistoryOutcome:
    """The reply to send, and what became of each unsupported claim."""

    text: str
    revised: tuple[str, ...]
    noted: tuple[str, ...]


def _words(text: str) -> frozenset[str]:
    """The content words of ``text``, each as its first four characters."""
    found: set[str] = set()
    for match in _WORD.finditer(text.lower()):
        word = match.group(0).replace("\u2019", "'").removesuffix("'s").strip("'_")
        if len(word) >= 4 and "'" not in word and word not in _COMMON:
            found.add(word[:4])
    return frozenset(found)


def _inner_stops(text: str) -> str:
    """``text`` with the stops that end no sentence as commas; its length is kept."""
    return _INNER_STOP.sub(lambda match: match.group(0).replace(".", ","), text)


def _scan(text: str) -> str:
    """``text`` for the sentence search, at the same length: quotes blanked, tags as NUL, inner stops as commas."""
    return _inner_stops(_TAG.sub(lambda match: "\x00" * len(match.group(0)), mask_quoted(text)))


def _claim_in(masked: str, original: str, start: int, end: int) -> SharedHistoryClaim | None:
    if masked.rstrip().endswith("?") and _REMEMBER.search(masked) is None:
        return None
    if _PAST.search(masked) is None or _UNSURE.search(masked) is not None:
        return None
    game = _GAME_WORD.search(masked) is not None
    for side, plain, beside_game in _RESULTS:
        event = plain.search(masked) or (beside_game.search(masked) if game else None)
        if event is None:
            continue
        if _CONDITION.search(masked, 0, event.start()) is not None:
            return None
        times = _TIMES.search(masked)
        count = 1
        if times is not None:
            number = (times.group(3) or "").lower()
            count = 2 if times.group(1) else 3 if times.group(2) else _NUMBERS.get(number) or int(number)
        return SharedHistoryClaim(start, end, original, _RESULT, side=side, count=count, game=True)
    event = _TALKED.search(masked)
    if event is None or _CONDITION.search(masked, 0, event.start()) is not None:
        return None
    return SharedHistoryClaim(start, end, original, _TALK, game=game, words=_words(original))


def find_shared_history_claims(text: object) -> list[SharedHistoryClaim]:
    """The sentences of ``text`` that claim a shared past, in order. The module docstring says what is passed over."""
    if type(text) is not str or not text:
        return []
    scan = _scan(text)
    claims: list[SharedHistoryClaim] = []
    for match in _SENTENCE.finditer(scan):
        start, end = match.span()
        while start < end and scan[start] in _LEAD:
            start += 1
        while end > start and (scan[end - 1] == "\x00" or text[end - 1] in " \t"):
            end -= 1
        claim = _claim_in(scan[start:end], text[start:end], start, end)
        if claim is not None:
            claims.append(claim)
    return claims


def honest_note(claims: Sequence[str]) -> str:
    """The sentence the ship adds under a reply whose claim stays: what was looked for, and that it was not found."""
    shown: list[str] = []
    for claim in claims:
        flat = " ".join(claim.split()).translate(_NOTE_PLAIN)
        shown.append(f'"{flat[:_NOTE_CLAIM_CHARS]}..."' if len(flat) > _NOTE_CLAIM_CHARS else f'"{flat}"')
    return f"\n\n[{_NOTE_LEAD} {'; '.join(shown)}]"


def _parted(text: str, at: int) -> bool:
    """True when one sentence ends and another begins at ``at``, by the marks below.

    That is the start or the end of the text, an empty line, or a stop (``_SENTENCE_END``), white space and a capital.
    """
    edge = _LEAD + "\r\n"
    before, after = text[:at].rstrip(edge), text[at:].lstrip(edge)
    if not before or not after:
        return True
    gap = text[len(before) : len(text) - len(after)]
    if gap.count("\n") > 1:
        return True
    return any(mark.isspace() for mark in gap) and after[0].isupper() and _SENTENCE_END.search(before) is not None


def _replaceable(text: str, claim: SharedHistoryClaim) -> bool:
    """True when another sentence can stand in the claim's place. Asked of the reply itself, not of its masked copy.

    If a test fails, the reply keeps its characters and the claim gets the note.
    """
    bare = _WHOLE_TAG.sub(lambda match: "\x00" * len(match.group(0)), text)
    sentence = bare[claim.start : claim.end]
    return (
        _MARKUP.search(bare) is None
        and sentence.isprintable()
        and _ONE_SENTENCE.fullmatch(sentence) is not None
        and _parted(bare, claim.start)
        and _parted(bare, claim.end)
    )


def _told_by_her(text: str) -> str:
    """The lines of her ``text`` that can be evidence: without a past time, a shared event or uncertain wording.

    An earlier claim of hers names the first two, a question or a reworded claim may name one of them, and the ship's
    note ("No stored record ...") is uncertain wording by ``_UNSURE``.
    """
    return "\n".join(
        line for line in text.splitlines() if not any(cue.search(line) for cue in (_PAST, _TALKED, _UNSURE))
    )


def _prompted(claim: SharedHistoryClaim, message: str, callsign: str) -> bool:
    """True when the Captain's own message raised what the claim is about."""
    if claim.kind == _RESULT:
        return _RESULT_WORD.search(message) is not None
    return bool((claim.words - _words(callsign)) & _words(message))


async def _recorded_games(runtime: Any, agent_id: str, callsign: str) -> tuple[int, int, int] | None:
    """(she won, the Captain won, drawn) over every game type, read as this agent; None when any part is not known."""
    from probos.cognitive.oracle_service import records_reader_for
    from probos.recreation.history import read_head_to_head

    store = getattr(runtime, "records_store", None)
    service = getattr(runtime, "recreation_service", None)
    if store is None or service is None or not callsign:
        return None
    reader_id, reader_department = records_reader_for(runtime, agent_id)
    game_types = service.get_available_games()
    if not game_types:
        return None
    mine = theirs = drawn = 0
    for game_type in game_types:
        tally = await read_head_to_head(
            store, game_type=game_type, me=callsign, opponent=_CAPTAIN,
            reader_id=reader_id, reader_department=reader_department, none_recorded_is_zero=True,
        )
        if tally is None:
            return None
        mine += tally.me_won
        theirs += tally.opponent_won
        drawn += tally.drawn
    return mine, theirs, drawn


def _texts_support(store: Any, own_ids: set[str], episodes: Sequence[Any], words: frozenset[str]) -> bool:
    """True when one stored text shares enough content words. Runs in a worker thread.

    Of an episode only the Captain's words count. Several writers cut the agent's own words there, at several lengths,
    and a cut claim can no longer be told from other text. The rows of her rooms hold her replies uncut.

    The rows of a room are read in time order. Once ``find_shared_history_claims`` finds a claim that shares enough
    content words in a row that is not the Captain's, only his rows after it count there: a later line may only repeat
    that claim, or take it back. The row with the claim is left out whole.
    """
    need = 2 if len(words) >= 3 else 1

    def holds(text: str) -> bool:
        return len(words & _words(text)) >= need

    for episode in episodes:
        said = _CAPTAIN_SAID.match(episode.user_input)
        if said is not None and holds(episode.user_input[said.end() :]):
            return True
    for thread in store.threads_for_participant(own_ids, limit=_ROOMS):
        claimed = False
        for row in store.list_messages(thread.id, limit=_ROWS, newest=True):
            if row.role == "captain":
                if holds(row.body):
                    return True
                continue
            # Not after a test of the whole row: ``lower()`` can give a word another form there than in the claim.
            claimed = claimed or any(holds(claim.text) for claim in find_shared_history_claims(row.body))
            if not claimed and holds(_told_by_her(row.body)):
                return True
    return False


async def _supported(
    claim: SharedHistoryClaim, *, runtime: Any, agent: Any, agent_id: str, callsign: str,
) -> bool | None:
    """Whether stored evidence supports ``claim``; None when that is not known."""
    if claim.game:
        games = await _recorded_games(runtime, agent_id, callsign)
        if games is None:
            return None
        mine, theirs, drawn = games
        if claim.kind == _RESULT:
            return (mine if claim.side == _ME else theirs) >= claim.count
        if mine + theirs + drawn > 0:
            return True
    store = getattr(runtime, "chat_thread_store", None)
    words = claim.words - _words(callsign)
    if store is None or not words:
        return None
    from probos.cognitive.episodic import resolve_sovereign_id

    sovereign_id = resolve_sovereign_id(agent)
    memory = getattr(runtime, "episodic_memory", None)
    episodes = await memory.recent_for_agent(sovereign_id, _EPISODES) if memory is not None else []
    return await asyncio.to_thread(_texts_support, store, {agent_id, sovereign_id}, episodes, words)


def _acceptable(content: object) -> str | None:
    """The revision when it passes each test below, or None. The tests know characters and wording, not grammar."""
    if type(content) is not str:
        return None
    candidate = content.strip()
    if len(candidate) > 2 and candidate[0] == candidate[-1] == '"':
        candidate = candidate[1:-1].strip()
    if not candidate or len(candidate) > _REVISION_CHARS or not candidate.isprintable():
        return None
    if _FORMAT.search(candidate) is not None or _WORDED.search(candidate) is None:
        return None
    plain = _inner_stops(candidate)
    if _MORE.search(plain) is not None or _ENDED.search(plain) is None:
        return None
    if find_shared_history_claims(candidate):
        return None
    if _DENIAL.search(_UNSURE.sub(" ", candidate)) is not None:
        return None
    return candidate


def _ended(task: asyncio.Future[Any]) -> None:
    _ENDING.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.debug("AD-1358: a revision call ended with an error", exc_info=task.exception())


async def _in_time(call: Coroutine[Any, Any, Any], seconds: float) -> Any:
    """What ``call`` gives, if the loop's clock has not passed ``seconds`` when it is taken; else ``TimeoutError``.

    ``asyncio.wait_for`` waits until the cancelled call has ended and takes what it still returns. Here such a call is
    told to stop, kept in ``_ENDING`` until it has, and its result dropped. A cancel from outside passes on. The wait
    is a timer of the event loop: work that holds the loop makes it longer, and an answer seen after that is dropped.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + seconds
    task = asyncio.create_task(call)
    try:
        await asyncio.wait({task}, timeout=seconds)
        if task.done() and not task.cancelled() and loop.time() <= deadline:
            return task.result()
        raise TimeoutError(f"no answer within {seconds} s")
    finally:
        task.add_done_callback(_ended)  # reads the error of a call whose answer is not taken
        if not task.done():
            _ENDING.add(task)
            task.cancel()


async def _revise(
    runtime: Any, *, agent_id: str, callsign: str, message: str, draft: str, claim: str,
) -> str | None:
    """One model call for one sentence; None when it fails, takes too long or gives no usable sentence."""
    client = crew_client(getattr(runtime, "llm_client", None), agent_id)  # AD-1351
    if client is None:
        return None
    request = LLMRequest(
        prompt=(
            f"The Captain's message:\n{message[:_MESSAGE_CHARS]}\n\n"
            f"Your draft reply:\n{draft}\n\n"
            f"One sentence of your draft speaks of a past event between you and the Captain:\n{claim}\n\n"
            "The ship looked for a stored record of that event and found none. That does not mean it never happened. "
            "Write one sentence to stand in its place, in your own voice and with the same purpose. Leave the past "
            "event out, or say plainly that you are not sure of it. Do not say that it did not happen. Use plain text "
            "without formatting. Output only that sentence."
        ),
        system_prompt=f"You are {callsign}. You are revising one sentence of your own reply to the Captain.",
        tier=_REVISION_TIER,
        exact_tier=True,
        max_tokens=_REVISION_TOKENS,
    )
    try:
        response = await _in_time(client.complete(request), REVISION_TIMEOUT_SECONDS)
    except Exception:
        logger.warning(
            "AD-1358: the one-sentence revision for %s failed or took too long; her words stay and the reply says "
            "that no record was found", callsign, exc_info=True,
        )
        return None
    if response is None or getattr(response, "error", None):
        return None
    return _acceptable(getattr(response, "content", None))


async def check_shared_history(
    text: str, message: str, *, runtime: Any, agent: Any, agent_id: str, callsign: str,
) -> SharedHistoryOutcome | None:
    """The reply to send in place of ``text``, or None when it stays as it is.

    A store that raises raises here; the pipeline step logs it and leaves the reply. One request to the model gateway
    at most; how often the gateway sends it is the gateway's own rule.
    """
    unsupported: list[SharedHistoryClaim] = []
    for index, claim in enumerate(find_shared_history_claims(text)):
        if index >= _MAX_CLAIMS:
            outcome = "not looked at"
        elif _prompted(claim, message, callsign):
            outcome = "raised by the Captain"
        else:
            verdict = await _supported(claim, runtime=runtime, agent=agent, agent_id=agent_id, callsign=callsign)
            outcome = _OUTCOMES[verdict]
            if verdict is False:
                unsupported.append(claim)
        logger.info(
            "AD-1358: shared-history claim agent=%s claim=%r outcome=%s",
            agent_id, claim.text[:_NOTE_CLAIM_CHARS], outcome,
        )
    if not unsupported:
        return None
    first, kept = unsupported[0], unsupported
    revised: str | None = None
    if _replaceable(text, first):
        revised = await _revise(
            runtime, agent_id=agent_id, callsign=callsign or agent_id, message=message, draft=text, claim=first.text,
        )
    if revised is not None:
        text = text[: first.start] + revised + text[first.end :]
        kept = unsupported[1:]
    if kept:
        text += honest_note([claim.text for claim in kept])
    return SharedHistoryOutcome(
        text=text,
        revised=(first.text,) if revised is not None else (),
        noted=tuple(claim.text for claim in kept),
    )
