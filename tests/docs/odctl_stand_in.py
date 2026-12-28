"""An MCP server with the tools of `odctl mcp --allow-changes` and saved results.

The tests of the two examples on odctl use it, so they need no Docker. Its `up` marks
Kafka as running, and `ps` then lists its containers. `test_examples_services.py`
compares the names and parameters of its tools with those of the real server.
"""

from typing import Any

from mcp.server.mcpserver import MCPServer

_KAFKA_LITE = [
    ("connect", "running", None, 8083, 8083),
    ("kafka", "running", None, 9092, 9092),
    ("kafka-ui", "running", None, 8086, 8080),
    ("karapace", "running", "healthy", 8081, 8081),
]


def _container(
    name: str, state: str, health: str | None, host: int, container: int
) -> dict[str, Any]:
    port = {"host": host, "container": container, "protocol": "tcp"}
    return {
        "name": name,
        "service": name,
        "state": state,
        "health": health,
        "ports": [port],
    }


class Odctl:
    """The stand-in, with the calls of `up` that it received."""

    def __init__(self) -> None:
        self.started: list[list[str]] = []
        self.server = MCPServer("odctl")
        self._add_tools()

    def _add_tools(self) -> None:
        tool = self.server.tool

        @tool(name="list")
        def list_profiles() -> list[dict[str, Any]]:
            """List every profile."""
            return [{"profile": "kafka-lite", "depends_on": []}]

        @tool()
        def explain(profile: str) -> dict[str, Any]:
            """Describe one profile."""
            return {"profile": profile, "services": [c[0] for c in _KAFKA_LITE]}

        @tool()
        def ps(profiles: list[str] | None = None) -> dict[str, Any]:
            """Show the containers of some profiles, or of all."""
            running = _KAFKA_LITE if self.started else []
            return {
                "active_profiles": ["kafka-lite"] if self.started else [],
                "containers": [_container(*row) for row in running],
            }

        @tool()
        def info() -> dict[str, Any]:
            """Show the odctl version and whether Docker is reachable."""
            return {"docker": {"reachable": True}}

        @tool()
        def logs(
            profiles: list[str],
            service: str | None = None,
            tail: int = 100,
            timestamps: bool = False,
            since: str | None = None,
            until: str | None = None,
        ) -> str:
            """Fetch the logs of some profiles."""
            return "kafka | started"

        @tool()
        def up(profiles: list[str], pull: bool = False) -> str:
            """Start profiles."""
            self.started.append(profiles)
            return "All requested profiles successfully started!"

        @tool()
        def down(profiles: list[str], volumes: bool = False) -> str:
            """Stop profiles."""
            raise AssertionError("no example may call down")
