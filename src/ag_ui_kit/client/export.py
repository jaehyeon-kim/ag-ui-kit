"""Writes a conversation as a file that a person or another program reads."""

from __future__ import annotations

import json
import re
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from ag_ui_kit.client.attachments import files_in, size_text
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    SubagentItem,
    ToolItem,
)
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.markdown_text import FENCE, code_spans
from ag_ui_kit.client.saved import SavedChat, read_chat
from ag_ui_kit.client.store import Conversation

Form = Literal["markdown", "json"]
"""`markdown` to read a conversation, or `json` for a program."""

_ENDINGS: dict[Form, str] = {"markdown": "md", "json": "json"}
_LONGEST_NAME = 40
# What Markdown would take for a sign of its own, in a name that stands in a heading
_SIGNS = re.compile(r"([\\`*_{}\[\]<>#|!~$])")
# The sign and the spaces before the first word of a list entry
_ENTRY = re.compile(r"( {0,3}(?:[-*+]|(\d{1,9})[.)]))( +)(?=\S)")
# The sign of a list entry whose text begins on the next line
_EMPTY_ENTRY = re.compile(r"\s*(?:[-*+]|\d{1,9}[.)])\s*$")
# A line across the page, which looks like a list entry in `- --`
_BREAK = re.compile(r" {0,3}([-*_])(?: *\1){2,} *$")
_QUOTE = re.compile(r" {0,3}> ?")
# A line that may begin or end a block of code, if a list goes on there
_LIKE_FENCE = re.compile(r"[\s\d.)*+-]*(?:`{3}|~{3})")
_MOST_LEVELS = 20
# Markdown ends a line at no other sign, and knows no other empty line than one of spaces
_LINE_END = re.compile(r"\r\n|\r|\n")
# HTML of an agent, but not an address in angle brackets
_TAG = re.compile(r"<(?!(?:https?://|mailto:)[^\s<>]*>)")


@dataclass(frozen=True, kw_only=True)
class Export:
    """A conversation as a file."""

    name: str
    """A name for the file, without a folder. It is made of the day, the title and the id."""
    text: str
    """The content of the file."""


def export_chat(
    entry: Conversation,
    content: str,
    form: Form,
    *,
    labels: Labels | None = None,
    user: str = "",
) -> Export:
    """Write a conversation as a file.

    Args:
        entry: Its entry in the store.
        content: What the store holds of it. Passwords that were typed into a card are not
            in there.
        form: The form of the file.
        labels: The texts of the interface.
        user: The user it belongs to, for a file that has to name them.

    Returns:
        The file.

    Raises:
        StoreError: The content is damaged.
        ValueError: `form` is unknown.
    """
    if form not in _ENDINGS:
        raise ValueError(f"the form is {form!r}. Use markdown or json")
    chat = read_chat(content)
    if form == "json":
        text = _as_json(entry, json.loads(content), user)
    else:
        text = _as_markdown(entry, chat, labels or Labels(), user)
    words = re.sub(r"\W+", "-", entry.title.lower()).strip("-_")[:_LONGEST_NAME]
    name = "-".join(
        part
        for part in (
            f"{entry.created_at.astimezone(UTC):%Y-%m-%d}",
            words.strip("-_"),
            re.sub(r"[^0-9A-Za-z]", "", entry.id)[:8],
        )
        if part
    )
    return Export(name=f"{name}.{_ENDINGS[form]}", text=text)


def save_new(name: str, text: str, folder: Path = Path()) -> Path:
    """Write a file, and leave one that has the name already as it is.

    Args:
        name: The name of the file, without a folder.
        text: What it holds.
        folder: Where it goes. Without it, the current folder.

    Returns:
        The path. A number follows the name when that was taken.

    Raises:
        OSError: The folder cannot be written.
    """
    wanted = folder / name
    path, number = wanted, 1
    while True:
        try:
            with path.open("x", encoding="utf-8", newline="") as file:
                file.write(text)
        except FileExistsError:
            number += 1
            path = wanted.with_name(f"{wanted.stem}-{number}{wanted.suffix}")
        else:
            return path


