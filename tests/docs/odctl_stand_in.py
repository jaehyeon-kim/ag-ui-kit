"""An MCP server with the tools of `odctl mcp --allow-changes` and saved results.

The tests of the two examples on odctl use it, so they need no Docker. Its `up` starts
the containers of Kafka one after the other, and `ps` lists them. `test_examples_services.py`
compares the names and parameters of its tools with those of the real server.
"""

import asyncio
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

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
    """The stand-in, with the calls of `up` that it received.

    Args:
        seconds: How long each container takes to start.
        broken: The service that does not start, so that `up` fails.
        is_blind: Whether `ps` fails.
    """

    def __init__(
        self, seconds: float = 0, broken: str | None = None, is_blind: bool = False
    ) -> None:
        self.started: list[list[str]] = []
        self._seconds, self._broken = seconds, broken
        self.is_blind = is_blind
        self._containers: list[dict[str, Any]] = []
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
            services = [
                {"name": name, "image": name, "ports": [f"{host}:{inside}"]}
                for name, _, _, host, inside in _KAFKA_LITE
            ]
            return {"profile": profile, "services": services}

        @tool()
        def ps(profiles: list[str] | None = None) -> dict[str, Any]:
            """Show the containers of some profiles, or of all."""
            if self.is_blind:
                raise ToolError("Docker does not answer")
            return {
                "active_profiles": ["kafka-lite"] if self._containers else [],
                "containers": self._containers,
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
        async def up(profiles: list[str], pull: bool = False) -> str:
            """Start profiles."""
            self.started.append(profiles)
            for name, state, health, host, inside in _KAFKA_LITE:
                container = _container(name, "created", None, host, inside)
                self._containers.append(container)
                await asyncio.sleep(self._seconds)
                if name == self._broken:
                    container["state"] = "exited"
                    raise ToolError(f"{name} did not start")
                container |= {"state": state, "health": health}
            return "All requested profiles successfully started!"

        @tool()
        def down(profiles: list[str], volumes: bool = False) -> str:
            """Stop profiles."""
            raise AssertionError("no example may call down")
