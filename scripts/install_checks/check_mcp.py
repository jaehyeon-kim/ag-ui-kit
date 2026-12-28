"""The extra `mcp` alone builds the server, with and without its tool for a live agent."""

from ag_ui_kit.mcp_server import build_server

build_server(allow_changes=False)
build_server(allow_changes=True)
