"""The environment variables of an app, and what of them no log may show.

An app is a program of somebody else. It sees the entries of `env` in its `app.yaml`, and no
key and no other setting of the gallery.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from urllib.parse import unquote, urlsplit

from ag_ui_kit.gallery.spec import AppSpec

OLLAMA = "http://127.0.0.1:11434/v1"
"""Ollama on this computer. The image sets `OLLAMA_BASE_URL` to that of its host."""
# What a program needs to run at all, and to reach the internet
_ALWAYS = frozenset(
    {
        "ALL_PROXY",
        "APPDATA",
        "COMSPEC",
        "HOME",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "LANG",
        "LOCALAPPDATA",
        "NO_PROXY",
        "NUMBER_OF_PROCESSORS",
        "PATH",
        "PATHEXT",
        "PROCESSOR_ARCHITECTURE",
        "PROGRAMDATA",
        "REQUESTS_CA_BUNDLE",
        "SSL_CERT_DIR",
        "SSL_CERT_FILE",
        "SYSTEMDRIVE",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "TZ",
        "USER",
        "USERNAME",
        "USERPROFILE",
        "WINDIR",
    }
)
# Providers whose key has another name than PROVIDER_API_KEY, by the name of Pydantic AI
_KEYS = {
    "cohere": "CO_API_KEY",
    "gateway": "PYDANTIC_AI_GATEWAY_API_KEY",
    "google": "GOOGLE_API_KEY",
    "google-gla": "GOOGLE_API_KEY",
    "openai-chat": "OPENAI_API_KEY",
    "openai-responses": "OPENAI_API_KEY",
}
# What the client of a provider reads the address of another server from
_ADDRESSES = {
    "anthropic": "ANTHROPIC_BASE_URL",
    "cohere": "CO_BASE_URL",
    "groq": "GROQ_BASE_URL",
    "ollama": "OLLAMA_BASE_URL",
    "openai": "OPENAI_BASE_URL",
    "openai-chat": "OPENAI_BASE_URL",
    "openai-responses": "OPENAI_BASE_URL",
}
# An app with one of these does not start without its key
_NEED_A_KEY = frozenset(
    {
        *_KEYS,
        "anthropic",
        "cerebras",
        "deepseek",
        "groq",
        "mistral",
        "openai",
        "openrouter",
        "xai",
    }
)
_OF_THE_LOGIN = frozenset(
    {
        "AG_UI_KIT_ALLOW_NO_LOGIN",
        "AG_UI_KIT_PASSWORD",
        "AG_UI_KIT_USER",
        "AG_UI_KIT_USERS",
        "AG_UI_KIT_USER_HEADER",
    }
)
_IS_SECRET = re.compile(r"KEY|PASSWORD|PASSWD|SECRET|TOKEN|CREDENTIAL", re.IGNORECASE)
_LOGIN = re.compile(r"(\w+://[^\s:/@]*):[^\s/@]+@")
_SHORTEST = 6
"""A shorter value is a word that a log also holds for other reasons."""


def provider_of(model: str | None) -> str:
    """Return the provider of a model.

    Args:
        model: The model of an app, such as `ollama:qwen3.5:4b`.

    Returns:
        The part before the first colon, or an empty text without one.
    """
    provider, colon, _ = (model or "").partition(":")
    # `gateway/anthropic:...` goes through the gateway, whose key is the one that counts
    return provider.strip().lower().partition("/")[0] if colon else ""


def key_of(model: str | None) -> str | None:
    """Return the variable from which the client of a model reads its key.

    Args:
        model: The model of an app.

    Returns:
        The variable, such as `ANTHROPIC_API_KEY`, or None for a model without a
            provider.
    """
    provider = provider_of(model)
    if not provider:
        return None
    plain = re.sub(r"[^A-Z0-9]+", "_", provider.upper())
    return _KEYS.get(provider, f"{plain}_API_KEY")


def needs_key(spec: AppSpec) -> bool:
    """Tell whether an app cannot start, because its `app.yaml` holds no `llm_api_key`.

    A provider that this package does not know may need no key, so it is not checked.

    Args:
        spec: The app.

    Returns:
        Whether the key is missing.
    """
    return provider_of(spec.model) in _NEED_A_KEY and spec.api_key is None


def plain_variables(given: Mapping[str, str]) -> dict[str, str]:
    """Return the variables that each program gets, and that hold no secret.

    Args:
        given: The variables of the gallery.

    Returns:
        The variables.
    """
    found = {
        name: value
        for name, value in given.items()
        if name.upper() in _ALWAYS or name.upper().startswith("LC_")
    }
    # Without these, a log misses the last lines, and Windows writes another character set
    return found | {"PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}


def ollama_address(given: Mapping[str, str], spec: AppSpec | None = None) -> str:
    """Return the address of Ollama, with the path of its OpenAI interface.

    Args:
        given: The variables of the gallery.
        spec: The app, whose `llm_base_url` comes first.

    Returns:
        The address.
    """
    if spec is not None and spec.base_url:
        return spec.base_url
    return given.get("LLM_BASE_URL") or given.get("OLLAMA_BASE_URL") or OLLAMA


def without_login(address: str) -> str:
    """Return an address without the user and the password in it.

    Args:
        address: The address.

    Returns:
        The address for a page or a log.
    """
    return re.sub(r"//[^/]*@", "//", address)


def variables_of(
    spec: AppSpec, given: Mapping[str, str], *, is_example: bool = False
) -> dict[str, str]:
    """Return the variables of an app, without its ports.

    Args:
        spec: The app.
        given: The variables of the gallery.
        is_example: Whether the app is a part of the image. Nobody can edit its `app.yaml`
            there, so a variable of the gallery comes before the entry of the same name.
            Its model and the key of its model stay as they are.

    Returns:
        The variables.
    """
    own = {name: value.get_secret_value() for name, value in spec.env.items()}
    if is_example:
        own |= {
            name: given[name]
            for name in own
            if given.get(name) and not name.startswith("LLM_")
        }
    # The client of the provider reads the key and the address under names of its own
    provider, of_client = provider_of(spec.model), {}
    if (name := key_of(spec.model)) and spec.api_key:
        of_client[name] = spec.api_key
    if (name := _ADDRESSES.get(provider)) and spec.base_url:
        of_client[name] = spec.base_url
    elif provider == "ollama":
        of_client["OLLAMA_BASE_URL"] = ollama_address(given)
    return plain_variables(given) | {"AG_UI_KIT_GALLERY": "true"} | of_client | own


def variables_of_chat(
    agent: str, given: Mapping[str, str], *, has_login: bool
) -> dict[str, str]:
    """Return the variables of `ag-ui-kit serve`, without its port.

    It runs behind the gallery, which has asked for the login and names the user.

    Args:
        agent: The address of the agent.
        given: The variables of the gallery, which can set the colours or a header too.
        has_login: Whether the gallery has a login.

    Returns:
        The variables.
    """
    found = plain_variables(given) | {
        name: value
        for name, value in given.items()
        if name.startswith("AG_UI_KIT_")
        and not name.startswith("AG_UI_KIT_GALLERY")
        and name not in _OF_THE_LOGIN
    }
    found |= {"AG_UI_KIT_AGENT": agent, "AG_UI_KIT_HOST": "127.0.0.1"}
    if has_login:
        found["AG_UI_KIT_USER_HEADER"] = "X-Forwarded-User"
        found["FORWARDED_ALLOW_IPS"] = "127.0.0.1"
    else:
        # The gallery has checked who may come without a login
        found["AG_UI_KIT_ALLOW_NO_LOGIN"] = "true"
    return found


def variables_of_made_chat(
    spec: AppSpec, given: Mapping[str, str], *, has_login: bool
) -> dict[str, str]:
    """Return the variables of the chat that the gallery makes for an agent elsewhere.

    Its look and its headers come from `app.yaml`, and none from the gallery.

    Args:
        spec: The app.
        given: The variables of the gallery.
        has_login: Whether the gallery has a login.

    Returns:
        The variables.
    """
    kept = {
        name: value
        for name, value in given.items()
        if not name.startswith("AG_UI_KIT_")
    }
    found = variables_of_chat(spec.agent, kept, has_login=has_login)
    found |= {
        "AG_UI_KIT_TITLE": spec.title,
        # In the folder of the app, so that a delete of the app removes it
        "AG_UI_KIT_CONVERSATIONS": "conversations.db",
    }
    if spec.logo:
        found["AG_UI_KIT_LOGO"] = spec.logo
    for name, colors in (("COLORS", spec.colors), ("DARK_COLORS", spec.dark_colors)):
        if colors:
            found[f"AG_UI_KIT_{name}"] = ",".join(
                f"{role}={color}" for role, color in colors.items()
            )
    if spec.headers:
        found["AG_UI_KIT_HEADERS"] = "\n".join(
            f"{name}: {value.get_secret_value()}"
            for name, value in spec.headers.items()
        )
    return found


class Censor:
    """Takes the keys and the passwords out of a line that a program has written."""

    def __init__(self, variables: Mapping[str, str]) -> None:
        """Note the values that no log may hold.

        Args:
            variables: The variables of the program.
        """
        # Each line of a value, because a log is cleaned line by line
        found = {
            line.strip()
            for name, value in variables.items()
            if _IS_SECRET.search(name)
            for line in value.splitlines()
        }
        # The value of a header, and the token in it without the word before
        for line in variables.get("AG_UI_KIT_HEADERS", "").splitlines():
            value = line.partition(":")[2].strip()
            found |= {value, value.rpartition(" ")[2]}
        for value in variables.values():
            try:
                password = urlsplit(value).password if "://" in value else None
            except ValueError:
                password = None
            # In an address, a special character is written as %40 for example
            found |= {password or "", unquote(password or "")}
        # The word is the password of a local PostgreSQL, and a part of many messages
        found.discard("password")
        self._secrets = sorted(
            (one for one in found if len(one) >= _SHORTEST), key=len, reverse=True
        )

    def clean(self, line: str) -> str:
        """Return a line without them.

        Args:
            line: The line.

        Returns:
            The line, with `***` in each place.
        """
        # Before the values, because a password can also be a part of the address
        line = _LOGIN.sub(r"\1:***@", line)
        for secret in self._secrets:
            line = line.replace(secret, "***")
        return line
