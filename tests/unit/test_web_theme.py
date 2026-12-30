"""Tests of the look of the web channel: the styles, `web.Theme` and `web.Brand`."""

import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import user_simulation

from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import say
from ag_ui_kit.web import theme as styles
from ag_ui_kit.web.brand import favicon

CSS = Path(styles.__file__).with_name("chat.css").read_text(encoding="utf-8")
GROUNDS = ("page", "surface", "quiet")


@pytest.fixture
def logo(tmp_path: Path) -> Path:
    """Return the file of a small logo, beside a file that must stay private."""
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    file = tmp_path / "logo.svg"
    file.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    return file


_GREY = web.Colors(
    **dict.fromkeys(("page", "surface", "quiet"), "#777777"),
    **dict.fromkeys(("text", "muted", "primary"), "#000000"),
)


async def _root(**options: Any) -> ui.element:
    """Open a chat, and return its outermost element."""
    async with user_simulation(
        lambda: web.chat(ScriptedAgent([say("Hello.")]), **options)
    ) as user:
        await user.open("/")
        with user:
            (root,) = [e for e in ElementFilter() if "agk-chat" in e.classes]
        return root


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize(
    "theme",
    [
        web.Theme(),
        web.Theme(light=web.Colors(primary="#ffe100", warning="#ffcc00")),
        web.Theme(dark=web.Colors(primary="#101030", danger="#400000")),
    ],
    ids=["default", "bright", "dark"],
)
def test_every_text_can_be_read(theme: web.Theme, mode: Any) -> None:
    """Each colour that a text has reaches the contrast of WCAG 2.2 on each ground."""
    colors = theme.colors(mode)
    for role in ("text", "muted", "accent", "success", "warning", "danger"):
        for ground in GROUNDS:
            assert styles.contrast(colors[role], colors[ground]) >= 4.5, (role, ground)
    for role in ("success", "warning", "danger"):
        tint = styles.mix(colors[role], colors["surface"], 0.12)
        assert styles.contrast(colors[role], tint) >= 4.5, role
    assert styles.contrast(colors["on-primary"], colors["primary"]) >= 4.5


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_border_of_a_control_can_be_seen(mode: Any) -> None:
    """The border of a box in a card reaches the 3 to 1 of WCAG 2.2, 1.4.11.

    A button and the message box are known by their own text, so theirs may be lighter.
    """
    assert re.search(
        r"\.agk-input \.q-field__control::before \{\s*border: 1px solid var\(--agk-control\)",
        CSS,
    )
    colors = web.Theme().colors(mode)
    for ground in ("page", "surface"):
        assert styles.contrast(colors["control"], colors[ground]) >= 3


def test_the_styles_hold_the_colours_that_the_theme_computes() -> None:
    """The default theme needs no variable, so chat.css and theme.py agree."""
    assert web.Theme().variables() == {}


def test_a_light_colour_gives_a_readable_dark_one() -> None:
    """The primary colour of the light mode serves the dark one, with links in a shade."""
    theme = web.Theme(light=web.Colors(primary="#0f766e"))
    dark = theme.colors("dark")
    assert dark["primary"] == "#0f766e"
    assert dark["accent"] != "#0f766e"


def test_no_style_reaches_outside_the_chat() -> None:
    """Each selector names a class of the chat, and each animation has its prefix."""
    text = re.sub(r"/\*.*?\*/", "", CSS, flags=re.DOTALL)
    names = re.findall(r"@keyframes (\S+)", text)
    # The steps of an animation, such as `from` and `50%`, are not selectors
    rules = re.sub(r"@keyframes [^{]+\{(?:[^{}]*\{[^{}]*\})*\s*\}", "", text)
    assert "@keyframes" not in rules
    selectors = re.findall(r"([^{};]+)\{", rules)
    assert len(selectors) > 100
    for selector in selectors:
        if not selector.strip().startswith("@"):
            for part in re.split(r",(?![^(]*\))", selector):
                assert ".agk" in part, part
    assert names
    assert all(name.startswith("agk-") for name in names)


