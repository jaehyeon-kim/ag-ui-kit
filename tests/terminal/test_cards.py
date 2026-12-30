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


# What a reader sees of each example
SHOWN = {
    "text": ["Order 1042 is two days late."],
    "markdown": ["2 orders are late:", "• 1051"],
    "header": ["Late orders", "2 of 14 orders"],
    "section": ["Bottleneck", "Orders wait longest for a packer."],
    "fields": ["Customer", "Ann Lee"],
    "alert": ["⚠ Two orders are late", "Order 1042 has waited since Monday."],
    "badges": ["Late", "Paid", "Gift"],
    "code": ["model.yaml", "-  count: 2", "+  count: 3"],
    "bar_chart": ["Wait for a packer", "Tue This week", "18 min", "Last week"],
    "line_chart": ["Orders by hour", "40 ┤", "11:00", "The orders grow from 14"],
    "pie_chart": ["Reasons for a return", "Too late", "18% (7 orders)"],
    "scatter_chart": ["Weight and price", "Price (USD)", "Weight in kg"],
    "radar_chart": ["Two carriers", "North Post", "Reach", "0 – 5"],
    "gauge_chart": ["Warehouse", "⚠ 82 %", "Shelves in use", "✕ ≥ 90 %"],
    "heatmap_chart": ["Orders by day and hour", "09:00", "Tue", "18"],
    "table": ["Customer", "Bo Chen", "Orders past their date"],
    "metrics": ["Orders", "1284", "↑ 12 %", "9.5 min", "↓ 2.5"],
    "progress": ["Import of the orders", "340 of 500 orders"],
    "tasks": ["1 of 3 done", "✓ Start Kafka", "◐ Start Flink", "Waits for its port"],
    "timeline": ["● Mon 09:12  Order received", "│ By Ann Lee", "⚠ Wed 08:05  Late"],
    "tree": ["▼ orders", "2026-12-29.csv  14 rows", "README.md"],
    "diagram": ["Pick → ⚠ Pack", "⚠ Pack → Ship: 95 %"],
    "divider": ["─" * 40],
    "columns": ["From", "Warehouse North", "To", "Ann Lee, Bremen"],
    "carousel": ["Linen shirt", "$52.00", "Wool scarf", "Choose the scarf"],
    "tabs": ["Order", "Customer", "1042"],
    "collapsible": ["▶ How this was worked out"],
    "actions": ["Refund", "Keep the order"],
    "button": ["Refund the order"],
    "select": ["Reason", "Damaged"],
    "input": ["Note to the customer", "Sorry for the delay"],
    "number_input": ["Number of parcels", "2"],
    "date_input": ["Day of the delivery", "2026-12-30"],
    "time_input": ["Time of the pickup", "14:30"],
    "password_input": ["Code of the voucher", "8 letters"],
    "tags_input": ["Tags of the order", "fragile, gift"],
    "checkbox": ["[x] Tell the customer", "Ann Lee gets a mail"],
    "slider": ["Packers at work", "3", "1 to 12"],
    "rating": ["How was the delivery?", "☆☆☆☆☆"],
    "image": ["[Image] Photo of the damaged parcel", "Parcel of order 1042"],
    "gallery": ["[Image]", "https://example.com/"],
    "video": ["[Video] How to pack", "https://example.com/orders/packing.mp4"],
    "audio": ["[Sound] Call of the customer", "https://example.com/orders/"],
    "links": ["Returns of damaged parcels", "https://example.com/returns"],
    "map": ["1. Warehouse North  53.55, 9.99", "Stop 2, about 14:30"],
}


@pytest.mark.parametrize("widget", WIDGETS, ids=lambda w: w.__name__)
async def test_every_widget_shows_its_example(widget):
    name = widget.model_fields["type"].default
    text = await _shown(widget_example(name).payload)
    for part in SHOWN[name]:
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
