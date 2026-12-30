"""Python functions behind a card: a value, a check and a button of an agent can call them.

An agent sends the name of a function and its arguments, and never code. What it sends is
checked against the type hints before the function runs.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from types import NoneType, UnionType
from typing import (
    Any,
    Literal,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
    overload,
)

from pydantic import BaseModel, TypeAdapter, ValidationError, validate_call
from pydantic_core import PydanticKnownError

Caller = Literal["card", "agent", "both"]
"""Who may call a function: the card that the agent drew, the agent itself, or both."""

_ANY: TypeAdapter[Any] = TypeAdapter(Any)
_CALLERS: dict[Caller, str] = {
    "card": "rendererOnly",
    "agent": "agentOnly",
    "both": "rendererOrAgent",
}
"""The names that A2UI gives them."""


class ArgumentsError(ValueError):
    """The arguments of a call do not fit the function."""


class AsyncResultError(TypeError):
    """A function returned something to await where nothing can wait for it."""


class CatalogFunction:
    """A Python function that an agent names in a card.

    Create it with the decorator `catalog_function`, and list it in the `functions` of a
    `Catalog`. It can still be called as the function.
    """

    def __init__(
        self,
        function: Callable[..., Any],
        *,
        name: str | None = None,
        description: str | None = None,
        called_by: Caller = "card",
        needs_click: bool = False,
    ) -> None:
        """Read the name, the description and the parameters from a function.

        Args:
            function: The function, with a type hint for each parameter.
            name: Name the agent sees. Without it, the function's own name.
            description: What it does. Without it, the function's docstring.
            called_by: Who may call it: `card`, `agent` or `both`.
            needs_click: Whether it runs only when the user presses a button.

        Raises:
            ValueError: The name is no identifier, `called_by` is unknown, or an agent
                could call a function that needs a click.
        """
        self.name = name or getattr(function, "__name__", "function")
        if not self.name.isidentifier():
            raise ValueError(f"{self.name!r} is no name of a function. Give `name`")
        if called_by not in _CALLERS:
            raise ValueError(f"called_by is {called_by!r}. Use card, agent or both")
        if needs_click and called_by != "card":
            raise ValueError(
                f"{self.name} needs a click, and an agent has none. Leave out `called_by`"
            )
        self.description = description or inspect.getdoc(function) or ""
        self.called_by = called_by
        self.needs_click = needs_click
        self.is_async = inspect.iscoroutinefunction(function)
        """Whether only a button and the agent can call it. The value of a card cannot wait."""
        adapter: TypeAdapter[Any] = TypeAdapter(cast(Any, function))
        self.parameters = adapter.json_schema()
        self._names = _names_in(self.parameters)
        self.returns = _type_of_result(function)
        """The type of the result, as A2UI names it."""
        self._function = function

        @functools.wraps(function)
        def collect(*args: Any, **kwargs: Any) -> Any:
            return args, kwargs

        # The function itself is not called, so an error in it is not one of the arguments
        self._read = validate_call(collect)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Call the function itself."""
        return self._function(*args, **kwargs)

    def run(self, arguments: dict[str, Any]) -> Any:
        """Run the function with the arguments of an agent.

        Args:
            arguments: The arguments, worked out already.

        Returns:
            What the function returns, as values of JSON. An async function returns
            something to await.

        Raises:
            ArgumentsError: An argument is missing, unknown or has a wrong type.
        """
        result = self._call(arguments)
        return _awaited(result) if inspect.isawaitable(result) else _as_json(result)

    def _run_at_once(self, arguments: dict[str, Any]) -> Any:
        """Run the function where nothing can wait for it, such as for a value of a card.

        Args:
            arguments: The arguments, worked out already.

        Returns:
            What the function returns, as values of JSON.

        Raises:
            ArgumentsError: An argument is missing, unknown or has a wrong type.
            AsyncResultError: The function returned something to await.
        """
        result = self._call(arguments)
        if inspect.isawaitable(result):
            if inspect.iscoroutine(result):
                result.close()
            raise AsyncResultError(self.name)
        return _as_json(result)

    def _call(self, arguments: dict[str, Any]) -> Any:
        try:
            args, kwargs = self._read(**arguments)
        except (ValidationError, TypeError) as error:
            raise ArgumentsError(_in_words(self.name, error, self._names)) from error
        return self._function(*args, **kwargs)

    def as_json(self, properties: dict[str, Any]) -> dict[str, Any]:
        """Write the function in the format of a catalog of A2UI 1.0.

        Args:
            properties: The schemas of its parameters, as the catalog writes them.

        Returns:
            The schema of a call of it.
        """
        written: dict[str, Any] = {
            "type": "object",
            "description": self.description,
            "returnType": self.returns,
            "allowedCallers": _CALLERS[self.called_by],
        }
        if self.needs_click:
            written["requiresUserActivation"] = True
        return written | {
            "properties": {
                "@call": {"const": self.name},
                "args": {
                    "type": "object",
                    "properties": properties,
                    "required": self.parameters.get("required", []),
                    "additionalProperties": False,
                },
            },
            "required": ["@call", "args"],
        }