async def test_each_setting_reaches_the_chat(logo: Path) -> None:
    """The theme and the brand become variables and classes of the chat alone."""
    root = await _root(
        theme=web.Theme(
            light=web.Colors(primary="#0f766e"),
            mode="dark",
            font="Inter, sans-serif",
            mono_font="Fira Code",
            radius=4,
        ),
        brand=web.Brand(logo=logo, assistant="SA", user=logo),
    )
    assert {"agk-dark", "agk-with-assistant", "agk-with-user"} <= set(root.classes)
    assert root.style["--agk-light-primary"] == "#0f766e"
    assert root.style["--agk-font"] == "Inter, sans-serif"
    assert root.style["--agk-mono-font"] == "Fira Code"
    assert root.style["--agk-radius"] == "4px"
    assert root.style["--agk-assistant-text"] == '"SA"'
    assert root.style["--agk-user-picture"].startswith('url("/')
    logos = [e for e in root.descendants() if "agk-logo" in e.classes]
    assert len({e.props["src"] for e in logos}) == 1


@pytest.mark.parametrize("icon", ["S", "SA", "A&B", "🛒", "🇰🇷", "👩‍💻"])
def test_an_icon_may_be_a_text(icon: str, logo: Path) -> None:
    """NiceGUI takes a text of several characters only as a drawing."""
    drawing = favicon(web.Brand(icon=icon))
    assert isinstance(drawing, str)
    assert "".join(ElementTree.fromstring(drawing).itertext()) == icon
    assert favicon(web.Brand(icon=logo)) == logo


def test_a_page_has_the_icon_of_the_package_unless_it_names_another() -> None:
    """The default stands in the tab, and None takes it away."""
    own = favicon(web.Brand())
    assert isinstance(own, Path)
    assert own.read_bytes().startswith(b"\x89PNG")
    assert favicon() == own
    # NiceGUI shows its own icon when it gets none
    assert favicon(web.Brand(logo=None, icon=None)) == "data:,"


async def test_a_page_of_an_application_draws_the_logo(logo: Path) -> None:
    """`draw_logo` needs no chat, and takes the logo of a brand."""

    def page() -> None:
        web.draw_logo()
        web.draw_logo(web.Brand(logo=logo))

    async with user_simulation(page) as user:
        await user.open("/")
        with user:
            logos = [e for e in ElementFilter() if "agk-logo" in e.classes]
        assert len({e.props["src"] for e in logos}) == 2


async def test_pictures_follow_the_path_of_a_proxy(logo: Path) -> None:
    """A proxy can serve the chat below a path, which the browser needs in each address."""
    brand = web.Brand(logo=logo, assistant=logo)
    async with user_simulation(
        lambda: web.chat(ScriptedAgent([]), brand=brand)
    ) as user:
        user.http_client.headers["X-Forwarded-Prefix"] = "/apps/shop"
        await user.open("/")
        with user:
            elements = list(ElementFilter())
        (picture, *_) = [e for e in elements if "agk-logo" in e.classes]
        assert picture.props["src"].startswith("/apps/shop/")
        styles = [e.style.get("--agk-assistant-picture", "") for e in elements]
        assert next(s for s in styles if s).startswith('url("/apps/shop/')


