"""Makes a text from an agent safe to print in a terminal."""

from datetime import datetime

from textual.content import Content

from ag_ui_kit.client.interrupts import in_order

# Every control character except the tab and the new line. An escape character starts a
# command to the terminal, such as one that sets the title or clears the screen. Textual and
# Rich remove only the bell, backspace, vertical tab, form feed and carriage return.
_CONTROL = dict.fromkeys(
    code for code in [*range(32), *range(127, 160)] if chr(code) not in "\t\n"
)


def plain(text: str) -> str:
    """
    Remove the control characters of a text, and the signs that change its order.

    Args:
        text (str): Text from an agent or a card.

    Returns:
        str: The text that a terminal shows and does not act on.
    """
    return in_order(text.translate(_CONTROL))


def clock(time: datetime) -> str:
    """
    Write a time as the clock of this computer shows it.

    Args:
        time (datetime): The time, with its zone.

    Returns:
        str: The hour and the minute, after the day when that is not today.
    """
    here = time.astimezone()
    is_today = here.date() == datetime.now().astimezone().date()
    return f"{here:%H:%M}" if is_today else f"{here:%Y-%m-%d %H:%M}"


def content(text: str) -> Content:
    """
    Turn a text into Textual content as it is, so that brackets in it are not markup.

    Args:
        text (str): Text from an agent or a card.

    Returns:
        Content: The content, without control characters.
    """
    return Content(plain(text))
