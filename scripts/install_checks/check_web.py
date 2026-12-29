"""The extra `web` alone imports the web channel and draws every widget."""

from nicegui import ui

from ag_ui_kit import web
from ag_ui_kit.models import Card, list_widgets, widget_example

for widget in list_widgets():
    # One card for each, because two examples use the same id
    payload = widget_example(widget.name).payload
    with ui.column():
        web.draw_card(Card.model_validate({"widgets": [payload]}))
