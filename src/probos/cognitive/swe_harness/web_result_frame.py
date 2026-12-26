"""BF-1136 (#2274): which tool results the agentic loop frames as untrusted text."""

from __future__ import annotations

from probos.cognitive.swe_harness.tool_call import ToolCallResult, ToolUseBlock, result_delivery
from probos.execution.workspace_results import WorkspaceResultRef
from probos.tools.untrusted_text import FRAMED_TOOL_IDS, PARTIAL_TEXT_EXCEPTION, frame_untrusted_text


class WebResultFrames:
    """One run's framing. It remembers where a large web result was stored (AD-1240).

    The model reads a stored result back through ``read_file``, so the piece it gets is web text under another tool's
    name. The memory ends with the run.
    """

    def __init__(self) -> None:
        self._stored: dict[str, str] = {}

    def frame(self, use: ToolUseBlock, result: ToolCallResult, content: str) -> str:
        """``content``, the bounded text the model is about to be shown, framed when it came from the web.

        An error is the ship's own text (a refusal, an approval to ask for), so it stays as it is.
        """
        source = self._source(use.tool_call.name, result)
        if not source or not content:
            return content
        return frame_untrusted_text(content, source, exception=PARTIAL_TEXT_EXCEPTION)

    def _source(self, tool_id: object, result: ToolCallResult) -> str:
        """The web tool that ``result``'s text came from, or ``""``."""
        if not isinstance(tool_id, str):  # BF-965: a provider's name is unchecked JSON; a list or a dict has no hash.
            return ""
        delivery = result_delivery(result)
        if delivery is not None:
            reference = delivery.reference
            if not isinstance(reference, WorkspaceResultRef):
                return ""
            if delivery.status == "recovered":
                return self._stored.get(reference.path, "")
            if tool_id in FRAMED_TOOL_IDS and not result.is_error:
                self._stored[reference.path] = tool_id
            return ""
        return tool_id if tool_id in FRAMED_TOOL_IDS and not result.is_error else ""