async def test_only_the_named_file_is_served(logo: Path) -> None:
    """The address of a logo gives the logo, and no other file of its folder."""
    async with user_simulation(
        lambda: web.chat(ScriptedAgent([]), brand=web.Brand(logo=logo))
    ) as user:
        await user.open("/")
        with user:
            (picture, *_) = [e for e in ElementFilter() if "agk-logo" in e.classes]
        address = picture.props["src"]
        assert (await user.http_client.get(address)).text == logo.read_text()
        folder = address.rsplit("/", 1)[0]
        for other in (f"{folder}/secret.txt", f"{address}/../secret.txt"):
            assert (await user.http_client.get(other)).text != "secret"


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: web.Colors(primary="teal"), "primary is 'teal'"),
        (lambda: web.Colors(page="#fff"), "page is '#fff'"),
        (lambda: web.Colors(text="#000000;}*{display:none"), "text is"),
        (lambda: web.Theme(mode="night"), "mode is 'night'"),  # type: ignore[arg-type]
        (lambda: web.Theme(radius=40), "radius is 40"),
        (lambda: web.Theme(radius=True), "radius is True"),
        (
            lambda: web.Theme(light=_GREY),
            "no shade of #000000 can be read on page #777777",
        ),
        (lambda: web.Theme(font="Inter; color: red"), "font is"),
        (lambda: web.Theme(mono_font=" "), "mono_font is"),
        (lambda: web.Theme(css="brand.css"), "css is 'brand.css'"),
        (lambda: web.Theme(css=Path("missing.css")), "no such file"),
        (
            lambda: web.Theme(light=web.Colors(text="#cccccc")),
            "in the light colours, text #cccccc",
        ),
        (lambda: web.Brand(logo="missing.png"), "logo is 'missing.png'"),
        (lambda: web.Brand(logo="javascript:alert(1)"), "logo is"),
        (lambda: web.Brand(logo='https://a.b/x.png"onerror="x'), "logo is"),
        (lambda: web.Brand(user='https://a.b/x.png");}*{}'), "user is"),
        (lambda: web.Brand(user="data:image/svg+xml,<svg onload=x>"), "user is"),
        (lambda: web.Brand(assistant="Shop Assistant"), "assistant is"),
        (lambda: web.Brand(logo=__file__), "Use a file that ends in"),
        (lambda: web.Brand(logo_dark="https://a.b/x.png"), "logo_dark needs logo"),
    ],
)
def test_a_wrong_value_is_refused(make: Any, message: str) -> None:
    """The message names the field, and a value cannot carry a style or a script."""
    with pytest.raises(ValueError, match=re.escape(message)):
        make()


async def test_own_styles_come_after_those_of_the_chat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stylesheet is added as text or as a file, outside the layer of the chat."""
    added: list[str] = []
    original = ui.add_css

    def add_css(css: str) -> None:
        added.append(css)
        original(css)

    monkeypatch.setattr(ui, "add_css", add_css)
    file = tmp_path / "brand.css"
    file.write_text(".agk-title { display: none }", encoding="utf-8")
    await _root(theme=web.Theme(css=file))
    assert added == [CSS, ".agk-title { display: none }"]
    added.clear()
    await _root(theme=web.Theme(css=".agk-card { border: 0 }"))
    assert added == [CSS, ".agk-card { border: 0 }"]


def test_the_names_on_the_page_are_those_of_the_styles() -> None:
    """Every class and variable that the guide promises is in use."""
    guide = Path(__file__).parents[2] / "docs" / "configuration" / "theme-and-icons.md"
    section = guide.read_text(encoding="utf-8").split("## Add a Stylesheet")[1]
    table = section.split("##")[0]
    names = re.findall(r"`(\.agk-[a-z-]+|--agk-[a-z-]+)`", table)
    assert len(names) > 10
    for name in names:
        pattern = re.escape(name) + r"(?![a-z-])"
        assert re.search(pattern, CSS), name


@pytest.mark.parametrize(
    "code",
    [
        "web.draw_card(Card(widgets=[Text(text='Two orders are late.')]))",
        "web.chat(ScriptedAgent([say('Hello.')]))",
    ],
    ids=["card", "chat"],
)
def test_a_script_without_pages_draws_before_nicegui_runs(code: str) -> None:
    """NiceGUI lets a script draw at its top level, before `ui.run()` starts the loop."""
    imports = (
        "from ag_ui_kit import ScriptedAgent, web\n"
        "from ag_ui_kit.client.scripted import say\n"
        "from ag_ui_kit.models import Card, Text\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", imports + code],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr


def test_nothing_moves_for_ever_when_the_user_wants_less_motion() -> None:
    """Each endless animation stands in the rules for reduced motion."""
    still = "".join(
        re.findall(
            r"prefers-reduced-motion: reduce\).*?animation: none", CSS, re.DOTALL
        )
    )
    moving = re.findall(r"([^{}]+)\{[^{}]*animation:[^;]*infinite", CSS)
    assert moving
    for rule in moving:
        name = re.findall(r"\.agk-[a-z-]+", rule)[0]
        assert name in still, rule


def test_a_wide_popup_stays_in_a_small_window() -> None:
    (rule,) = re.findall(r"\.agk-panel-popup \{\s+right[^}]+", CSS)
    assert "width: min(calc(100vw - 40px)" in rule
