"""The environment variables of an app, and what of them no log may show.

An app is a program of somebody else. It sees the variables that its `app.yaml` names, the key
of its own model, and no other variable of the gallery.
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
    """Return the variable with the key that a model needs.

    Args:
        model: The model of an app.

    Returns:
        The variable, such as `ANTHROPIC_API_KEY`, or None for a model without one.
    """
    provider = provider_of(model)
    if not provider or provider == "ollama":
        return None
    plain = re.sub(r"[^A-Z0-9]+", "_", provider.upper())
    return _KEYS.get(provider, f"{plain}_API_KEY")


def missing_key(spec: AppSpec, given: Mapping[str, str]) -> str | None:
    """Return the variable that an app cannot start without, when nobody has set it.

    A provider that this package does not know may need no key, so it is not checked.

    Args:
        spec: The app.
        given: The variables of the gallery.

    Returns:
        The name of the variable, or None.
    """
    name = key_of(spec.model)
    if name is None or provider_of(spec.model) not in _NEED_A_KEY or given.get(name):
        return None
    return name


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


def ollama_address(given: Mapping[str, str]) -> str:
    """Return the address of Ollama, with the path of its OpenAI interface.

    Args:
        given: The variables of the gallery.

    Returns:
        The address.
    """
    return given.get("LLM_BASE_URL") or given.get("OLLAMA_BASE_URL") or OLLAMA


def ollama_key(given: Mapping[str, str]) -> str | None:
    """Return the key of an Ollama that asks for one, or None.

    Args:
        given: The variables of the gallery.
    """
    return given.get("LLM_API_KEY") or given.get("OLLAMA_API_KEY") or None


def without_login(address: str) -> str:
    """Return an address without the user and the password in it.

    Args:
        address: The address.

    Returns:
        The address for a page or a log.
    """
    return re.sub(r"//[^/]*@", "//", address)


def variables_of(spec: AppSpec, given: Mapping[str, str]) -> dict[str, str]:
    """Return the variables of an app, without its ports.

    Args:
        spec: The app.
        given: The variables of the gallery.

    Returns:
        The variables.
    """
    found = plain_variables(given) | {"AG_UI_KIT_GALLERY": "true"}
    names = [*spec.variables, key_of(spec.model)]
    found |= {name: given[name] for name in names if name and name in given}
    if spec.model:
        found["LLM_MODEL"] = spec.model
    if provider_of(spec.model) == "ollama":
        found["OLLAMA_BASE_URL"] = ollama_address(given)
        if key := ollama_key(given):
            found["OLLAMA_API_KEY"] = key
    return found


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
