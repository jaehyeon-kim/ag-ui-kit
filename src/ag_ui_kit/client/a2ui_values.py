"""Works out the values of an A2UI interface: paths into its data, and the known functions.

An agent sends names of functions and never code. Each function here is written in Python, and
the work that one drawing may cost has a limit.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from itertools import pairwise
from typing import Any, NoReturn

from ag_ui_kit.client.patterns import PatternError, Steps, matches
from ag_ui_kit.config import (
    MAX_EXPRESSION_DEPTH,
    MAX_SURFACE_DEPTH,
    MAX_SURFACE_WORK,
)

Path = tuple[str, ...]
"""The steps into the data of an interface, from its root."""

OwnFunctions = Callable[[str, dict[str, Any], Any], Any]
"""Runs a function that A2UI does not have, by its name, its arguments and its catalog."""

_EMAIL = re.compile(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+")
_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_DATE_PART = re.compile(r"'([^']*)'|([A-Za-z])\2*")
_CURRENCIES = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "INR": "₹", "KRW": "₩"}
_WORD = re.compile(r"[^\s(){},'\"$]+")
_NUMBER = re.compile(r"-?\d{1,30}(\.\d{1,30})?")


class InterfaceError(ValueError):
    """An interface of an agent breaks a limit or a rule, so that it is not drawn."""


class UnknownFunctionError(ValueError):
    """An interface names a function that is not known here."""


@dataclass(frozen=True)
class Scope:
    """Where a component stands: at the root, or in one entry of a list."""

    path: Path = ()
    index: int | None = None


class Work:
    """Counts what one drawing has cost."""

    def __init__(self) -> None:
        """Start at zero."""
        self._left = MAX_SURFACE_WORK
        self.steps = Steps()

    def count(self, size: int) -> None:
        """Count some characters.

        Args:
            size: How many.

        Raises:
            InterfaceError: The drawing has passed its limit.
        """
        self._left -= size + 1
        if self._left < 0:
            raise InterfaceError("the values of the interface are too large")


def path_of(text: str, scope: Scope) -> Path:
    """Read a JSON pointer of an interface.

    Args:
        text: The pointer. Without a slash at its start, it goes on from the scope.
        scope: Where the component stands.

    Returns:
        The steps from the root.

    Raises:
        InterfaceError: The path has too many steps.
    """
    if text.count("/") > MAX_SURFACE_DEPTH:
        raise InterfaceError("a path of the interface is too long")
    steps = tuple(
        step.replace("~1", "/").replace("~0", "~")
        for step in text.split("/")
        if step and step != "."
    )
    return steps if text.startswith("/") else scope.path + steps


def read(data: Any, path: Path) -> Any:
    """Return the value at a path, None when there is none.

    Args:
        data: The data of an interface.
        path: The steps into it.

    Returns:
        The value.
    """
    for step in path:
        if isinstance(data, dict):
            data = data.get(step)
        elif isinstance(data, list) and _is_place(step) and int(step) < len(data):
            data = data[int(step)]
        else:
            return None
    return data


def write(data: Any, path: Path, value: Any) -> Any:
    """Put a value into the data of an interface.

    Args:
        data: The data, which is changed in place.
        path: The steps to the place. Missing objects and lists are made.
        value: The value, or None to take the entry away.

    Returns:
        The data, another object when the path is the root.
    """
    if not path:
        return {} if value is None else value
    if not isinstance(data, dict | list):
        data = {}
    inner: Any = data
    for step, following in pairwise(path):
        found = read(inner, (step,))
        if not isinstance(found, dict | list):
            if value is None:
                return data
            found = [] if following == "0" else {}
            _put(inner, step, found)
        inner = found
    _put(inner, path[-1], value)
    return data


def _put(inner: Any, step: str, value: Any) -> None:
    """Set or remove one entry. A place far behind the end of a list is left out."""
    if isinstance(inner, dict):
        if value is None:
            inner.pop(step, None)
        else:
            inner[step] = value
    elif _is_place(step):
        place = int(step)
        if place < len(inner):
            inner[place] = value
        elif place == len(inner) and value is not None:
            inner.append(value)


def _is_place(step: str) -> bool:
    return step.isascii() and step.isdigit() and len(step) < 10


def as_words(value: Any) -> str:
    """Write a value as A2UI shows it: nothing for a missing one, and JSON for an object.

    Args:
        value: The value.

    Returns:
        The text.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return json.dumps(value, ensure_ascii=False)


