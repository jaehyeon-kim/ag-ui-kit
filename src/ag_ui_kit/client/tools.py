"""Front-end tools: functions of the interface that the agent may call."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, overload

from ag_ui.core import Tool
from pydantic import TypeAdapter, validate_call

from ag_ui_kit.client.json_text import is_too_deep, load_json

_ANY: TypeAdapter[Any] = TypeAdapter(Any)


class FrontendTool:
    """A Python function the agent calls and the interface runs.

    Create it with the decorator `frontend_tool`. It can still be called as the function.
    """

    def __init__(
        self,
        function: Callable[..., Any],
        *,
        name: str | None = None,
        description: str | None = None,
        approval: bool = False,
    ) -> None:
        """Read the name, the description and the parameters from a function.

        Args:
            function: The function, with a type hint for each parameter. It may be async.
            name: Name the agent sees. Without it, the function's own name.
            description: What the tool does. Without it, the function's docstring.
            approval: Whether the user has to approve each call.
        """
        self.name = name or getattr(function, "__name__", "tool")
        self.description = description or inspect.getdoc(function) or ""
        self.approval = approval
        self.parameters: dict[str, Any] = _schema_of(function)
        self._function = function
        self._validated = validate_call(function)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Call the function itself."""
        return self._function(*args, **kwargs)

    def definition(self) -> Tool:
        """Return the tool as the agent receives it.

        Returns:
            The name, the description and the JSON Schema of the parameters.
        """
        return Tool(
            name=self.name, description=self.description, parameters=self.parameters
        )

    async def run(self, arguments: dict[str, Any]) -> Any:
        """Run the function with the arguments of a tool call.

        Args:
            arguments: The arguments the agent sent.

        Returns:
            What the function returns.

        Raises:
            ValidationError: An argument is missing or has a wrong type.
        """
        result = self._validated(**arguments)
        return await result if inspect.isawaitable(result) else result


@overload
def frontend_tool(
    function: Callable[..., Any],
    /,
    *,
    name: str | None = None,
    description: str | None = None,
    approval: bool = False,
) -> FrontendTool: ...


@overload
def frontend_tool(
    *, name: str | None = None, description: str | None = None, approval: bool = False
) -> Callable[[Callable[..., Any]], FrontendTool]: ...


def frontend_tool(
    function: Callable[..., Any] | None = None,
    /,
    *,
    name: str | None = None,
    description: str | None = None,
    approval: bool = False,
) -> FrontendTool | Callable[[Callable[..., Any]], FrontendTool]:
    """Make a function a tool that the agent calls and the interface runs.

    Example:
        ```python
        @frontend_tool(approval=True)
        def save_note(text: str) -> str:
            "Save a note on the user's computer."
            Path("note.txt").write_text(text)
            return "saved"
        ```

    Args:
        function: The function, when the decorator is used without brackets.
        name: Name the agent sees. Without it, the function's own name.
        description: What the tool does. Without it, the function's docstring.
        approval: Whether the user has to approve each call.

    Returns:
        The tool, to list in the `tools` of a chat.
    """

    def decorate(inner: Callable[..., Any]) -> FrontendTool:
        return FrontendTool(
            inner, name=name, description=description, approval=approval
        )

    return decorate if function is None else decorate(function)


def _schema_of(function: Any) -> dict[str, Any]:
    """Return the JSON Schema of a function's parameters."""
    return TypeAdapter(function).json_schema()


def parse_arguments(text: str) -> dict[str, Any]:
    """Read the arguments of a tool call.

    Args:
        text: The arguments as the agent streamed them.

    Returns:
        The arguments, empty for an empty text.

    Raises:
        ValueError: The text is not a JSON object, or is nested too deep.
    """
    if is_too_deep(text):
        raise ValueError("the arguments are nested too deep")
    arguments = load_json(text) if text.strip() else {}
    if not isinstance(arguments, dict):
        raise ValueError(f"the arguments are not a JSON object: {text[:80]}")  # noqa: TRY004
    return arguments


def as_text(value: Any) -> str:
    """Write a value as the text of a tool's result.

    Args:
        value: Text, or a value that Pydantic can write as JSON.

    Returns:
        The text itself, or the value as JSON.
    """
    return value if isinstance(value, str) else _ANY.dump_json(value).decode()


def parse_result(content: Any) -> tuple[Any, str]:
    """Read the result of a tool.

    Args:
        content: The text or the list of parts the agent sent.

    Returns:
        The value, parsed when the text is JSON that is not nested too deep, and the text.
    """
    if not isinstance(content, str):
        content = "\n".join(part.text for part in content if part.type == "text")
    if is_too_deep(content):
        return content, content
    try:
        return load_json(content), content
    except ValueError:
        return content, content
