"""What only a real browser shows: the focus, the keys, two tabs and the space on the page."""

import re
from typing import Literal

import pytest
from playwright.sync_api import Locator, Page, expect

from ag_ui_kit.models import list_widgets


def _box(page: Page) -> Locator:
    """Return the message box."""
    return page.get_by_role("textbox", name="Message", exact=True)


def _say(page: Page, text: str) -> None:
    """Write a message, and send it with Enter."""
    _box(page).fill(text)
    _box(page).press("Enter")


def _is_wider(page: Page, place: str) -> bool:
    """Tell whether something in a place is cut off at its right side."""
    return bool(
        page.evaluate(
            "(place) => { const at = document.querySelector(place);"
            " return at.scrollWidth > at.clientWidth + 1; }",
            place,
        )
    )


def test_enter_sends_and_the_cursor_stays(page: Page, server: str) -> None:
    page.goto(f"{server}/?user=enter")
    _say(page, "Hello")
    expect(page.get_by_text("You said: Hello")).to_be_visible()
    expect(_box(page)).to_be_focused()
    expect(_box(page)).to_have_value("")
    _box(page).press("Shift+Enter")
    expect(_box(page)).to_have_value("\n")


def test_the_enter_that_ends_a_korean_word_sends_nothing(
    page: Page, server: str
) -> None:
    page.goto(f"{server}/?user=word")
    _box(page).fill("안녕")
    _box(page).evaluate(
        "(box) => box.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'Enter', isComposing: true, bubbles: true, cancelable: true}))"
    )
    page.wait_for_timeout(300)
    expect(_box(page)).to_have_value("안녕")
    expect(page.get_by_text("You said")).to_have_count(0)


def test_an_approval_with_the_keyboard_alone(page: Page, server: str) -> None:
    page.goto(f"{server}/?user=keys")
    _say(page, "Cancel order 1042")
    approve = page.get_by_role("button", name="Approve")
    expect(approve).to_be_visible()
    for _ in range(30):
        page.keyboard.press("Shift+Tab")
        if approve.evaluate("(button) => button === document.activeElement"):
            break
    expect(approve).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_text("It is cancelled.")).to_be_visible()
    expect(_box(page)).to_be_focused()


def test_a_second_tab_follows_the_run_and_a_reload_keeps_it(
    page: Page, server: str
) -> None:
    address = f"{server}/?user=tabs"
    page.goto(address)
    _say(page, "Write a lot")
    expect(page.get_by_text("word word").first).to_be_visible()
    second = page.context.new_page()
    second.goto(address)
    # While the agent works, the name of the button says so too
    second.get_by_role("button", name=re.compile("^Write a lot")).click()
    page.reload()
    for tab in (page, second):
        expect(tab.get_by_text("The end.")).to_be_visible(timeout=20_000)
        expect(tab.get_by_text("Write a lot").last).to_be_visible()


def test_stop_from_the_second_tab(page: Page, server: str) -> None:
    address = f"{server}/?user=stop"
    page.goto(address)
    _say(page, "Write a lot")
    expect(page.get_by_text("word word").first).to_be_visible()
    second = page.context.new_page()
    second.goto(address)
    # While the agent works, the name of the button says so too
    second.get_by_role("button", name=re.compile("^Write a lot")).click()
    second.get_by_role("button", name="Stop", exact=True).click()
    for tab in (page, second):
        expect(tab.get_by_role("button", name="Stop", exact=True)).to_have_count(0)
        expect(tab.get_by_text("The end.")).to_have_count(0)


def test_escape_in_a_list_leaves_the_popup_open(page: Page, server: str) -> None:
    page.goto(f"{server}/popup")
    _say(page, "Hello")
    expect(page.get_by_text("You said: Hello")).to_be_visible()
    page.get_by_role(
        "button", name=re.compile("conversations", re.IGNORECASE)
    ).first.click()
    # At once, before the focus has gone into the list
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    expect(_box(page)).to_be_visible()
    _box(page).focus()
    page.keyboard.press("Escape")
    expect(_box(page)).to_be_hidden()