def is_true(value: Any) -> bool:
    """Read a value as true or false, by the table of the A2UI specification.

    Args:
        value: The value, or the result of a check.

    Returns:
        The truth value.
    """
    if isinstance(value, dict):
        return value.get("valid") is True
    if isinstance(value, str):
        return value.lower() == "true"
    return isinstance(value, bool | int | float) and bool(value)


class Values:
    """Works out the values of one interface for one drawing."""

    def __init__(
        self, data: Any, *, is_v1: bool, work: Work, own: OwnFunctions | None = None
    ) -> None:
        """Take the data of the interface.

        Args:
            data: The data.
            is_v1: Whether the agent writes A2UI 1.0, where `path` alone is no binding.
            work: Counts what the drawing costs.
            own: Runs the functions of the application and of the agent.
        """
        self._own = own
        self._data = data
        self._is_v1 = is_v1
        self._work = work

    def get(self, path: Path) -> Any:
        """Return the value at a path.

        Args:
            path: The steps from the root.

        Returns:
            The value, None when there is none.
        """
        self._work.count(len(path))
        return read(self._data, path)

    def binding(self, value: Any, scope: Scope) -> Path | None:
        """Return the path that a value is bound to.

        Args:
            value: A property of a component.
            scope: Where the component stands.

        Returns:
            The path, or None for any other value.
        """
        if not isinstance(value, dict):
            return None
        text = value.get("@path")
        if text is None and not self._is_v1 and set(value) == {"path"}:
            text = value["path"]
        return path_of(text, scope) if isinstance(text, str) else None

    def value(self, value: Any, scope: Scope, depth: int = 0) -> Any:
        """Work out a property of a component.

        Args:
            value: What the agent wrote: a value, a path or the call of a function.
            scope: Where the component stands.
            depth: How many functions stand around it.

        Returns:
            The value.

        Raises:
            InterfaceError: It is nested too deep, or costs too much.
            UnknownFunctionError: It names a function that is not known.
            PatternError: A pattern cannot be checked.
        """
        self._work.count(len(value) if isinstance(value, str | list | dict) else 1)
        if not isinstance(value, dict | list):
            return value
        if depth > MAX_EXPRESSION_DEPTH:
            raise InterfaceError("a value of the interface is nested too deep")
        if isinstance(value, list):
            return [self.value(entry, scope, depth + 1) for entry in value]
        path = self.binding(value, scope)
        if path is not None:
            return self.get(path)
        name = value.get("@call")
        if name is None and not self._is_v1:
            name = value.get("call")
        if isinstance(name, str):
            arguments = value.get("args")
            if not isinstance(arguments, dict):
                arguments = {}
            return self._call(
                name,
                {k: self.value(v, scope, depth + 1) for k, v in arguments.items()},
                scope,
                depth,
                value.get("catalogId"),
            )
        return {
            key[1:] if key.startswith("@@") else key: self.value(v, scope, depth + 1)
            for key, v in value.items()
        }

    def text(self, value: Any, scope: Scope) -> str:
        """Work out a property that is shown as text.

        Args:
            value: What the agent wrote.
            scope: Where the component stands.

        Returns:
            The text, empty when its function is not known.
        """
        try:
            text = as_words(self.value(value, scope))
        except (UnknownFunctionError, PatternError):
            return ""
        self._work.count(len(text))
        return text

    def _call(
        self,
        name: str,
        arguments: dict[str, Any],
        scope: Scope,
        depth: int,
        catalog: Any,
    ) -> Any:
        """Run one of the known functions."""
        if name == "@index":
            offset = arguments.get("offset")
            first = int(offset) if offset is not None and _is_number(offset) else 0
            return None if scope.index is None else scope.index + first
        if name == "formatString":
            template = as_words(arguments.get("value"))
            return _Template(self, template, scope, depth, catalog).fill(self._work)
        if name == "regex":
            pattern, text = as_words(arguments.get("pattern")), arguments.get("value")
            return matches(pattern, as_words(text), self._work.steps)
        function = _FUNCTIONS.get(name)
        if function is None:
            if self._own is not None and not name.startswith("@"):
                return self._own(name, arguments, catalog)
            raise UnknownFunctionError(f"the function {name[:80]} is not known")
        return function(arguments)

    def call(
        self,
        name: str,
        arguments: dict[str, Any],
        scope: Scope,
        depth: int,
        catalog: Any,
    ) -> Any:
        """Run a function that a text names.

        Args:
            name: The function.
            arguments: Its arguments, worked out already.
            scope: Where the component stands.
            depth: How many functions stand around it.
            catalog: The catalog that the text belongs to.

        Returns:
            What the function returns.
        """
        self._work.count(1)
        return self._call(name, arguments, scope, depth + 1, catalog)


