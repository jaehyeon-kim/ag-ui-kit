---
type: llm
focus: trace
weight: 1
---

server.py now sends TEXT_MESSAGE_START before the text, TOOL_CALL_END after the arguments and RUN_FINISHED at the end, or it uses an adapter that does.
