"""Settings that more than one module of ag-ui-kit uses, each with the reason for its value."""

import re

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

HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
"""The name of a header, which is a token (RFC 9110, section 5.1)."""

HEADER_VALUE = re.compile(r"[\x21-\x7e](?:[\t\x20-\x7e]*[\x21-\x7e])?")
"""The value of a header, which has no control character (RFC 9110, section 5.5)."""

OWN_HEADERS = frozenset(
    {
        "accept",
        "connection",
        "content-length",
        "content-type",
        "transfer-encoding",
    }
)
"""Headers that a run sets itself. Another value would break it."""

MAX_TOOL_ROUNDS = 20
"""Runs in a row that front-end tools may start for one message of the user, so an agent that
calls the same tool again and again stops."""

KEEP_RUNNING = 3600.0
"""Seconds that a run on the web goes on while no page shows its conversation. Long work of an
agent ends within an hour, and a run that hangs would otherwise cost money until the server
stops."""

KEEP_TAB = 3600.0
"""Seconds that the conversation of a closed page is kept for its browser tab. Whoever comes
back later finds it in the list of conversations."""

MAX_SEARCH_WORDS = 10
"""Words that a search of the conversations looks for. Each one reads every text again."""

OLD_DAYS = 30
"""Days without a change after which the list of conversations offers to delete one."""

STORE_CLEANING = 3600.0
"""Seconds between two deletions of the conversations that are older than `keep_days`, which
is counted in days."""

STORE_TIMEOUT = 2.0
"""Seconds to wait for a file of conversations that another program writes to. A write takes
a few milliseconds, and the user waits for it."""

MAX_ATTACHMENT_SIZE = 5 * 1024 * 1024
"""Bytes of one file that the user sends, unless the application sets another limit. AG-UI
has no place to keep a file, so each later run of the conversation sends it again."""

MAX_ATTACHMENTS = 5
"""Files of one message, unless the application sets another limit."""

MAX_FILE_NAME_LENGTH = 120
"""Characters of the name of a file, so that one name does not fill the chat."""

MAX_TITLE_LENGTH = 80
"""Characters of the title of a conversation, about two lines of the list beside the chat."""

MAX_SUBAGENT_DEPTH = 4
"""Sub-agents that a chat shows one inside the other. A deeper one stands beside the last of
them, because a narrow window has no room to indent it further."""

CAPABILITIES_TIMEOUT = 5.0
"""Seconds an agent has to say what it supports. The first message waits for it, and a chat
works without it."""

MAX_RECORDING_SECONDS = 600
"""Seconds that an application may let a user speak at once."""

MAX_RECORDING_SIZE = 20 * 1024 * 1024
"""Bytes of one recording. Ten minutes have 2.4 MB as the chat asks for them, and more in a
browser that chooses the quality itself."""

MAX_SURFACES = 20
"""Interfaces that an agent may draw in one place of the chat."""

MAX_COMPONENTS = 1000
"""Components that one interface of an agent may have. A long form has fewer than 100."""

MAX_SURFACE_SIZE = 1024 * 1024
"""Characters of JSON that describe the interfaces of one place, with all later changes."""

MAX_SURFACE_DEPTH = 50
"""Components inside each other, and the steps of a path into the data. It is the default of
the A2UI specification for components."""

MAX_EXPRESSION_DEPTH = 20
"""Functions inside each other in one value of an interface. The specification allows 100,
and Python would then come near its own limit."""

MAX_DRAWN_PARTS = 500
"""Texts, fields, buttons and rows that one place of the chat draws. A template repeats a
component for each entry of a list, so a short description could fill the page."""

MAX_SURFACE_WORK = 500_000
"""Characters that the values of an interface may give in one drawing. A value of 1 MB that
a thousand components name would otherwise fill the memory."""

MAX_PATTERN_LENGTH = 256
"""Signs of a pattern for a field of an interface, as the A2UI specification says."""

MAX_PATTERN_VALUE = 4096
"""Signs of a text that is checked with a pattern, as the A2UI specification says."""

MAX_PATTERN_STEPS = 200_000
"""Steps of all such checks in one click or in one drawing together, which take less than a
tenth of a second. A step is a position in the text that a part of a pattern handles."""

MAX_FUNCTION_RUNS = 5
"""Runs that calls between a card and the agent may start for one message or click of the user.
Each run costs tokens, and nobody has asked for it. CopilotKit has the same limit."""

MAX_FUNCTION_CALLS = 20
"""Such calls that may be open at once. A list with a call in each row could start hundreds."""

MAX_PAGE_SIZE = 4 * 1024 * 1024
"""Characters of one page of an agent. An MCP app holds its scripts, and one with a library for
maps has 2 to 3 MB."""

MAX_PAGE_TEXT = 4000
"""Characters of the text beside a page, and of a message that a page writes for the user."""

MAX_PAGE_HEIGHT = 800
"""Pixels that a page may take in the chat. A taller one scrolls inside its frame."""

MAX_PAGE_CALLS = 4
"""Calls of a tool that one page may have open at once."""

MAX_PAGE_FILES = 5
"""Files that a page may offer the user at once. More names do not fit into one question."""

MAX_VIEW_STATE = 65_536
"""Bytes of the state that an MCP app keeps with the conversation. The draft of MCP Apps asks for
at least as much, and each save writes the whole conversation."""

PAGE_GOODBYE = 0.5
"""Seconds that a page gets to save its work before it is removed. An app that answers does so in
a few milliseconds, and the user waits for this time with one that does not."""

PAGE_TIMEOUT = 60.0
"""Seconds to wait for the MCP server of a page, for example until it has called a tool."""

MAX_USAGE_MODELS = 20
"""Models whose tokens a conversation counts apart. The tokens of more models are added
up together, because each name is saved with the conversation."""

MAX_USAGE_LABEL = 100
"""Characters of the name of a model or a provider, which the agent writes."""

MAX_INSPECTED_RUNS = 20
"""Runs that the inspector of a chat keeps."""

MAX_INSPECTED_SIZE = 10 * 1024 * 1024
"""Bytes in memory of all events that the inspector keeps."""

MAX_INSPECTED_TEXT = 100_000
"""Characters of one event, or of the state, that the inspector shows. The saved file has
the whole event."""

DEFAULT_TITLE = "Chat"
"""Title of a chat whose agent and options name none."""