class _Template:
    """Fills the `${...}` in a text of `formatString`."""

    def __init__(
        self, values: Values, text: str, scope: Scope, depth: int, catalog: Any
    ) -> None:
        self._catalog = catalog
        self._values = values
        self._text = text
        self._scope = scope
        self._depth = depth
        self._place = 0

    def fill(self, work: Work) -> str:
        """Return the text with its values. One that is written wrong stays as it is."""
        parts: list[str] = []
        done = 0
        while (start := self._text.find("${", done)) >= 0:
            if start > done and self._text[start - 1] == "\\":
                parts += [self._text[done : start - 1], "${"]
                done = start + 2
                continue
            parts.append(self._text[done:start])
            self._place = start + 2
            try:
                value = self._expression(self._depth)
                self._expect("}")
            except _WrittenWrongError:
                # The rest is shown as the agent wrote it
                done = start
                break
            part = as_words(value)
            work.count(len(part))
            parts.append(part)
            done = self._place
        parts.append(self._text[done:])
        return "".join(parts)

    def _expression(self, depth: int) -> Any:
        """Read a path, a value or a call."""
        if depth > MAX_EXPRESSION_DEPTH:
            raise InterfaceError("a text of the interface is nested too deep")
        self._skip()
        if self._text.startswith("${", self._place):
            self._place += 2
            value = self._expression(depth + 1)
            self._expect("}")
            return value
        sign = self._text[self._place : self._place + 1]
        if sign in ("'", '"') and sign:
            return self._quoted(sign)
        found = _WORD.match(self._text, self._place)
        if found is None:
            raise _WrittenWrongError
        word = found.group()
        self._place = found.end()
        if self._text.startswith("(", self._place):
            self._place += 1
            arguments = self._arguments(depth)
            return self._values.call(word, arguments, self._scope, depth, self._catalog)
        if word in ("true", "false", "null"):
            return {"true": True, "false": False, "null": None}[word]
        if _NUMBER.fullmatch(word):
            return float(word) if "." in word else int(word)
        return self._values.get(path_of(word, self._scope))

    def _arguments(self, depth: int) -> dict[str, Any]:
        """Read the named arguments of a call up to its bracket."""
        arguments: dict[str, Any] = {}
        self._skip()
        while not self._text.startswith(")", self._place):
            found = re.compile(r"\s*(\w{1,40})\s*:").match(self._text, self._place)
            if found is None or len(arguments) > MAX_EXPRESSION_DEPTH:
                raise _WrittenWrongError
            self._place = found.end()
            arguments[found.group(1)] = self._expression(depth + 1)
            self._skip()
            if self._text.startswith(",", self._place):
                self._place += 1
            elif not self._text.startswith(")", self._place):
                raise _WrittenWrongError
        self._place += 1
        return arguments

    def _quoted(self, quote: str) -> str:
        """Read a text in quotes."""
        signs: list[str] = []
        place = self._place + 1
        while place < len(self._text):
            sign = self._text[place]
            if sign == quote:
                self._place = place + 1
                return "".join(signs)
            if sign == "\\":
                place += 1
                sign = self._text[place : place + 1]
            signs.append(sign)
            place += 1
        raise _WrittenWrongError

    def _skip(self) -> None:
        while self._text[self._place : self._place + 1].isspace():
            self._place += 1

    def _expect(self, sign: str) -> None:
        self._skip()
        if not self._text.startswith(sign, self._place):
            raise _WrittenWrongError
        self._place += 1


class _WrittenWrongError(ValueError):
    """A `${...}` that cannot be read."""


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and abs(value) < 1e30
    )


def as_number(value: Any) -> float | int | None:
    """Read a number, also from the text of a field.

    Args:
        value: The value.

    Returns:
        The number, or None.
    """
    if isinstance(value, str) and _NUMBER.fullmatch(value.strip()):
        text = value.strip()
        return float(text) if "." in text else int(text)
    return value if _is_number(value) else None


def _required(arguments: dict[str, Any]) -> bool:
    value = arguments.get("value")
    return value is not None and value not in ("", [], {}) and value is not False


def _length(arguments: dict[str, Any]) -> bool:
    value = arguments.get("value")
    size = len(value) if isinstance(value, list) else len(as_words(value))
    return _is_between(size, arguments)


