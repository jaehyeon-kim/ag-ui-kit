"""The core: an AG-UI client, the state of a chat, front-end tools and approvals."""

from ag_ui_kit.client.agent import Agent, HttpAgent
from ag_ui_kit.client.check import check_stream
from ag_ui_kit.client.errors import (
    AgentError,
    AgUiKitError,
    ChatBusyError,
    MissingExtraError,
    StreamError,
)
from ag_ui_kit.client.items import Interaction
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.scripted import ScriptedAgent
from ag_ui_kit.client.session import ChatSession
from ag_ui_kit.client.tools import FrontendTool, frontend_tool

__all__ = [
    "AgUiKitError",
    "Agent",
    "AgentError",
    "ChatBusyError",
    "ChatSession",
    "ComponentRegistry",
    "FrontendTool",
    "HttpAgent",
    "Interaction",
    "Labels",
    "MissingExtraError",
    "ScriptedAgent",
    "StreamError",
    "check_stream",
    "frontend_tool",
]
