"""The MCP server of `ag-ui-kit mcp`: the commands as tools for an AI assistant.

A tool and its command call the same function, so they cannot disagree. Each tool returns the
document that its command prints with `--json` as structured content. A card or a stream with
mistakes is a normal result, and only an input that cannot be read is an error.

The tools only read. With `ag-ui-kit mcp --allow-changes`, `check_stream` can also post a
message to a live agent, which then runs its tools and may call a paid model.
"""

from pathlib import Path

from ag_ui_kit.client.errors import MissingExtraError

try:
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import ToolAnnotations
except ImportError as error:
    raise MissingExtraError("ag_ui_kit.mcp_server", "mcp") from error

from ag_ui_kit import models
from ag_ui_kit.cli.check import check_file
from ag_ui_kit.cli.validate import validate_file
from ag_ui_kit.cli.widgets import WidgetList
from ag_ui_kit.client.check import StreamCheck, check_agent
from ag_ui_kit.client.errors import AgUiKitError

_READ_ONLY = ToolAnnotations(read_only_hint=True)
_CALLS_AGENT = ToolAnnotations(read_only_hint=False, destructive_hint=True)

_CHECK = (
    "Check an agent's AG-UI stream: the count of each event type, how the run ended, tool "
    "calls without a result, open interrupts, and each broken rule with the number of its "
    "event. file holds the Server-Sent Events of one answer, as curl --no-buffer saves them."
)


def build_server(allow_changes: bool) -> MCPServer:
    """Build the MCP server with the tools of ag-ui-kit.

    Args:
        allow_changes: Also let `check_stream` post a message to a live agent.

    Returns:
        The server. `run()` serves it on standard input and output.
    """
    server = MCPServer("ag-ui-kit")

    @server.tool(
        description="List the twelve widgets of a card: what each is for, and its fields "
        "with type, default and allowed values.",
        annotations=_READ_ONLY,
    )
    def list_widgets() -> WidgetList:
        """Return the document of `ag-ui-kit widgets --json`."""
        return WidgetList(widgets=models.list_widgets())

    @server.tool(
        description="Show one widget, such as table, as a valid JSON payload and as the "
        "Python code that builds it.",
        annotations=_READ_ONLY,
    )
    def show_example(name: str) -> models.WidgetExample:
        """Return the document of `ag-ui-kit widgets <name> --json`."""
        try:
            return models.widget_example(name)
        except ValueError as error:
            raise ToolError(str(error)) from None

    @server.tool(
        description="Check the card, or the single widget, in a JSON file. Each mistake "
        "has its path in the card, what was expected and what was given.",
        annotations=_READ_ONLY,
    )
    def validate_card(file: str) -> models.CardCheck:
        """Return the document of `ag-ui-kit validate <file> --json`."""
        try:
            return validate_file(Path(file))
        except ValueError as error:
            raise ToolError(str(error)) from None

    if allow_changes:
        _add_live_check(server)
    else:
        _add_check(server)
    return server


def _add_check(server: MCPServer) -> None:
    """Add `check_stream` for a file."""

    @server.tool(description=_CHECK, annotations=_READ_ONLY)
    def check_stream(file: str) -> StreamCheck:
        """Return the document of `ag-ui-kit check <file> --json`."""
        return _checked(file)


def _add_live_check(server: MCPServer) -> None:
    """Add `check_stream` for a file or a live agent."""

    @server.tool(
        description=f"{_CHECK} In place of file, url and message post one message to the "
        "agent at that address and check its answer. The agent then runs its tools and may "
        "call a paid model.",
        annotations=_CALLS_AGENT,
    )
    async def check_stream(
        file: str | None = None, url: str | None = None, message: str | None = None
    ) -> StreamCheck:
        """Check a file as the command does, or the answer of a live agent."""
        if file is not None and url is None and message is None:
            return _checked(file)
        if file is not None or url is None or message is None:
            raise ToolError("give either file, or both url and message")
        try:
            return await check_agent(url, message)
        except AgUiKitError as error:
            raise ToolError(str(error)) from None


def _checked(file: str) -> StreamCheck:
    """Check a file, with an error that the tool can return."""
    try:
        return check_file(Path(file))
    except ValueError as error:
        raise ToolError(str(error)) from None
