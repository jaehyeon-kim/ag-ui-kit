"""Finds the code in a Markdown text, by the rules of CommonMark."""

from __future__ import annotations

import re
from collections.abc import Iterator

FENCE = re.compile(r" {0,3}(`{3,}(?!.*`)|~{3,})(.*)")
"""The line that begins or ends a block of code. Behind backticks stands no other one."""
_TICKS = re.compile(r"`+")


def code_spans(line: str) -> Iterator[tuple[int, int]]:
    """Find the code between backticks in a line.

    Args:
        line: The line.

    Yields:
        Where the first backtick of each piece stands, and the place after its last one.
    """
    # Code ends at the next run of as many backticks. Finding it in lists takes one pass,
    # and a pattern would search the rest of the line again for each run.
    runs = [found.span() for found in _TICKS.finditer(line)]
    ends: dict[int, list[int]] = {}
    for start, end in reversed(runs):
        ends.setdefault(end - start, []).append(end)
    done = 0
    for start, end in runs:
        if start < done:
            continue
        before = start
        while before and line[before - 1] == "\\":
            before -= 1
        if (start - before) % 2:
            # Behind a backslash, the first one is only a sign
            start += 1
        later = ends.get(end - start, [])
        while later and later[-1] <= end:
            later.pop()
        if later:
            done = later[-1]
            yield start, done
