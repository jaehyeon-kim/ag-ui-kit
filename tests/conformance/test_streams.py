"""Runs the conformance streams of the AG-UI 1.0 specification through the client."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from ag_ui.core import RunAgentInput

from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.errors import StreamError
from ag_ui_kit.client.run_state import RunState

STREAMS = Path(__file__).parent / "streams"
FIXTURES = {
    path.stem: json.loads(path.read_text(encoding="utf-8"))
    for path in sorted(STREAMS.glob("*.json"))
}

# Expectations this client does not take over, with the reason. The specification permits
# translation for agents older than 1.0, and ag-ui-kit supports 1.0 only.
_OLD_PEER = "translates for an agent older than AG-UI 1.0, which is not supported"
DIFFERENCES: dict[str, tuple[set[str], str]] = {
    "era-0-0-39-flattens-content": ({"warnings", "request"}, _OLD_PEER),
    "era-0-0-45-thinking-translated": ({"messages"}, _OLD_PEER),
    "era-0-0-47-upgrades-binary-content": ({"request"}, _OLD_PEER),
    "era-0-0-57-subagent-dropped-with-warning": (
        {"warnings", "eventTypesAbsent"},
        _OLD_PEER,
    ),
    "era-current-peer-keeps-modern-content": (
        {"request"},
        "upgrades binary parts, which the models of AG-UI 1.0 do not have",
    ),
    "era-pinned-peer-omits-protocol-version": ({"requestAbsentPaths"}, _OLD_PEER),
}

# The specification says that an unknown role is left out. This stream holds what its reference
# implementation does instead, and names that a gap.
RULE_OF_THE_SPECIFICATION: dict[str, dict[str, Any]] = {
    "unknown-enum-value-role-fatal": {
        "outcome": "completed",
        "warnings": ["/role"],
        "messageCount": 1,
    }
}

# The streams quote the validator of the TypeScript client. Pydantic says the same in other
# words.
ERROR_WORDS = {
    "expected object, received array": "should be an object, got [",
    'expected \\"reasoning\\"': "should be 'reasoning'",
}


def _run_input(fixture: dict[str, Any]) -> RunAgentInput:
    """Build the request a fixture starts from, without parts older than AG-UI 1.0."""
    given = json.loads(json.dumps(fixture.get("input", {})))
    for message in given.get("messages", []):
        if isinstance(message.get("content"), list):
            message["content"] = [
                p for p in message["content"] if p["type"] != "binary"
            ]
    values = {
        "threadId": "thread",
        "runId": "run",
        "state": {},
        "messages": [],
        "tools": [],
        "context": [],
        "forwardedProps": {},
        "protocolVersion": "1.0",
        **given,
    }
    return RunAgentInput.model_validate(values)


def _at(value: Any, path: str) -> tuple[bool, Any]:
    """Return whether a dotted path exists in a JSON value, and what is there."""
    for part in path.split("."):
        if isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        elif isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return False, None
    return True, value


def _assert_subset(expected: Any, actual: Any, path: str = "") -> None:
    """Compare lists by length and element, and objects by the keys that are expected."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: {actual!r} is not an object"
        for key, value in expected.items():
            assert key in actual, f"{path}.{key} is missing in {actual!r}"
            _assert_subset(value, actual[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"{path}: {actual!r} is not a list"
        assert len(actual) == len(expected), f"{path}: {actual!r}"
        for index, value in enumerate(expected):
            _assert_subset(value, actual[index], f"{path}.{index}")
    else:
        assert actual == expected, path


def test_the_corpus_is_complete() -> None:
    """Every stream the specification lists is here, and no difference is out of date."""
    manifest = (STREAMS / "MANIFEST.txt").read_text(encoding="utf-8").splitlines()
    listed = {line.strip() for line in manifest if line.strip().endswith(".json")}
    assert listed == {f"{name}.json" for name in FIXTURES}
    for name, (keys, _) in DIFFERENCES.items():
        assert keys <= set(FIXTURES[name]["expect"]), name


@pytest.mark.parametrize("name", FIXTURES)
async def test_stream(name: str) -> None:
    """The client does with the stream what the specification expects."""
    fixture = FIXTURES[name]
    ignored = DIFFERENCES.get(name, (set(), ""))[0]
    expected = RULE_OF_THE_SPECIFICATION.get(name, fixture["expect"])
    expect = {key: value for key, value in expected.items() if key not in ignored}
    requests: list[Any] = []
    body = "".join(f"data: {json.dumps(event)}\n\n" for event in fixture["stream"])

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, headers=headers, content=body.encode())

    warnings: list[str] = []
    agent = HttpAgent(
        "http://agent.test/",
        transport=httpx.MockTransport(answer),
        warn=warnings.append,
    )
    run_input = _run_input(fixture)
    state = RunState(run_input.messages, run_input.state)
    events: list[dict[str, Any]] = []
    error: StreamError | None = None
    try:
        async for event in agent.run(run_input):
            events.append(event.model_dump(mode="json", by_alias=True))
            state.apply(event, warnings.append)
    except StreamError as raised:
        error = raised

    messages = [m.model_dump(mode="json", by_alias=True) for m in state.messages]
    outcome = "completed" if error is None else "failed"
    assert outcome == expect.pop("outcome"), f"{error} {warnings}"
    for key, value in expect.items():
        match key:
            case "errorContains":
                assert ERROR_WORDS.get(value, value) in str(error)
            case "runError":
                failures = [e["message"] for e in events if e["type"] == "RUN_ERROR"]
                assert failures
                assert value is True or any(value in failure for failure in failures)
            case "eventTypes":
                assert [event["type"] for event in events] == value
            case "eventTypesAbsent":
                assert not {event["type"] for event in events} & set(value)
            case "eventPaths":
                for path, wanted in value.items():
                    assert _at(events, path) == (True, wanted), path
            case "eventAbsentPaths":
                assert not [path for path in value if _at(events, path)[0]]
            case "warnings":
                for text in value:
                    assert any(text in warning for warning in warnings), warnings
            case "noWarnings":
                assert warnings == []
            case "messageCount":
                assert len(messages) == value, messages
            case "messages":
                _assert_subset(value, messages)
            case "messageAbsentPaths":
                assert not [path for path in value if _at(messages, path)[0]]
            case "state":
                _assert_subset(value, state.state)
            case "request":
                _assert_subset(value, requests[0])
            case "requestAbsentPaths":
                assert not [path for path in value if _at(requests[0], path)[0]]
            case _:
                pytest.fail(f"unknown expectation {key}")
