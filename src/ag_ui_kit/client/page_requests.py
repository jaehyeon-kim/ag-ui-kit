"""What a page of the agent may give to the chat: files, words for the model and its own state.

A page is code of somebody else, so each request is read here and refused when it breaks a
limit. The requests are those of MCP Apps. `ui/set-view-state` and `ui/download-file` follow its
draft, which can still change.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any
from urllib.parse import unquote, urlsplit

from ag_ui_kit.client.errors import PageError
from ag_ui_kit.client.items import Attachment
from ag_ui_kit.client.json_text import is_too_deep, replace_halves
from ag_ui_kit.config import MAX_PAGE_FILES, MAX_PAGE_TEXT, MAX_VIEW_STATE

# Signs that Python calls printable and that nobody sees. A message could carry words in them.
_UNSEEN = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0e\uffa0"
    "\U000e0100-\U000e01ef]"
)
# This one makes a picture of the sign before it, so it stays behind one that is seen
_EMOJI_SIGN = re.compile("(?:^|(?<=[\\s\ufe0f]))\ufe0f+")


def visible_text(text: str) -> str:
    """Return the part of a text that the user can see, without empty lines.

    Args:
        text: The text of a page.

    Returns:
        The text that may reach the agent.
    """
    # What the user cannot see, the agent does not get
    text = "".join(sign for sign in text if sign.isprintable() or sign == "\n")
    text = _EMOJI_SIGN.sub("", _UNSEEN.sub("", text))
    # Empty lines would push the end of a text out of the sight of the user
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def context_of(params: dict[str, Any]) -> str:
    """Read what a page tells the model with `ui/update-model-context`.

    Args:
        params: The parameters of the request.

    Returns:
        The text that the user sees and the agent gets, empty to take the last one back.

    Raises:
        PageError: It holds something else than text and data, or too much.
    """
    content = params.get("content")
    if not isinstance(content, list | None):
        raise PageError("content is a list")
    texts = []
    for part in content or []:
        if not isinstance(part, dict) or part.get("type") != "text":
            raise PageError("the chat takes text only")
        texts.append(str(part.get("text", "")))
    data = params.get("structuredContent")
    if not isinstance(data, dict | None):
        raise PageError("structuredContent is an object")
    if data:
        texts.append(json.dumps(data, ensure_ascii=False))
    text = visible_text("\n".join(texts))
    if len(text) > MAX_PAGE_TEXT:
        raise PageError(f"the text has more than {MAX_PAGE_TEXT} characters, the limit")
    return text


def state_of(params: dict[str, Any]) -> dict[str, Any] | None:
    """Read the state that a page keeps with `ui/set-view-state`.

    Args:
        params: The parameters of the request.

    Returns:
        The state, or None to forget it.

    Raises:
        PageError: It is no object, or it is too large.
    """
    state = params.get("state")
    if "state" not in params or not isinstance(state, dict | None):
        raise PageError("the state is an object or null")
    text = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    # The browser measures it as the draft says. Python writes some numbers a little longer.
    size = len(text.encode("utf-8", "surrogatepass"))
    if size > MAX_VIEW_STATE * 2 or is_too_deep(text):
        raise PageError(f"the state has more than {MAX_VIEW_STATE} bytes, the limit")
    return replace_halves(state)  # type: ignore[no-any-return]


def download_of(params: dict[str, Any]) -> tuple[list[Attachment], str]:
    """Read what a page wants the user to save with `ui/download-file`.

    Args:
        params: The parameters of the request.

    Returns:
        The files, or no file and the address of one on the web.

    Raises:
        PageError: There is nothing to save, too much of it, or it cannot be read.
    """
    contents = params.get("contents")
    if not isinstance(contents, list) or not contents:
        raise PageError("contents is a list with a file")
    if len(contents) > MAX_PAGE_FILES:
        raise PageError(f"there are more than {MAX_PAGE_FILES} files, the limit")
    parts = [part if isinstance(part, dict) else {} for part in contents]
    if len(parts) == 1 and parts[0].get("type") == "resource_link":
        return [], str(parts[0].get("uri", ""))
    return [_file(part) for part in parts], ""


def _file(part: dict[str, Any]) -> Attachment:
    """Read a file that the page has made."""
    resource = part.get("resource")
    if part.get("type") != "resource" or not isinstance(resource, dict):
        raise PageError("a file is a resource with its content, or one link alone")
    text, blob = resource.get("text"), resource.get("blob")
    if isinstance(text, str):
        data = replace_halves(text).encode()
    elif isinstance(blob, str):
        try:
            data = base64.b64decode(blob, validate=True)
        except ValueError as error:
            raise PageError("the blob of the file is not base64") from error
    else:
        raise PageError("the file has neither text nor blob")
    try:
        path = unquote(urlsplit(str(resource.get("uri", ""))).path)
    except ValueError:
        path = ""
    # The attachment takes the folder and every sign that hides something out of the name
    name = visible_text(path.rstrip("/"))
    # Never the type of the page, with which a browser might open the file
    return Attachment(name=name, media_type="application/octet-stream", data=data)
