"""The calls between a card and an agent: functions of either side that the other one names.

A2UI 1.0 has a message for each direction and for its answer. AG-UI has no place for the ones
that go to the agent, so they are messages of the user that the chat does not show, as the
message about a pressed button is.
"""

from __future__ import annotations

import inspect
import json
import logging
import re
from collections.abc import Callable, Iterable, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from ag_ui_kit.client.a2ui_values import (
    InterfaceError,
    Scope,
    UnknownFunctionError,
    Values,
    Work,
    as_words,
)
from ag_ui_kit.client.functions import (
    ArgumentsError,
    AsyncResultError,
    CatalogFunction,
)
from ag_ui_kit.client.json_text import is_too_deep, load_json, replace_halves
from ag_ui_kit.client.patterns import PatternError
from ag_ui_kit.config import MAX_EXPRESSION_DEPTH, MAX_FUNCTION_CALLS

if TYPE_CHECKING:
    from ag_ui_kit.client.catalog import Catalog

_log = logging.getLogger("ag_ui_kit.client")

PREFIX = "A2UI messages:\n"
"""Starts a message with what a card tells the agent, apart from a pressed button."""

CALL = "callRendererFunction"
ANSWER = "agentFunctionResponse"
_VERSION = "1.0"
_MAX_ID = 200
_MAX_WORDS = 500
_ASYNC = "it is async, and only a button can wait for it"
_MISSING: Any = object()
# The place before the id of a call in the JSON of messages. In a text inside it, a backslash
# stands before each quote, and more of them the deeper the text is
_BEFORE_ID = re.compile(r'"functionCallId(\\*)"\s*:\s*\1"')
# A row of backslashes is read once, and not again from each of them
_QUOTE = re.compile(r'(?<!\\)(\\*)"')
_LONGEST_WRITTEN = 20_000


def write_messages(messages: Sequence[dict[str, Any]], shown: str = "") -> str:
    """Write messages of A2UI as the text of a message to the agent.

    Args:
        messages: The messages.
        shown: What the chat shows in its place. Without it, nothing.

    Returns:
        The text.
    """
    content: dict[str, Any] = {"messages": list(messages)}
    if shown:
        content["userMessage"] = shown
    return PREFIX + json.dumps(replace_halves(content), ensure_ascii=False)


def ids_of_calls(text: str) -> set[str]:
    """Find the ids of the calls that messages hold, wherever they stand.

    Args:
        text: The messages as JSON.

    Returns:
        The ids.
    """
    ids = set()
    for found in _BEFORE_ID.finditer(text):
        depth, start = len(found[1]), found.end()
        # A quote in the id has twice as many backslashes, and one more
        end = next(
            (
                quote.end() - 1 - depth
                for quote in _QUOTE.finditer(text, start, start + _LONGEST_WRITTEN)
                if len(quote[1]) % (2 * depth + 2) == depth
            ),
            None,
        )
        if end is None:
            continue
        value = text[start:end]
        try:
            for _ in range((depth + 1).bit_length()):
                value = json.loads(f'"{value}"')
        except ValueError:
            continue
        ids.add(value)
    return ids


def shown_words(content: str) -> str | None:
    """Return what the chat shows for a message with messages of A2UI.

    Args:
        content: The text of a message of the user.

    Returns:
        The words, empty for a message that is not shown, and None for any other message.
    """
    if not content.startswith(PREFIX):
        return None
    text = content.removeprefix(PREFIX)
    try:
        found = None if is_too_deep(text) else load_json(text)
    except ValueError:
        return None
    if not isinstance(found, dict) or not isinstance(found.get("messages"), list):
        return None
    shown = found.get("userMessage")
    return shown if isinstance(shown, str) else ""


def error_message(code: str, message: str, **place: str) -> dict[str, Any]:
    """Write an error for the agent.

    Args:
        code: The code of A2UI.
        message: What is wrong.
        **place: `surfaceId` or `functionCallId`.

    Returns:
        The message.
    """
    return {"version": _VERSION, "error": {"code": code, "message": message, **place}}


def _answer(call_id: str, **result: Any) -> dict[str, Any]:
    """Write the answer to a call of the agent, with `value` or `error`."""
    return {
        "version": _VERSION,
        "rendererFunctionResponse": {"functionCallId": call_id, **result},
    }


def _failure(call_id: str, code: str, message: str) -> dict[str, Any]:
    return _answer(call_id, error={"code": code, "message": message})


