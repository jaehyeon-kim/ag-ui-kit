"""Reads that a tool of the agent failed, from the marks that agents put on its result.

A failure is never read from the text of a result, because a text such as "Error: none found"
can be a good answer. The marks are:

- `error` on `TOOL_CALL_RESULT`, which the draft of AG-UI 1.1 describes.
- `error` on a tool message in `MESSAGES_SNAPSHOT`, which AG-UI 1.0 has.
- The outcome that Pydantic AI sends behind a result, in `REASONING_ENCRYPTED_VALUE`.
- The event `mcp_tool_execution_failed` that CrewAI sends behind the result of an MCP tool.
"""

from __future__ import annotations

from ag_ui.core import (
    BaseEvent,
    CustomEvent,
    ReasoningEncryptedValueEvent,
    ToolCallResultEvent,
    ToolMessage,
)

from ag_ui_kit.client.json_text import is_too_deep, load_json
from ag_ui_kit.client.run_state import RunState

_CREWAI_FAILED = "mcp_tool_execution_failed"
# What Pydantic AI counts as an error, in its `ERROR_OUTCOMES`
_PYDANTIC_AI_FAILED = ("failed", "retried")


class MarkReader:
    """Finds the marks that an agent sends in an event of their own, behind a result."""

    def __init__(self) -> None:
        """Start before the first event."""
        self._last: BaseEvent | None = None

    def read(self, event: BaseEvent, run: RunState) -> ToolMessage | None:
        """Take the next event of a run.

        Args:
            event: The event.
            run: The conversation, with the event in it.

        Returns:
            The result of the call that the event marks as failed, or None.
        """
        last, self._last = self._last, event
        if isinstance(event, ReasoningEncryptedValueEvent):
            if event.subtype == "message" and _is_failed(event.encrypted_value):
                message = run.find(event.entity_id)
                return message if isinstance(message, ToolMessage) else None
        elif (
            isinstance(event, CustomEvent)
            and event.name == _CREWAI_FAILED
            and isinstance(event.value, dict)
            # The event names no call, so only the result right before it can be the one
            and isinstance(last, ToolCallResultEvent)
        ):
            call = run.find_call(last.tool_call_id)
            if call is None or call.function.name != event.value.get("tool_name"):
                return None
            message = run.find(last.message_id)
            return message if isinstance(message, ToolMessage) else None
        return None


def reason_of(error: str, text: str) -> str:
    """Return what to tell the user about a failed call.

    Args:
        error: The error of the result.
        text: The text of the result.

    Returns:
        The error, or the text of the result when the error only says that there is one.
        LangGraph sends the word "error".
    """
    return text if error.strip().lower() in ("", "error") and text else error


def _is_failed(value: str) -> bool:
    """Tell whether an encrypted value is the outcome of a call that Pydantic AI failed."""
    if is_too_deep(value):
        return False
    try:
        content = load_json(value)
    except ValueError:
        return False
    own = content.get("pydantic_ai") if isinstance(content, dict) else None
    return isinstance(own, dict) and own.get("outcome") in _PYDANTIC_AI_FAILED
