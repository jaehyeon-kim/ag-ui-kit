"""The texts of the interface, in one object, so that a chat can speak another language."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields

TOOL_STATUS = {
    "running": "running",
    "waiting": "waiting for you",
    "done": "done",
    "denied": "denied",
    "failed": "failed",
}
"""What the user reads for each status of a tool call."""


@dataclass(frozen=True, kw_only=True)
class Labels:
    """Every text that a chat shows of its own, English unless you give another one.

    A name in braces, such as `{key}`, is filled in by the chat. The messages of errors are
    not here, because they help the one who runs the agent.

    Example:
        ```python
        labels = Labels(
            welcome="Womit kann ich helfen?",
            placeholder="Nachricht schreiben",
            tools={"list_orders": "Bestellungen"},
        )
        web.run("http://127.0.0.1:8000/", labels=labels)
        ```
    """

    # An empty chat
    welcome: str = "How can I help?"
    """The greeting of an empty chat. The suggestions stand below it."""
    hint: str = ""
    """A line below the greeting."""

    # The message box
    placeholder: str = "Write a message"
    message: str = "Message"
    """The name of the message box, for a screen reader."""
    send: str = "Send"
    stop: str = "Stop"

    # What the chat does now
    working: str = "The agent is working."
    press_to_stop: str = "Press {key} to stop it."
    waiting: str = "Answer the question above, or press {key} to cancel it."
    busy_running: str = "The agent is still answering. Wait or stop it first."
    busy_waiting: str = "The agent waits for an answer. Give it first."
    stopped: str = "Stopped"
    agent_stopped: str = "The agent stopped the run"
    run_ended: str = "The run ended before the result."
    try_again: str = "Try again"

    # A message
    copy: str = "Copy"
    copied: str = "Copied"
    copy_code: str = "Copy the code"
    regenerate: str = "Answer again"
    good_answer: str = "Good answer"
    bad_answer: str = "Bad answer"
    newest_message: str = "Go to the newest message"

    # A tool call
    tools: Mapping[str, str] = field(default_factory=dict)
    """The words for a tool, by its name. Without them, `list_orders` is "List orders"."""
    tool_running: str = "running"
    tool_waiting: str = "waiting for you"
    tool_done: str = "done"
    tool_denied: str = "denied"
    tool_failed: str = "failed"

    # A question of the agent
    question: str = "{tool}?"
    """The title of the question whether a tool may run."""
    agent_asks: str = "The agent asks"
    """The title of a question that is not about a tool."""
    approve: str = "Approve"
    deny: str = "Deny"
    submit: str = "Send"
    cancel: str = "Cancel"
    approved: str = "Approved"
    denied: str = "Denied"
    answered: str = "Sent"
    cancelled: str = "Cancelled"
    expired: str = "Expired"
    yes: str = "Yes"
    no: str = "No"
    choose: str = "Choose"
    """Stands in a list without a choice."""
    value_missing: str = "{field} is missing"
    value_no_number: str = "{field} takes a number, not {value}"

    # The web page
    open_chat: str = "Open the chat"
    close_chat: str = "Close the chat"

    # The keys of the terminal
    quit: str = "Quit"
    switch_theme: str = "Light or dark"
    image: str = "Image"
    """Stands before the description of a picture, which a terminal cannot show."""

    def __post_init__(self) -> None:
        """Check the texts, so that a wrong one is found before the chat needs it.

        Raises:
            TypeError: A text is not a string.
            ValueError: A text holds a name in braces that the chat does not fill in.
        """
        for entry in fields(self):
            value = getattr(self, entry.name)
            if entry.name == "tools":
                continue
            if not isinstance(value, str):
                raise TypeError(f"{entry.name} is {value!r}, and it takes a text")
            known = _names_in(str(entry.default))
            if unknown := _names_in(value) - known:
                allowed = ", ".join(f"{{{name}}}" for name in sorted(known)) or "none"
                raise ValueError(
                    f"{entry.name} holds {{{min(unknown)}}}, which the chat does not "
                    f"fill in. It fills in: {allowed}"
                )

    def tool(self, name: str) -> str:
        """Return the words for a tool.

        Args:
            name: The name of the tool.

        Returns:
            Your words from `tools`, or the name as words.
        """
        return self.tools.get(name) or tool_label(name)

    @property
    def tool_status(self) -> dict[str, str]:
        """The word for each status of a tool call."""
        return {status: getattr(self, f"tool_{status}") for status in TOOL_STATUS}


def fill(text: str, **values: str) -> str:
    """Put values into a text of `Labels`.

    Args:
        text: The text, with names in braces.
        values: The value for each name. A text may leave a name out.

    Returns:
        The text to show.
    """
    # Not `str.format`, which would stumble over any other brace in a text
    for name, value in values.items():
        text = text.replace(f"{{{name}}}", value)
    return text


def _names_in(text: str) -> set[str]:
    """List the names that a text holds in braces."""
    return set(re.findall(r"\{(\w+)\}", text))


def tool_label(name: str) -> str:
    """Turn the name of a tool into words for the user.

    Args:
        name: The name, such as `list_orders`, `list-orders` or `listOrders`.

    Returns:
        The words, such as "List orders". A name without a letter or a digit stays as it is.
    """
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    words = [
        word if word.isupper() and len(word) > 1 else word.lower()
        for word in re.split(r"[\s_\-./:]+", spaced)
        if word
    ]
    text = " ".join(words)
    if not any(character.isalnum() for character in text):
        return name
    return text[0].upper() + text[1:]
