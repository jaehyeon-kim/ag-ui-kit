"""Reads JSON that an agent wrote, without the values that Python's own functions fail on."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from ag_ui_kit.config import MAX_JSON_DEPTH

# Half of a UTF-16 pair, as an escape or as a character. JSON may hold one, and Python
# cannot write it as UTF-8
_HALF_PAIR = re.compile(r"\\u[dD][89a-fA-F]|[\ud800-\udfff]")

# The last quote is optional. A text that never ends would otherwise be read again from each
# quote inside it, which takes minutes for a large event
_TOKEN = re.compile(r'(?s)"(?:[^"\\]|\\.)*+"?|[\[{]|[\]}]')


def load_json(text: str) -> Any:
    """Parse JSON, and put U+FFFD in place of each half of a UTF-16 pair.

    Args:
        text: The JSON text.

    Returns:
        The value.

    Raises:
        ValueError: The text is not JSON.
        RecursionError: The text is nested too deep. `is_too_deep` tells before.
    """
    value = json.loads(text)
    return replace_halves(value) if _HALF_PAIR.search(text) else value


def is_too_deep(text: str) -> bool:
    """Tell whether a JSON text passes the limit on nesting, without parsing it.

    Args:
        text: The JSON text.

    Returns:
        True when its brackets are nested deeper than `MAX_JSON_DEPTH`.
    """
    # Only a text with this many brackets can be too deep, so the others are not walked
    if text.count("{") + text.count("[") <= MAX_JSON_DEPTH:
        return False
    depth = 0
    for match in _TOKEN.finditer(text):
        if match[0] in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                return True
        elif match[0] in "]}":
            depth -= 1
    return False


def replace_texts(text: str, texts: Mapping[str, str]) -> str:
    """Put other texts in place of some that a JSON text holds, wherever they stand.

    Args:
        text: The JSON text.
        texts: The texts to replace, each with the one that takes its place.

    Returns:
        The JSON text, as it was when it holds none of them.
    """

    def written(match: re.Match[str]) -> str:
        if match[0][0] != '"':
            return match[0]
        try:
            before = json.loads(match[0], strict=False)
        except ValueError:
            return match[0]
        after = before
        for old, new in texts.items():
            after = after.replace(old, new)
        if "\\" in after:
            # JSON inside a text, such as the arguments of a tool call. It is always shorter
            after = replace_texts(after, texts)
        return match[0] if after == before else json.dumps(after)

    # Each text on its own, however deep it stands and however its signs are escaped
    text = _TOKEN.sub(written, text)
    for old, new in texts.items():
        # In a line that is not JSON, the quotes may not show where a text begins
        for is_ascii in (True, False):
            text = text.replace(
                json.dumps(old, ensure_ascii=is_ascii)[1:-1],
                json.dumps(new, ensure_ascii=is_ascii)[1:-1],
            )
    return text


def replace_halves(value: Any) -> Any:
    """Put U+FFFD in place of each half of a UTF-16 pair, which nobody can write as UTF-8.

    A browser or a function of the application can bring one, for example when a text is cut
    in the middle of an emoji.

    Args:
        value: A text, or lists and dictionaries that hold texts.

    Returns:
        A value whose texts and names can be written as UTF-8. Lists and dictionaries are new.
    """
    if isinstance(value, str):
        # The first step joins two halves that stand beside each other
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, list):
        return [replace_halves(entry) for entry in value]
    if isinstance(value, dict):
        return {replace_halves(k): replace_halves(v) for k, v in value.items()}
    return value
