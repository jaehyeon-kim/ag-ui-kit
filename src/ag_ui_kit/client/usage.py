"""Adds up the tokens that the runs of a conversation took, as the agent reports them."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from ag_ui.core import TokenUsage
from pydantic import TypeAdapter

from ag_ui_kit.config import MAX_USAGE_LABEL, MAX_USAGE_MODELS

# The largest number that JSON carries without a change, which the protocol allows
_MOST = 2**53 - 1
# Without one of these, the number of all tokens is not known
_TOTALS = ("input_tokens", "output_tokens")
# These are parts of the totals, and an agent leaves out one that is 0
_PARTS = ("reasoning_tokens", "cached_input_tokens", "cache_write_input_tokens")


@dataclass(frozen=True, kw_only=True)
class Usage:
    """The tokens of a run, of an answer or of a conversation.

    A count is None when the agent did not report it. That is not 0.
    """

    entries: tuple[TokenUsage, ...] = ()
    """The counts, one entry for each provider and model."""
    is_complete: bool = True
    """Whether the agent reported every run. Otherwise the counts are the least it can be."""

    @property
    def total_tokens(self) -> int | None:
        """The input and the output together."""
        known = [entry.total_tokens for entry in self.entries]
        return _limited(sum(n for n in known if n is not None)) if _any(known) else None

    @property
    def input_tokens(self) -> int | None:
        """What the model read, with the part from a cache."""
        return self._sum("input_tokens")

    @property
    def output_tokens(self) -> int | None:
        """What the model wrote, with the part that it thought."""
        return self._sum("output_tokens")

    def plus(self, other: Usage) -> Usage:
        """Add the tokens of something else.

        Args:
            other: The tokens to add.

        Returns:
            Both together.
        """
        entries = {(e.provider, e.model): e for e in self.entries}
        for entry in other.entries:
            key = (entry.provider, entry.model)
            if key not in entries and len(entries) >= MAX_USAGE_MODELS:
                # An agent may make up a name for each run
                key = (None, None)
                entry = entry.model_copy(update={"provider": None, "model": None})
            before = entries.get(key)
            entries[key] = _both(before, entry) if before else entry
        return Usage(
            entries=tuple(entries.values()),
            is_complete=self.is_complete and other.is_complete,
        )

    def _sum(self, name: str) -> int | None:
        """Add up one count, which is unknown when an entry does not have it."""
        values = [getattr(entry, name) for entry in self.entries]
        if not values or None in values:
            return None
        return _limited(sum(values))


def _any(values: list[int | None]) -> bool:
    """Tell whether at least one count is known."""
    return any(value is not None for value in values)


def usage_of_run(reported: Iterable[TokenUsage] | None) -> Usage:
    """Read what an agent reported at the end of a run.

    Args:
        reported: The `usage` of the event, or None when the agent sent none.

    Returns:
        The tokens. Without a count, they are not complete.
    """
    usage = Usage()
    is_complete = True
    for entry in reported or ():
        counts = {name: getattr(entry, name) for name in (*_TOTALS, *_PARTS)}
        total, both = entry.total_tokens, [counts[name] for name in _TOTALS]
        if total is None and _any(both):
            is_complete = is_complete and None not in both
            total = _limited(sum(n for n in both if n is not None))
        if total is None:
            is_complete = False
            continue
        known = TokenUsage(
            provider=_short(entry.provider),
            model=_short(entry.model),
            total_tokens=total,
            **counts,
        )
        usage = usage.plus(Usage(entries=(known,)))
    return Usage(entries=usage.entries, is_complete=is_complete and bool(usage.entries))


_SAVED: TypeAdapter[Usage] = TypeAdapter(Usage)


def read_usage(value: Any) -> Usage:
    """Read the tokens that a file of conversations holds.

    Args:
        value: The value from the JSON, None in a file of an older version.

    Returns:
        The tokens.

    Raises:
        ValueError: The value is damaged.
    """
    return Usage() if value is None else _SAVED.validate_python(value)


def _both(first: TokenUsage, second: TokenUsage) -> TokenUsage:
    """Add two entries of one model."""
    counts: dict[str, int | None] = {}
    for name in (*_TOTALS, "total_tokens", *_PARTS):
        values = [getattr(first, name), getattr(second, name)]
        # A total that one of them lacks is unknown. A part that one lacks counts as none.
        is_known = _any(values) if name not in _TOTALS else None not in values
        counts[name] = (
            _limited(sum(n for n in values if n is not None)) if is_known else None
        )
    return TokenUsage(provider=first.provider, model=first.model, **counts)


def _limited(count: int) -> int:
    return min(count, _MOST)


def _short(name: str | None) -> str | None:
    """Cut the name of a provider or a model, which the agent writes."""
    return " ".join(name.split())[:MAX_USAGE_LABEL] or None if name else None
