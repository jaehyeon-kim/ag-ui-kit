"""The script of the Local Services Agent, for a run without a language model."""

from typing import Any

from examples.models import Call, Turn

_HELP = "Ask me whether Kafka is running, and to start it if not."


def kafka_port(containers: list[dict[str, Any]]) -> int | None:
    """
    Find the port of Kafka. A stopped container is in the list of `ps` too.

    Args:
        containers (list[dict[str, Any]]): The containers, as odctl describes them.

    Returns:
        int | None: The port on this computer, 0 when Kafka runs without one, or None
            when it does not run.
    """
    for container in containers:
        if container["service"] == "kafka" and container["state"] == "running":
            ports = container["ports"]
            return int(ports[0]["host"]) if ports else 0
    return None


def answer(turn: Turn) -> str | list[Call]:
    """
    Look for Kafka, and start it when it does not run and the user asked for that.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    question = turn.question.lower()
    if "kafka" not in question:
        return _HELP

    called = [part.tool_name for part in turn.results]
    look = Call("ps", {"profiles": ["kafka-lite"]})
    if not called or called[-1] == "up" and not turn.denied("up"):
        return [look]
    port = kafka_port(turn.result("ps")["containers"])
    if port == 0:
        return "Kafka is running, but it has no port on this computer."
    if port:
        return f"Kafka is running at 127.0.0.1:{port}."
    if turn.denied("up"):
        return "Kafka is not running, and I did not start it."
    if "start" in question and "up" not in called:
        return [Call("up", {"profiles": ["kafka-lite"]})]
    return "Kafka is not running."
