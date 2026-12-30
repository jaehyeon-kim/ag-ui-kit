"""Matches a text against a pattern that an agent wrote, in a time that has a limit.

Python's own `re` can take years for a short pattern such as `(a+)+$`, and nothing can stop it.
Here each part of a pattern turns a set of positions into the set where it may end. No position
is tried twice for the same part. A part counts a step for each position that it takes and for
each that it gives, so no pattern does work that the limit does not see.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import NoReturn

from ag_ui_kit.config import MAX_PATTERN_LENGTH, MAX_PATTERN_STEPS, MAX_PATTERN_VALUE

_MAX_GROUPS = 20
"""Groups inside each other. Each one calls the parser again."""

_LINE_ENDS = "\n\r\u2028\u2029"
_SPACES = " \t\n\v\f\r\u00a0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff" + "".join(
    chr(number) for number in range(0x2000, 0x200B)
)
_CONTROLS = {"t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r", "0": "\0"}
_SYNTAX = "^$\\.*+?()[]{}|/"

_Test = Callable[[str], bool]
_Ends = Callable[[set[int]], set[int]]


class PatternError(ValueError):
    """A pattern is not in the dialect of A2UI, or it takes too many steps."""


class Steps:
    """Counts the work of one or more checks, which share a limit."""

    def __init__(self) -> None:
        """Start at zero."""
        self.taken = 0

    def count(self, steps: int = 0) -> None:
        """Count some positions, and one step for the part itself.

        Args:
            steps: How many positions.

        Raises:
            PatternError: The checks have passed their limit.
        """
        self.taken += steps + 1
        if self.taken > MAX_PATTERN_STEPS:
            raise PatternError("the pattern takes too many steps")


def matches(pattern: str, value: str, steps: Steps | None = None) -> bool:
    """Tell whether a pattern matches somewhere in a text.

    Args:
        pattern: The pattern, in the regex dialect of A2UI 1.0.
        value: The text. One that is longer than the limit does not match.
        steps: The count of the checks that share a limit. Without it, this one has its own.

    Returns:
        Whether it matches.

    Raises:
        PatternError: The pattern is too long, uses something that the dialect leaves out,
            or needs too many steps for this text.
    """
    if len(pattern) > MAX_PATTERN_LENGTH:
        raise PatternError(f"the pattern is longer than {MAX_PATTERN_LENGTH}")
    steps = steps or Steps()
    steps.count(len(pattern))
    ends = _Parser(pattern, value, steps).read()
    if len(value) > MAX_PATTERN_VALUE:
        return False
    return bool(ends(set(range(len(value) + 1))))


class _Parser:
    """Turns a pattern into functions that go through one text."""

    def __init__(self, pattern: str, value: str, steps: Steps) -> None:
        self._pattern = pattern
        self._value = value
        self._place = 0
        self._depth = 0
        self._count = steps.count
        self._looks_ahead = False

    def read(self) -> _Ends:
        """Read the whole pattern."""
        ends = self._choice()
        if self._place < len(self._pattern):
            self._refuse("a bracket has no beginning")
        return ends

    def _refuse(self, reason: str) -> NoReturn:
        raise PatternError(f"{reason}, at {self._place} of the pattern")

    def _take(self, text: str) -> bool:
        """Go past a text, if it stands here."""
        if self._pattern.startswith(text, self._place):
            self._place += len(text)
            return True
        return False

    def _next(self) -> str:
        if self._place >= len(self._pattern):
            self._refuse("the pattern ends too early")
        self._place += 1
        return self._pattern[self._place - 1]

    def _choice(self) -> _Ends:
        """Read the branches between two brackets."""
        branches = [self._sequence()]
        while self._take("|"):
            branches.append(self._sequence())
        if len(branches) == 1:
            return branches[0]

        def ends(starts: set[int]) -> set[int]:
            found: set[int] = set()
            for branch in branches:
                places = branch(starts)
                self._count(len(places))
                found |= places
            return found

        return ends

    def _sequence(self) -> _Ends:
        """Read the parts that stand one after the other."""
        parts: list[_Ends] = []
        while self._place < len(self._pattern) and self._pattern[self._place] not in (
            "|)"
        ):
            parts.append(self._repeated())

        def ends(places: set[int]) -> set[int]:
            self._count()
            for part in parts:
                if not places:
                    break
                places = part(places)
            return places

        return ends

    def _repeated(self) -> _Ends:
        """Read one part with its quantifier."""
        can_repeat = self._pattern[self._place] not in "^$"
        part = self._part()
        least, most = 1, 1
        if self._take("*"):
            least, most = 0, -1
        elif self._take("+"):
            least, most = 1, -1
        elif self._take("?"):
            least, most = 0, 1
        elif self._take("{"):
            least, most = self._bounds()
        else:
            return part
        if not can_repeat:
            self._refuse("there is nothing to repeat")
        # A lazy quantifier finds the same matches
        self._take("?")

        def ends(starts: set[int]) -> set[int]:
            places = starts
            for _ in range(least):
                places = part(places)
                self._count(len(places))
                if not places:
                    return places
            self._count(len(places))
            found, new, left = set(places), places, most - least
            while new and left:
                places = part(new)
                self._count(len(places))
                new = places - found
                found |= new
                left -= 1
            return found

        return ends

    def _bounds(self) -> tuple[int, int]:
        end = self._pattern.find("}", self._place)
        low, comma, high = self._pattern[self._place : max(end, 0)].partition(",")
        if not (low.isascii() and low.isdigit()) or (
            high and not (high.isascii() and high.isdigit())
        ):
            self._refuse("a repetition is wrong")
        self._place = end + 1
        least = int(low)
        most = int(high) if high else (-1 if comma else least)
        if 0 <= most < least:
            self._refuse("a repetition ends before it begins")
        return least, most

    def _part(self) -> _Ends:  # noqa: C901
        """Read a sign, a class, a group or a place."""
        value, size = self._value, len(self._value)
        if self._take("("):
            return self._group()
        if self._take("["):
            return self._sign(*self._class())
        if self._take("^"):
            return self._at(lambda place: place == 0)
        if self._take("$"):
            return self._at(lambda place: place == size)
        if self._take("."):
            return self._sign(lambda sign: sign not in _LINE_ENDS)
        for text, wanted in ((r"\b", True), (r"\B", False)):
            if self._take(text):

                def is_edge(place: int) -> bool:
                    before = place > 0 and _is_word(value[place - 1])
                    return before != (place < size and _is_word(value[place]))

                return self._at(lambda place, wanted=wanted: is_edge(place) == wanted)  # type: ignore[misc]
        sign = self._next()
        if sign == "\\":
            return self._sign(self._escape())
        if sign in "*+?{}]":
            self._refuse(f"{sign} stands alone")
        return self._sign(lambda other: other == sign)

    def _at(self, test: Callable[[int], bool]) -> _Ends:
        """Return the function for a part that is a place, and takes no sign."""

        def ends(starts: set[int]) -> set[int]:
            self._count(len(starts))
            return {place for place in starts if test(place)}

        return ends

    def _sign(self, test: _Test, entries: int = 1) -> _Ends:
        """Return the function for a part that takes one sign, after some tests of it."""
        value, size = self._value, len(self._value)

        def ends(starts: set[int]) -> set[int]:
            self._count(len(starts) * entries)
            return {n + 1 for n in starts if n < size and test(value[n])}

        return ends

    def _group(self) -> _Ends:
        """Read what stands in round brackets."""
        self._depth += 1
        if self._depth > _MAX_GROUPS:
            self._refuse("the groups are too deep")
        looks_ahead: bool | None = None
        if self._take("?="):
            looks_ahead = True
        elif self._take("?!"):
            looks_ahead = False
        elif not self._take("?:") and self._take("?"):
            self._refuse("this kind of group is not known")
        if looks_ahead is not None:
            if self._looks_ahead:
                self._refuse("a look ahead stands inside another")
            self._looks_ahead = True
        inner = self._choice()
        if not self._take(")"):
            self._refuse("a bracket has no end")
        self._depth -= 1
        if looks_ahead is None:
            return inner
        self._looks_ahead = False

        def ends(starts: set[int]) -> set[int]:
            self._count(len(starts))
            return {n for n in starts if bool(inner({n})) == looks_ahead}

        return ends

    def _class(self) -> tuple[_Test, int]:
        """Read what stands in square brackets, and count its entries."""
        is_other = self._take("^")
        tests: list[_Test] = []
        while not self._take("]"):
            first = self._class_sign()
            if (
                isinstance(first, str)
                and self._pattern[self._place : self._place + 1] == "-"
                and self._pattern[self._place + 1 : self._place + 2] not in ("", "]")
            ):
                self._place += 1
                last = self._class_sign()
                if not isinstance(last, str) or last < first:
                    self._refuse("a range is wrong")
                tests.append(lambda sign, a=first, b=last: a <= sign <= b)  # type: ignore[misc]
            elif isinstance(first, str):
                tests.append(lambda sign, a=first: sign == a)  # type: ignore[misc]
            else:
                tests.append(first)
        return lambda sign: any(test(sign) for test in tests) != is_other, len(
            tests
        ) + 1

    def _class_sign(self) -> str | _Test:
        sign = self._next()
        if sign != "\\":
            return sign
        if self._take("b"):
            return "\b"
        if self._take("-"):
            return "-"
        return self._escaped()

    def _escape(self) -> _Test:
        found = self._escaped()
        return (lambda sign: sign == found) if isinstance(found, str) else found

    def _escaped(self) -> str | _Test:
        """Read what follows a backslash."""
        sign = self._next()
        if sign in "dDwWsS":
            tests: dict[str, _Test] = {
                "d": lambda other: "0" <= other <= "9",
                "w": _is_word,
                "s": lambda other: other in _SPACES,
            }
            test = tests[sign.lower()]
            return test if sign.islower() else lambda other: not test(other)
        if sign in _CONTROLS:
            return _CONTROLS[sign]
        if sign in _SYNTAX:
            return sign
        if sign == "x":
            return self._code(2)
        if sign == "u":
            if self._take("{"):
                end = self._pattern.find("}", self._place)
                found = self._code(max(end - self._place, 0))
                self._place += 1
                return found
            return self._code(4)
        self._refuse(f"\\{sign} is not known")

    def _code(self, length: int) -> str:
        """Read a sign that is written as its number."""
        digits = self._pattern[self._place : self._place + length]
        self._place += length
        if len(digits) != length or not digits or not digits.isalnum():
            self._refuse("the number of a sign is wrong")
        try:
            return chr(int(digits, 16))
        except (ValueError, OverflowError):
            self._refuse("the number of a sign is wrong")


def _is_word(sign: str) -> bool:
    """Tell whether a sign belongs to a word, in ASCII alone."""
    return sign.isascii() and (sign.isalnum() or sign == "_")
