"""Each widget as the terminal draws it, and what the user typed in a card."""

import pytest
from terminal_screen import screen_text
from textual.app import App
from textual.widgets import Input, Select, TextArea

from ag_ui_kit.models import WIDGETS, Card, widget_example
from ag_ui_kit.terminal import draw_card
from ag_ui_kit.terminal.cards import CardButton, SafeMarkdown, card_values


class _CardApp(App[None]):
    def __init__(self, *widgets):
        super().__init__()
        self.card = Card.model_validate({"widgets": list(widgets)})
        self.opened = []

    def compose(self):
        yield draw_card(self.card)

    def open_url(self, url, *, new_tab=True):
        self.opened.append(url)


async def _shown(*widgets):
    app = _CardApp(*widgets)
    async with app.run_test(size=(80, 40)) as pilot:
        await pilot.pause()
        return screen_text(app)


@pytest.mark.parametrize("widget", WIDGETS, ids=lambda w: w.__name__)
async def test_every_widget_shows_the_text_of_its_example(widget):
    example = widget_example(widget.model_fields["type"].default).payload
    text = await _shown(example)
    # The parts of an example that are for a program and not for a reader
    hidden = {"type", "style", "id", "value", "url", "options", "multiline", "unit"}

    def shown_strings(value, key=""):
        if isinstance(value, dict):
            for name, inner in value.items():
                if name not in hidden or (name == "value" and "type" not in value):
                    yield from shown_strings(inner, name)
        elif isinstance(value, list):
            for inner in value:
                yield from shown_strings(inner, key)
        elif key != "placeholder" and value is not None:
            yield str(value)

    if example["type"] == "markdown":
        assert "2 orders are late:" in text
        assert "• 1051" in text
        return
    for part in shown_strings(example):
        assert part in text


async def test_text_from_an_agent_is_not_read_as_markup():
    hostile = "[bold]x[/bold] [@click=app.quit]quit[/] \x1b[2J\x1b]0;title\x07"
    text = await _shown(
        {"type": "text", "text": hostile},
        {"type": "header", "text": hostile, "subtitle": hostile},
        {"type": "section", "title": hostile, "text": hostile},
        {"type": "fields", "fields": [{"label": hostile, "value": hostile}]},
        {"type": "button", "id": "b", "label": hostile},
    )
    assert text.count("[@click=app.quit]quit[/]") == 8
    assert "\x1b" not in text
    assert "\x07" not in text


async def test_an_empty_cell_and_a_table_without_rows():
    text = await _shown(
        {"type": "table", "columns": ["Order", "Note"], "rows": [[1042, None]]},
        {"type": "table", "columns": ["Empty"], "rows": []},
    )
    assert "1042" in text
    assert "None" not in text
    assert "Empty" in text


async def test_an_image_in_the_card_itself_shows_no_address():
    url = "data:image/png;base64,iVBORw0KGgo="
    text = await _shown({"type": "image", "url": url, "alt": "A parcel"})
    assert "[Image] A parcel" in text
    assert "base64" not in text


async def test_card_values_reads_every_field():
    app = _CardApp(
        {
            "type": "select",
            "id": "reason",
            "label": "Reason",
            "options": [{"label": "Late", "value": "late"}],
        },
        {"type": "input", "id": "name", "label": "Name", "value": "Ana"},
        {"type": "input", "id": "note", "label": "Note", "multiline": True},
    )
    async with app.run_test(size=(80, 40)) as pilot:
        card = app.query_one(".card")
        assert card_values(card) == {"reason": None, "name": "Ana", "note": ""}
        app.query_one(Select).value = "late"
        app.query_one(Input).value = "Tom"
        app.query_one(TextArea).text = "one\ntwo"
        await pilot.pause()
        assert card_values(card) == {
            "reason": "late",
            "name": "Tom",
            "note": "one\ntwo",
        }


@pytest.mark.parametrize("width", [80, 44, 24])
async def test_a_row_takes_a_next_line_where_it_has_no_room(width):
    names = [f"Choose the option {n}" for n in range(6)]
    buttons = [{"type": "button", "id": name, "label": name} for name in names]
    options = [{"label": "Late", "value": "late"}]
    fields = [
        {"type": "select", "id": "s", "label": "Status", "options": options},
        {"type": "input", "id": "n", "label": "Note"},
        {"type": "button", "id": "save", "label": "Save the change"},
    ]
    rows = [{"type": "actions", "items": items} for items in (buttons, fields)]
    app = _CardApp(*rows)
    async with app.run_test(size=(width, 60)) as pilot:
        await pilot.pause()
        text = screen_text(app)
        for name in [*names, "Status", "Choose ", "Note", "Save the change"]:
            assert name in text
        drawn = [*app.query(CardButton), *app.query(".card-control")]
        assert max(one.region.right for one in drawn) <= width
        regions = [one.region for one in drawn]
        assert not any(
            a.overlaps(b) for n, a in enumerate(regions) for b in regions[:n]
        )


async def test_a_long_label_is_shown_whole():
    label = "Send the new parcel to the address of the customer in Germany today"
    app = _CardApp({"type": "button", "id": "send", "label": label})
    async with app.run_test(size=(40, 20)) as pilot:
        await pilot.pause()
        assert " ".join(screen_text(app).split()) == label


async def test_no_sign_turns_the_order_of_a_text():
    text = await _shown({"type": "text", "text": "delete \u202eknil.on\u202c \u2066x"})
    assert "delete knil.on x" in text


async def test_a_button_carries_its_id_and_value():
    app = _CardApp(
        {"type": "button", "id": "refund", "label": "Refund", "value": {"order": 1042}}
    )
    async with app.run_test():
        button = app.query_one(CardButton)
        assert (button.widget_id, button.widget_value) == ("refund", {"order": 1042})


@pytest.mark.parametrize(
    ("address", "opens"),
    [
        ("https://example.com", True),
        ("mailto:ana@example.com", True),
        ("file:///etc/passwd", False),
        ("ssh://host", False),
    ],
)
async def test_only_web_and_mail_links_open(address, opens):
    app = _CardApp({"type": "markdown", "text": "text"})
    async with app.run_test() as pilot:
        markdown = app.query_one(SafeMarkdown)
        markdown.post_message(SafeMarkdown.LinkClicked(markdown, address))
        await pilot.pause()
    assert app.opened == ([address] if opens else [])


async def test_markdown_that_is_changed_later_holds_no_control_sign():
    class MarkdownApp(App[None]):
        def compose(self):
            yield SafeMarkdown("One.")

    app = MarkdownApp()
    async with app.run_test(size=(80, 10)) as pilot:
        markdown = app.query_one(SafeMarkdown)
        await markdown.append("\n\nTwo\x1b[31m.")
        assert "\x1b" not in markdown.source
        await markdown.update("Three\x1b[31m.")
        assert "\x1b" not in markdown.source
        await pilot.pause()
        assert "Three" in screen_text(app)