class _RefusedError(ValueError):
    """A call of the agent that is answered with an error."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class AgentCall:
    """A function of the agent that a card has called."""

    id: str
    message: dict[str, Any]
    key: str = ""
    """The same for equal calls of a value or a check, empty for a button."""
    widget_id: str = ""
    """The button that was pressed."""
    has_secrets: bool = False
    """Whether a password may be in the arguments."""
    is_sent: bool = False

    def without_secrets(self) -> dict[str, Any]:
        """Return the message as a file may hold it."""
        if not self.has_secrets:
            return self.message
        call = self.message["callAgentFunction"]
        function = {**call["callFunction"], "args": {}}
        return {**self.message, "callAgentFunction": {**call, "callFunction": function}}


@dataclass
class CardCall:
    """A Python function that a pressed button runs."""

    widget_id: str
    surface_id: str
    function: CatalogFunction
    arguments: dict[str, Any]


def _own_function(
    catalog: Catalog | None, name: str, catalog_id: Any
) -> CatalogFunction | None:
    """Return a function of the application, when the catalog is the one of the call."""
    if catalog is None or catalog_id != catalog.id:
        return None
    return catalog.function(name)


@dataclass
class CardCalls:
    """The functions that the interfaces in one place of the chat have called."""

    catalog: Catalog | None = None
    asks_agent: bool = False
    """Whether a value and a check may call a function of the agent."""
    open: dict[str, AgentCall] = field(default_factory=dict)
    """The calls without an answer, by id."""
    closed: dict[str, AgentCall] = field(default_factory=dict)
    """The calls of the last pressed button. The user can ask the agent again, and then the
    answer comes for the same call."""
    answers: dict[str, Any] = field(default_factory=dict)
    """The answers for values and checks, by the key of the call."""
    secret_keys: set[str] = field(default_factory=set)
    """The answers whose key may hold a password, which no file gets."""
    words: dict[str, tuple[str, bool]] = field(default_factory=dict)
    """What stands below a button after its function ran, and whether it is a problem."""
    running: set[str] = field(default_factory=set)
    """The buttons whose Python function runs now."""
    has_waited: bool = False
    """Whether a value lacked the answer of the agent since this was set to False."""
    problems: list[dict[str, Any]] = field(default_factory=list)
    """The errors that the agent has to hear of."""
    errors: list[Exception] = field(default_factory=list)
    """The errors of functions of the application."""
    lost: set[str] = field(default_factory=set)
    """The answers that a broken run left out, which the next run asks for again."""
    _told: set[str] = field(default_factory=set)

    def find(self, name: str, catalog_id: Any) -> CatalogFunction | None:
        """Return a function of the application.

        Args:
            name: Its name.
            catalog_id: The catalog of the call.

        Returns:
            The function, or None when the application has none of this name there.
        """
        return _own_function(self.catalog, name, catalog_id)

    def fail(self, code: str, message: str, **place: str) -> None:
        """Remember an error for the agent, once.

        Args:
            code: The code of A2UI.
            message: What is wrong.
            **place: `surfaceId` or `functionCallId`.
        """
        told = json.dumps([code, message, place])
        if told not in self._told and len(self._told) < MAX_FUNCTION_CALLS:
            self._told.add(told)
            self.problems.append(error_message(code, message[:_MAX_WORDS], **place))

    def reader(
        self,
        surface_id: str,
        catalog_id: Any,
        *,
        is_v1: bool,
        has_secrets: bool,
        asks: bool = True,
    ) -> Callable[[str, dict[str, Any], Any], Any]:
        """Return the function that works out the calls in the values of an interface.

        Args:
            surface_id: The interface.
            catalog_id: Its catalog, for a call that names none.
            is_v1: Whether the agent writes A2UI 1.0, which has functions of the agent.
            has_secrets: Whether the user typed a password into it.
            asks: Whether a new call may go to the agent.

        Returns:
            A function of the name, the arguments and the catalog of a call.
        """

        def read(name: str, arguments: dict[str, Any], named: Any) -> Any:
            catalog = named if isinstance(named, str) else catalog_id
            function = self.find(name, catalog)
            if function is not None:
                return self._run(function, arguments, surface_id)
            if not (self.asks_agent and is_v1 and isinstance(catalog, str)):
                raise UnknownFunctionError(f"the function {name[:80]} is not known")
            return self._ask(name, arguments, catalog, surface_id, has_secrets, asks)

        return read

    def _run(
        self, function: CatalogFunction, arguments: dict[str, Any], surface_id: str
    ) -> Any:
        """Run a function for a value or a check. A failure is told and gives None."""
        reason = ""
        if function.called_by == "agent":
            reason = "only the agent can call it"
        elif function.needs_click:
            reason = "it runs only when the user presses a button"
        elif function.is_async:
            reason = _ASYNC
        if not reason:
            try:
                return function._run_at_once(arguments)
            except AsyncResultError:
                reason = _ASYNC
            except ArgumentsError as error:
                if None in arguments.values():
                    # The data behind the value has not come yet
                    return None
                reason = str(error)
            except Exception as error:  # noqa: BLE001 - code of the application
                _log.warning("the function %s failed", function.name, exc_info=True)
                self.errors.append(error)
                # Its text can repeat a password, which must not get into the file
                reason = type(error).__name__
        self.fail(
            "EXPRESSION_ERROR", f"{function.name}: {reason}", surfaceId=surface_id
        )
        return None

    def _ask(
        self,
        name: str,
        arguments: dict[str, Any],
        catalog_id: str,
        surface_id: str,
        has_secrets: bool,
        asks: bool,
    ) -> Any:
        """Return the answer of the agent, or None and ask for it."""
        key = json.dumps([surface_id, catalog_id, name, arguments], sort_keys=True)
        if key in self.answers:
            return self.answers[key]
        self.has_waited = True
        if asks and not any(call.key == key for call in self.open.values()):
            if len(self.open) >= MAX_FUNCTION_CALLS:
                self.fail(
                    "EXPRESSION_ERROR",
                    f"{name[:80]}: more than {MAX_FUNCTION_CALLS} calls are open",
                    surfaceId=surface_id,
                )
                return None
            self.ask(name, arguments, catalog_id, surface_id, key, has_secrets)
        return None

    def ask(
        self,
        name: str,
        arguments: dict[str, Any],
        catalog_id: str,
        surface_id: str,
        key: str = "",
        has_secrets: bool = False,
    ) -> AgentCall:
        """Write a call of a function of the agent.

        Args:
            name: The function.
            arguments: Its arguments, worked out already.
            catalog_id: The catalog that the call belongs to.
            surface_id: The interface that calls.
            key: The same for equal calls of a value, empty for a button.
            has_secrets: Whether a password may be in the arguments.

        Returns:
            The call.
        """
        call_id = str(uuid4())
        function = {"@call": name, "catalogId": catalog_id, "args": arguments}
        message = {
            "version": _VERSION,
            "callAgentFunction": {
                "surfaceId": surface_id,
                "functionCallId": call_id,
                "callFunction": function,
            },
        }
        call = AgentCall(call_id, message, key=key, has_secrets=has_secrets)
        self.open[call_id] = call
        return call

    @property
    def has_wishes(self) -> bool:
        """Whether a value or a check waits for a call that was not sent."""
        return any(not call.is_sent for call in self.open.values())

    def take_wishes(self) -> list[AgentCall]:
        """Return the calls that go to the agent now, and note that they are sent.

        Returns:
            The calls.
        """
        wishes = [call for call in self.open.values() if not call.is_sent]
        for call in wishes:
            call.is_sent = True
        return wishes

    def settle(self, call_id: str, body: dict[str, Any]) -> None:
        """Take the answer of the agent to one of the open calls.

        Args:
            call_id: The call.
            body: The answer, with `value` or `error`.
        """
        call = self.open.pop(call_id, None) or self.closed.pop(call_id)
        if call.widget_id:
            self.closed[call_id] = call
            self.words.pop(call.widget_id, None)
        error = body.get("error")
        value = body.get("value")
        if "value" not in body or error is not None:
            given = error.get("message") if isinstance(error, dict) else None
            reason = given if isinstance(given, str) and given else "it has no value"
            self.fail("EXPRESSION_ERROR", reason, functionCallId=call_id)
            value = None
            if call.widget_id:
                self.words[call.widget_id] = (reason[:_MAX_WORDS], True)
        elif call.widget_id and isinstance(value, str) and value.strip():
            self.words[call.widget_id] = (value[:_MAX_WORDS], False)
        self._keep(call, value)

    def knows(self, call_id: str) -> bool:
        """Tell whether an answer of the agent belongs here.

        Args:
            call_id: The id of the call that it answers.

        Returns:
            True for an open call, and for one of a button that can be asked again.
        """
        return call_id in self.open or call_id in self.closed

    def press(self) -> None:
        """Forget what the last pressed button left, before the next one is pressed."""
        self.has_waited = False
        self.words.clear()
        self.closed.clear()

    def give_up(self, words: str, *, is_over: bool) -> bool:
        """End the calls that have no answer when the work of the agent ends.

        Args:
            words: What stands below a button that waited.
            is_over: Whether the work ended well, so that a second try gives nothing else.

        Returns:
            Whether there was one.
        """
        is_changed = bool(self.running or self.open)
        self.running.clear()
        for call in self.open.values():
            if call.widget_id:
                self.words[call.widget_id] = (words, True)
                self.closed[call.id] = call
            else:
                self._keep(call, None)
                if not is_over:
                    self.lost.add(call.key)
        self.open.clear()
        return is_changed

    def forget_lost(self) -> bool:
        """Let the next drawing ask again for what a broken run left out.

        Returns:
            Whether there was something.
        """
        is_changed = bool(self.lost)
        for key in self.lost:
            self.answers.pop(key, None)
        self.lost.clear()
        return is_changed

    def saved_answers(self) -> list[dict[str, Any]]:
        """Return the answers that a file may hold.

        Returns:
            The interface, the key and the value of each.
        """
        return [
            {"surfaceId": json.loads(key)[0], "key": key, "value": value}
            for key, value in self.answers.items()
            if key not in self.lost and key not in self.secret_keys
        ]

    def _keep(self, call: AgentCall, value: Any) -> None:
        if call.key:
            self.answers[call.key] = value
            if call.has_secrets:
                self.secret_keys.add(call.key)

    def waits(self, widget_id: str) -> bool:
        """Tell whether the function of a button is not done.

        Args:
            widget_id: The button.

        Returns:
            True while the function runs, here or at the agent.
        """
        return widget_id in self.running or any(
            call.widget_id == widget_id for call in self.open.values()
        )


@dataclass
class _Call:
    """A Python function that the agent has called."""

    id: str
    function: CatalogFunction | None = None
    arguments: dict[str, Any] = field(default_factory=dict)
    refusal: _RefusedError | None = None


class AgentCalls:
    """The Python functions that the agent of one conversation calls, and what it has to hear.

    Each call is answered once, also after an error, a stop or a second start.
    """

    def __init__(self, catalog: Catalog | None) -> None:
        """Start without a call.

        Args:
            catalog: The functions of the application.
        """
        self.catalog = catalog
        """The functions of the application, which each page may give."""
        self._seen: dict[str, None] = {}
        self._queue: list[_Call] = []
        self._notes: list[dict[str, Any]] = []

    def restore(self, seen: Iterable[str], notes: Iterable[dict[str, Any]]) -> None:
        """Take what a saved conversation holds.

        Args:
            seen: The ids of the calls so far.
            notes: What the agent has not heard yet.
        """
        self._seen = dict.fromkeys(seen)
        self._queue = []
        self._notes = list(notes)

    @property
    def seen(self) -> list[str]:
        """The ids of the calls so far. An agent sends a list of changes again and again."""
        return list(self._seen)

    def forget(self, kept: str) -> None:
        """Forget what followed a message, after the user changed or asked it again.

        Args:
            kept: The messages that are left. An agent can use the id of a call again
                that stands in none of them.
        """
        ids = ids_of_calls(kept)
        self._seen = {call_id: None for call_id in self._seen if call_id in ids}
        self._queue, self._notes = [], []

    @property
    def unheard(self) -> list[dict[str, Any]]:
        """What the agent has not heard yet, with an error for each call that did not run."""
        stopped = "the run ended before the function was called"
        return self._notes + [
            _failure(call.id, "EXECUTION_ERROR", stopped) for call in self._queue
        ]

    def note(self, messages: Iterable[dict[str, Any]]) -> None:
        """Keep messages for the next run.

        Args:
            messages: The messages.
        """
        self._notes += messages

    def take_unheard(self) -> list[dict[str, Any]]:
        """Return what the agent has to hear now, and forget it.

        Returns:
            The messages.
        """
        messages = self.unheard
        self._notes, self._queue = [], []
        return messages

    def take(self, body: Any, data: Any = _MISSING) -> None:
        """Take a call of the agent, which `run` answers later.

        The arguments are worked out at once, because a later change of the interface may
        come before the function runs.

        Args:
            body: The content of `callRendererFunction`.
            data: The data of its interface. Without it, no interface has this id.
        """
        call_id = body.get("functionCallId") if isinstance(body, dict) else None
        if not isinstance(call_id, str) or not call_id or len(call_id) > _MAX_ID:
            _log.warning("a call of the agent has no functionCallId, and is left out")
            return
        if call_id in self._seen:
            return
        self._seen[call_id] = None
        written = body.get("callFunction")
        if not isinstance(written, dict) or not (
            isinstance(written.get("@call"), str)
            and isinstance(written.get("catalogId"), str)
            and isinstance(written.get("args", {}), dict)
        ):
            message = "callFunction needs @call, catalogId and args"
            self._notes.append(
                error_message("INVALID_FUNCTION_CALL", message, functionCallId=call_id)
            )
            return
        call = _Call(call_id)
        try:
            if len(self._queue) >= MAX_FUNCTION_CALLS:
                raise _RefusedError("EXECUTION_ERROR", "too many calls are open")
            if data is _MISSING:
                raise _RefusedError(
                    "INVALID_FUNCTION_CALL", "no interface has this surfaceId"
                )
            call.function = self._allowed(written["@call"], written["catalogId"])
            call.arguments = self._arguments(
                written.get("args", {}), written["catalogId"], data
            )
        except _RefusedError as refusal:
            call.refusal = refusal
        self._queue.append(call)

    async def run(self, on_error: Callable[[Exception], Any]) -> bool:
        """Run what the agent has called, one after the other.

        Args:
            on_error: Takes the error of a function. It is async.

        Returns:
            Whether the agent has an answer to hear.
        """
        is_answered = False
        while self._queue:
            # It leaves the queue with its answer, so a stop in between answers it too
            call = self._queue[0]
            answer = await self._answer(call, on_error)
            if call in self._queue:
                self._queue.remove(call)
                self._notes.append(answer)
                is_answered = True
        return is_answered

    async def _answer(
        self, call: _Call, on_error: Callable[[Exception], Any]
    ) -> dict[str, Any]:
        if call.refusal is not None or call.function is None:
            code = call.refusal.code if call.refusal else "INVALID_FUNCTION_CALL"
            return _failure(call.id, code, str(call.refusal or "no such function"))
        try:
            value = call.function.run(call.arguments)
            if inspect.isawaitable(value):
                value = await value
        except ArgumentsError as error:
            return _failure(call.id, "INVALID_FUNCTION_CALL", str(error))
        except Exception as error:  # noqa: BLE001 - code of the application
            _log.warning("the function %s failed", call.function.name, exc_info=True)
            await on_error(error)
            # The data of its card can hold a password, and the text can repeat it
            return _failure(call.id, "EXECUTION_ERROR", type(error).__name__)
        return _answer(call.id, value=value)

    def _allowed(self, name: str, catalog_id: Any) -> CatalogFunction:
        """Return a function that the agent may call."""
        catalog = self.catalog
        if catalog is None or catalog_id != catalog.id:
            raise _RefusedError(
                "INVALID_FUNCTION_CALL",
                f"the catalog {as_words(catalog_id)[:_MAX_ID]} is not known",
            )
        function = catalog.function(name)
        if function is None or function.called_by == "card":
            reason = "is not known" if function is None else "is only for a card"
            raise _RefusedError(
                "INVALID_FUNCTION_CALL", f"the function {name[:80]} {reason}"
            )
        return function

    def _arguments(
        self, written: dict[str, Any], catalog_id: str, data: Any
    ) -> dict[str, Any]:
        """Work out the arguments, which may hold paths and calls."""
        # Before any of them runs, so that a forbidden one stops all
        self._check_nested(written, catalog_id)

        def nested(name: str, arguments: dict[str, Any], named: Any) -> Any:
            function = self._allowed(name, named or catalog_id)
            refusal = _RefusedError(
                "EXECUTION_ERROR", f"{name} is async and cannot be an argument"
            )
            if function.is_async:
                raise refusal
            try:
                return function._run_at_once(arguments)
            except AsyncResultError as error:
                raise refusal from error
            except ArgumentsError as error:
                raise _RefusedError("INVALID_FUNCTION_CALL", str(error)) from error
            except Exception as error:
                _log.warning("the function %s failed", name, exc_info=True)
                raise _RefusedError("EXECUTION_ERROR", type(error).__name__) from error

        values = Values(data, is_v1=True, work=Work(), own=nested)
        try:
            # A copy, because the data can change before the function runs
            return deepcopy(
                {key: values.value(v, Scope(), 1) for key, v in written.items()}
            )
        except (InterfaceError, UnknownFunctionError, PatternError) as error:
            raise _RefusedError("EXECUTION_ERROR", str(error)) from error

    def _check_nested(self, value: Any, catalog_id: str, depth: int = 0) -> None:
        """Refuse a function in the arguments that the agent may not call."""
        if depth > MAX_EXPRESSION_DEPTH:
            raise _RefusedError("EXECUTION_ERROR", "the arguments are nested too deep")
        if isinstance(value, dict):
            name = value.get("@call")
            if name == "@index":
                raise _RefusedError("EXECUTION_ERROR", "@index stands in no list")
            if isinstance(name, str):
                self._allowed(name, value.get("catalogId", catalog_id))
            value = list(value.values())
        for entry in value if isinstance(value, list) else []:
            self._check_nested(entry, catalog_id, depth + 1)
