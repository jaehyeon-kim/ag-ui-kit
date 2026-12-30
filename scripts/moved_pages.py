"""The former addresses of the site, and the pages that open the new ones.

A released package, an old post or a search result can hold any address that the site once
had. `gen_pages.py` writes a page at each of them, which leads to the new address and keeps
the heading after the `#`. A page that moves again gets one entry for each former address,
so that no redirect leads to another one.
"""

import json
import posixpath
import re
from pathlib import Path

import widget_pages

REPO = Path(__file__).resolve().parent.parent
API = REPO / "docs" / "reference" / "api"

MOVED_PAGES = {
    # 0.5.0
    "guides/your-own-style": "configuration/theme-and-icons",
    "examples/shop-assistant": "examples/support-desk",
    "examples/simulation-agent": "examples/warehouse-operations",
    "examples/shop-operations": "examples/warehouse-operations",
    "examples/local-services-agent": "examples",
    # After 0.5.0, a page's folder is its place in the menu
    "getting-started": "get-started/first-chat",
    "chat-components": "components/chat",
    "api": "reference/api",
    "guides/theme-and-layout": "configuration/theme-and-icons",
    "guides/run-in-docker": "server/docker",
    "guides/connect-an-agent": "guides/agents/connect-an-agent",
    "guides/shared-state": "guides/agents/shared-state",
    "guides/approvals": "guides/agents/approvals",
    "guides/front-end-tools": "guides/agents/front-end-tools",
    "guides/several-agents": "guides/agents/several-agents",
    "guides/cards-and-widgets": "guides/results-and-interfaces/cards-and-widgets",
    "guides/agent-interfaces": "guides/results-and-interfaces/agent-interfaces",
    "guides/widget-catalog": "guides/results-and-interfaces/widget-catalog",
    "guides/catalog-functions": "guides/results-and-interfaces/catalog-functions",
    "guides/agent-pages": "guides/results-and-interfaces/agent-pages",
    "guides/web-channel": "guides/chat-features/web-channel",
    "guides/terminal-channel": "guides/chat-features/terminal-channel",
    "guides/conversations": "guides/chat-features/conversations",
    "guides/attachments": "guides/chat-features/attachments",
    "guides/inspector": "guides/debug-and-test/inspector",
    "guides/test-an-interface": "guides/debug-and-test/test-an-interface",
}
"""The address of each page that moved, and that of the page in its place."""

MOVED_HEADINGS = {
    "getting-started": {
        "install": "get-started/installation#install",
        "choose-a-channel": "get-started/installation#choose-a-channel",
    },
    "guides/theme-and-layout": {
        "add-a-logo": "configuration/theme-and-icons#logo-and-icons",
    },
    "guides/run-in-docker": {
        "ask-for-a-login": "server/login-and-https",
        "https": "server/login-and-https#https",
        "login-proxy": "server/login-and-https#login-proxy",
        "settings": "server/settings",
        "keep-and-remove-conversations": "server/backup-and-upgrade",
        "serve-without-docker": "server#serve-without-docker",
        "runnable-example": "server/docker#full-files",
    },
    "guides/terminal-channel": {
        "ask-from-a-script": "cli/ask",
        "theme-and-styles": "configuration/theme-and-icons#theme-of-the-terminal",
        "your-own-style": "configuration/theme-and-icons#theme-of-the-terminal",
    },
    "api": {
        "client": "reference/api/client",
        "items": "reference/api/items",
        "cards": "reference/api/cards",
        "channels": "reference/api/channels",
        "web": "reference/api/web",
        "terminal": "reference/api/terminal",
        "scripted-agents": "reference/api/scripted",
        "errors": "reference/api/client#errors",
    },
}
"""The headings that did not move with their page, by the former address of the page. Any
other heading is on the new page under the same name."""


def api_names() -> dict[str, str]:
    """
    Find the page of each entry of the Python API.

    Returns:
        dict[str, str]: The address of the page, by the full name of the class or function.
    """
    found = {}
    for page in sorted(API.glob("*.md")):
        text = page.read_text(encoding="utf-8")
        for name in re.findall(r"(?m)^::: (\S+)$", text):
            found[name] = f"reference/api/{page.stem}"
    return found


def moves() -> dict[str, str]:
    """
    Name every former address.

    Returns:
        dict[str, str]: The address of the page that took its place, by the former one.
    """
    section = widget_pages.SECTION
    widgets = {}
    for page in widget_pages.pages():
        new = page.removesuffix("index.md").removesuffix(".md").rstrip("/")
        widgets["widgets" + new.removeprefix(section)] = new
    return MOVED_PAGES | widgets


def _path(old: str, new: str) -> str:
    """Write the way from the folder of a former page to a new address."""
    page, sign, heading = new.partition("#")
    return f"{posixpath.relpath(page, old)}/{sign}{heading}"


def redirect(old: str, new: str) -> str:
    """
    Write the page that sends a reader of a former address to the new one.

    Args:
        old (str): The former address, from the root of the site.
        new (str): The new address, from the root of the site.

    Returns:
        str: The HTML of the page.
    """
    headings = dict(MOVED_HEADINGS.get(old, {}))
    if old == "api":
        headings |= {name: f"{page}#{name}" for name, page in api_names().items()}
    moved = json.dumps({name: _path(old, to) for name, to in headings.items()})
    target = _path(old, new)
    # The server does not see what follows the #, so a script passes it on. A method has the
    # name of its class and a dot in front, and is on the page of the class
    script = (
        f"var moved = {moved}; "
        "var heading = decodeURIComponent(location.hash.slice(1)); var name = heading; "
        "while (name && !moved[name]) {"
        ' name = name.slice(0, Math.max(name.lastIndexOf("."), 0)); } '
        f'location.replace(!name ? "{target}" + location.hash : name === heading ? '
        'moved[name] : moved[name].split("#")[0] + location.hash);'
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        "<title>This page moved</title>"
        f'<link rel="canonical" href="{target}">'
        f"<script>{script}</script>"
        f'<noscript><meta http-equiv="refresh" content="0; url={target}"></noscript>'
        f'</head><body><a href="{target}">This page moved here.</a></body></html>\n'
    )


def pages() -> dict[str, str]:
    """
    Write the page of every former address.

    Returns:
        dict[str, str]: The HTML, by the path in the site.
    """
    return {f"{old}/index.html": redirect(old, new) for old, new in moves().items()}