def _numeric(arguments: dict[str, Any]) -> bool:
    number = as_number(arguments.get("value"))
    return number is not None and _is_between(number, arguments)


def _is_between(number: float, arguments: dict[str, Any]) -> bool:
    least, most = as_number(arguments.get("min")), as_number(arguments.get("max"))
    return (least is None or number >= least) and (most is None or number <= most)


def _email(arguments: dict[str, Any]) -> bool:
    value = as_words(arguments.get("value"))
    return len(value) <= 254 and _EMAIL.fullmatch(value) is not None


def _format_number(arguments: dict[str, Any]) -> str:
    number = as_number(arguments.get("value"))
    if number is None:
        return as_words(arguments.get("value"))
    decimals = as_number(arguments.get("decimals"))
    comma = "" if arguments.get("grouping") is False else ","
    if decimals is None:
        text = f"{number:{comma}.3f}".rstrip("0").rstrip(".")
        return text if isinstance(number, float) else f"{number:{comma}d}"
    return f"{number:{comma}.{min(max(int(decimals), 0), 20)}f}"


def _format_currency(arguments: dict[str, Any]) -> str:
    code = as_words(arguments.get("currency"))[:3].upper()
    if as_number(arguments.get("value")) is None:
        return as_words(arguments.get("value"))
    places = 0 if code in ("JPY", "KRW") else 2
    if arguments.get("decimals") is None:
        arguments = {**arguments, "decimals": places}
    text = _format_number(arguments)
    sign = "-" if text.startswith("-") else ""
    symbol = _CURRENCIES.get(code, f"{code} " if code else "")
    return f"{sign}{symbol}{text.removeprefix('-')}"


def _format_date(arguments: dict[str, Any]) -> str:
    text = as_words(arguments.get("value"))
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return text
    hour = moment.hour % 12 or 12
    month, day = _MONTHS[moment.month - 1], _DAYS[moment.weekday()]
    parts = {
        "yy": f"{moment.year % 100:02}",
        "yyyy": f"{moment.year:04}",
        "y": str(moment.year),
        "M": str(moment.month),
        "MM": f"{moment.month:02}",
        "MMM": month[:3],
        "MMMM": month,
        "d": str(moment.day),
        "dd": f"{moment.day:02}",
        "E": day[:3],
        "EE": day[:3],
        "EEE": day[:3],
        "EEEE": day,
        "h": str(hour),
        "hh": f"{hour:02}",
        "H": str(moment.hour),
        "HH": f"{moment.hour:02}",
        "m": str(moment.minute),
        "mm": f"{moment.minute:02}",
        "s": str(moment.second),
        "ss": f"{moment.second:02}",
        "a": "AM" if moment.hour < 12 else "PM",
    }

    def fill(found: re.Match[str]) -> str:
        if found.group(1) is not None:
            return found.group(1) or "'"
        return parts.get(found.group(), found.group())

    return _DATE_PART.sub(fill, as_words(arguments.get("format"))[:200])


def _pluralize(arguments: dict[str, Any]) -> Any:
    number = as_number(arguments.get("value"))
    exact = {0: "zero", 1: "one", 2: "two"}.get(int(number or 0))
    if number is not None and exact and number == int(number) and exact in arguments:
        return arguments[exact]
    return arguments.get("other")


def _all_of(arguments: dict[str, Any]) -> bool:
    values = arguments.get("values")
    return isinstance(values, list) and all(is_true(value) for value in values)


def _any_of(arguments: dict[str, Any]) -> bool:
    values = arguments.get("values")
    return isinstance(values, list) and any(is_true(value) for value in values)


def _refuse_url(_: dict[str, Any]) -> NoReturn:
    raise UnknownFunctionError("openUrl works on a button alone")


def is_built_in(name: str) -> bool:
    """Tell whether A2UI has a function of this name itself.

    Args:
        name: The name.

    Returns:
        True for one that no application can have.
    """
    return name in _FUNCTIONS or name in ("formatString", "regex")


_FUNCTIONS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "required": _required,
    "length": _length,
    "numeric": _numeric,
    "email": _email,
    "formatNumber": _format_number,
    "formatCurrency": _format_currency,
    "formatDate": _format_date,
    "pluralize": _pluralize,
    "and": _all_of,
    "or": _any_of,
    "not": lambda arguments: not is_true(arguments.get("value")),
    "openUrl": _refuse_url,
}
