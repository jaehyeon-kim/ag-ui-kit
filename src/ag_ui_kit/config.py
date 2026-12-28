"""Settings that more than one module of ag-ui-kit uses, each with the reason for its value."""

PROTOCOL_VERSION = "1.0"
"""The AG-UI version the client declares on every run. ag-ui-protocol 1.0.0 implements it."""

MAX_EVENT_SIZE = 8 * 1024 * 1024
"""Characters one event of a stream, or one streamed message, may have. An agent that never
ends an event would otherwise fill the memory. The value is the cap of AG-UI's Dart client."""

MAX_JSON_DEPTH = 100
"""Levels of nesting one event may have. Deeper JSON makes Python's own functions fail with
a RecursionError in places that do not expect it. Real events stay below 20. The limit also
holds for the state that patches build and for the JSON in the text of a tool call."""

MAX_STREAM_SIZE = 64 * 1024 * 1024
"""Characters of a whole answer that is kept as text to check it. A chat reads its events
one by one and does not need this limit."""

CONNECT_TIMEOUT = 10.0
"""Seconds to wait for a connection to the agent, so a wrong address fails at once."""

READ_TIMEOUT = 600.0
"""Seconds an agent may stay silent within a run. A tool that starts a container or runs a
simulation takes minutes, and an agent that sends no comment lines is silent all that time."""

MAX_TOOL_ROUNDS = 20
"""Runs in a row that front-end tools may start for one message of the user, so an agent that
calls the same tool again and again stops."""

STORE_TIMEOUT = 2.0
"""Seconds to wait for a file of conversations that another program writes to. A write takes
a few milliseconds, and the user waits for it."""

MAX_TITLE_LENGTH = 80
"""Characters of the title of a conversation, about two lines of the list beside the chat."""

DEFAULT_TITLE = "Chat"
"""Title of a chat whose agent and options name none."""