def _as_json(entry: Conversation, values: dict[str, Any], user: str) -> str:
    """Write what is of use outside the chat: the messages, the state and what was shown."""
    found = {
        "id": entry.id,
        "title": entry.title,
        **({"user": user} if user else {}),
        "agent": entry.agent,
        "created_at": entry.created_at.isoformat(),
        "updated_at": entry.updated_at.isoformat(),
        "messages": values.get("messages", []),
        "state": values.get("state"),
        "items": values.get("items", []),
    }
    return json.dumps(found, ensure_ascii=False, indent=2) + "\n"


def _as_markdown(
    entry: Conversation, chat: SavedChat, labels: Labels, user: str
) -> str:
    """Write the messages with a heading each, and what the agent did between them."""
    files = {
        message.id: files_in(message.content)
        for message in chat.messages
        if message.role == "user"
    }
    about = [entry.agent, user, _time(entry.created_at), _time(entry.updated_at)]
    parts = [
        f"# {_name(entry.title)}",
        ", ".join(_name(text) for text in about if text),
    ]
    subagents = {i.id: i.name for i in chat.items if isinstance(i, SubagentItem)}
    for item in chat.items:
        owner = subagents.get(item.subagent, "")
        parts += _part(item, owner, labels)
        parts += [
            f"- {_name(file.name)} ({size_text(file.size)})"
            for file in files.get(item.id, ())
        ]
    return "\n\n".join(part for part in parts if part) + "\n"


def _part(item: Item, owner: str, labels: Labels) -> list[str]:  # noqa: C901
    """Write one item, as one paragraph or several."""
    if isinstance(item, MessageItem):
        who = labels.user if item.role == "user" else owner or labels.agent
        when = f", {_time(item.time)}" if item.time is not None else ""
        parts = [f"## {_name(who)}{when}", _without_html(item.text)]
        if item.rating is not None:
            sign = labels.good_answer if item.rating == "up" else labels.bad_answer
            comment = " ".join(item.comment.split())
            parts.append(f"*{_name(sign)}*{f': {_name(comment)}' if comment else ''}")
        return parts
    if isinstance(item, ReasoningItem):
        if not item.text:
            return []
        return [f"### {_name(labels.thinking)}", _without_html(item.text)]
    if isinstance(item, ToolItem):
        parts = [f"### {_name(item.name)}: {_name(_state(item.status, labels))}"]
        if item.arguments:
            parts += [f"{_name(labels.tool_arguments)}:", _block(item.arguments)]
        if item.data is not None or item.text:
            value = item.text if item.data is None else item.data
            parts += [f"{_name(labels.tool_result)}:", _block(value)]
        return parts
    if isinstance(item, SubagentItem):
        return [f"### {_name(item.name)}", _name(item.description)]
    if isinstance(item, ApprovalItem):
        status = "" if item.status == "open" else getattr(labels, item.status)
        parts = [f"### {_name(item.message or labels.agent_asks)}", _name(status)]
        return parts + ([_block(item.arguments)] if item.arguments else [])
    if isinstance(item, ActivityItem):
        return [f"### {_name(item.name)}", _block(item.data)]
    if isinstance(item, NoticeItem):
        return [f"*{_name(' '.join(item.text.split()))}*"]
    # The shared state is as the last run left it, and only the JSON has it
    return []


def _state(status: str, labels: Labels) -> str:
    """Return the word for the state of a tool call."""
    return str(getattr(labels, f"tool_{status}"))


def _time(value: datetime) -> str:
    """Write a time that reads the same on every computer."""
    return f"{value.astimezone(UTC):%Y-%m-%d %H:%M} UTC"


def _name(text: str) -> str:
    """Write a text on one line, in which nothing is Markdown."""
    return _SIGNS.sub(r"\\\1", " ".join(text.split()))


def _block(value: Any) -> str:
    """Write a value as a block of code that nothing in it can end."""
    if isinstance(value, str):
        text, kind = value, ""
    else:
        text = json.dumps(value, ensure_ascii=False, indent=2, default=str)
        kind = "json"
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{kind}\n{text}\n{fence}"


