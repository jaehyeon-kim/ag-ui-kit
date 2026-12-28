"""The agent of a shop behind an address that speaks AG-UI."""

import json

import uvicorn
from starlette.applications import Starlette
from starlette.responses import StreamingResponse
from starlette.routing import Route


async def run(request):
    """Answer one run."""
    body = await request.json()

    async def events():
        ids = {"threadId": body["threadId"], "runId": body["runId"]}
        yield {"type": "RUN_STARTED", **ids}
        yield {
            "type": "TOOL_CALL_START",
            "toolCallId": "c1",
            "toolCallName": "list_orders",
        }
        yield {"type": "TOOL_CALL_ARGS", "toolCallId": "c1", "delta": "{}"}
        yield {
            "type": "TOOL_CALL_RESULT",
            "messageId": "m1",
            "toolCallId": "c1",
            "content": json.dumps([{"id": 1042}]),
        }
        yield {
            "type": "TEXT_MESSAGE_CONTENT",
            "messageId": "m2",
            "delta": "One is late.",
        }
        yield {"type": "TEXT_MESSAGE_END", "messageId": "m2"}

    async def lines():
        async for event in events():
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(lines(), media_type="text/event-stream")


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