@overload
def catalog_function(
    function: Callable[..., Any],
    /,
    *,
    name: str | None = None,
    description: str | None = None,
    called_by: Caller = "card",
    needs_click: bool = False,
) -> CatalogFunction: ...


@overload
def catalog_function(
    *,
    name: str | None = None,
    description: str | None = None,
    called_by: Caller = "card",
    needs_click: bool = False,
) -> Callable[[Callable[..., Any]], CatalogFunction]: ...


def catalog_function(
    function: Callable[..., Any] | None = None,
    /,
    *,
    name: str | None = None,
    description: str | None = None,
    called_by: Caller = "card",
    needs_click: bool = False,
) -> CatalogFunction | Callable[[Callable[..., Any]], CatalogFunction]:
    """Make a function one that a card of the agent can call.

    A value shows what it returns. A check passes when it returns True, or
    `{"valid": False, "message": "..."}` says why not. A button runs it, and a text that it
    returns stands below the button.

    Example:
        ```python
        @catalog_function(needs_click=True)
        def reorder(sku: str, count: int = 1) -> str:
            "Order more of an article."
            return f"Ordered {count} of {sku}"

        catalog = Catalog(functions=[reorder], id="https://example.com/shop/v1")
        ```

    Args:
        function: The function, when the decorator is used without brackets.
        name: Name the agent sees. Without it, the function's own name.
        description: What it does. Without it, the function's docstring.
        called_by: Who may call it. `card` is a card that the agent drew, `agent` the
            agent itself, which gets the result in its next run, and `both` either.
        needs_click: Whether it runs only when the user presses a button, for a function
            that changes something.

    Returns:
        The function, to list in the `functions` of a `Catalog`.
    """

    def decorate(inner: Callable[..., Any]) -> CatalogFunction:
        return CatalogFunction(
            inner,
            name=name,
            description=description,
            called_by=called_by,
            needs_click=needs_click,
        )

    return decorate if function is None else decorate(function)


async def _awaited(result: Any) -> Any:
    return _as_json(await result)


def _as_json(value: Any) -> Any:
    """Turn a result into values of JSON, so that the card and the agent get the same."""
    return _ANY.dump_python(value, mode="json")


def _names_in(schema: Any) -> set[str]:
    """List the names that the types of the application have, at any depth of a schema."""
    if isinstance(schema, list):
        return {name for part in schema for name in _names_in(part)}
    if not isinstance(schema, dict):
        return set()
    # A default value can hold these keys too, with anything in them
    parts = (schema.get("properties"), schema.get("$defs"))
    names = {name for part in parts if isinstance(part, dict) for name in part}
    return names.union(*(_names_in(part) for part in schema.values()))


def _in_words(name: str, error: Exception, known: set[str]) -> str:
    """Say what is wrong with the arguments, without the values, which may be secret.

    The key of a dictionary is a value too, so a `*` stands for each step on the way to a
    mistake that is no name in `known`.
    """
    if not isinstance(error, ValidationError):
        return f"{name}: the arguments do not fit"
    parts = []
    for mistake in error.errors(include_url=False):
        steps = mistake["loc"]
        # What an agent calls an argument, or a field that is not allowed, is a name
        named = {0, len(steps) - 1} if mistake["type"] == "extra_forbidden" else {0}
        place = ".".join(
            str(step)
            if number in named or isinstance(step, int) or step in {*known, "[key]"}
            else "*"
            for number, step in enumerate(steps)
        )
        said = _words_of(mistake["type"], mistake.get("ctx"))
        parts.append(f"{place}: {said}" if place else said)
    return f"{name}: {'; '.join(parts[:5])}"


def _words_of(kind: str, context: dict[str, Any] | None) -> str:
    """Return the words of Pydantic for a mistake.

    A check of the application can put the value into its own words, in any form, and Pydantic
    repeats a tag that it does not know, so those are left out.
    """
    if kind not in ("value_error", "assertion_error", "union_tag_invalid"):
        try:
            return PydanticKnownError(kind, context).message()  # type: ignore[arg-type]
        except (KeyError, TypeError, ValueError):
            pass
    return "the value is not valid"


def _type_of_result(function: Callable[..., Any]) -> str:
    """Name the type that a function returns, `any` for one that is not clear."""
    try:
        hint = get_type_hints(function).get("return", Any)
    except (NameError, TypeError):
        return "any"
    if get_origin(hint) in (Union, UnionType):
        return "any"
    if get_origin(hint) is Literal:
        kinds = {type(value) for value in get_args(hint)}
        hint = kinds.pop() if len(kinds) == 1 else Any
    kind = get_origin(hint) or hint
    if kind in (None, NoneType):
        return "void"
    names = {
        str: "string",
        bool: "boolean",
        int: "number",
        float: "number",
        list: "array",
        tuple: "array",
        dict: "object",
    }
    if isinstance(kind, type) and issubclass(kind, BaseModel):
        return "object"
    return names.get(kind, "any")