def _without_html(text: str, depth: int = 0) -> str:  # noqa: C901
    """Keep the Markdown of a message, and show its HTML as text, as the chat does.

    HTML stays as it is in code, so this follows the rules by which a block of code begins
    and ends. A text in which that is not clear becomes one block of code. HTML in code that
    is only indented, or that goes from one line to the next, is changed too.

    Args:
        text: The Markdown.
        depth: In how many quotations it stands.
    """
    if depth > _MOST_LEVELS:
        return _block(text)
    lines: list[str] = []
    is_after_quote = False
    fence, is_after_text, is_code_open, is_loose = "", False, False, False
    # Where the text of each open list entry begins, and whether its list has numbers
    levels: list[tuple[int, bool]] = []
    ahead = deque(_LINE_END.split(text))
    while ahead:
        line = ahead.popleft()
        flat = line.expandtabs(4)
        place = levels[-1][0] if levels else 0
        width = len(flat) - len(flat.lstrip(" "))
        if not flat.strip(" "):
            lines.append(line)
            is_after_text = is_code_open = is_after_quote = False
            continue
        if fence and width >= place:
            found = FENCE.match(flat[place:])
            if found and found[1].startswith(fence) and not found[2].strip(" "):
                fence = ""
            lines.append(line)
            continue
        # A line further to the left ends the list entry, and the code in it
        fence, was_numbered, may_go_on = "", False, False
        while levels and width < levels[-1][0]:
            was_numbered, may_go_on = levels.pop()[1], is_after_text
        place = levels[-1][0] if levels else 0
        if width == 0 and not is_after_text:
            is_loose = False
        if _QUOTE.match(flat) and not (levels or is_loose or is_after_quote):
            # Behind a line that only goes on with its text, a quotation can hold the rest of
            # a list, so such a line is no longer read as one
            quoted = [flat]
            while ahead and _QUOTE.match(ahead[0].expandtabs(4)):
                quoted.append(ahead.popleft().expandtabs(4))
            inside = "\n".join(_QUOTE.sub("", part, count=1) for part in quoted)
            inner = _without_html(inside, depth + 1)
            lines += [f"> {part}" for part in inner.split("\n")]
            is_after_text = is_after_quote = True
            is_code_open = "`" in inside
            continue
        rest, is_refused = flat[place:], False
        entry = None
        while (
            not _BREAK.match(rest)
            and (entry := _ENTRY.match(rest))
            and len(levels) < _MOST_LEVELS
        ):
            number = entry[2]
            if is_after_text and number and int(number) != 1 and not was_numbered:
                # A paragraph goes on with a number, if this is one and not code
                is_refused = is_loose = True
                break
            size = len(entry[0]) if len(entry[3]) < 5 else len(entry[1]) + 1
            place, rest, is_after_text = place + size, rest[size:], False
            levels.append((place, bool(number)))
        if _BREAK.match(rest):
            lines.append(line)
            is_after_text = is_code_open = False
            continue
        if _EMPTY_ENTRY.match(rest):
            # The next lines may belong to it
            is_loose = True
            lines.append(line)
            continue
        found = FENCE.match(rest)
        if _LIKE_FENCE.match(flat) and (is_refused or entry or (is_loose and width)):
            return _block(text)
        if found:
            fence, is_after_text, is_code_open = found[1], False, False
            lines.append(line)
            continue
        if may_go_on and rest == flat[place:]:
            # The line may belong to the paragraph of the entry, which is open then
            is_loose = True
        line, is_code_open = _escape(line, is_code_open)
        lines.append(line)
        is_after_text = True
    if fence:
        # Without its end, the rest of the file would be code
        lines.append(" " * (levels[-1][0] if levels else 0) + fence)
    return "\n".join(lines)


def _escape(line: str, is_code_open: bool) -> tuple[str, bool]:
    """Escape the HTML of a line outside of its code.

    Args:
        line: The line.
        is_code_open: Whether a line before it in the paragraph has a backtick that ends
            there or further on, so that nobody can tell what is code here.

    Returns:
        The line, and whether that holds for the next one.
    """
    if is_code_open:
        return _TAG.sub("&lt;", line), True
    parts, end = [], 0
    for start, stop in code_spans(line):
        between = line[end:start]
        is_code_open = is_code_open or "`" in between
        parts += [_TAG.sub("&lt;", between), line[start:stop]]
        end = stop
    parts.append(_TAG.sub("&lt;", line[end:]))
    return "".join(parts), is_code_open or "`" in line[end:]
