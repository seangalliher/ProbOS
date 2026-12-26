"""AD-547 v1: Session compaction for long agentic-loop conversations.

v1 ships a char-count token approximation (``len(text) // 4``). Exact
tokenizer is deferred to AD-547b — forcing function: first compaction
false-trip where the len/4 estimate diverges >25% from actual model
context counting.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from probos.knowledge.archive_store import ARCHIVE_ORIGIN_NOTICE, holds_archive_label  # AD-1341 S2 (A2)
from probos.tools.untrusted_text import frame_untrusted_text, holds_untrusted_text  # BF-1136 S2 (#2274)
from probos.types import LLMRequest

if TYPE_CHECKING:
    from probos.cognitive.llm_client import BaseLLMClient

logger = logging.getLogger(__name__)


def estimate_tokens(text: str) -> int:
    """v1 char-count approximation. AD-547b ships exact tokenizer."""
    if not text:
        return 1
    return max(1, len(text) // 4)


def estimate_messages_tokens(messages: list[dict]) -> int:
    """Sum estimated tokens across message contents."""
    return sum(estimate_tokens(str(m.get("content", ""))) for m in messages)


def align_to_group_start(messages: list[dict], index: int) -> int:
    """AD-1146 (DD-5): move ``index`` back so a tail slice never starts mid-group.

    With AD-1146 structured tool messages, an assistant turn carrying
    ``tool_calls`` is followed by one ``role:"tool"`` entry per call. A blind
    ``messages[-n:]`` slice can begin in the middle of that group, leaving
    ``role:"tool"`` entries whose owning assistant was summarised away — the
    provider rejects that correlation with a 400.

    Walks backwards over any leading ``role:"tool"`` entries so the returned
    index lands on the assistant that owns them. Returns ``index`` unchanged
    (clamped to ``[0, len(messages)]``) when the slice already starts on a
    group boundary, so histories without tool messages are unaffected.
    """
    if index <= 0:
        return 0
    if index >= len(messages):
        return len(messages)
    while index > 0 and messages[index].get("role") == "tool":
        index -= 1
    return index


class SessionCompactor:
    """AD-547: Compact older messages via fast-tier LLM summarisation."""

    SYSTEM_PROMPT = (
        "Summarise the following tool interactions concisely. Preserve: "
        "(1) key findings the LLM produced, (2) decisions made, "
        "(3) files changed and the rationale, (4) any errors that informed "
        "later choices. Output a single paragraph, no preamble."
    )

    async def compact(
        self,
        messages: list[dict],
        *,
        preserve_count: int = 5,
        budget_tokens: int | None = None,
        fast_llm: "BaseLLMClient",
    ) -> list[dict]:
        """Compact messages while preserving system prompt + last preserve_count exchanges.

        Args:
            messages: Full message list including system prompt at index 0.
            preserve_count: Number of trailing assistant+tool exchanges to keep verbatim.
            budget_tokens: Token budget the result must fit within. Re-compaction
                is triggered if first pass result still exceeds budget.
            fast_llm: LLMClient using fast-tier (Sonnet via Copilot proxy).

        Returns:
            Compacted message list. System prompt + summary + preserved tail.
        """
        if len(messages) <= preserve_count + 2:
            return messages

        system_msg = (
            messages[0]
            if messages and messages[0].get("role") == "system"
            else None
        )
        original_user = None
        for m in messages[1:]:
            if m.get("role") == "user":
                original_user = m
                break

        tail: list[dict] = []
        if preserve_count > 0:
            # AD-1146 (DD-5): never start the preserved tail mid tool-call group.
            tail = messages[align_to_group_start(messages, len(messages) - preserve_count):]
        preserved_ids: set[int] = set()
        if system_msg is not None:
            preserved_ids.add(id(system_msg))
        if original_user is not None:
            preserved_ids.add(id(original_user))
        preserved_ids.update(id(m) for m in tail)

        older = [m for m in messages if id(m) not in preserved_ids]
        if not older:
            return messages

        older_text = "\n\n".join(
            f"[{m.get('role','?')}] {m.get('content','')}" for m in older
        )

        try:
            req = LLMRequest(
                prompt=older_text,
                system_prompt=self.SYSTEM_PROMPT,
                tier="fast",
                max_tokens=1024,
            )
            response = await fast_llm.complete(req)
            summary = response.content or "[compaction summary unavailable]"
        except Exception:
            logger.warning(
                "AD-547: Compaction LLM call failed; returning original messages",
                exc_info=True,
            )
            return messages

        compacted: list[dict] = []
        if system_msg is not None:
            compacted.append(system_msg)
        if original_user is not None and (
            system_msg is None or id(original_user) != id(system_msg)
        ):
            compacted.append(original_user)
        # AD-1341 S2 (A2): the summary is the model's words and may restate Ship's Archive knowledge without its
        # label. When the summarised messages held a label (or an earlier summary's notice), code, not the model,
        # puts the archive origin notice first, so restated archive knowledge never reaches the next request
        # unlabelled. It cannot say which sentence is archived (RS2-9).
        notice = f"{ARCHIVE_ORIGIN_NOTICE}\n" if holds_archive_label(older_text) else ""
        # BF-1136 S2 (#2274): a summary by a model that read framed web text is text a page could have shaped, so it
        # is framed as the page was. A later compaction finds this frame and frames its own summary too.
        # ``str``: a model's content is not checked to be text, and the line below shows any value.
        if holds_untrusted_text(older_text):
            summary = frame_untrusted_text(
                str(summary), "a model that summarised your earlier steps, web text among them,",
            )
        summary_msg: dict = {
            "role": "user",
            "content": f"[CONTEXT SUMMARY — earlier exchanges]\n{notice}{summary}",
        }
        compacted.append(summary_msg)
        compacted.extend(tail)

        if budget_tokens is not None:
            current = estimate_messages_tokens(compacted)
            if current > budget_tokens and len(compacted) > 3:
                logger.info(
                    "AD-547: First pass still over budget (%d > %d); re-compacting",
                    current,
                    budget_tokens,
                )
                if len(compacted) > 4:
                    # AD-1146 (DD-5): keep the head + the summary we just built
                    # (identity, not index 2 — that position is only the summary
                    # when both a system and an original-user message survived)
                    # and a group-aligned trailing slice. The alignment walk is
                    # floored at the start of the preserved tail (already a group
                    # boundary) so it can never reach back into the head/summary
                    # region and duplicate an entry.
                    #
                    # ``tail_floor`` is derived from the FIRST-PASS ``compacted``
                    # and is consumed before the rebind below, so the AD-1142
                    # head change cannot move it.
                    tail_floor = len(compacted) - len(tail)
                    start = max(
                        tail_floor,
                        align_to_group_start(compacted, len(compacted) - 2),
                    )
                    # AD-1142 (DD-6) — Defect A. This previously spliced
                    # ``[compacted[0]]``. When both a system message and an
                    # original-user message survived the first pass,
                    # ``compacted[0]`` is the SYSTEM message, so the original
                    # task the agent was given — at index 1 — was silently
                    # discarded on the second pass. Rebuild the head PAIR by
                    # identity instead, exactly mirroring the first-pass head
                    # construction above: the summary itself is excluded (when
                    # neither a system nor an original-user message survived,
                    # ``compacted[0]`` IS the summary and splicing it alongside
                    # ``summary_msg`` would duplicate it), and a degenerate
                    # input where the two are the same object contributes one
                    # entry, not two.
                    head: list[dict] = []
                    for candidate in (system_msg, original_user):
                        if candidate is None or candidate is summary_msg:
                            continue
                        if any(kept is candidate for kept in head):
                            continue
                        head.append(candidate)
                    compacted = head + [summary_msg] + compacted[start:]
        return compacted
