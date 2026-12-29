"""Finds the function that draws a tool's result, a part of the state or an approval."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, TypeVar

from ag_ui_kit.client.items import ApprovalItem, Item, ToolItem
from ag_ui_kit.models import CustomWidget

FunctionT = TypeVar("FunctionT", bound=Callable[..., Any])


class ComponentRegistry:
    """The functions that draw the items of a chat, by tool, state path or activity type.

    As the `cards` of a chat, each function returns a `Card`, or None to show nothing. As the
    `components` of one channel, each function draws with the toolkit of that channel instead.
    `widget` adds a function for a widget of your own there.

    Example:
        ```python
        cards = ComponentRegistry()

        @cards.tool("list_orders")
        def orders(result):
            return Card(widgets=[Table.from_records(result)])
        ```
    """

    def __init__(self) -> None:
        """Start without functions."""
        self._functions: dict[tuple[str, str], Callable[..., Any]] = {}

    def tool(self, name: str) -> Callable[[FunctionT], FunctionT]:
        """Register a function for the result of a tool.

        Args:
            name: Name of the tool.

        Returns:
            A decorator for a function of the result, or of the result and the arguments.
        """
        return self._register("tool", name)

    def state(self, path: str = "") -> Callable[[FunctionT], FunctionT]:
        """Register a function for a part of the shared state.

        Args:
            path: JSON pointer to the part, such as `/orders`. Empty is the whole state.

        Returns:
            A decorator for a function of the value at the path.

        Raises:
            ValueError: The path is not empty and does not start with a slash.
        """
        if path and not path.startswith("/"):
            raise ValueError(
                f"the state path {path!r} must start with a slash: /{path}"
            )
        return self._register("state", path)

    def activity(self, activity_type: str) -> Callable[[FunctionT], FunctionT]:
        """Register a function for a type of activity.

        Args:
            activity_type: The type the agent sends, such as `web_search`.

        Returns:
            A decorator for a function of the activity's content.
        """
        return self._register("activity", activity_type)

    def approval(self, tool: str) -> Callable[[FunctionT], FunctionT]:
        """Register a function for the approval of a tool call.

        Args:
            tool: Name of the tool that needs the approval.

        Returns:
            A decorator for a function of the arguments of the call. The buttons to approve
            and to deny are added below what it draws.
        """
        return self._register("approval", tool)

    def widget(self, widget: type[CustomWidget]) -> Callable[[FunctionT], FunctionT]:
        """Register a function that draws a widget of your own, for one channel.

        Args:
            widget: The class of the widget.

        Returns:
            A decorator for a function of the widget. On the web it draws NiceGUI
            elements at the current place, and in the terminal it returns a Textual
            widget.

        Raises:
            TypeError: The class is not a `CustomWidget`.
        """
        if not issubclass(widget, CustomWidget):
            raise TypeError(f"{widget.__name__} is not a subclass of CustomWidget")
        return self._register("widget", str(widget.model_fields["type"].default))

    def find(self, kind: str, name: str) -> Callable[..., Any] | None:
        """Return the function for an item.

        Args:
            kind: The `kind` of the item, or `widget`.
            name: The `name` of the item, or the type of the widget.

        Returns:
            The function, or None when none is registered.
        """
        return self._functions.get((kind, name))

    def names(self, kind: str) -> list[str]:
        """List what is registered for one kind of item.

        Args:
            kind: The `kind` of the items, such as `state`.

        Returns:
            The names, in the order they were registered.
        """
        return [name for registered, name in self._functions if registered == kind]

    def draw(self, item: Item) -> Any:
        """Call the function for an item with the item's data.

        Args:
            item: The item. A tool call is drawn only once it has a result.

        Returns:
            What the function returns, or None without a function or a result.
        """
        function = self.find(item.kind, item.name)
        if function is None:
            return None
        if isinstance(item, ToolItem):
            if item.status != "done":
                return None
            if _takes_two(function):
                return function(item.data, item.arguments)
        if isinstance(item, ApprovalItem):
            return function(item.arguments)
        return function(item.data)

    def _register(self, kind: str, name: str) -> Callable[[FunctionT], FunctionT]:
        """Return the decorator that stores a function."""

        def decorate(function: FunctionT) -> FunctionT:
            if (kind, name) in self._functions:
                raise ValueError(
                    f"two functions are registered for the {kind} {name!r}"
                )
            self._functions[kind, name] = function
            return function

        return decorate


def _takes_two(function: Callable[..., Any]) -> bool:
    """Return whether the second parameter of a function takes the arguments of a call.

    One with a default is an option of the function, unless it is named `arguments`.
    """
    positional = []
    for parameter in inspect.signature(function).parameters.values():
        if parameter.kind is parameter.VAR_POSITIONAL:
            return True
        if parameter.kind in (
            parameter.POSITIONAL_ONLY,
            parameter.POSITIONAL_OR_KEYWORD,
        ):
            positional.append(parameter)
    if len(positional) < 2:
        return False
    second = positional[1]
    return second.default is second.empty or second.name == "arguments"