def test_a_carousel_moves_with_its_buttons_and_with_the_keyboard(
    page: Page, server: str
) -> None:
    page.set_viewport_size({"width": 330, "height": 700})
    page.goto(f"{server}/widget/carousel")
    row = page.locator(".agk-slides")
    last = page.get_by_role("listitem").last
    expect(last).not_to_be_in_viewport(ratio=0.9)
    # At the start, the button to the left goes to the end, and the one to the right back
    left, right = page.locator(".agk-slide-buttons button").all()
    left.click()
    expect(last).to_be_in_viewport(ratio=0.9)
    right.click()
    expect(last).not_to_be_in_viewport(ratio=0.9)
    # The keyboard reaches the row, moves it, and goes on to the buttons in the cards
    row.focus()
    for _ in range(12):
        page.keyboard.press("ArrowRight")
    expect(last).to_be_in_viewport(ratio=0.9)
    row.focus()
    page.keyboard.press("Tab")
    expect(page.get_by_role("listitem").first.get_by_role("button")).to_be_focused()


@pytest.mark.parametrize("system", ["light", "dark"])
def test_the_button_for_light_and_dark_is_remembered(
    page: Page, server: str, system: Literal["light", "dark"]
) -> None:
    page.emulate_media(color_scheme=system)
    page.goto(f"{server}/mode")
    is_dark = re.compile("body--dark")
    body, button = page.locator("body"), page.get_by_role("button")
    # It follows the system until the first click
    for turn in range(3):
        if (system == "dark") == (turn % 2 == 0):
            expect(body).to_have_class(is_dark)
        else:
            expect(body).not_to_have_class(is_dark)
        # One of the two signs shows
        expect(button.locator(".q-icon:visible")).to_have_count(1)
        button.click()
    page.wait_for_timeout(200)
    page.reload()
    if system == "dark":
        expect(body).not_to_have_class(is_dark)
    else:
        expect(body).to_have_class(is_dark)


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_the_chat_fits_the_window(page: Page, server: str, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 700})
    page.goto(f"{server}/?user=wide{width}")
    _say(page, "List the orders")
    expect(page.get_by_text("Here they are.")).to_be_visible()
    assert not _is_wider(page, "html")
    # The message box is in the window, however long the conversation is
    box = _box(page).bounding_box()
    assert box is not None
    assert box["y"] + box["height"] <= 700
    # The answer that has just come is in sight
    expect(page.get_by_text("Here they are.")).to_be_in_viewport()


@pytest.mark.parametrize("dark", ["false", "true"], ids=["light", "dark"])
@pytest.mark.parametrize("name", [info.name for info in list_widgets()])
def test_a_widget_fits_a_narrow_card(
    page: Page, server: str, name: str, dark: str
) -> None:
    page.set_viewport_size({"width": 360, "height": 900})
    page.goto(f"{server}/widget/{name}?dark={dark}")
    place = page.locator("#place .agk-card, #place .agk").first
    expect(place).to_be_visible()
    size = place.bounding_box()
    assert size is not None
    assert size["height"] > 10, "nothing is drawn"
    assert not _is_wider(page, "html")


def test_the_names_on_a_map_do_not_cover_each_other(page: Page, server: str) -> None:
    """The first of the near places keeps its name, and a closer look shows more."""
    page.goto(f"{server}/map")
    names = page.locator(".leaflet-tooltip")
    expect(names).to_have_count(5)
    seen = page.locator(".leaflet-tooltip:visible")
    expect(seen).to_have_text(["Stop 0 of the van", "Warehouse"])
    # The list has every name
    expect(page.locator(".agk-place-name")).to_have_count(5)
    page.locator(".agk-map").focus()
    for _ in range(7):
        page.keyboard.press("+")
        page.wait_for_timeout(400)
    expect(seen).to_have_count(5)
