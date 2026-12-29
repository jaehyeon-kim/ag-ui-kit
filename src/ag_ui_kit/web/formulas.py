"""Draws a formula of an agent as MathML, which every current browser shows by itself."""

from __future__ import annotations

import re
from functools import lru_cache
from html import escape, unescape
from typing import TYPE_CHECKING

from latex2mathml.converter import convert_to_element

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

_MOST_SIGNS = 2000
"""A longer formula is shown as it was written, because its conversion would hold up the page."""

# A formula that defines commands can grow without an end, and no answer needs one
_DEFINES = re.compile(r"\\(re|provide)?new|\\[egx]?def|\\Declare|\\let")

_TAGS = frozenset(
    [
        "menclose",
        "mfrac",
        "mi",
        "mn",
        "mo",
        "mover",
        "mpadded",
        "mroot",
        "mrow",
        "mspace",
        "msqrt",
        "mstyle",
        "msub",
        "msubsup",
        "msup",
        "mtable",
        "mtd",
        "mtext",
        "mtr",
        "munder",
        "munderover",
    ]
)
_FLAG = re.compile(r"true|false")
_WORDS = re.compile(r"[a-z]+( [a-z]+)*")
# Not more than ten letters wide, so that a formula covers nothing beside it
_LENGTH = re.compile(r"[+-]?(\d?(\.\d+)?(em|ex)|0(px)?)")
_LENGTHS = re.compile(r"[+-]?\d?(\.\d+)?(em|ex)( [+-]?\d?(\.\d+)?(em|ex))*")

# A colour or a size is not in the list, because it could hide a part of the formula
_ATTRIBUTES = {
    "accent": _FLAG,
    "accentunder": _FLAG,
    "columnalign": _WORDS,
    "columnlines": _WORDS,
    "columnspacing": _LENGTHS,
    "depth": _LENGTH,
    "displaystyle": _FLAG,
    "fence": _FLAG,
    "form": _WORDS,
    "height": _LENGTH,
    "largeop": _FLAG,
    "linebreak": _WORDS,
    "linethickness": _LENGTH,
    "lspace": _LENGTH,
    "mathvariant": re.compile(r"[a-z-]+"),
    "maxsize": _LENGTH,
    "minsize": _LENGTH,
    "movablelimits": _FLAG,
    "notation": _WORDS,
    "rowlines": _WORDS,
    "rowspacing": _LENGTHS,
    "rspace": _LENGTH,
    "scriptlevel": re.compile(r"[+-]?\d"),
    "separator": _FLAG,
    "stretchy": _FLAG,
    "symmetric": _FLAG,
    "voffset": _LENGTH,
    "width": _LENGTH,
}


@lru_cache(maxsize=1024)
def formula_html(latex: str, *, block: bool = False) -> str | None:
    """Write a formula as MathML.

    Args:
        latex: The formula without its dollar signs.
        block: Whether it stands on a line of its own.

    Returns:
        The MathML, whose tags and attributes come from a short list and whose texts are
        escaped, or None for a formula that cannot be drawn.
    """
    if len(latex) > _MOST_SIGNS or _DEFINES.search(latex):
        return None
    try:
        element = convert_to_element(latex, display="block" if block else "inline")
        content = "".join(_write(child) for child in element)
    except Exception:  # noqa: BLE001
        # The library has errors of its own and of Python for what it cannot read
        return None
    return f'<math display="{"block" if block else "inline"}">{content}</math>'


def _write(element: Element) -> str:
    """Write an element again, with what the lists allow."""
    # A tag outside the list, such as one that hides its content, becomes a plain group
    tag = element.tag if element.tag in _TAGS else "mrow"
    attributes = "".join(
        f' {name}="{value}"'
        for name, value in element.attrib.items()
        if name in _ATTRIBUTES and _ATTRIBUTES[name].fullmatch(value)
    )
    # The library writes a sign as its number, such as &#x02211;
    text = escape(unescape(element.text or ""), quote=False)
    return f"<{tag}{attributes}>{text}{''.join(_write(one) for one in element)}</{tag}>"
